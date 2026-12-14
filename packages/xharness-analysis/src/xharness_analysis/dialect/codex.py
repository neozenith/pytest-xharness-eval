"""The Codex dialect: how a ``codex`` rollout folds, and what its records mean.

Codex writes ``$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<ts>-<uuid>.jsonl`` with one
``token_count`` event per model call, carrying ``last_token_usage`` (that call) and
``total_token_usage`` (cumulative). A spawned subagent forks its own rollout beside the
primary, so "exactly one primary" is checked rather than assumed.

A rollout is self-contained -- the session id, model, timing and usage are all in it --
but it records no process exit code. That is the side-channel :class:`CodexSessionLog`
carries, and it is why a replay needs nothing from the stored ``result.json`` but that
one integer.
"""

from __future__ import annotations

# Standard Library
import json
import re
from typing import TYPE_CHECKING, Any

# Our Libraries
from xharness_analysis.clock import ms_between
from xharness_analysis.dialect import records as record_kinds
from xharness_analysis.dialect import threads
from xharness_analysis.dialect.base import Dialect, NativeSession, RunError, SessionLog, register
from xharness_analysis.dialect.normalise import (
    Numbered,
    ended,
    join_text,
    read_jsonl_numbered,
    summarise,
    text_of,
)
from xharness_analysis.runresult import (
    Call,
    ExecutedCommand,
    Reviewer,
    RunResult,
    Subagent,
    ToolCall,
    ToolResult,
    Usage,
)

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path

    # Our Libraries
    from xharness_analysis.capture import Captured


# Codex item types that represent the agent acting rather than talking.
_TOOL_ITEMS = {"CommandExecution", "FileChange", "Extension"}
_CALL_ITEMS = {"custom_tool_call", "function_call"}
_OUTPUT_ITEMS = {"custom_tool_call_output", "function_call_output"}
#: Where one shell command opens inside an ``exec`` script: the JSON object after it is its arguments.
_EXEC_COMMAND = re.compile(r"\bexec_command\(\s*")


def _first_payload(rollout: Path) -> dict[str, Any]:
    """The ``payload`` of a rollout's first line, its ``session_meta``; empty when unreadable."""
    try:
        with rollout.open(encoding="utf-8") as handle:
            first = json.loads(handle.readline())
    except (OSError, json.JSONDecodeError):
        return {}
    payload = first.get("payload") if isinstance(first, dict) else None
    return payload if isinstance(payload, dict) else {}


def _rollout_is_subagent(rollout: Path) -> bool:
    """A rollout another thread spawned: Codex subagents fork their own rollout files.

    The primary session's ``session_meta`` carries ``source: "exec"``; a subagent's
    carries ``source: {"subagent": {"thread_spawn": {...}}}`` and ``forked_from_id``
    naming the primary. An unreadable first line counts as primary, so a schema drift
    surfaces as "more than one primary" rather than silently dropping a candidate.
    """
    payload = _first_payload(rollout)
    if not payload:
        return False
    source = payload.get("source")
    return bool(payload.get("forked_from_id")) or (isinstance(source, dict) and "subagent" in source)


def _is_reviewer(payload: dict[str, Any]) -> bool:
    """Whether a ``session_meta`` payload opens an automatic approval reviewer's rollout (ADR 0086).

    ``--approve-for-me`` runs one beside the thread it reviews, with ``source``
    ``{"subagent": {"other": "guardian"}}`` (verified on codex-cli 0.174.0). Nothing spawned
    it, so it is never linked as a subagent.
    """
    source = payload.get("source")
    subagent = source.get("subagent") if isinstance(source, dict) else None
    return isinstance(subagent, dict) and subagent.get("other") == "guardian"


def _forked_from(payload: dict[str, Any]) -> str:
    """The thread a rollout hangs off: the one it was forked from, or the one it reviews."""
    parent = payload.get("parent_thread_id") if _is_reviewer(payload) else payload.get("forked_from_id")
    return str(parent or "")


def primary_rollout(rollouts: list[Path]) -> Path:
    """The one rollout that is the session itself, among any its subagents forked.

    A single ``codex exec`` writes one rollout per thread: the primary plus one per
    spawned subagent. The session log the harness captures is the primary's; anything
    other than exactly one primary is a hard failure, never a guess (the evidence
    contract: a mismatched session log must fail loudly).
    """
    primaries = [r for r in rollouts if not _rollout_is_subagent(r)]
    if len(primaries) != 1:
        names = ", ".join(r.name for r in rollouts)
        raise RunError(
            f"expected exactly one primary rollout under private CODEX_HOME, "
            f"found {len(primaries)} of {len(rollouts)} ({names})"
        )
    return primaries[0]


# -- folding the rollout ---------------------------------------------------------------


def _call_usage(last: dict[str, Any]) -> Usage:
    """OpenAI's ``input_tokens`` is the whole prompt; ``cached_input_tokens`` and
    ``cache_write_input_tokens`` are *subsets* of it (``input_tokens_details`` in the
    Responses API). Anthropic reports the three tiers disjointly. Split Codex's figure
    so each tier prices once and ``context_tokens`` (the tiers summed) is the prompt
    again. See docs/token-accounting.md.
    """
    cached = int(last.get("cached_input_tokens") or 0)
    written = int(last.get("cache_write_input_tokens") or 0)
    raw_input = int(last.get("input_tokens") or 0)
    return Usage(
        input_tokens=max(raw_input - cached - written, 0),
        output_tokens=int(last.get("output_tokens") or 0),
        cache_read_tokens=cached,
        cache_write_tokens=written,
        reasoning_tokens=int(last.get("reasoning_output_tokens") or 0),
    )


class _Ledger:
    """Fold a Codex rollout into per-``token_count`` calls.

    Order in the rollout is: the model's response items (reasoning, message, tool
    calls), then the tool outputs, then the ``token_count`` for that call. So the
    tool calls before a count belong to that call, and the outputs before it enter
    the *next* call's context.
    """

    def __init__(self) -> None:
        self.calls: list[Call] = []
        self.tools: dict[str, int] = {}
        self.last_total: dict[str, Any] = {}
        self._tool_calls: list[ToolCall] = []
        self._executed: list[ExecutedCommand] = []
        self._outputs: list[ToolResult] = []
        self._carried: list[ToolResult] = []
        self._text: str = ""
        self._thinking: str = ""
        self._lines: list[int] = []
        self._call_names: dict[str, str] = {}  # call_id -> tool name
        self.context_window: int | None = None
        self.tasks = 0
        self.duration_ms = 0
        self.final_text = ""
        self.ttft_ms: int | None = None
        self._boundary_ts: str | None = None  # task_started or the previous token_count: where this call's clock starts

    def line(self, line: int) -> None:
        self._lines.append(line)

    def started(self, at: str, payload: dict[str, Any]) -> None:
        self._boundary_ts = at or self._boundary_ts
        window = payload.get("model_context_window")
        if isinstance(window, int):
            self.context_window = window

    def response_item(self, p: dict[str, Any], at: str = "") -> None:
        ptype = p.get("type")
        if ptype in _CALL_ITEMS:
            name = str(p.get("name") or ptype)
            self._call_names[str(p.get("call_id") or "")] = name
            args = p.get("input") if "input" in p else p.get("arguments")
            self._tool_calls.append(
                ToolCall(
                    name=name,
                    summary=summarise(name, args),
                    input=args,
                    id=str(p.get("call_id") or ""),
                    started_at=at,
                )
            )
        elif ptype in _OUTPUT_ITEMS:
            call_id = str(p.get("call_id") or "")
            text = text_of(p.get("output"))
            tool = self._call_names.get(call_id, "unknown")
            self._outputs.append(ToolResult(tool=tool, chars=len(text), content=text, id=call_id))
            # Normally still pending (outputs precede their turn's count); else the turn just closed.
            if not ended(self._tool_calls, call_id, at) and self.calls:
                ended(self.calls[-1].tools, call_id, at)
        elif ptype == "message" and p.get("role") == "assistant":
            self._text = join_text(self._text, text_of(p.get("content")))
        elif ptype == "reasoning":
            summary = p.get("summary") or p.get("content") or []
            self._thinking = join_text(self._thinking, text_of(summary))

    def token_count(self, at: str, info: dict[str, Any]) -> None:
        last = info.get("last_token_usage") or {}
        total = info.get("total_token_usage") or {}
        if not last and not total:
            return
        if not last:
            # Older rollouts carry only the cumulative figure; this call is the step since the last one.
            last = {k: int(v) - int(self.last_total.get(k) or 0) for k, v in total.items() if isinstance(v, int)}
        if total:
            self.last_total = total
        window = info.get("model_context_window")
        if isinstance(window, int):
            self.context_window = window
        self.calls.append(
            Call(
                n=len(self.calls) + 1,
                at=at,
                usage=_call_usage(last),
                stop_reason="tool_use" if self._tool_calls else "end_turn",
                text=self._text,
                thinking=self._thinking,
                tools=self._tool_calls,
                executed=self._executed,
                results_in=self._carried,
                records=self._lines,
                latency_ms=ms_between(self._boundary_ts, at),
            )
        )
        self._boundary_ts = at or self._boundary_ts
        self._carried, self._outputs = self._outputs, []
        self._tool_calls, self._text, self._thinking, self._lines = [], "", "", []
        self._executed = []

    def item_completed(self, item: dict[str, Any]) -> None:
        kind = str(item.get("item_type") or item.get("type") or "")
        if kind in _TOOL_ITEMS:
            self.tools[kind] = self.tools.get(kind, 0) + 1
        if kind == "CommandExecution":
            # The shell's own record of what it ran, after Codex expanded whatever the model
            # wrote -- a template literal inside a code-mode ``exec``, a variable, a wrapper
            # script. It is the ground truth attribution reads (ADR 0048).
            command = item.get("command")
            if isinstance(command, list):
                command = " ".join(str(c) for c in command)
            if command:
                self._executed.append(
                    ExecutedCommand(
                        tool=kind,
                        command=str(command),
                        cwd=str(item.get("cwd") or item.get("workdir") or ""),
                    )
                )

    def event(self, rec: dict[str, Any], payload: dict[str, Any]) -> None:
        """Route one ``event_msg`` record to the handler for its payload type."""
        ptype = payload.get("type")
        at = str(rec.get("timestamp") or "")
        if ptype == "token_count":
            self.token_count(at, payload.get("info") or {})
        elif ptype == "task_started":
            self.started(at, payload)
        elif ptype == "task_complete":
            self.tasks += 1
            self.duration_ms += int(payload.get("duration_ms") or 0)
            self.final_text = str(payload.get("last_agent_message") or self.final_text)
            first_token = payload.get("time_to_first_token_ms")
            if isinstance(first_token, int | float) and self.ttft_ms is None:
                self.ttft_ms = int(first_token)
        elif ptype == "item_completed":
            self.item_completed(payload.get("item") or {})

    def finish(self) -> None:
        if not self.calls:
            return
        if self._lines:
            self.calls[-1].records.extend(self._lines)
            self._lines = []
        if self._executed:
            # A command completed after the last ``token_count`` still ran in that turn.
            self.calls[-1].executed.extend(self._executed)
            self._executed = []


def replayed_lines(records: Numbered) -> frozenset[int]:
    """The lines a forked rollout copied from its parent, before its own history starts.

    A thread spawned with its parent's history (``fork_turns``) writes that history again, with
    the parent's ``call_id``s, and its ``session_meta`` states the ``ordinal`` its own records
    start at. Read off codex-cli 0.177.4; a rollout that states none replays nothing known.
    """
    meta = next((rec.get("payload") or {} for _, rec in records if rec.get("type") == "session_meta"), {})
    start = meta.get("subagent_history_start_ordinal")
    if start is None:
        return frozenset()
    unnumbered = next((line for line, rec in records if "ordinal" not in rec), None)
    if unnumbered is not None:
        raise RunError(f"a forked rollout starts its own history at ordinal {start}, but line {unnumbered} has none")
    return frozenset(line for line, rec in records if int(rec["ordinal"]) < int(start))


def fold(records: Numbered) -> tuple[str, str, _Ledger]:
    """Fold one rollout's records into a ledger; returns (session id, model, ledger).

    The session id is the first ``session_meta``'s: a forked rollout writes its own and then
    replays its parent's, and the later one names the parent (ADR 0072). What it replays is the
    parent's work, already in the parent's ledger, so it adds no tool, text or timing here: those
    lines join the fork's first call as the context it was given.
    """
    replayed = replayed_lines(records)
    session_id: str | None = None
    model = ""
    ledger = _Ledger()
    for line, rec in records:
        ledger.line(line)
        rtype = rec.get("type")
        payload = rec.get("payload") or {}
        if rtype == "session_meta" and session_id is None:
            session_id = str(payload.get("id") or "")
        elif rtype == "turn_context":
            model = str(payload.get("model") or model)
        elif line in replayed:
            continue
        elif rtype == "response_item":
            ledger.response_item(payload, str(rec.get("timestamp") or ""))
        elif rtype == "event_msg":
            ledger.event(rec, payload)
    ledger.finish()
    return session_id or "", model, ledger


class CodexSessionLog(SessionLog):
    """A Codex rollout, the process exit code, and the subagent rollouts forked beside it.

    The rollout carries its own session id, model, timing and usage, so the only thing it
    cannot know is how the process ended. ``sub_rollouts`` is ``None`` for a captured log,
    where the forks are discovered under ``<session dir>/subagents/``.
    """

    def __init__(self, path: Path, exit_code: int, sub_rollouts: list[Path] | None = None) -> None:
        super().__init__(path)
        self.exit_code = exit_code
        self.sub_rollouts = sub_rollouts

    def to_result(self, workspace: Path, files_written: list[str]) -> RunResult:
        """Fold this rollout into a run: one :class:`Call` per ``token_count`` event."""
        records = read_jsonl_numbered(self.path)
        session_id, model, ledger = fold(records)
        total = ledger.last_total
        reported = {k: int(v) for k, v in total.items() if isinstance(v, int | float) and not isinstance(v, bool)}
        forks = self.sub_rollouts
        if forks is None:
            forks = sorted((self.path.parent / "subagents").glob("*.jsonl"))
        reviews = [r for r in forks if _is_reviewer(_first_payload(r))]
        spawned = [r for r in forks if r not in reviews]
        subagents = subagents_of(spawned, session_id, records, ledger.calls, self.path.name)

        return RunResult.folded(
            ledger.calls,
            subagents,
            reviewers=reviewers_of(reviews, session_id, {s.id for s in subagents}),
            harness="codex",
            model=model,
            session_id=session_id,
            session_log=str(self.path),
            workspace=str(workspace),
            exit_code=self.exit_code,
            duration_ms=ledger.duration_ms,
            final_text=ledger.final_text,
            tool_calls=ledger.tools,
            files_written=files_written,
            harness_reported_cost_usd=None,
            reported_usage=reported,
            reported_turns=ledger.tasks,
            record_kinds=(kinds := CODEX.census([rec for _, rec in records])),
            compactions=record_kinds.compactions(kinds),
            context_window=ledger.context_window,
            ttft_ms=ledger.ttft_ms,
            api_duration_ms=ledger.duration_ms or None,
        )


#: The tool a thread calls to spawn another, under either spawn shape.
SPAWN_TOOL = "spawn_agent"


def spawns_in(thread: str, own_id: str, records: Numbered, calls: list[Call], where: str) -> list[threads.Spawn]:
    """Every spawn one thread's rollout logged, in either of Codex's two shapes.

    A code-mode ``exec`` that calls the spawn tool completes a ``CollabAgentToolCall`` item
    naming each new thread's id in ``receiver_thread_ids``. A direct ``spawn_agent`` call is
    answered by an output naming the new thread's ``task_name``, which is the spawned
    rollout's ``agent_path``. Only an item this thread sent is its own spawn, and a direct
    call whose output names no task spawned nothing.
    """
    spawns: list[threads.Spawn] = []
    direct: dict[str, int] = {}  # call_id -> the line of the spawn call
    replayed = replayed_lines(records)
    for line, rec in records:
        if line in replayed:  # its parent's spawns, linked from the parent's own rollout
            continue
        payload = rec.get("payload") or {}
        item = payload.get("item") or {}
        if (
            payload.get("type") == "item_completed"
            and item.get("type") == "CollabAgentToolCall"
            and item.get("tool") == SPAWN_TOOL
            and item.get("sender_thread_id") == own_id
        ):
            turn = threads.turn_of_line(calls, line, where)
            spawns += [
                threads.Spawn(thread=thread, turn=turn, id=str(item.get("id") or ""), key=str(receiver))
                for receiver in item.get("receiver_thread_ids") or []
            ]
        elif rec.get("type") != "response_item":
            continue
        elif payload.get("type") in _CALL_ITEMS and payload.get("name") == SPAWN_TOOL:
            direct[str(payload.get("call_id") or "")] = line
        elif payload.get("type") in _OUTPUT_ITEMS and (call_id := str(payload.get("call_id") or "")) in direct:
            task = _task_name(payload.get("output"))
            if task:
                turn = threads.turn_of_line(calls, direct[call_id], where)
                spawns.append(threads.Spawn(thread=thread, turn=turn, id=call_id, key=task))
    return spawns


def _task_name(output: Any) -> str:
    """The ``task_name`` a direct spawn's output names, or empty for an output that spawned nothing."""
    try:
        parsed = json.loads(text_of(output))
    except json.JSONDecodeError:
        return ""
    return str(parsed.get("task_name") or "") if isinstance(parsed, dict) else ""


def subagents_of(
    rollouts: list[Path], primary_id: str, primary: Numbered, primary_calls: list[Call], where: str
) -> list[Subagent]:
    """Fold each forked rollout into a subagent ledger, linked to its spawn (ADR 0072).

    A fork's ``session_meta`` carries its own id and, under ``source.subagent.thread_spawn``,
    the ``parent_thread_id`` that spawned it, its ``agent_path`` and nickname. Its spawn is
    found in that parent's rollout by either id or path (:func:`spawns_in`), so a fork that
    spawns its own threads is linked exactly as the primary's are.
    """
    spawns = spawns_in(threads.PRIMARY, primary_id, primary, primary_calls, where)
    folded: list[tuple[Path, dict[str, Any], Numbered, str, str, _Ledger]] = []
    for rollout in rollouts:
        records = read_jsonl_numbered(rollout)
        meta = next((rec.get("payload") or {} for _, rec in records if rec.get("type") == "session_meta"), {})
        # The last turn_context is the thread's own: a fork first replays its parent's, so
        # the earlier one names the parent's model, not the one that answered (ADR 0065).
        session_id, model, ledger = fold(records)
        thread_id = session_id or str(meta.get("id") or "")
        spawns += spawns_in(thread_id, thread_id, records, ledger.calls, rollout.name)
        folded.append((rollout, meta, records, thread_id, model, ledger))

    def thread(meta: dict[str, Any], thread_id: str, name: str) -> threads.Thread:
        source = meta.get("source")
        spawn = ((source.get("subagent") or {}).get("thread_spawn") or {}) if isinstance(source, dict) else {}
        parent = str(spawn.get("parent_thread_id") or "")
        if not parent:
            raise threads.SubagentMismatch(f"forked rollout {name} names no parent_thread_id")
        path = str(spawn.get("agent_path") or "")
        return threads.Thread(
            id=thread_id,
            parent=threads.PRIMARY if parent == primary_id else parent,
            keys=frozenset({thread_id, path}) - {""},
        )

    links = threads.link(spawns, (thread(meta, tid, r.name) for r, meta, _, tid, _, _ in folded))
    subs: list[Subagent] = []
    for rollout, meta, records, thread_id, model, ledger in folded:
        placed = links[thread_id]
        started_at, ended_at = threads.span(records, rollout.name)
        spawn = ((meta.get("source") or {}).get("subagent") or {}).get("thread_spawn") or {}
        subs.append(
            Subagent.folded(
                ledger.calls,
                agent=str(spawn.get("agent_nickname") or meta.get("agent_nickname") or "subagent"),
                id=thread_id,
                log=str(rollout),
                spawned_by=placed.spawn.id,
                parent=placed.spawn.thread,
                depth=placed.depth,
                parent_turn=placed.parent_turn,
                started_at=started_at,
                ended_at=ended_at,
                description=str(spawn.get("agent_path") or meta.get("agent_path") or ""),
                model=model,
            )
        )
    return subs


def reviewers_of(rollouts: list[Path], primary_id: str, spawned: set[str]) -> list[Reviewer]:
    """Fold each automatic reviewer's rollout, checked against the thread it reviewed (ADR 0086).

    A reviewer naming a thread this session does not have is another run's evidence, so it
    stops the fold as an unlinked subagent does (ADR 0072).
    """
    found: list[Reviewer] = []
    for rollout in rollouts:
        records = read_jsonl_numbered(rollout)
        thread_id, model, ledger = fold(records)
        parent = _forked_from(_first_payload(rollout))
        if parent != primary_id and parent not in spawned:
            raise threads.SubagentMismatch(
                f"reviewer rollout {rollout.name} reviews thread {parent or '(unnamed)'}, not one of this session's"
            )
        started_at, ended_at = threads.span(records, rollout.name)
        found.append(
            Reviewer(
                id=thread_id,
                log=str(rollout),
                parent=threads.PRIMARY if parent == primary_id else parent,
                model=model,
                reviews=ledger.tasks,
                usage=Usage.total(c.usage for c in ledger.calls),
                started_at=started_at,
                ended_at=ended_at,
            )
        )
    return sorted(found, key=lambda r: (r.started_at, r.id))


# -- record classification -------------------------------------------------------------


def _classify(rec: dict[str, Any]) -> str:
    rtype = str(rec.get("type") or "unknown")
    payload = rec.get("payload") or {}
    if rtype == "response_item":
        sub = str(payload.get("type") or "unknown")
        if sub == "message":
            role = str(payload.get("role") or "unknown")
            injected = role == "user" and record_kinds.leading_tag(record_kinds.message_text(payload.get("content")))
            return f"codex/response_item/message/{role}{'/injected' if injected else ''}"
        return f"codex/response_item/{sub}"
    if rtype == "event_msg":
        sub = str(payload.get("type") or "unknown")
        if sub == "item_completed":
            item = payload.get("item") or {}
            kind = str(item.get("item_type") or item.get("type") or "unknown")
            injected = kind == "UserMessage" and record_kinds.leading_tag(
                record_kinds.message_text(item.get("content"))
            )
            return f"codex/event_msg/item_completed/{kind}{'/injected' if injected else ''}"
        return f"codex/event_msg/{sub}"
    return f"codex/{rtype}"


#: One step of an object literal, whitespace first: a bare key, a quoted key, or a ``}``.
_KEY_OR_CLOSE = re.compile(r"\s*(?:(?P<bare>[A-Za-z_$][\w$]*)|(?P<quoted>\")|(?P<close>\}))")
#: What follows a key (``:``) or a value (``,`` or ``}``), whitespace first.
_PUNCT = re.compile(r"\s*([:,}])\s*")


def _object_literal(text: str, at: int) -> dict[str, Any] | None:
    """The JavaScript object literal starting at ``text[at]``, or None when it is not one this reads.

    Keys may be bare (``{cmd: "ls"}``, as the model often writes them) or quoted; values are
    JSON, which every string, number and array the ``exec`` scripts pass is.
    """
    if text[at : at + 1] != "{":
        return None
    decoder = json.JSONDecoder()
    out: dict[str, Any] = {}
    pos = at + 1
    try:
        while (key := _KEY_OR_CLOSE.match(text, pos)) and not key.group("close"):
            if key.group("bare"):
                name, pos = key.group("bare"), key.end()
            else:
                name, pos = decoder.raw_decode(text, key.end() - 1)
            colon = _PUNCT.match(text, pos)
            if colon is None or colon.group(1) != ":":
                return None
            out[str(name)], pos = decoder.raw_decode(text, colon.end())
            after = _PUNCT.match(text, pos)
            if after is None or after.group(1) == ":":
                return None
            if after.group(1) == "}":
                return out
            pos = after.end()
    except json.JSONDecodeError:
        return None
    return out if key else None


# -- the dialect -----------------------------------------------------------------------


class CodexDialect(Dialect):
    """A Codex rollout: self-contained but for the exit code, one rollout per thread."""

    name = "codex"
    shell_tools = frozenset({"exec", "shell", "CommandExecution", "bash", "exec_command"})
    persistent_shells = frozenset()  # every exec runs in its own process at ``workdir``

    home_env = "CODEX_HOME"
    home_default = ".codex"

    def native_logs(self, home: Path) -> list[Path]:
        """``<home>/sessions/YYYY/MM/DD/rollout-*.jsonl``, primaries only: a fork is its parent's subagent."""
        return sorted(r for r in home.glob("sessions/*/*/*/rollout-*.jsonl") if not _rollout_is_subagent(r))

    def recognises(self, log: Path, first: dict[str, Any]) -> bool:
        """A rollout opens with its ``session_meta`` record."""
        return first.get("type") == "session_meta"

    def session_from_native(self, log: Path) -> NativeSession:
        """A rollout and the forks it spawned, found anywhere in the same ``sessions/`` tree.

        A fork names the thread it was forked from as ``forked_from_id``: the primary for a
        depth-1 thread, its own parent for a nested one (verified on codex-cli 0.155 rollouts).
        A reviewer names the thread it reviews as ``parent_thread_id`` instead (ADR 0086).
        So the forks are every rollout whose chain of either reaches the primary,
        read one first line per rollout. The exit code is the one fact no rollout records.
        """
        root = next((p for p in log.parents if p.name == "sessions"), log.parent)
        parent_of = {r: _forked_from(_first_payload(r)) for r in root.rglob("rollout-*.jsonl")}
        id_of = {r: str(_first_payload(r).get("id") or "") for r in parent_of if parent_of[r]}
        family = {str(_first_payload(log).get("id") or "")}
        forks: set[Path] = set()
        grew = True
        while grew:
            found = {r for r, parent in parent_of.items() if parent and parent in family and r not in forks}
            grew = bool(found)
            forks |= found
            family |= {id_of[r] for r in found}
        return NativeSession(CodexSessionLog(log, 0, sub_rollouts=sorted(forks)), frozenset({"exit_code"}))

    @staticmethod
    def shell_commands(tool_input: Any) -> list[tuple[str, str | None]]:
        """Codex's ``exec`` tool takes a script, not a command: read each ``exec_command`` it makes.

        The input is JavaScript, ``const r = await tools.exec_command({"cmd": ..., "workdir": ...})``,
        one or more calls. Read whole, the script's first statement swallows the command's
        leading ``skill_root='<dir>'`` assignment, and the ``$skill_root/scripts/...`` it then
        runs is never expanded (ADR 0066). An argument that is not a JSON object is left as
        the script text, which is what was matched before.
        """
        if not isinstance(tool_input, str) or "exec_command(" not in tool_input:
            return Dialect.shell_commands(tool_input)
        found: list[tuple[str, str | None]] = []
        for call in _EXEC_COMMAND.finditer(tool_input):
            args = _object_literal(tool_input, call.end())
            if args is not None:
                found.extend(Dialect.shell_commands(args))
        return found or Dialect.shell_commands(tool_input)

    def session_from_capture(self, session: Captured, stored: dict[str, Any]) -> CodexSessionLog:
        """The rollout is self-contained; only the exit code has to come from the stored result."""
        return CodexSessionLog(session.log, int(stored.get("exit_code") or 0))

    def classify_record(self, rec: dict[str, Any]) -> str:
        return _classify(rec)


CODEX = register(CodexDialect())

"""The Claude Code dialect: how a ``claude`` session log folds, and what its records mean.

Claude Code writes ``<config>/projects/<cwd-slug>/<session-uuid>.jsonl`` with one record
per *content block*, so the records of a single API call share ``message.id`` and repeat
its ``usage``.

The log alone is not the whole run. ``total_cost_usd``, the session id and the aggregate
usage exist only on the ``-p --output-format json`` stdout envelope. :class:`ClaudeSessionLog`
carries that envelope, which is why a replay from a captured directory reconstructs one
from the stored ``result.json`` *here* rather than in the replay module (ADR 0023).
"""

from __future__ import annotations

# Standard Library
import json
from typing import TYPE_CHECKING, Any

# Our Libraries
from xharness_analysis.clock import ms_between
from xharness_analysis.dialect import records as record_kinds
from xharness_analysis.dialect import threads
from xharness_analysis.dialect.base import Dialect, NativeSession, SessionLog, register
from xharness_analysis.dialect.normalise import (
    Numbered,
    ended,
    join_text,
    read_jsonl_numbered,
    summarise,
    text_of,
)
from xharness_analysis.runresult import Call, RunResult, Subagent, ToolCall, ToolResult, Usage

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path

    # Our Libraries
    from xharness_analysis.capture import Captured


def claude_log_path(config_dir: Path, workspace: Path, session_id: str) -> Path:
    """The correlation contract: derived, never searched.

    Claude slugifies the cwd by replacing EVERY non-alphanumeric character
    with ``-`` (verified 2026-08-21 against claude 2.1.237: underscores in
    the path also become dashes, not just slashes and dots).
    """
    slug = "".join(c if c.isalnum() else "-" for c in str(workspace.resolve()))
    return config_dir / "projects" / slug / f"{session_id}.jsonl"


# -- folding the log -------------------------------------------------------------------


def _call_usage(u: dict[str, Any]) -> Usage:
    creation = u.get("cache_creation") or {}
    return Usage(
        input_tokens=int(u.get("input_tokens") or 0),
        output_tokens=int(u.get("output_tokens") or 0),
        cache_read_tokens=int(u.get("cache_read_input_tokens") or 0),
        cache_write_tokens=int(u.get("cache_creation_input_tokens") or 0),
        reasoning_tokens=int((u.get("output_tokens_details") or {}).get("thinking_tokens") or 0),
        cache_write_1h_tokens=int(creation.get("ephemeral_1h_input_tokens") or 0),
        cache_write_5m_tokens=int(creation.get("ephemeral_5m_input_tokens") or 0),
    )


class _Ledger:
    """Fold Claude's per-block records into per-message calls.

    Turn boundaries (ADR 0023): Claude Code writes each content block of a message as
    its own record and appends a tool's result record the moment that tool finishes,
    so the results of a turn's early tools land *between* that turn's later blocks.
    A tool result therefore belongs to the turn that issued the tool (matched by
    ``tool_use_id``), and any other record belongs to the turn in progress. Records
    before the first call belong to the first call. The outcome is one contiguous,
    monotonic line range per turn, in the order the log wrote them.

    ``results_in`` keeps its own meaning: the results that entered a call's context,
    which are the previous turn's results.
    """

    def __init__(self) -> None:
        self.calls: list[Call] = []
        self.tools: dict[str, int] = {}
        self._by_id: dict[str, Call] = {}
        self._tool_names: dict[str, str] = {}  # tool_use_id -> tool name
        self._tool_owner: dict[str, Call] = {}  # tool_use_id -> the call that issued it
        self._pending: list[ToolResult] = []
        self._pending_lines: list[int] = []
        self._last_ts: str | None = None  # timestamp of the previous record, for per-call latency

    def seen(self, rec: dict[str, Any]) -> None:
        """Remember the record's timestamp after it has been folded, for the next call's latency.

        An attachment is not a request boundary: Claude Code writes one in the same millisecond
        as the reply it precedes, which measured that call's latency as zero (ADR 0072).
        """
        if rec.get("type") == "attachment":
            return
        self._last_ts = str(rec.get("timestamp") or self._last_ts or "") or None

    def _attribute(self, line: int, owner: Call | None = None) -> None:
        target = owner or (self.calls[-1] if self.calls else None)
        if target is None:
            self._pending_lines.append(line)
        elif not target.records or target.records[-1] != line:
            target.records.append(line)

    def other(self, line: int) -> None:
        """A harness record belongs to the turn in progress."""
        self._attribute(line)

    def user(self, line: int, rec: dict[str, Any]) -> None:
        content = (rec.get("message") or {}).get("content")
        owner: Call | None = None
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    tool_use_id = str(block.get("tool_use_id") or "")
                    text = text_of(block.get("content"))
                    tool = self._tool_names.get(tool_use_id, "unknown")
                    self._pending.append(ToolResult(tool=tool, chars=len(text), content=text, id=tool_use_id))
                    issuer = self._tool_owner.get(tool_use_id)
                    if issuer is not None:
                        ended(issuer.tools, tool_use_id, str(rec.get("timestamp") or ""))
                    owner = owner or issuer
        self._attribute(line, owner)

    def assistant(self, line: int, rec: dict[str, Any]) -> None:
        msg = rec.get("message") or {}
        if record_kinds.is_synthetic(msg):
            # Not a model call: Claude Code's own "API Error ..." notice. Evidence, not a turn.
            self._attribute(line)
            return
        mid = str(msg.get("id") or f"anon-{len(self.calls)}")
        call = self._by_id.get(mid)
        if call is not None:
            # A message is written as one record per content block. The primary log repeats
            # the final usage on each, but a subagent transcript streams it: the first record
            # of a call can say 4 output tokens where the last says 917. Keep the furthest
            # along, so a call bills what it produced rather than its first fragment (ADR 0065).
            later = _call_usage(msg.get("usage") or {})
            if later.output_tokens > call.usage.output_tokens:
                call.usage = later
        if call is None:
            call = Call(
                n=len(self.calls) + 1,
                at=str(rec.get("timestamp") or ""),
                usage=_call_usage(msg.get("usage") or {}),
                stop_reason=str(msg.get("stop_reason") or ""),
                results_in=self._pending,
                records=self._pending_lines,
                latency_ms=ms_between(self._last_ts, str(rec.get("timestamp") or "")),
            )
            self._pending, self._pending_lines = [], []
            self._by_id[mid] = call
            self.calls.append(call)
        self._attribute(line, call)
        for block in msg.get("content") or []:
            if not isinstance(block, dict):
                continue
            kind = block.get("type")
            if kind == "tool_use":
                name = str(block.get("name") or "unknown")
                self.tools[name] = self.tools.get(name, 0) + 1
                self._tool_names[str(block.get("id") or "")] = name
                self._tool_owner[str(block.get("id") or "")] = call
                call.tools.append(
                    ToolCall(
                        name=name,
                        summary=summarise(name, block.get("input")),
                        input=block.get("input"),
                        id=str(block.get("id") or ""),
                        # The block's own record: a message's blocks are written as they finish.
                        started_at=str(rec.get("timestamp") or ""),
                    )
                )
            elif kind == "text":
                call.text = join_text(call.text, str(block.get("text") or ""))
            elif kind == "thinking":
                call.thinking = join_text(call.thinking, str(block.get("thinking") or ""))

    def finish(self) -> None:
        """Records are attributed as they arrive; only a log with no call at all leaves lines pending."""
        if self.calls and self._pending_lines:
            self.calls[-1].records.extend(self._pending_lines)
            self._pending_lines = []
        for call in self.calls:
            call.records.sort()


def ledger_of(records: Numbered) -> tuple[list[Call], dict[str, int]]:
    """One Call per ``message.id``, tool calls counted across every record."""
    ledger = _Ledger()
    for line, rec in records:
        rtype = rec.get("type")
        if rtype == "user":
            ledger.user(line, rec)
        elif rtype == "assistant":
            ledger.assistant(line, rec)
        else:
            ledger.other(line)
        ledger.seen(rec)
    ledger.finish()
    return ledger.calls, ledger.tools


def _context_window(envelope: dict[str, Any], model: str) -> int | None:
    """``modelUsage[<model>].contextWindow`` from the envelope, matched exactly or by prefix."""
    usage = envelope.get("modelUsage") or {}
    for key, value in usage.items():
        if isinstance(value, dict) and (key == model or key.startswith(model) or model.startswith(key)):
            window = value.get("contextWindow")
            if isinstance(window, int):
                return window
    return None


class ClaudeSessionLog(SessionLog):
    """A Claude session log and the stdout envelope that completes it.

    The envelope is not an optional extra: the session id, ``total_cost_usd`` and the
    aggregate usage appear nowhere in the log, so a log without one cannot be folded.
    Holding it here is what lets :meth:`to_result` share a signature with every other
    dialect.
    """

    def __init__(self, path: Path, envelope: dict[str, Any]) -> None:
        super().__init__(path)
        self.envelope = envelope

    def to_result(self, workspace: Path, files_written: list[str]) -> RunResult:
        """Fold this log and its envelope into a run: one :class:`Call` per ``message.id``."""
        envelope = self.envelope
        records = read_jsonl_numbered(self.path)
        calls, tools = ledger_of(records)

        model = ""
        for _, rec in records:
            msg = rec.get("message") or {}
            if rec.get("type") == "assistant" and not record_kinds.is_synthetic(msg):
                model = str(msg.get("model") or model)

        env_usage = envelope.get("usage") or {}
        reported = {k: int(v) for k, v in env_usage.items() if isinstance(v, int | float) and not isinstance(v, bool)}
        num_turns = envelope.get("num_turns")
        model_id = model or str(envelope.get("model") or "")
        ttft = envelope.get("ttft_ms")
        api_ms = envelope.get("duration_api_ms")

        return RunResult.folded(
            calls,
            subagents_of(self.path, records, calls),
            harness="claude",
            model=model_id,
            session_id=str(envelope.get("session_id") or ""),
            session_log=str(self.path),
            workspace=str(workspace),
            exit_code=1 if envelope.get("is_error") else 0,
            duration_ms=int(envelope.get("duration_ms") or 0),
            final_text=str(envelope.get("result") or ""),
            tool_calls=tools,
            files_written=files_written,
            harness_reported_cost_usd=envelope.get("total_cost_usd"),
            reported_usage=reported,
            reported_turns=int(num_turns) if num_turns is not None else None,
            reported_model_usage=dict(envelope.get("modelUsage") or {}),
            envelope={k: v for k, v in envelope.items() if k != "result"},
            record_kinds=(kinds := CLAUDE.census([rec for _, rec in records])),
            compactions=record_kinds.compactions(kinds),
            context_window=_context_window(envelope, model_id),
            ttft_ms=int(ttft) if isinstance(ttft, int | float) else None,
            api_duration_ms=int(api_ms) if isinstance(api_ms, int | float) else None,
        )


def model_of(records: Numbered) -> str:
    """The model a transcript's assistant records name, or empty when none does (ADR 0065).

    A subagent's transcript says which model answered it, and that is the model its calls
    are billed at: Claude Code runs an ``Agent(model: "haiku")`` subagent on Haiku however
    expensive the parent is. Synthetic notices name ``<synthetic>`` and are skipped.
    """
    for _, rec in records:
        msg = rec.get("message") or {}
        if rec.get("type") == "assistant" and not record_kinds.is_synthetic(msg) and msg.get("model"):
            return str(msg["model"])
    return ""


#: The tools whose call spawns a subagent (``Task`` is the name earlier Claude Code versions logged).
SPAWN_TOOLS = frozenset({"Agent", "Task"})


def spawns_in(thread: str, records: Numbered, calls: list[Call]) -> list[threads.Spawn]:
    """Every spawning tool call one thread's ledger issued, keyed by its ``tool_use.id``.

    A spawn whose tool result is an error owes no transcript, so it is not required.
    """
    failed = {
        str(block.get("tool_use_id") or "")
        for _, rec in records
        if rec.get("type") == "user" and isinstance(content := (rec.get("message") or {}).get("content"), list)
        for block in content
        if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error")
    }
    return [
        threads.Spawn(thread=thread, turn=call.n, id=tool.id, key=tool.id, required=tool.id not in failed)
        for call in calls
        for tool in call.tools
        if tool.name in SPAWN_TOOLS and tool.id
    ]


def own_records(records: Numbered, parent: Numbered) -> Numbered:
    """A thread's own records: those it did not replay from the thread that spawned it.

    A forked subagent (``agentType: "fork"``) opens its transcript with its parent's history,
    restamped with its own ``agentId`` but keeping each record's ``uuid`` and each message's
    ``id``. Folding that prefix would bill the parent's calls a second time, find the
    parent's spawn of this very thread again, and start its span before it was spawned.
    """
    uuids = {rec["uuid"] for _, rec in parent if rec.get("uuid")}
    messages = {msg["id"] for _, rec in parent if (msg := rec.get("message") or {}).get("id")}
    return [
        (line, rec)
        for line, rec in records
        if rec.get("uuid") not in uuids and (rec.get("message") or {}).get("id") not in messages
    ]


def sidecar_of(transcript: Path) -> dict[str, Any]:
    """The ``agent-<id>.meta.json`` beside a transcript: it alone names the spawn, so it is required."""
    sidecar = transcript.with_name(f"{transcript.stem}.meta.json")
    try:
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise threads.SubagentMismatch(f"subagent transcript {transcript.name} has no readable sidecar: {exc}") from exc
    if not isinstance(meta, dict):
        raise threads.SubagentMismatch(f"subagent sidecar {sidecar.name} is not a JSON object")
    return meta


def subagents_of(log: Path, primary: Numbered, primary_calls: list[Call]) -> list[Subagent]:
    """Fold every subagent transcript beside a Claude session log, each linked to its spawn (ADR 0072).

    Native layout: ``<config>/projects/<slug>/<session-id>/subagents/agent-<id>.jsonl``,
    each with an ``agent-<id>.meta.json`` sidecar naming the agent type, the spawn
    description, the ``toolUseId`` of the tool call that spawned it, and the
    ``parentAgentId`` of a subagent that spawned it. Captured layout: the same pairs under
    ``<session dir>/subagents/``. Every thread's transcript is the session log's dialect,
    so :func:`ledger_of` folds each one, and its spawns join the primary's for linking.
    """
    directory = next(
        (d for d in (log.parent / "subagents", log.with_suffix("") / "subagents") if d.is_dir()),
        None,
    )
    spawns = spawns_in(threads.PRIMARY, primary, primary_calls)
    read: dict[str, tuple[Path, dict[str, Any], Numbered]] = {}
    for transcript in sorted(directory.glob("agent-*.jsonl")) if directory else []:
        records = read_jsonl_numbered(transcript)
        agent_id = str((records[0][1].get("agentId") if records else "") or transcript.stem.removeprefix("agent-"))
        read[agent_id] = (transcript, sidecar_of(transcript), records)
    folded: list[tuple[Path, dict[str, Any], Numbered, list[Call], str]] = []
    for agent_id, (transcript, meta, raw) in read.items():
        parent_id = str(meta.get("parentAgentId") or "")
        parent_records = read[parent_id][2] if parent_id in read else primary
        records = own_records(raw, parent_records)
        calls, _tools = ledger_of(records)
        spawns += spawns_in(agent_id, records, calls)
        folded.append((transcript, meta, records, calls, agent_id))
    links = threads.link(
        spawns,
        (
            threads.Thread(
                id=agent_id,
                parent=str(meta.get("parentAgentId") or threads.PRIMARY),
                keys=frozenset({str(meta.get("toolUseId") or "")}) - {""},
            )
            for _, meta, _, _, agent_id in folded
        ),
    )
    subs: list[Subagent] = []
    for transcript, meta, records, calls, agent_id in folded:
        placed = links[agent_id]
        started_at, ended_at = threads.span(records, transcript.name)
        subs.append(
            Subagent.folded(
                calls,
                agent=str(meta.get("agentType") or "subagent"),
                id=agent_id,
                log=str(transcript),
                spawned_by=placed.spawn.id,
                parent=placed.spawn.thread,
                depth=placed.depth,
                parent_turn=placed.parent_turn,
                started_at=started_at,
                ended_at=ended_at,
                description=str(meta.get("description") or ""),
                model=model_of(records),
            )
        )
    return subs


# -- record classification -------------------------------------------------------------


def _classify(rec: dict[str, Any]) -> str:
    rtype = str(rec.get("type") or "unknown")
    if rtype == "user":
        content = (rec.get("message") or {}).get("content")
        if not isinstance(content, str) and "tool_result" in record_kinds.block_types(content):
            return "claude/user/tool_result"
        return (
            "claude/user/injected"
            if record_kinds.leading_tag(record_kinds.message_text(content))
            else "claude/user/prompt"
        )
    if rtype == "assistant":
        msg = rec.get("message") or {}
        if record_kinds.is_synthetic(msg):
            return "claude/assistant/synthetic"
        kinds = record_kinds.block_types(msg.get("content"))
        if "tool_use" in kinds:
            return "claude/assistant/tool_use"
        if "thinking" in kinds and "text" not in kinds:
            return "claude/assistant/thinking"
        return "claude/assistant/text"
    if rtype == "attachment":
        return f"claude/attachment/{(rec.get('attachment') or {}).get('type') or 'unknown'}"
    if rtype == "system" and rec.get("subtype") == "compact_boundary":
        return "claude/system/compact_boundary"
    return f"claude/{rtype}"


#: What a native Claude log cannot state: everything only the stdout envelope carries.
NATIVE_UNAVAILABLE = frozenset(
    {
        "exit_code",
        "duration_ms",
        "final_text",
        "harness_reported_cost_usd",
        "reported_usage",
        "reported_turns",
        "reported_model_usage",
        "ttft_ms",
        "api_duration_ms",
    }
)


# -- the dialect -----------------------------------------------------------------------


class ClaudeDialect(Dialect):
    """A Claude Code session log: one record per content block, its envelope beside it."""

    name = "claude"
    shell_tools = frozenset({"Bash"})
    persistent_shells = frozenset({"Bash"})  # one shell process spans the session, so ``cd`` sticks
    skill_tools = frozenset({"Skill"})

    home_env = "CLAUDE_CONFIG_DIR"
    home_default = ".claude"

    def native_logs(self, home: Path) -> list[Path]:
        """``<home>/projects/<cwd-slug>/<session>.jsonl``; subagent transcripts sit one level deeper."""
        return sorted(home.glob("projects/*/*.jsonl"))

    def recognises(self, log: Path, first: dict[str, Any]) -> bool:
        """Every Claude Code record names its ``sessionId``; no other dialect's does."""
        return "sessionId" in first

    def session_from_native(self, log: Path) -> NativeSession:
        """A log with no stdout envelope: the session id is read from the log, the rest is unknown.

        The envelope alone carries the exit status, the CLI's own cost, its aggregate usage and
        turn count, the wall time and the final answer, so each is named unavailable.
        """
        session_id = next((str(rec["sessionId"]) for _, rec in read_jsonl_numbered(log) if rec.get("sessionId")), "")
        envelope = {"session_id": session_id or log.stem, "result": ""}
        return NativeSession(ClaudeSessionLog(log, envelope), NATIVE_UNAVAILABLE)

    def session_from_capture(self, session: Captured, stored: dict[str, Any]) -> ClaudeSessionLog:
        """Rebuild the envelope from the stored result, then fold as the live run did.

        The captured ``result.json`` keeps the envelope minus its ``result`` text (which
        lives on ``final_text``), so replay restores that text and the three fields the
        writer lifted out of it. This reconstruction belongs to the Claude dialect: it is
        the price of a log that is not self-contained, and no other module should know it.
        """
        envelope = dict(stored.get("envelope") or {})
        envelope.setdefault("session_id", stored.get("session_id"))
        envelope.setdefault("total_cost_usd", stored.get("harness_reported_cost_usd"))
        envelope.setdefault("duration_ms", stored.get("duration_ms"))
        envelope["result"] = stored.get("final_text") or ""
        return ClaudeSessionLog(session.log, envelope)

    def classify_record(self, rec: dict[str, Any]) -> str:
        return _classify(rec)


CLAUDE = register(ClaudeDialect())

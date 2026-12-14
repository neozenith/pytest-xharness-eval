"""The Kiro dialect: how a ``kiro-cli chat --v3`` session log folds, and what its records mean.

Kiro's V3 engine writes ``$KIRO_HOME/sessions/<workspace>/sess_<uuid>/messages.jsonl``, where
``<workspace>`` is the first 16 hex digits of the SHA-256 of the workspace path, with
``session.json`` beside it naming the session and its model. A subagent's transcript is
``sub-executions/<subSessionId>.jsonl`` in the same directory, named by the parent's
``sub_agent_start`` record. There is no ``--session-id``, so the correlation contract is
isolation, as for Codex (ADR 0005): ``KIRO_HOME`` points at a private per-run directory, and
exactly one session can then exist under it. Authentication lives outside ``KIRO_HOME`` (the
desktop login's store, or ``KIRO_API_KEY``), so nothing needs seeding but the skill.

Kiro bills credits, not tokens (ADR 0078): no record carries a provider token count. Each
prompt turn closes with a ``usage_summary`` whose ``promptTurnSummaries[].usage`` is the turn's
credits, subagents' work included. On 3.10.2, though not on 3.2.1, the log also writes a
``session_metadata`` record keyed ``creditSplit`` after every model request: running totals for
the session's own requests (``main``), its subagents' (``delegated``) and the CLI's helper
requests (``auxiliary``). Each step of a total is one request's credits, so one :class:`Call` is
folded per step, as Claude and Codex fold one per request (ADR 0090). A log without ``creditSplit`` folds one call per
metered turn, and its subagents meter nothing of their own.

The log names neither its own session id nor a concrete model (``reasoningModelId`` is the
router's ``qdev::auto``). Both come from ``session.json`` at run time and from the stored
``result.json`` on replay: that pair is the side-channel :class:`KiroSessionLog` carries.

Verified against kiro-cli 3.1.0: interactive V3 sessions, the CLI's help and bundle, and a paid
headless smoke run on claude-haiku-5.5 and claude-opus-5.5 (the session landed under the private
home, `session.json` named the requested model, and the skill loaded through `disclose_context`).
Per-request credits, spawns and `load_resource` were read off a paid headless run on 3.10.2.
"""

from __future__ import annotations

# Standard Library
import json
from collections import Counter
from typing import TYPE_CHECKING, Any

# Our Libraries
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
from xharness_analysis.runresult import Call, RunResult, Subagent, ToolCall, ToolResult, Usage

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path

    # Our Libraries
    from xharness_analysis.capture import Captured

#: The directory, inside a session, that holds its subagents' transcripts.
SUB_EXECUTIONS = "sub-executions"
#: The record ``promptTurnSummaries`` states credits in; any other unit stops the fold.
CREDIT_UNIT = "credit"
#: How far a turn's ``creditSplit`` steps may sum from its ``usage_summary``: float rounding, nothing more.
CREDIT_TOLERANCE = 1e-6
#: ``usage_summary.status`` to the stop reason its call records.
_STOP = {"success": "end_turn", "aborted": "aborted", "failed": "failed"}


def primary_session(home: Path) -> Path:
    """The one session directory under a private ``KIRO_HOME``; anything else is a hard failure.

    A private home holds only what this run wrote, so more than one session, or none, means
    the run cannot prove which log is its own (the evidence contract).
    """
    found = sorted(p.parent for p in home.glob("sessions/*/sess_*/messages.jsonl"))
    if len(found) != 1:
        names = ", ".join(p.name for p in found) or "none"
        raise RunError(f"expected exactly one session under private KIRO_HOME {home}, found {len(found)} ({names})")
    return found[0]


def session_meta(session: Path) -> tuple[str, str]:
    """The session id and model ``session.json`` names; a session that names no id is refused."""
    meta = json.loads((session / "session.json").read_text(encoding="utf-8"))
    session_id = str(meta.get("id") or "")
    if not session_id:
        raise RunError(f"{session / 'session.json'} names no session id")
    return session_id, str(meta.get("modelId") or "")


# -- folding the log -------------------------------------------------------------------


def turn_credits(payload: dict[str, Any], where: str) -> float:
    """A ``usage_summary``'s credits, summed over its prompt turns; a unit other than credits stops the fold.

    Pricing in a unit the log did not state would be a guess (ADR 0078).
    """
    total = 0.0
    for summary in payload.get("promptTurnSummaries") or []:
        unit = summary.get("unit")
        if unit is not None and unit != CREDIT_UNIT:
            raise RunError(f"{where}: a usage_summary meters {unit!r}, not {CREDIT_UNIT!r}")
        total += float(summary.get("usage") or 0.0)
    return total


def _model_output(payload: dict[str, Any]) -> bool:
    """Whether a record is something the model generated, rather than something it was given."""
    return payload.get("type") in {"assistant", "tool_call", "sub_agent_start"}


def _concurrent(records: Numbered) -> set[str]:
    """The subagents that ran while another was running: ``creditSplit`` does not say whose step is whose."""
    running: set[str] = set()
    shared: set[str] = set()
    for _, rec in records:
        payload = rec.get("payload") or {}
        sub = str(payload.get("subSessionId") or "")
        if payload.get("type") == "sub_agent_start":
            running.add(sub)
            if len(running) > 1:
                shared |= running
        elif payload.get("type") == "sub_agent_complete":
            running.discard(sub)
    return shared


class _Ledger:
    """Fold one Kiro transcript into calls: one per metered request, or one per turn where only turns are metered.

    A request's records arrive in order -- the assistant's ``Reasoning`` and ``Say`` chunks and
    its ``tool_call`` records -- then the ``creditSplit`` that meters it. A fast tool's result
    can land before that step; it entered the *next* request's context, so it is carried there.
    The turn's last ``Say`` is written after its step, so :meth:`_summary` gives it to that call.

    A subagent's transcript meters nothing itself, so :meth:`finish` closes whatever it holds as
    one unmetered call. The credits of its requests are in the spawning transcript's
    :attr:`delegated` steps.
    """

    def __init__(self, shared: frozenset[str] = frozenset()) -> None:
        self.calls: list[Call] = []
        self.tools: Counter[str] = Counter()
        self.requests = 0
        self.metered_turns = 0
        self.duration_ms = 0
        #: Each subagent's own requests' credits, in order, for those that ran with no other beside them.
        self.delegated: dict[str, list[float]] = {}
        self._shared = shared
        self._running: list[str] = []
        self._totals = {"main": 0.0, "delegated": 0.0}
        self._turn_credits: float | None = None  # this turn's steps so far; None when it logged none
        self._own: Call | None = None  # this turn's last call that is the thread's own request
        self._tool_calls: list[ToolCall] = []
        self._outputs: list[ToolResult] = []
        self._names: dict[str, str] = {}
        self._spawned: dict[str, str] = {}  # subagent id -> the id of the tool call that spawned it
        self._text = ""
        self._thinking = ""
        self._lines: list[int] = []

    def record(self, line: int, rec: dict[str, Any], where: str) -> None:
        payload = rec.get("payload") or {}
        at = str(rec.get("timestamp") or "")
        self._lines.append(line)
        kind = payload.get("type")
        if kind == "assistant":
            content = text_of(payload.get("content"))
            if payload.get("operationType") == "Say":
                self._text = join_text(self._text, content)
            else:
                self._thinking = join_text(self._thinking, content)
        elif kind == "tool_call":
            name = str(payload.get("toolName") or payload.get("actionType") or "unknown")
            self._issued(name, str(payload.get("toolCallId") or ""), payload.get("args"), at)
        elif kind == "tool_result":
            self._answered(str(payload.get("toolCallId") or ""), text_of(payload.get("content")), at)
        elif kind == "sub_agent_start":
            self._running.append(str(payload.get("subSessionId") or ""))
            if payload.get("toolName"):  # the spawn is logged here alone, never as a tool_call
                self._spawned[str(payload.get("subSessionId") or "")] = spawn_id(payload)
                self._issued(str(payload["toolName"]), spawn_id(payload), payload.get("toolArgs"), at)
        elif kind == "sub_agent_complete":
            self._completed(str(payload.get("subSessionId") or ""), text_of(payload.get("response")), at)
        elif kind == "session_metadata" and payload.get("key") == "creditSplit":
            self._split(line, at, payload.get("value") or {})
        elif kind == "usage_summary":
            self._summary(at, payload, where)

    def _issued(self, name: str, tool_id: str, args: Any, at: str) -> None:
        self._names[tool_id] = name
        self.tools[name] += 1
        self._tool_calls.append(
            ToolCall(name=name, summary=summarise(name, args), input=args, id=tool_id, started_at=at)
        )

    def _answered(self, tool_id: str, text: str, at: str) -> None:
        self._outputs.append(
            ToolResult(tool=self._names.get(tool_id, "unknown"), chars=len(text), content=text, id=tool_id)
        )
        # A slow tool outlives the step that metered its request, and others may follow it.
        for tools in (self._tool_calls, *(c.tools for c in reversed(self.calls))):
            if ended(tools, tool_id, at):
                return

    def _completed(self, sub: str, response: str, at: str) -> None:
        if sub in self._running:
            self._running.remove(sub)
        if sub in self._spawned:
            self._answered(self._spawned[sub], response, at)

    def _split(self, line: int, at: str, value: dict[str, Any]) -> None:
        """One ``creditSplit``: what each running total grew by is what one request billed."""
        steps: dict[str, float] = {}
        for part, before in self._totals.items():
            total = float(value.get(part) or 0.0)
            # A total that fell was restarted, so all of it is new; the turn's summary checks the sum.
            steps[part] = total - before if total >= before else total
            self._totals[part] = total
        self._turn_credits = (self._turn_credits or 0.0) + sum(steps.values())
        if steps["delegated"]:
            self._delegate(line, at, steps["delegated"])
        if steps["main"]:
            self._own = self._close(at, Usage(credits=steps["main"]), "tool_use" if self._tool_calls else "end_turn")

    def _delegate(self, line: int, at: str, credits: float) -> None:
        """Credit a delegated step to the one subagent running, or bill it as a call that claims no tool."""
        if len(self._running) == 1 and self._running[0] not in self._shared:
            self.delegated.setdefault(self._running[0], []).append(credits)
            return
        self._lines.remove(line)
        self.calls.append(unplaced(len(self.calls) + 1, at, credits, [line]))

    def _summary(self, at: str, payload: dict[str, Any], where: str) -> None:
        """Close a prompt turn, whose stated credits must be the sum of the steps it logged."""
        self.requests += len(payload.get("requestIds") or [])
        self.duration_ms += int(payload.get("elapsedTime") or 0)
        stop = _STOP.get(str(payload.get("status") or "success"), str(payload.get("status")))
        credits = turn_credits(payload, where)
        self.metered_turns += bool(credits)
        if self._turn_credits is None:
            self._close(at, Usage(credits=credits), stop)
            return
        if abs(self._turn_credits - credits) > CREDIT_TOLERANCE:
            raise RunError(
                f"{where}: a prompt turn billed {credits} credits,"
                f" but its creditSplit steps sum to {self._turn_credits}"
            )
        if self._tool_calls or self._own is None:
            # A request cut short before it was metered: its cost is unknown, so it is never zero or shared.
            self._close(at, Usage(), stop)
        else:
            self._own.text = join_text(self._own.text, self._text)
            self._own.thinking = join_text(self._own.thinking, self._thinking)
            self._own.stop_reason = stop
            self._own.records.extend(self._lines)
            self._text, self._thinking, self._lines = "", "", []
        self._turn_credits, self._own = None, None

    def _close(self, at: str, usage: Usage, stop_reason: str) -> Call:
        # Only a per-request call can tell that a result answers its own tools, and so entered the next one.
        own = {t.id for t in self._tool_calls} if self._turn_credits is not None else set()
        call = Call(
            n=len(self.calls) + 1,
            at=at,
            usage=usage,
            stop_reason=stop_reason,
            text=self._text,
            thinking=self._thinking,
            tools=self._tool_calls,
            results_in=[o for o in self._outputs if o.id not in own],
            records=self._lines,
        )
        self.calls.append(call)
        self._outputs = [o for o in self._outputs if o.id in own]
        self._tool_calls, self._text, self._thinking, self._lines = [], "", "", []
        return call

    def metered(self, at: str, credits: float) -> None:
        """Close a subagent's request, billed the delegated step that metered it."""
        self._turn_credits = credits
        self._close(at, Usage(credits=credits), "tool_use" if self._tool_calls else "end_turn")

    def finish(self, at: str) -> None:
        """Close what is left: trailing records join the last call, or form the one unmetered call."""
        if self._tool_calls or self._text or self._thinking or not self.calls:
            if self._lines:
                self._close(at, Usage(), "end_turn")
            return
        self.calls[-1].records.extend(self._lines)
        self._lines = []


def unplaced(n: int, at: str, credits: float, lines: list[int]) -> Call:
    """Credits the log meters but ties to no one request: billed as a call of its own, with no tools to charge."""
    return Call(n=n, at=at, usage=Usage(credits=credits), stop_reason="delegated", records=lines)


def spawn_id(start: dict[str, Any]) -> str:
    """The id a spawn's tool call and its subagent share: the model's own tool-use id, else the subagent's."""
    return str(start.get("modelToolUseId") or start.get("subSessionId") or "")


def fold(records: Numbered, where: str) -> _Ledger:
    """Fold one transcript's records into a ledger."""
    ledger = _Ledger(frozenset(_concurrent(records)))
    last = ""
    for line, rec in records:
        ledger.record(line, rec, where)
        last = str(rec.get("timestamp") or last)
    ledger.finish(last)
    return ledger


def _requests(records: Numbered) -> list[Numbered]:
    """A subagent's transcript cut into its model requests.

    A request opens at model output that follows a tool's result, unless both name one
    ``responseMessageId``: a request's later tool call can be logged after its earlier one's
    result. The closing ``Say`` names no id.
    """
    requests: list[Numbered] = [[]]
    current = ""
    answered = False
    for line, rec in records:
        payload = rec.get("payload") or {}
        if _model_output(payload):
            message = str(payload.get("responseMessageId") or "")
            if (message != current) if message and current else answered:
                requests.append([])
                current, answered = "", False
            current = message or current
        answered = answered or payload.get("type") == "tool_result"
        requests[-1].append((line, rec))
    return requests


def fold_subagent(records: Numbered, steps: list[float], where: str) -> _Ledger:
    """Fold a subagent's transcript, each of its requests billed the ``delegated`` step that metered it.

    The steps carry no request id, so they pair with the requests only by order, and only when
    there are as many of one as the other. Otherwise, and for a subagent that spawned its own
    (whose steps are among these), the credits are billed as calls that claim no tool.
    """
    ledger = fold(records, where)
    if not steps:
        return ledger
    requests = _requests(records)
    if len(requests) != len(steps) or _starts(records):
        ledger.calls += [unplaced(len(ledger.calls) + i, ledger.calls[-1].at, s, []) for i, s in enumerate(steps, 1)]
        return ledger
    placed = _Ledger()
    for request, credits in zip(requests, steps, strict=True):
        for line, rec in request:
            placed.record(line, rec, where)
        placed.metered(str(request[-1][1].get("timestamp") or ""), credits)
    return placed


def spawns_in(thread: str, records: Numbered, calls: list[Call], where: str) -> list[threads.Spawn]:
    """Every ``sub_agent_start`` one transcript logged: the spawn names its transcript by ``subSessionId``."""
    spawns: list[threads.Spawn] = []
    for line, rec in records:
        payload = rec.get("payload") or {}
        if payload.get("type") == "sub_agent_start":
            key = str(payload.get("subSessionId") or "")
            turn = threads.turn_of_line(calls, line, where)
            spawns.append(threads.Spawn(thread=thread, turn=turn, id=spawn_id(payload), key=key))
    return spawns


def _starts(records: Numbered) -> dict[str, dict[str, Any]]:
    """Each ``sub_agent_start`` payload a transcript logged, by the subagent it names."""
    out: dict[str, dict[str, Any]] = {}
    for _, rec in records:
        payload = rec.get("payload") or {}
        if payload.get("type") == "sub_agent_start":
            out[str(payload.get("subSessionId") or "")] = payload
    return out


def subagents_of(transcripts: list[Path], primary: Numbered, main: _Ledger, where: str) -> list[Subagent]:
    """Fold each ``sub-executions/<id>.jsonl`` into a subagent ledger, linked to its spawn (ADR 0072).

    A transcript's id is its file stem, the ``subSessionId`` the spawning transcript's
    ``sub_agent_start`` names. Its parent is whichever transcript logged that start: the
    primary, or another subagent for a nested spawn.
    """
    spawns = spawns_in(threads.PRIMARY, primary, main.calls, where)
    started = {key: (threads.PRIMARY, payload) for key, payload in _starts(primary).items()}
    folded: list[tuple[Path, Numbered, _Ledger]] = []
    for path in transcripts:
        records = read_jsonl_numbered(path)
        ledger = fold_subagent(records, main.delegated.get(path.stem, []), path.name)
        spawns += spawns_in(path.stem, records, ledger.calls, path.name)
        started.update({key: (path.stem, payload) for key, payload in _starts(records).items()})
        folded.append((path, records, ledger))

    links = threads.link(
        spawns,
        (
            threads.Thread(id=p.stem, parent=started.get(p.stem, (threads.PRIMARY, {}))[0], keys=frozenset({p.stem}))
            for p, _, _ in folded
        ),
    )
    subs: list[Subagent] = []
    for path, records, ledger in folded:
        placed = links[path.stem]
        start = started[path.stem][1]
        started_at, ended_at = threads.span(records, path.name)
        subs.append(
            Subagent.folded(
                ledger.calls,
                agent=str(start.get("subAgentName") or "subagent"),
                id=path.stem,
                log=str(path),
                spawned_by=placed.spawn.id,
                parent=placed.spawn.thread,
                depth=placed.depth,
                parent_turn=placed.parent_turn,
                started_at=started_at,
                ended_at=ended_at,
                description=str(start.get("explanation") or ""),
            )
        )
    return subs


class KiroSessionLog(SessionLog):
    """A Kiro ``messages.jsonl``, the process exit code, and the side-channel the log lacks.

    ``session_id`` and ``model`` come from ``session.json`` at run time and from the stored
    ``result.json`` on replay. ``sub_transcripts`` is ``None`` for a captured log, where the
    transcripts are discovered under ``<session dir>/subagents/``.
    """

    def __init__(
        self, path: Path, exit_code: int, session_id: str, model: str, sub_transcripts: list[Path] | None = None
    ) -> None:
        super().__init__(path)
        self.exit_code = exit_code
        self.session_id = session_id
        self.model = model
        self.sub_transcripts = sub_transcripts

    def to_result(self, workspace: Path, files_written: list[str]) -> RunResult:
        """Fold this log into a run: one :class:`Call` per metered request, credits only (ADR 0078, ADR 0090)."""
        records = read_jsonl_numbered(self.path)
        ledger = fold(records, self.path.name)
        transcripts = self.sub_transcripts
        if transcripts is None:
            transcripts = sorted((self.path.parent / "subagents").glob("*.jsonl"))
        return RunResult.folded(
            ledger.calls,
            subagents_of(transcripts, records, ledger, self.path.name),
            harness="kiro",
            model=self.model,
            session_id=self.session_id,
            session_log=str(self.path),
            workspace=str(workspace),
            exit_code=self.exit_code,
            duration_ms=ledger.duration_ms,
            final_text=ledger.calls[-1].text if ledger.calls else "",
            tool_calls=dict(ledger.tools),
            files_written=files_written,
            harness_reported_cost_usd=None,
            reported_usage={"requests": ledger.requests},
            reported_turns=ledger.metered_turns,
            record_kinds=(kinds := KIRO.census([rec for _, rec in records])),
            compactions=record_kinds.compactions(kinds),
            api_duration_ms=ledger.duration_ms or None,
        )


# -- record classification -------------------------------------------------------------


def _classify(rec: dict[str, Any]) -> str:
    payload = rec.get("payload")
    if not isinstance(payload, dict):
        return "kiro/unknown"
    kind = str(payload.get("type") or "unknown")
    if kind == "assistant":
        return f"kiro/assistant/{str(payload.get('operationType') or 'unknown').lower()}"
    if kind == "session_metadata":
        return f"kiro/session_metadata/{payload.get('key') or 'unknown'}"
    if kind == "session_event":
        return f"kiro/session_event/{payload.get('category') or 'unknown'}"
    if kind == "tombstone":
        return f"kiro/tombstone/{payload.get('kind') or 'unknown'}"
    return f"kiro/{kind}"


# -- the dialect -----------------------------------------------------------------------


class KiroDialect(Dialect):
    """A Kiro V3 session log: credit-metered, its id and model in ``session.json`` beside it."""

    name = "kiro"
    shell_tools = frozenset({"run_command", "execute_bash", "execute_pwsh", "shell"})
    persistent_shells = frozenset()  # each command runs at its own ``cwd``
    # Kiro loads a skill by name, never by a file read: ``disclose_context {"name": <skill>}`` in
    # 3.1.0, ``load_resource {"id": "skill::<skill>"}`` in 3.10.2 (each verified in a paid run).
    skill_tools = frozenset({"disclose_context", "load_resource"})

    home_env = "KIRO_HOME"
    home_default = ".kiro"

    def native_logs(self, home: Path) -> list[Path]:
        """``<home>/sessions/<workspace>/sess_<uuid>/messages.jsonl``, one per session."""
        return sorted(home.glob("sessions/*/sess_*/messages.jsonl"))

    def recognises(self, log: Path, first: dict[str, Any]) -> bool:
        """A V3 record wraps its content in ``payload`` and, unlike a rollout, names no ``type`` beside it."""
        return isinstance(first.get("payload"), dict) and "type" not in first

    def session_from_native(self, log: Path) -> NativeSession:
        """The session's own ``session.json`` names its id and model; the exit code is unknown."""
        session_id, model = session_meta(log.parent)
        subs = sorted((log.parent / SUB_EXECUTIONS).glob("*.jsonl"))
        return NativeSession(KiroSessionLog(log, 0, session_id, model, subs), frozenset({"exit_code"}))

    def session_from_capture(self, session: Captured, stored: dict[str, Any]) -> KiroSessionLog:
        """The log names neither its id nor its model, so both come back from the stored result."""
        return KiroSessionLog(
            session.log,
            int(stored.get("exit_code") or 0),
            str(stored.get("session_id") or ""),
            str(stored.get("model") or ""),
        )

    def classify_record(self, rec: dict[str, Any]) -> str:
        return _classify(rec)


KIRO = register(KiroDialect())

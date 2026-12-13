"""The normalised record both harness adapters produce (ADR 0003, ADR 0019, ADR 0021).

The types here carry their own invariants rather than restating them in prose (ADR 0035):
:class:`Usage` is frozen and accumulates only by producing a new total, so "usage is the
whole bill" is enforced by :meth:`RunResult.folded` computing it once — and that
constructor names the fields a caller may set, as a TypedDict it unpacks, so the fields
belonging to another owner are unreachable through it rather than merely unmentioned
(ADR 0036). A price estimate lands through :meth:`RunResult.apply_cost` as one
indivisible block; and the case that produced a run and the skill files it touched are
typed records, not free-form mappings.

``to_dict`` stays ``asdict(self)`` plus derived keys. That is the serialisation contract:
every field name below is a key of ``result.json``, which ``report-ui/src/lib/types.ts``
mirrors, so a field rename here is a wire-format change.
"""

from __future__ import annotations

# Standard Library
import json
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Any, NotRequired, Self, TypedDict, Unpack

# Our Libraries
from xharness_analysis.clock import Interval, ms_between

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable, Mapping
    from pathlib import Path

    # Our Libraries
    # The two derived documents a result carries are annotated here and nowhere else:
    # these names are needed to declare the fields, never at run time, so the derivation
    # layer stays strictly above this one (ADR 0039).
    from xharness_analysis.derive.pricing import AppliedRates, CostEstimate
    from xharness_analysis.derive.skillcov import SkillCoverage
    from xharness_analysis.derive.toolcost import SkillUse, ToolCost


class CaseKind(StrEnum):
    """Whether a case invokes a skill or sends its task as it stands (ADR 0074)."""

    SKILL = "skill"
    SCENARIO = "scenario"


@dataclass(frozen=True, slots=True)
class Usage:
    """Token counts, normalised across both harness dialects; a total is never mutated.

    Cache tiers are kept separate because they price differently; collapsing
    them into ``input_tokens`` overstates cost by roughly an order of magnitude.
    ``cache_write_1h_tokens`` and ``cache_write_5m_tokens`` are the TTL split of
    ``cache_write_tokens`` where the harness reports one (Claude does); the
    remainder is priced at the plain cache-write rate.

    ``credits`` is what a credit-metered harness bills instead of tokens: the metered
    units its session log records, zero for a token-metered one (ADR 0078). A harness
    records only the unit its log carries, so a Kiro run has credits and no tokens.

    Frozen so that "a run's usage is its whole bill" cannot be broken by a second
    fold adding the same subagents twice: the only way to accumulate is
    :meth:`__add__`, and the only caller that does is :meth:`RunResult.folded`
    (ADR 0035).
    """

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    cache_write_1h_tokens: int = 0
    cache_write_5m_tokens: int = 0
    credits: float = 0.0

    @property
    def accumulative_billed_tokens(self) -> int:
        """Every billed token: the four priced tiers summed (reasoning is inside output).

        Summed over every model call, so the cached prefix counts once per call
        that re-read it. The per-turn waterfall in the report shows the same
        figure accumulating turn by turn.
        """
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens

    def __add__(self, other: Usage) -> Usage:
        """The tier-wise sum of two usages, as a new total."""
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            reasoning_tokens=self.reasoning_tokens + other.reasoning_tokens,
            cache_write_1h_tokens=self.cache_write_1h_tokens + other.cache_write_1h_tokens,
            cache_write_5m_tokens=self.cache_write_5m_tokens + other.cache_write_5m_tokens,
            credits=self.credits + other.credits,
        )

    @classmethod
    def total(cls, usages: Iterable[Usage]) -> Usage:
        """The tier-wise sum of ``usages``, zero when there are none."""
        out = cls()
        for usage in usages:
            out = out + usage
        return out


@dataclass(frozen=True, slots=True)
class ToolCall:
    """One tool invocation the model issued in a turn; ``input`` is the full argument payload.

    ``id`` is the harness's tool-use id (Claude ``tool_use.id``, Codex ``call_id``): the key a
    tool result — or a subagent transcript — points back at.
    """

    name: str
    summary: str
    input: Any = None
    id: str = ""
    #: When the log recorded the call, and when it recorded the call's result (ADR 0073). Empty
    #: when the log has no such record: a run killed before the result came back has no end.
    started_at: str = ""
    ended_at: str = ""

    @property
    def duration_ms(self) -> int | None:
        """Wall time from the call to its result: the tool's run, as the log saw it; None without both."""
        return ms_between(self.started_at, self.ended_at)


@dataclass(frozen=True, slots=True)
class ExecutedCommand:
    """One shell command the harness itself reports as executed, after its own expansion.

    A tool call records what the *model* asked for, which may name a script through a
    shell variable or a template literal in some wrapper language. Where the harness also
    logs the command its shell actually ran -- Codex's ``CommandExecution`` item -- that
    string is the ground truth for what was run, and it needs no parsing of the
    indirection that produced it (ADR 0048). ``tool`` is the harness's own name for the
    record, so the shell vocabulary of :class:`~xharness_analysis.dialect.base.Shells`
    recognises it; ``cwd`` is the directory it ran in, empty when the log does not say.

    A harness that reports no such record leaves the list empty, which is the whole of
    what it knows, not a gap.
    """

    tool: str
    command: str
    cwd: str = ""


@dataclass(frozen=True, slots=True)
class ToolResult:
    """One tool result that entered the context before a turn; ``content`` is complete, never truncated."""

    tool: str
    chars: int
    content: str
    #: The tool call this answers (Claude ``tool_use_id``, Codex ``call_id``); empty when unmatched.
    id: str = ""


@dataclass(slots=True)
class Call:
    """One model API call, a *SessionTurn* in the report: what it cost, was given, and did (ADR 0019).

    ``records`` are the 1-based line numbers of the captured session log that belong
    to this turn (the call's own records and everything logged since the previous
    turn), so a reader can render the raw evidence without re-deriving the split.
    """

    n: int
    at: str
    usage: Usage = field(default_factory=Usage)
    stop_reason: str = ""
    text: str = ""
    thinking: str = ""
    tools: list[ToolCall] = field(default_factory=list)
    #: The commands the harness reported its shell as having run this turn, fully expanded.
    executed: list[ExecutedCommand] = field(default_factory=list)
    results_in: list[ToolResult] = field(default_factory=list)
    records: list[int] = field(default_factory=list)
    # Wall time from the previous log record to this call's first record: request + generation (ADR 0024).
    latency_ms: int | None = None

    @property
    def context_tokens(self) -> int:
        """The prompt this call processed: uncached input plus both cache tiers.

        This is the figure the provider reported, so it already reflects whatever the
        server kept or dropped of earlier thinking; it is measured, not estimated.
        """
        return self.usage.input_tokens + self.usage.cache_read_tokens + self.usage.cache_write_tokens

    @property
    def output_tokens_per_sec(self) -> float | None:
        """Output tokens over the call's latency; None when latency is unknown or zero."""
        if not self.latency_ms:
            return None
        return round(self.usage.output_tokens / (self.latency_ms / 1000), 2)


class SubagentFields(TypedDict):
    """The identity a spawned thread's metadata supplies; the ledger derives the rest.

    Every key is a :class:`Subagent` field, with the same type, and the keys this
    declares are exactly the ones :meth:`Subagent.folded` does *not* derive —
    ``tests/model/test_runresult.py`` asserts that partition, so the two cannot drift. Unpacked
    into ``folded``'s ``**fields`` (PEP 692) so that misnaming or mistyping one is a
    type error at the adapter, not a ``TypeError`` during a paid run (ADR 0036).
    """

    agent: str
    id: str
    log: str
    spawned_by: str
    parent: str
    depth: int
    parent_turn: int
    started_at: str
    ended_at: str
    description: NotRequired[str]
    model: NotRequired[str]


@dataclass(slots=True)
class Subagent:
    """One thread the session spawned, linked to the record that spawned it (ADR 0072).

    Claude writes each subagent to ``<session>/subagents/agent-<id>.jsonl`` beside the
    session log; Codex forks one rollout per spawned thread. Both fold through the same
    ledger machinery as the primary, so a subagent carries its own :class:`Call` list and
    :class:`Usage`. ``log`` is the captured transcript path relative to the session
    directory (``subagents/<name>``), absolute only before capture.

    Every field of its link is required, because a thread the fold cannot link to its spawn
    stops the fold (``harness/threads.py``): there is no unlinked subagent to describe.
    """

    agent: str
    id: str
    log: str
    #: The id of the record that spawned it: Claude's ``tool_use.id``, Codex's ``call_id`` or
    #: ``CollabAgentToolCall`` item id.
    spawned_by: str
    #: The id of the thread that spawned it, empty for the primary; a subagent can spawn its own.
    parent: str
    #: 1 for a thread the primary spawned, one more for each subagent between it and the primary.
    depth: int
    #: The primary turn its spawn descends from: its own spawning turn at depth 1, else its
    #: depth-1 ancestor's. The run is credited with the thread's work at that turn (ADR 0056).
    parent_turn: int
    #: The first and last timestamps its transcript records, ISO-8601 as the log wrote them.
    started_at: str
    ended_at: str
    turns: int = 0
    description: str = ""
    usage: Usage = field(default_factory=Usage)
    calls: list[Call] = field(default_factory=list)
    #: The model that answered this thread's calls, read from its own transcript. A subagent
    #: often runs on a cheaper model than its parent, and is priced at that model's rates;
    #: empty when the transcript names none, which prices it at the parent's (ADR 0065).
    model: str = ""
    #: What this thread's calls cost at its own model's rates; written by pricing, with the
    #: run's ``estimated_cost_usd`` its sum with the primary's (ADR 0065).
    estimated_cost_usd: float | None = None

    @classmethod
    def folded(cls, calls: list[Call], **fields: Unpack[SubagentFields]) -> Self:
        """A subagent whose ``turns`` and ``usage`` are derived from its own ledger.

        ``fields`` is :class:`SubagentFields`: the identity the transcript's metadata
        supplies, checked field by field by the type checker.
        """
        return cls(turns=len(calls), usage=Usage.total(c.usage for c in calls), calls=calls, **fields)

    @property
    def interval(self) -> Interval:
        """The thread's observed transcript span, first timestamped record to last (ADR 0080)."""
        return Interval.of(self.started_at, self.ended_at)

    @property
    def duration_ms(self) -> int | None:
        """The interval's length in milliseconds; None when the interval is unavailable (ADR 0080)."""
        return self.interval.duration_ms

    @property
    def output_tokens_per_sec(self) -> float | None:
        """The thread's output tokens over the summed latency of its calls that measured one.

        Generation speed, as :attr:`RunResult.output_tokens_per_sec_by_model` measures it, so
        the two compare. Not over :attr:`duration_ms`: the span includes tool runs and, for a
        thread with its own subagents, waiting on them (ADR 0072). None when no call measured
        a latency.
        """
        timed = [c for c in self.calls if c.latency_ms]
        millis = sum(c.latency_ms or 0 for c in timed)
        if not millis:
            return None
        return round(sum(c.usage.output_tokens for c in timed) / (millis / 1000), 2)


@dataclass(frozen=True, slots=True)
class Reviewer:
    """One automatic approval reviewer thread: what it used, kept beside the bill and never in it (ADR 0086).

    A harness that answers approval requests itself asks a model of its own. That thread is not
    the agent's work and is not billed, so it is neither a :class:`Subagent` nor part of
    ``RunResult.usage``; it is recorded so a reader can see the review happened.
    """

    id: str
    #: The captured transcript, relative to the session directory once captured, as ``Subagent.log`` is.
    log: str
    #: The id of the thread whose requests it reviewed, empty for the primary.
    parent: str
    #: The model its transcript names; empty for a thread that was opened and never asked.
    model: str
    #: How many reviews it completed: one thread answers every request its parent makes.
    reviews: int
    usage: Usage
    started_at: str
    ended_at: str


class CostStatus(StrEnum):
    """Whether a result carries a price-table estimate. There is no third state (ADR 0007).

    A ``str`` subclass, so ``asdict`` keeps the member and ``json.dumps`` writes the
    bare word the wire format has always carried.
    """

    UNPRICED = "unpriced"
    PRICED = "priced"


@dataclass(frozen=True, slots=True, kw_only=True)
class CaseRef:
    """The case that produced a run: suite file, name, skill, fixture, task and prompt (ADR 0025).

    One type for the three places that used to hand-build this record — the live cell, a
    replay carrying it forward, and a replay recovering it from the suite — so they cannot
    disagree about its keys. The field names are the ``case`` keys of ``result.json``.

    ``task`` and ``prompt`` are both kept, and they are not the same string (ADR 0044).
    ``task`` is what the suite declared, identical across every cell of the case; ``prompt``
    is the harness-native invocation actually sent, which differs per arm. So a reader
    holding one ``result.json`` can see exactly what was asked without also holding the
    suite file, and two arms of one case can be compared knowing how their asks differed.
    """

    suite: str = ""
    name: str = ""
    #: The subject coordinate: the skill under test, or the directory a scenario case lives
    #: under (ADR 0074). ``kind`` says which. Written under the wire key ``skill``, which
    #: every record has carried since before a subject could be anything but a skill.
    subject: str = ""
    fixture: str = ""
    task: str = ""
    prompt: str = ""
    #: None for a capture that predates ADR 0074 or names a kind this version does not know.
    kind: CaseKind | None = None
    #: The generated scenario this run measured: its id, the digest of its bytes, and the
    #: parameters the grader read (ADR 0074). Empty for a committed fixture.
    scenario: str | None = None
    scenario_fingerprint: str | None = None
    scenario_params: dict[str, Any] = field(default_factory=dict)
    #: The digest of the paths the case tracks: which version of the subject ran.
    subject_version: str | None = None

    @classmethod
    def stored(cls, raw: Mapping[str, Any] | None) -> Self | None:
        """The reference a captured ``result.json`` carries, or None when it names no case.

        A capture written before ADR 0044 carries a ``prompt`` and no ``task``; its task
        reads back empty rather than being reverse-engineered from the prompt, because a
        tolerant reader degrades to its declaration and never invents a value (ADR 0038).
        """
        if not raw:
            return None
        params = raw.get("scenario_params")
        kind = raw.get("kind")
        return cls(
            suite=str(raw.get("suite") or ""),
            name=str(raw.get("name") or ""),
            subject=str(raw.get("skill") or ""),
            fixture=str(raw.get("fixture") or ""),
            task=str(raw.get("task") or ""),
            prompt=str(raw.get("prompt") or ""),
            # A word this version does not know reads back as no kind, never as a guess (ADR 0038).
            kind=CaseKind(kind) if kind in {k.value for k in CaseKind} else None,
            scenario=str(raw["scenario"]) if raw.get("scenario") else None,
            scenario_fingerprint=str(raw["scenario_fingerprint"]) if raw.get("scenario_fingerprint") else None,
            scenario_params=dict(params) if isinstance(params, dict) else {},
            subject_version=str(raw["subject_version"]) if raw.get("subject_version") else None,
        )

    @property
    def skill_under_test(self) -> str | None:
        """The skill this run measured, or None for a scenario case, which measured none (ADR 0074).

        A capture with no ``kind`` predates scenario cases, so its subject was a skill.
        """
        if self.kind is CaseKind.SCENARIO:
            return None
        return self.subject or None

    def to_dict(self) -> dict[str, Any]:
        """The ``case`` keys of ``result.json``: the subject under its wire key ``skill``, the kind as its word.

        An unknown kind is written as the empty string it has always been on the wire.
        """
        return {
            "suite": self.suite,
            "name": self.name,
            "skill": self.subject,
            "fixture": self.fixture,
            "task": self.task,
            "prompt": self.prompt,
            "kind": self.kind.value if self.kind else "",
            "scenario": self.scenario,
            "scenario_fingerprint": self.scenario_fingerprint,
            "scenario_params": dict(self.scenario_params),
            "subject_version": self.subject_version,
        }


class RunResultFields(TypedDict):
    """What a harness adapter observed in its own dialect, and nothing else (ADR 0036).

    These are the supplied fields of :class:`RunResult`. The three other groups have
    their own owners and are absent here on purpose, so a dialect cannot reach them
    through the constructor: :meth:`RunResult.folded` derives ``turns``, ``usage``,
    ``calls`` and ``subagents`` from the ledgers, :meth:`RunResult.apply_cost` writes the
    four cost fields together, and the derivation pipeline attaches ``case``, ``effort``,
    ``treatment``, ``approval``, ``rules``, the model's catalogue facts and ``skill_coverage`` once the run is graded.

    Every key is a :class:`RunResult` field with the same type; the required ones are the
    fields that have no default. ``tests/model/test_runresult.py`` asserts that the four groups
    partition the dataclass exactly, so this declaration cannot drift from it. Unpacked
    into ``folded``'s ``**fields`` (PEP 692), which is what makes a misspelled or
    mistyped field a type error at the adapter rather than a ``TypeError`` mid-run.
    """

    harness: str
    model: str
    session_id: str
    session_log: str
    workspace: str
    exit_code: int
    duration_ms: int
    final_text: str
    tool_calls: NotRequired[dict[str, int]]
    files_written: NotRequired[list[str]]
    harness_reported_cost_usd: NotRequired[float | None]
    reported_usage: NotRequired[dict[str, int]]
    reported_turns: NotRequired[int | None]
    reported_model_usage: NotRequired[dict[str, Any]]
    envelope: NotRequired[dict[str, Any]]
    record_kinds: NotRequired[dict[str, int]]
    compactions: NotRequired[int]
    context_window: NotRequired[int | None]
    ttft_ms: NotRequired[int | None]
    api_duration_ms: NotRequired[int | None]
    reviewers: NotRequired[list[Reviewer]]


@dataclass
class RunResult:
    """One eval cell's outcome: what the agent did, cost, and where the proof is.

    A harness adapter builds one through :meth:`folded`, which is what makes ``usage``
    the run's whole bill and ``turns`` the primary ledger's length, derived once from the
    same ledger rather than by each adapter (ADR 0035).
    """

    harness: str
    model: str
    session_id: str
    session_log: str
    workspace: str
    exit_code: int
    duration_ms: int
    turns: int
    final_text: str
    usage: Usage = field(default_factory=Usage)
    tool_calls: dict[str, int] = field(default_factory=dict)
    files_written: list[str] = field(default_factory=list)
    # What the harness CLI itself said the run cost (Claude only); never used to price.
    harness_reported_cost_usd: float | None = None
    # What this plugin's price table says, with the rates it applied (ADR 0021). The four
    # move together through ``apply_cost`` and are written nowhere else.
    estimated_cost_usd: float | None = None
    cost_status: CostStatus = CostStatus.UNPRICED
    cost_by_tier: dict[str, float] = field(default_factory=dict)
    rates_applied: AppliedRates | None = None
    # How many calls were billed at the row's long-context tier, or None while unpriced (ADR 0051).
    long_context_calls: int | None = None
    # The per-call ledger of the primary thread. ``turns`` is its length; ``usage`` is its
    # sum plus every subagent's, so pricing bills the whole run.
    calls: list[Call] = field(default_factory=list)
    # The CLI's own aggregates, kept verbatim so a sweep can show how far they sit from the ledger.
    reported_usage: dict[str, int] = field(default_factory=dict)
    reported_turns: int | None = None
    # Claude's envelope ``modelUsage``: per-model tokens and USD, including side calls the log omits.
    reported_model_usage: dict[str, Any] = field(default_factory=dict)
    # The CLI's whole stdout envelope (Claude) verbatim, minus the result text already on ``final_text``,
    # so a cost or usage figure that drifts from the ledger can be explained later without a re-run.
    envelope: dict[str, Any] = field(default_factory=dict)
    # How many session-log records of each kind the run produced (ADR 0022; see ``records.py``).
    record_kinds: dict[str, int] = field(default_factory=dict)
    # How many times the primary thread compacted its context, counted off ``record_kinds`` by
    # the harness that knows which of its kinds mark one (ADR 0071).
    compactions: int = 0
    # Which of the skill's files the run loaded or ran, per turn, and which it never touched (ADR 0022).
    skill_coverage: SkillCoverage | None = None
    # Every tool call of every thread, timed and priced two ways, and the skill under test's span
    # and cost built from the calls that touched it (ADR 0073). Attached by the derivation
    # pipeline once the run is priced; empty and None until then.
    tool_costs: list[ToolCost] = field(default_factory=list)
    skill_use: SkillUse | None = None
    # The model's context window as the harness reported it, and the run's timing (ADR 0024).
    context_window: int | None = None
    ttft_ms: int | None = None
    api_duration_ms: int | None = None
    # The case that produced this run (ADR 0025).
    case: CaseRef | None = None
    # The reasoning-effort rung the CLI was asked for, or None when it was left on its own
    # default (ADR 0049). Attached by the derivation pipeline rather than folded out of the
    # log, because no dialect records what it was *told* -- only what it then did -- so a
    # harness that folded it would be reporting its own argv back to itself.
    effort: str | None = None
    # The treatment the workspace was given over its fixture, or None for the control
    # (ADR 0055). Attached by the derivation pipeline for the same reason as ``effort``: the
    # log shows what the agent read, never which overlay put it there.
    treatment: str | None = None
    # How the harness answered approval requests, and the rules files it was given, each as
    # ``<name>@<digest>`` (ADR 0086). None and empty where the project set neither. Attached by
    # the derivation pipeline, as ``effort`` is.
    approval: str | None = None
    rules: list[str] = field(default_factory=list)
    # What kind of model ran, from the catalogue (ADR 0057): its product line, its frozen
    # family tier and its release date as ``YYYY-MM-DD``. Stored rather than looked up at
    # report time, so an archived run says what it was even after the catalogue moves on.
    # None on a capture of a model the catalogue never described.
    line: str | None = None
    family_tier: int | None = None
    released: str | None = None
    # Set when the CLI was killed at the wall-clock limit (ADR 0064): the limit it ran into,
    # and how long its session logs had been silent at that moment. Observed by the harness
    # at the kill, never folded from a log. None on a run that finished on its own.
    timed_out_after_s: int | None = None
    idle_before_timeout_s: float | None = None
    # Threads the session spawned, at any depth, each with its own ledger and linked to its
    # spawn (ADR 0072). Their usage is folded into ``usage`` (the run's billed total);
    # ``turns`` and ``calls`` stay the primary's.
    subagents: list[Subagent] = field(default_factory=list)
    # The automatic approval reviewers, whose usage is deliberately absent from ``usage``:
    # every harness's reviewer model is free (ADR 0086).
    reviewers: list[Reviewer] = field(default_factory=list)

    @classmethod
    def folded(cls, calls: list[Call], subagents: Iterable[Subagent] = (), **fields: Unpack[RunResultFields]) -> Self:
        """The one constructor a harness adapter uses once its ledgers are folded.

        ``turns`` is the primary ledger's length and ``usage`` is that ledger's sum plus
        every subagent's — the run's whole bill, computed here and nowhere else, so a
        second fold cannot bill the spawned threads twice (ADR 0033, ADR 0035).
        ``fields`` is :class:`RunResultFields`: the dialect's own observations, every one
        of them checked by name and type against the dataclass.
        """
        subs = sorted(subagents, key=lambda s: (s.parent_turn, s.started_at, s.id))
        return cls(
            turns=len(calls),
            usage=Usage.total(c.usage for c in calls) + Usage.total(s.usage for s in subs),
            calls=calls,
            subagents=subs,
            **fields,
        )

    def apply_cost(self, estimate: CostEstimate) -> None:
        """Record a price-table estimate: the total, the tier split, the rates, the long-context count and the status.

        The fields are written together and only here, so a result can never carry a cost
        without the provenance that explains it (ADR 0007, ADR 0021, ADR 0051).
        """
        self.estimated_cost_usd = estimate.total_usd
        self.cost_by_tier = estimate.by_tier
        self.rates_applied = estimate.rates
        self.long_context_calls = estimate.long_context_calls
        self.cost_status = CostStatus.PRICED

    @property
    def attempted(self) -> bool:
        """Whether the CLI reached the model at all: it exited cleanly, or made at least one call.

        A non-zero exit with no model call is a run that never attempted the task (a session
        limit, an expired login, a refused request), and is graded as an error rather than a
        fail (ADR 0063). A run that called the model and then exited non-zero did attempt it.
        """
        return self.exit_code == 0 or bool(self.calls)

    @property
    def baseline_tokens(self) -> int:
        """The context of the first call: everything the harness loads before the agent acts."""
        return self.calls[0].context_tokens if self.calls else 0

    @property
    def peak_context_tokens(self) -> int:
        """The largest prompt any call processed."""
        return max((c.context_tokens for c in self.calls), default=0)

    @property
    def final_context_tokens(self) -> int:
        """The context after the last call: its prompt plus what it generated."""
        return (self.calls[-1].context_tokens + self.calls[-1].usage.output_tokens) if self.calls else 0

    def pct_of_window(self, tokens: int) -> float | None:
        """``tokens`` as a percentage of the context window; None when the window is unknown."""
        if not self.context_window:
            return None
        return round(100.0 * tokens / self.context_window, 2)

    @property
    def context_window_pct(self) -> float | None:
        """Peak context as a percentage of the window: how close the run came to the limit."""
        return self.pct_of_window(self.peak_context_tokens)

    @property
    def final_context_pct(self) -> float | None:
        """Final context (last prompt plus its output) as a percentage of the window."""
        return self.pct_of_window(self.final_context_tokens)

    @property
    def output_tokens_per_sec(self) -> float | None:
        """Output tokens over the harness-reported API time (else wall duration); None if neither is known."""
        ms = self.api_duration_ms or self.duration_ms
        if not ms:
            return None
        return round(self.usage.output_tokens / (ms / 1000), 2)

    @property
    def reasoning_share(self) -> float | None:
        """Reasoning tokens over output tokens, whole run (ADR 0071); None when nothing was generated.

        Both providers bill reasoning inside output, so this is a share of a whole, in ``[0, 1]``.
        """
        if not self.usage.output_tokens:
            return None
        return round(self.usage.reasoning_tokens / self.usage.output_tokens, 4)

    @property
    def cache_read_share(self) -> float | None:
        """Cache reads over every prompt token, whole run, subagents included; None with no prompt.

        ``cache_read / (input + cache_read + cache_write)``: how well the run reused its context.
        A low share on a long run usually means the prefix kept changing.
        """
        u = self.usage
        prompt = u.input_tokens + u.cache_read_tokens + u.cache_write_tokens
        if not prompt:
            return None
        return round(u.cache_read_tokens / prompt, 6)

    @property
    def subagent_token_share(self) -> float | None:
        """The subagents' part of the run's billed tokens, in ``[0, 1]`` (ADR 0071); None on an empty bill."""
        total = self.usage.accumulative_billed_tokens
        if not total:
            return None
        return round(sum(s.usage.accumulative_billed_tokens for s in self.subagents) / total, 4)

    @property
    def subagent_cost_share(self) -> float | None:
        """The subagents' part of the estimated cost, in ``[0, 1]`` (ADR 0071).

        None while the run is unpriced, when it cost nothing, or when a subagent carries no
        estimate of its own: a share of an unknown is not zero.
        """
        if not self.estimated_cost_usd:
            return None
        costs = [s.estimated_cost_usd for s in self.subagents]
        if any(c is None for c in costs):
            return None
        return round(sum(c for c in costs if c is not None) / self.estimated_cost_usd, 4)

    @property
    def output_tokens_per_sec_by_model(self) -> dict[str, float]:
        """Output tokens per second of call latency, per model that answered (ADR 0071).

        A subagent that names no model of its own ran on the parent's. Only calls with a
        measured latency count, on both sides of the division; a model with none is absent.
        """
        tokens: dict[str, int] = {}
        millis: dict[str, int] = {}
        threads = [(self.model, self.calls)] + [(s.model or self.model, s.calls) for s in self.subagents]
        for model, calls in threads:
            for call in calls:
                if call.latency_ms:
                    tokens[model] = tokens.get(model, 0) + call.usage.output_tokens
                    millis[model] = millis.get(model, 0) + call.latency_ms
        return {model: round(tokens[model] / (millis[model] / 1000), 2) for model in sorted(millis)}

    def to_dict(self) -> dict[str, Any]:
        """A JSON-ready mapping, with the derived token and timing figures included.

        ``asdict`` is the serialiser, not a per-field walk: it renders the typed records
        (``case``, ``skill_coverage``, ``rates_applied``) into the exact key sets they
        declare, and passes a plain mapping through unchanged for the callers that hand
        one straight to the field. An absent record has always serialised as ``{}``.
        """
        d = asdict(self)
        # The case maps its subject back to the wire key ``skill`` (ADR 0074), so asdict's field walk is replaced.
        d["case"] = self.case.to_dict() if self.case else {}
        for absent in ("skill_coverage", "rates_applied", "skill_use"):
            d[absent] = d[absent] or {}
        d["usage"]["accumulative_billed_tokens"] = self.usage.accumulative_billed_tokens
        d["baseline_tokens"] = self.baseline_tokens
        d["peak_context_tokens"] = self.peak_context_tokens
        d["final_context_tokens"] = self.final_context_tokens
        d["context_window_pct"] = self.context_window_pct
        d["final_context_pct"] = self.final_context_pct
        d["output_tokens_per_sec"] = self.output_tokens_per_sec
        d["output_tokens_per_sec_by_model"] = self.output_tokens_per_sec_by_model
        d["reasoning_share"] = self.reasoning_share
        d["cache_read_share"] = self.cache_read_share
        d["subagent_token_share"] = self.subagent_token_share
        d["subagent_cost_share"] = self.subagent_cost_share
        for call, raw in zip(self.calls, d["calls"], strict=True):
            for tool, raw_tool in zip(call.tools, raw["tools"], strict=True):
                raw_tool["duration_ms"] = tool.duration_ms
            raw["context_tokens"] = call.context_tokens
            raw["context_pct"] = self.pct_of_window(call.context_tokens)
            raw["output_tokens_per_sec"] = call.output_tokens_per_sec
        for sub, raw_sub in zip(self.subagents, d["subagents"], strict=True):
            raw_sub["usage"]["accumulative_billed_tokens"] = sub.usage.accumulative_billed_tokens
            raw_sub["duration_ms"] = sub.duration_ms
            raw_sub["output_tokens_per_sec"] = sub.output_tokens_per_sec
            for call, raw in zip(sub.calls, raw_sub["calls"], strict=True):
                for tool, raw_tool in zip(call.tools, raw["tools"], strict=True):
                    raw_tool["duration_ms"] = tool.duration_ms
                raw["context_tokens"] = call.context_tokens
                raw["context_pct"] = self.pct_of_window(call.context_tokens)
                raw["output_tokens_per_sec"] = call.output_tokens_per_sec
        return d

    def write(self, path: Path) -> Path:
        """Serialise to ``path`` as indented JSON; parents are created."""
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.to_dict(), indent=2, sort_keys=True), encoding="utf-8")
        return path

"""The shipped detectors: what every session's log determines on its own.

Each is a small function over a :class:`~xharness_analysis.detect.engine.Session`. Adding
one is a function here (or in any module imported before the engine runs) with
``@detector``; nothing else changes.
"""

from __future__ import annotations

# Standard Library
from collections import Counter
from datetime import date, datetime
from typing import TYPE_CHECKING

# Our Libraries
from xharness_analysis.clock import Interval
from xharness_analysis.derive import pricing
from xharness_analysis.detect.engine import Fact, Unmeasurable, detector

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable, Mapping

    # Our Libraries
    from xharness_analysis.detect.engine import Session


def _stamped(session: Session) -> list[tuple[datetime, int, str]]:
    """Every timestamped primary record as (instant, line, stamp as written), in time order."""
    found: list[tuple[datetime, int, str]] = []
    for line, rec in session.records:
        raw = rec.get("timestamp")
        if not isinstance(raw, str) or not raw:
            continue
        try:
            found.append((datetime.fromisoformat(raw.replace("Z", "+00:00")), line, raw))
        except ValueError:
            continue
    try:
        return sorted(found)
    except TypeError as exc:
        raise Unmeasurable("the log mixes zoned and unzoned timestamps") from exc


@detector("session.identity")
def identity(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """Which CLI, model and session this is."""
    r = session.result
    yield Fact("", "harness", r.harness)
    yield Fact("", "model", r.model or None, unavailable=None if r.model else "the log names no model")
    yield Fact("", "session_id", r.session_id or None, unavailable=None if r.session_id else "the log names no id")


@detector("session.interval")
def session_interval(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """The primary log's observed span: its earliest timestamped record to its latest (ADR 0080)."""
    stamps = _stamped(session)
    if not stamps:
        raise Unmeasurable("the log records no readable timestamp")
    (_, first_line, first), (_, last_line, last) = stamps[0], stamps[-1]
    interval = Interval.of(first, last)
    yield Fact("", "interval", interval.to_dict(), "ms", (first_line, last_line), interval.unavailable)


@detector("session.turns")
def turns(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """How many model calls the primary made, and how many of its records they span."""
    calls = session.result.calls
    yield Fact("", "calls", len(calls), "calls", tuple(sorted({n for c in calls for n in c.records})))


@detector("usage.totals")
def usage_totals(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """The run's whole bill in the units its log meters: tokens by tier, and credits."""
    u = session.result.usage
    for key, value in (
        ("input_tokens", u.input_tokens),
        ("output_tokens", u.output_tokens),
        ("cache_read_tokens", u.cache_read_tokens),
        ("cache_write_tokens", u.cache_write_tokens),
    ):
        yield Fact("", key, value, "tokens")
    yield Fact("", "credits", u.credits, "credits")


@detector("tools.calls")
def tool_calls(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """How often the primary called each tool, with the records of the calls that did."""
    counts: Counter[str] = Counter()
    lines: dict[str, set[int]] = {}
    for call in session.result.calls:
        for tool in call.tools:
            counts[tool.name] += 1
            lines.setdefault(tool.name, set()).update(call.records)
    for name, count in sorted(counts.items()):
        yield Fact("", name, count, "calls", tuple(sorted(lines[name])))


@detector("records.kinds")
def record_kinds(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """How many records of each kind the primary log holds (ADR 0022)."""
    for kind, count in session.dialect.census([rec for _, rec in session.records]).items():
        yield Fact("", kind, count, "records")


@detector("subagents.intervals")
def subagent_intervals(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """Each subagent's identity, parent and observed transcript interval (ADR 0080)."""
    for sub in session.result.subagents:
        interval = sub.interval
        yield Fact(
            "",
            sub.id,
            {
                "agent": sub.agent,
                "parent": sub.parent,
                "depth": sub.depth,
                "parent_turn": sub.parent_turn,
                "model": sub.model,
                **interval.to_dict(),
            },
            "ms",
            unavailable=interval.unavailable,
        )


@detector("cost.estimate", needs=("session.interval",))
def cost_estimate(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
    """What the run cost at the bundled rates in effect on the day it started (ADR 0050)."""
    started = next((f.value for f in prior["session.interval"] if f.key == "interval"), None)
    if not started:
        raise Unmeasurable("the run's start is unknown, so no dated rate applies")
    day = date.fromisoformat(str(started["started_at"])[:10])
    try:
        priced = pricing.price(session.result, pricing.load_table(), day)
    except pricing.PricingError as exc:
        raise Unmeasurable(str(exc)) from exc
    yield Fact("", "estimated_cost_usd", priced.estimated_cost_usd, "usd")

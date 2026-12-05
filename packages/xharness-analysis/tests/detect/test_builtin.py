"""``detect.builtin``: the shipped detectors, read off a genuine Kiro capture and edge-case logs."""

# Standard Library
from dataclasses import replace
from pathlib import Path

# Third Party
import pytest

# Our Libraries
from xharness_analysis import detect, sources
from xharness_analysis.cli import fold
from xharness_analysis.detect import Fact, Session

KIRO_CAPTURE = Path(__file__).parents[1] / "fixtures" / "kiro-claude-haiku-5.5"


@pytest.fixture
def session() -> Session:
    return fold(sources.resolve(KIRO_CAPTURE)[0])


def _facts(session: Session, name: str) -> dict[str, Fact]:
    return {f.key: f for f in detect.run(session, [name]) if f.detector == name}


def test_identity_interval_and_turns_are_read_off_the_log(session: Session) -> None:
    identity = _facts(session, "session.identity")
    assert {k: f.value for k, f in identity.items()} == {
        "harness": "kiro",
        "model": "claude-haiku-5.5",
        "session_id": "sess_b969b48b-e6a0-4f12-9565-50f8f991aefe",
    }
    interval = _facts(session, "session.interval")["interval"]
    assert interval.value["duration_ms"] > 0 and interval.unit == "ms"
    assert interval.lines[0] < interval.lines[1]
    assert _facts(session, "session.turns")["calls"].value == 1


def test_a_credit_metered_run_reports_credits_and_its_dated_cost(session: Session) -> None:
    usage = _facts(session, "usage.totals")
    assert usage["output_tokens"].value == 0 and usage["credits"].value == pytest.approx(0.0377, abs=1e-4)
    assert _facts(session, "cost.estimate")["estimated_cost_usd"].value == pytest.approx(0.001509)


def test_tools_and_record_kinds_are_counted_with_their_lines(session: Session) -> None:
    tools = _facts(session, "tools.calls")
    assert "disclose_context" in tools and all(f.lines for f in tools.values())
    kinds = _facts(session, "records.kinds")
    assert sum(f.value for f in kinds.values()) == len(session.records)
    assert _facts(session, "subagents.intervals") == {}


def test_a_log_with_no_timestamp_has_no_interval_and_so_no_dated_price(session: Session) -> None:
    bare = replace(
        session, records=[(n, {k: v for k, v in rec.items() if k != "timestamp"}) for n, rec in session.records]
    )
    assert _facts(bare, "session.interval")["session.interval"].unavailable == "the log records no readable timestamp"
    cost = {f.key: f for f in detect.run(bare, ["cost.estimate"])}
    assert cost["cost.estimate"].unavailable == "the run's start is unknown, so no dated rate applies"


def test_an_unpriced_model_is_unmeasurable_never_zero(session: Session) -> None:
    unpriced = replace(session, result=replace(session.result, model="auto"))
    fact = _facts(unpriced, "cost.estimate")["cost.estimate"]
    assert fact.value is None and "no price row for kiro/auto" in str(fact.unavailable)
    nameless = replace(session, result=replace(session.result, model="", session_id=""))
    identity = _facts(nameless, "session.identity")
    assert identity["model"].unavailable == "the log names no model"
    assert identity["session_id"].unavailable == "the log names no id"

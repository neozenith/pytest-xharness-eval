"""Genuine captures: each folds, offline, to the result its live run wrote (issue #20).

Each fixture is one paid smoke cell's session, copied as captured. The Claude and Codex
ones each spawned one subagent, so they carry a real spawn link and a real transcript span.
The only edits are literal replacements of the signed-in account's email and the host
user's name in paths. The replay must agree with the live run on identity, the spawn tree,
usage, timing and the bill, using nothing but the log and the bundled price records.
"""

# Standard Library
from datetime import date
from pathlib import Path
from typing import Any

# Third Party
import pytest

# Our Libraries
from xharness_analysis import sources
from xharness_analysis.derive import pricing
from xharness_analysis.runresult import RunResult

FIXTURES = Path(__file__).parent / "fixtures"
CAPTURES = ["claude-claude-haiku-5-5", "codex-gpt-6-luna", "kiro-claude-haiku-5.5"]
WITH_A_SUBAGENT = ["claude-claude-haiku-5-5", "codex-gpt-6-luna"]


def _replay(name: str) -> tuple[RunResult, dict[str, Any]]:
    [source] = sources.resolve(FIXTURES / name)
    log, unavailable = source.session_log()
    assert unavailable == frozenset()
    workspace, files = source.workspace_and_files()
    return log.to_result(workspace, files), source.stored


def _thread(sub: Any) -> tuple[Any, ...]:
    """A subagent's identity, place in the spawn tree, model and observed span."""
    if isinstance(sub, dict):
        return tuple(sub[k] for k in ("id", "spawned_by", "parent", "depth", "model", "started_at", "ended_at"))
    return (sub.id, sub.spawned_by, sub.parent, sub.depth, sub.model, sub.started_at, sub.ended_at)


@pytest.mark.parametrize("name", CAPTURES)
def test_a_genuine_capture_replays_to_the_live_runs_identity_usage_and_spawn_tree(name: str) -> None:
    result, stored = _replay(name)
    assert (result.harness, result.model, result.session_id) == (
        stored["harness"],
        stored["model"],
        stored["session_id"],
    )
    assert result.to_dict()["usage"] == stored["usage"]
    assert len(result.calls) == len(stored["calls"])
    assert [_thread(s) for s in result.subagents] == [_thread(s) for s in stored["subagents"]]


@pytest.mark.parametrize("name", CAPTURES)
def test_a_genuine_capture_reprices_to_the_live_runs_bill_from_the_bundled_records(name: str) -> None:
    """Dated rates reproduce the bill offline, on the day the run was stamped (ADR 0050)."""
    result, stored = _replay(name)
    day = date.fromisoformat(stored["rates_applied"]["applied_at"][:10])
    table = pricing.PriceTable(tuple(pricing.load_records(pricing.PRICES_DIR)))
    pricing.price(result, table, day)
    assert result.estimated_cost_usd == pytest.approx(stored["estimated_cost_usd"])


@pytest.mark.parametrize("name", WITH_A_SUBAGENT)
def test_a_genuine_subagent_is_linked_to_its_spawn_and_has_a_measured_span(name: str) -> None:
    """One delegated thread: a spawn record, a top-level place in the tree, an interval (ADR 0072, ADR 0080)."""
    result, _ = _replay(name)
    [sub] = result.subagents
    assert sub.spawned_by and sub.depth == 1 and sub.parent == ""
    assert sub.interval.unavailable is None and sub.duration_ms is not None and sub.duration_ms > 0

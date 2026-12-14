"""Genuine captures: each folds, offline, to the result its live run wrote (issue #20).

Each fixture is one paid smoke cell's session, copied as captured. The Claude and Codex
ones each spawned one subagent, so they carry a real spawn link and a real transcript span.
The only edits are literal replacements of the signed-in account's email and the host
user's name in paths. The two named by CLI version are later runs, kept for what those versions
changed; in them the Codex account ids are replaced too, and ``result.json`` is written on one
line. The replay must agree with the live run on identity, the spawn tree,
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
from xharness_analysis.derive import pricing, toolcost
from xharness_analysis.runresult import RunResult

FIXTURES = Path(__file__).parent / "fixtures"
CODEX_FORK = "codex-0.177.4-gpt-6-luna"
KIRO_SPLIT = "kiro-3.10.2-claude-haiku-5.5"
CAPTURES = ["claude-claude-haiku-5-5", "codex-gpt-6-luna", CODEX_FORK, "kiro-claude-haiku-5.5"]
WITH_A_SUBAGENT = ["claude-claude-haiku-5-5", "codex-gpt-6-luna", CODEX_FORK, KIRO_SPLIT]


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


@pytest.mark.parametrize("name", [*CAPTURES, KIRO_SPLIT])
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


def _tool_costs(result: RunResult) -> list[tuple[str, str, float | None]]:
    table = pricing.PriceTable(tuple(pricing.load_records(pricing.PRICES_DIR)))
    costs = toolcost.run_tool_costs(result, table, date(2026, 12, 14))
    return [("subagent" if c.thread else "main", c.name, c.issuing_cost_usd) for c in costs]


def test_a_genuine_kiro_run_bills_each_request_and_tool_its_own_credits() -> None:
    """kiro-cli 3.10.2 logged seven requests: four of the session's own, three of its subagent's (ADR 0090).

    The live run's stored result predates the per-request fold, so it agrees on the bill, not the turns.
    """
    result, stored = _replay(KIRO_SPLIT)
    assert result.usage.credits == pytest.approx(stored["usage"]["credits"])
    [sub] = result.subagents
    assert (len(result.calls), len(sub.calls), result.reported_usage) == (4, 3, {"requests": 7})
    assert _tool_costs(result) == [
        ("main", "load_resource", 0.000422),
        ("main", "read_file", 0.000073),
        ("main", "invoke_sub_agent", 0.000097),
        ("subagent", "read_file", 0.000452),
        ("subagent", "fs_write", 0.000109),
    ]


def test_a_genuine_codex_fork_is_charged_for_its_own_tool_and_not_its_parents() -> None:
    """codex-cli 0.177.4 replayed the parent's two ``exec`` calls and its spawn into the fork's rollout."""
    result, _ = _replay(CODEX_FORK)
    assert [(who, tool, usd) for who, tool, usd in _tool_costs(result) if who == "subagent"] == [
        ("subagent", "exec", 0.000874)
    ]

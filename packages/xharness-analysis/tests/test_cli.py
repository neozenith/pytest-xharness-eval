"""``cli``: ``xharness-analysis`` finds sessions, analyses them, and lists its detectors."""

# Standard Library
import json
from pathlib import Path

# Third Party
import pytest

# Our Libraries
from tests.support import _jsonl
from xharness_analysis import cli

KIRO_CAPTURE = Path(__file__).parent / "fixtures" / "kiro-claude-haiku-5.5"


def test_analyse_writes_one_document_of_facts_per_session(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["analyse", str(KIRO_CAPTURE), "--detector", "cost.estimate", "--pretty"]) == 0
    document = json.loads(capsys.readouterr().out)
    [session] = document["sessions"]
    assert session["source"]["origin"] == "captured" and session["unavailable"] == []
    facts = {(f["detector"], f["key"]): f for f in session["facts"]}
    # The cost detector needs the interval, so both ran; the bill is the paid smoke run's.
    assert set(facts) == {("session.interval", "interval"), ("cost.estimate", "estimated_cost_usd")}
    assert facts["cost.estimate", "estimated_cost_usd"]["value"] == pytest.approx(0.001509)


def test_find_lists_each_session_with_its_dialect_and_origin(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["find", str(KIRO_CAPTURE)]) == 0
    harness, origin, _written, log = capsys.readouterr().out.strip().split("\t")
    assert (harness, origin, log) == ("kiro", "captured", str(KIRO_CAPTURE / "log.jsonl"))


def test_detectors_lists_every_registered_detector(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["detectors"]) == 0
    out = capsys.readouterr().out
    assert "cost.estimate\tv1\t" in out and "(needs session.interval)" in out


def test_a_session_that_will_not_fold_is_reported_and_the_exit_is_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A spawn whose fork is nowhere stops that session's fold, not the whole document (ADR 0072)."""
    spawn = {"type": "function_call", "name": "spawn_agent", "call_id": "call_1"}
    output = {"type": "function_call_output", "call_id": "call_1", "output": json.dumps({"task_name": "/root/x"})}
    log = _jsonl(
        tmp_path / "sessions" / "rollout-p.jsonl",
        [
            {"type": "session_meta", "timestamp": "2026-08-28T00:00:00Z", "payload": {"id": "p"}},
            {"type": "response_item", "payload": spawn},
            {"type": "response_item", "payload": output},
        ],
    )
    assert cli.main(["analyse", str(log)]) == 1
    [entry] = json.loads(capsys.readouterr().out)["sessions"]
    assert entry["error"].startswith("SubagentMismatch: ")


def test_an_unknown_detector_or_an_empty_path_exits_two(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["analyse", str(KIRO_CAPTURE), "--detector", "nope"]) == 2
    assert "unknown detector" in capsys.readouterr().err
    assert cli.main(["find", str(tmp_path / "absent")]) == 2
    assert "no such file" in capsys.readouterr().err

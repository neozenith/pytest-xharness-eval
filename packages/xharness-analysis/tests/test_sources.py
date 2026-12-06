"""``sources``: any path resolves to the sessions it holds, captured or native (ADR 0079)."""

# Standard Library
import json
import os
import shutil
from pathlib import Path

# Third Party
import pytest

# Our Libraries
from tests.support import _jsonl
from xharness_analysis import sources
from xharness_analysis.cli import fold
from xharness_analysis.dialect.claude import NATIVE_UNAVAILABLE

#: A genuine Kiro capture: the paid smoke run on claude-haiku-5.5, home paths rewritten.
KIRO_CAPTURE = Path(__file__).parent / "fixtures" / "kiro-claude-haiku-5.5"


def _claude_home(root: Path) -> Path:
    """A Claude config dir holding one native session, as Claude Code writes it."""
    msg = {
        "id": "m1",
        "model": "claude-opus-5",
        "usage": {"input_tokens": 5, "output_tokens": 7},
        "stop_reason": "end_turn",
        "content": [{"type": "text", "text": "done"}],
    }
    _jsonl(
        root / "projects" / "-w" / "c1.jsonl",
        [
            {"type": "mode", "sessionId": "c1"},
            {"type": "user", "sessionId": "c1", "timestamp": "2026-10-01T00:00:00Z", "message": {"content": "go"}},
            {"type": "assistant", "sessionId": "c1", "timestamp": "2026-10-01T00:00:03Z", "message": msg},
        ],
    )
    return root


def _kiro_home(root: Path) -> Path:
    """A Kiro home holding the genuine capture's log where Kiro itself writes one."""
    session = root / "sessions" / "3ef2a33371478438" / "sess_smoke"
    session.mkdir(parents=True)
    shutil.copy(KIRO_CAPTURE / "log.jsonl", session / "messages.jsonl")
    (session / "session.json").write_text(json.dumps({"id": "sess_smoke", "modelId": "claude-haiku-5.5"}))
    return root


def test_a_captured_session_folds_as_replay_does_from_its_stored_result() -> None:
    [source] = sources.resolve(KIRO_CAPTURE)
    assert (source.dialect.name, source.origin) == ("kiro", sources.Origin.CAPTURED)
    assert sources.resolve(KIRO_CAPTURE / "result.json") == [source]
    session = fold(source)
    stored = json.loads((KIRO_CAPTURE / "result.json").read_text())
    assert session.unavailable == frozenset()
    assert session.result.usage.credits == pytest.approx(stored["usage"]["credits"])


def test_a_native_kiro_session_folds_to_the_same_bill_as_its_capture(tmp_path: Path) -> None:
    """The same log, found where Kiro writes it, meters the same credits; only the exit code is unknown."""
    [native] = sources.resolve(_kiro_home(tmp_path))
    session = fold(native)
    captured = fold(sources.resolve(KIRO_CAPTURE)[0])
    assert (native.origin, session.unavailable) == (sources.Origin.NATIVE, frozenset({"exit_code"}))
    assert (session.result.session_id, session.result.model) == ("sess_smoke", "claude-haiku-5.5")
    assert session.result.usage == captured.result.usage


def test_a_native_claude_session_reads_its_id_from_the_log_and_names_what_only_the_envelope_had(
    tmp_path: Path,
) -> None:
    [source] = sources.resolve(_claude_home(tmp_path))
    session = fold(source)
    assert (session.result.session_id, session.result.model) == ("c1", "claude-opus-5")
    assert session.unavailable == NATIVE_UNAVAILABLE and "exit_code" in session.unavailable


def test_a_bare_log_is_read_in_the_one_dialect_that_recognises_it(tmp_path: Path) -> None:
    claude = _claude_home(tmp_path / "c") / "projects" / "-w" / "c1.jsonl"
    kiro = KIRO_CAPTURE / "log.jsonl"
    codex = _jsonl(tmp_path / "rollout.jsonl", [{"type": "session_meta", "payload": {"id": "x"}}])
    assert [sources.resolve(p)[0].dialect.name for p in (claude, kiro, codex)] == ["claude", "kiro", "codex"]
    assert sources.native_log(kiro, "kiro").dialect.name == "kiro"


def test_a_path_that_holds_no_session_is_refused_never_skipped(tmp_path: Path) -> None:
    stranger = _jsonl(tmp_path / "notes.jsonl", [{"hello": "world"}])
    with pytest.raises(sources.SourceError, match="found none"):
        sources.resolve(stranger)
    with pytest.raises(sources.SourceError, match="no such file"):
        sources.resolve(tmp_path / "absent")
    (tmp_path / "empty").mkdir()
    with pytest.raises(sources.SourceError, match="holds no captured session"):
        sources.resolve(tmp_path / "empty")
    orphan = tmp_path / "orphan"
    orphan.mkdir()
    (orphan / "result.json").write_text("{}")
    with pytest.raises(sources.SourceError, match="no log.jsonl"):
        sources.resolve(orphan / "result.json")


def test_a_cache_root_yields_every_capture_under_it_for_the_harness_asked(tmp_path: Path) -> None:
    for name in ("a", "b"):
        shutil.copytree(KIRO_CAPTURE, tmp_path / "results" / name)
    assert len(sources.resolve(tmp_path)) == 2
    assert sources.resolve(_claude_home(tmp_path / "home"), "claude")[0].dialect.name == "claude"
    with pytest.raises(sources.SourceError):
        sources.resolve(tmp_path / "home", "codex")


def test_this_machines_homes_follow_each_clis_own_override(tmp_path: Path) -> None:
    environ = {"CLAUDE_CONFIG_DIR": str(_claude_home(tmp_path / "c")), "KIRO_HOME": str(_kiro_home(tmp_path / "k"))}
    environ["CODEX_HOME"] = str(tmp_path / "no-codex")
    found = sources.local_homes(environ)
    assert sorted(s.dialect.name for s in found) == ["claude", "kiro"]
    assert [s.dialect.name for s in sources.local_homes(environ, "kiro")] == ["kiro"]


def test_latest_orders_by_when_each_log_was_written(tmp_path: Path) -> None:
    old = _jsonl(tmp_path / "old.jsonl", [{"type": "session_meta", "payload": {"id": "o"}}])
    new = _jsonl(tmp_path / "new.jsonl", [{"type": "session_meta", "payload": {"id": "n"}}])
    os.utime(old, (1, 1))
    both = [sources.native_log(old), sources.native_log(new)]
    assert [s.log for s in sources.latest(both, 1)] == [new]
    assert [s.log for s in sources.latest(reversed(both), None)] == [old, new]

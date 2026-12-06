"""``harness.base``: what every harness shares when a CLI is killed at the wall-clock limit (ADR 0064)."""

# Standard Library
import os
import subprocess
from pathlib import Path

# Our Libraries
from pytest_xharness_eval.harness import base
from pytest_xharness_eval.harness import claude as claude_harness


def test_seconds_idle_is_the_gap_since_the_newest_log_was_written(tmp_path: Path) -> None:
    """The last sign of activity a killed run left behind (ADR 0064)."""
    old, new = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    old.write_text("{}\n", encoding="utf-8")
    new.write_text("{}\n", encoding="utf-8")
    os.utime(old, (1000.0, 1000.0))
    os.utime(new, (1900.0, 1900.0))
    assert base.seconds_idle([old, new, tmp_path / "missing.jsonl"], now=2000.0) == 100.0
    assert base.seconds_idle([tmp_path / "missing.jsonl"], now=2000.0) is None


def test_a_timed_out_claude_run_gets_an_envelope_that_claims_no_figures() -> None:
    envelope = claude_harness.timed_out_envelope("sid-1")
    assert envelope == {"session_id": "sid-1", "is_error": True, "result": ""}


def test_a_skill_is_copied_whole_but_for_interpreter_noise(tmp_path: Path) -> None:
    """ADR 0083: the exam lives under the evals root, so nothing inside a skill folder is held back."""
    skill = tmp_path / "skills" / "demo"
    for rel in ("SKILL.md", "evals/notes.md", "captured/x.md", "scripts/run.py", "scripts/__pycache__/run.pyc"):
        (skill / rel).parent.mkdir(parents=True, exist_ok=True)
        (skill / rel).write_text("x", encoding="utf-8")
    dest = base.copy_skill(skill, tmp_path / "home" / "skills" / "demo")
    assert sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()) == [
        "SKILL.md",
        "captured/x.md",
        "evals/notes.md",
        "scripts/run.py",
    ]


def test_a_workspace_inside_a_repository_shows_git_no_repository(tmp_path: Path) -> None:
    """The consuming project's branch, commits and remote stay out of the agent's view (ADR 0004, ADR 0084)."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    workspace = tmp_path / ".xharness_eval_cache" / "build" / "ws"
    workspace.mkdir(parents=True)
    probe = ["git", "-C", str(workspace), "rev-parse", "--show-toplevel"]
    found = subprocess.run(probe, capture_output=True, text=True, check=False)
    assert Path(found.stdout.strip()).resolve() == tmp_path.resolve()
    env = {**os.environ, **base.ancestors_out(workspace)}
    hidden = subprocess.run(probe, capture_output=True, text=True, check=False, env=env)
    assert hidden.returncode != 0 and "not a git repository" in hidden.stderr

"""Shared builders for the analysis package's tests."""

# Standard Library
import json
from datetime import date
from pathlib import Path
from typing import Any

# Our Libraries
from xharness_analysis.runresult import Call, RunResult, Subagent, Usage


def _subagent(calls: list[Call] | None = None, **overrides: Any) -> Subagent:
    """A depth-1 thread spawned at primary turn 1, folded from ``calls``, its span ten seconds.

    Every link field is required on a subagent (ADR 0072), so a test sets only what it is about.
    """
    fields: dict[str, Any] = {
        "agent": "general-purpose",
        "id": "a1",
        "log": "l",
        "spawned_by": "toolu_1",
        "parent": "",
        "depth": 1,
        "parent_turn": 1,
        "started_at": "2026-10-01T00:00:00.000Z",
        "ended_at": "2026-10-01T00:00:10.000Z",
    }
    return Subagent.folded(calls or [], **(fields | overrides))


def _result(model: str, usage: Usage, harness: str = "claude") -> RunResult:
    # A real harness name: coverage attribution resolves it to ask which tool names mean
    # "ran a shell command" and which of those keep their cwd (ADR 0034).
    return RunResult(
        harness=harness,
        model=model,
        session_id="s",
        session_log="l",
        workspace="w",
        exit_code=0,
        duration_ms=1,
        turns=1,
        final_text="",
        usage=usage,
    )


# The day every bundled-table test prices on: inside the one open record, so the tests
# pin today's rates without depending on the wall clock (ADR 0050).
DAY = date(2026, 9, 29)


def _jsonl(path: Path, records: list[dict[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n\nnot json\n", encoding="utf-8")
    return path


def _skill(tmp_path: Path) -> Path:
    skill = tmp_path / "demo"
    for rel, body in {
        "SKILL.md": "# demo",
        "resources/guide.md": "guide",
        "resources/unused.md": "never read",
        "scripts/check.ts": "console.log(1)",
        "scripts/never.py": "print(1)",
        "scripts/check.test.ts": "test",
        "scripts/package.json": "{}",
        "assets/icon.png": "png",
        "evals/eval_demo.py": "not part of the skill surface",
        "scripts/node_modules/x/index.js": "vendored",
        "scripts/__pycache__/a.pyc": "cache",
        ".hidden": "dotfile",
    }.items():
        (skill / rel).parent.mkdir(parents=True, exist_ok=True)
        (skill / rel).write_text(body, encoding="utf-8")
    return skill

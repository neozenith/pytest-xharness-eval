"""The Claude harness's spawn side: what it adds to ``claude -p`` (the fold is xharness-analysis's)."""

# Standard Library
from pathlib import Path

# Our Libraries
from pytest_xharness_eval.harness import claude as claude_harness


def test_the_workspace_is_added_so_its_own_claude_md_is_read_and_nothing_above_it(tmp_path: Path) -> None:
    """``--setting-sources ""`` drops every CLAUDE.md; this re-admits the workspace's alone (ADR 0055)."""
    assert claude_harness.workspace_memory_argv(tmp_path) == ["--add-dir", str(tmp_path)]
    assert claude_harness._WORKSPACE_MEMORY_ENV == {"CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1"}

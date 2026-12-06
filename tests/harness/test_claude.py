"""The Claude harness's spawn side: what it adds to ``claude -p`` (the fold is xharness-analysis's)."""

# Standard Library
from pathlib import Path

# Our Libraries
from pytest_xharness_eval.harness import claude as claude_harness


def test_the_workspace_is_added_so_its_own_claude_md_is_read_and_nothing_above_it(tmp_path: Path) -> None:
    """``--setting-sources ""`` drops every CLAUDE.md; this re-admits the workspace's alone (ADR 0055)."""
    assert claude_harness.workspace_memory_argv(tmp_path) == ["--add-dir", str(tmp_path)]
    assert claude_harness._WORKSPACE_MEMORY_ENV == {"CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1"}


def test_a_run_has_auto_memory_and_the_git_snapshot_off_and_git_capped_at_the_workspace(tmp_path: Path) -> None:
    """Context from outside the workspace is off; the workspace's own CLAUDE.md is still read (ADR 0084)."""
    workspace = tmp_path / "ws"
    env = claude_harness.run_env(workspace, {"PATH": "/bin", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "0"})
    assert env == {
        "PATH": "/bin",
        "CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1",
        "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
        "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
    }

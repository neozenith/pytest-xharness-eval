"""The Claude Code harness: how ``claude -p`` is invoked, and how its session log folds.

Claude Code writes ``<config>/projects/<cwd-slug>/<session-uuid>.jsonl`` with one record
per *content block*, so the records of a single API call share ``message.id`` and repeat
its ``usage``. The correlation contract is derivation, never search: the harness mints
the session UUID with ``--session-id``, so the log path is known before the process
starts and a mismatch is a hard failure.

The log alone is not the whole run. ``total_cost_usd``, the session id and the aggregate
usage exist only on the ``-p --output-format json`` stdout envelope. :class:`ClaudeSessionLog`
carries that envelope, which is why a replay from a captured directory reconstructs one
from the stored ``result.json`` *here* rather than in the replay module (ADR 0023).
"""

from __future__ import annotations

# Standard Library
import json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Our Libraries
from pytest_xharness_eval.harness.base import (
    DEFAULT_TIMEOUT_S,
    TIMED_OUT,
    Evidence,
    Harness,
    RunError,
    UnfoldedRun,
    ancestors_out,
    copy_skill,
    mark_timed_out,
    register,
    seconds_idle,
    spawn,
)
from pytest_xharness_eval.model import workspace as ws
from pytest_xharness_eval.model.permissions import NO_PERMISSIONS
from xharness_analysis.dialect.claude import CLAUDE as CLAUDE_DIALECT
from xharness_analysis.dialect.claude import ClaudeSessionLog, claude_log_path
from xharness_analysis.dialect.threads import SubagentMismatch

if TYPE_CHECKING:
    # Our Libraries
    from pytest_xharness_eval.model.permissions import Permissions
    from xharness_analysis.runresult import RunResult

# Isolation levers verified against the installed CLI (claude 2.1.237).
_ISOLATION = ["--setting-sources", ""]

# The workspace's own instruction file, and nothing above it (ADR 0055; claude 2.1.287).
# ``--setting-sources ""`` drops every CLAUDE.md, the workspace's included, while
# ``project`` loads the user's and every ancestor directory's as well. ``--add-dir`` on the
# workspace with this variable set loads the workspace's CLAUDE.md, and its ``@`` imports,
# alone -- the same file codex already reads as ``AGENTS.md`` from its cwd.
_WORKSPACE_MEMORY_ENV = {"CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD": "1"}


def workspace_memory_argv(workspace: Path) -> list[str]:
    """``--add-dir <workspace>``: with :data:`_WORKSPACE_MEMORY_ENV`, its CLAUDE.md is read."""
    return ["--add-dir", str(workspace)]


# Context Claude Code injects from outside the workspace, off for every run (ADR 0084;
# claude 2.1.337). Auto memory keys its directory on the enclosing git repository, so a
# workspace inside the consuming project loaded that project's memory index; and the git
# status snapshot described the project's branch, commits and author. Neither is a
# settings level, so ``--setting-sources ""`` leaves both on.
_AMBIENT_CONTEXT_OFF_ENV = {
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",
    "CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS": "1",
}


def run_env(workspace: Path, inherited: dict[str, str]) -> dict[str, str]:
    """The environment ``claude -p`` runs under: the inherited one with every isolation lever set."""
    return {**inherited, **_WORKSPACE_MEMORY_ENV, **_AMBIENT_CONTEXT_OFF_ENV, **ancestors_out(workspace)}


# -- invocation ------------------------------------------------------------------------


def skill_plugin(skill_dir: Path, run_dir: Path) -> Path:
    """Wrap ``skill_dir`` as a single-skill Claude plugin, and return the plugin root.

    ``--add-dir`` grants tool access to a path; it does not register a skill, so a prompt
    relying on it had to tell the agent where to read a file from. ``--plugin-dir`` is the
    registration, and a plugin is a manifest plus a ``skills/`` tree -- so the skill under
    test is copied in beside a minimal ``plugin.json`` and reached as ``/<skill>``
    (ADR 0011, ADR 0044; verified against claude 2.1.251).

    A copy rather than a symlink: the CLI rejects symlinked skill trees, and a copy also
    freezes the skill for the duration of the run.
    """
    root = run_dir / "plugin"
    if root.exists():
        shutil.rmtree(root)
    (root / ".claude-plugin").mkdir(parents=True)
    copy_skill(skill_dir, root / "skills" / skill_dir.name)
    manifest = {
        "name": skill_dir.name,
        "version": "0.0.0",
        "description": f"{skill_dir.name}, under evaluation by pytest-xharness-eval",
    }
    (root / ".claude-plugin" / "plugin.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


#: claude's reasoning-effort ladder, lowest rung first (``claude --help``, 2.1.278).
CLAUDE_EFFORTS = ("low", "medium", "high", "xhigh", "max")


def effort_argv(effort: str | None) -> list[str]:
    """``--effort <rung>``, or nothing at all when no rung was asked for (ADR 0049).

    An unknown value is *not* checked here: claude accepts one, warns, and runs at its
    default, so the check has to happen before spend and does -- at matrix expansion,
    against :data:`CLAUDE_EFFORTS`.
    """
    return ["--effort", effort] if effort else []


def run_claude(
    prompt: str,
    model: str,
    workspace: Path,
    effort: str | None = None,
    skill_dir: Path | None = None,
    timeout_s: int = DEFAULT_TIMEOUT_S,
) -> RunResult:  # pragma: no cover - spawns a real CLI (ADR 0002)
    """Run ``claude -p`` in the workspace; return the normalised RunResult."""
    session_id = str(uuid.uuid4())
    config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR", str(Path.home() / ".claude")))

    cmd = [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "json",
        "--model",
        model,
        "--session-id",
        session_id,
        "--permission-mode",
        "bypassPermissions",
        *effort_argv(effort),
        *_ISOLATION,
        *workspace_memory_argv(workspace),
    ]
    if skill_dir is not None:
        run_dir = workspace.parent / f"{workspace.name}.claude"
        cmd += ["--plugin-dir", str(skill_plugin(skill_dir, run_dir))]

    before = ws.snapshot(workspace)
    proc = spawn(cmd, cwd=workspace, env=run_env(workspace, dict(os.environ)), timeout_s=timeout_s)
    ended_at = time.time()
    after = ws.snapshot(workspace)
    log = claude_log_path(config_dir, workspace, session_id)
    timed_out = proc.returncode == TIMED_OUT

    if timed_out:
        # Killed at the wall: claude prints its envelope only when it finishes, so the
        # session log it wrote up to the kill is the whole of the evidence (ADR 0064).
        envelope = timed_out_envelope(session_id)
    else:
        if proc.returncode != 0 and not proc.stdout.strip():
            raise RunError(f"claude exited {proc.returncode} with no result envelope: {proc.stderr[:2000]}")
        try:
            envelope = json.loads(proc.stdout)
        except json.JSONDecodeError as exc:
            raise RunError(f"claude stdout was not the JSON envelope: {proc.stdout[:500]}") from exc

    if not log.is_file():
        raise RunError(f"claude session log not found at derived path: {log}")

    got = str(envelope.get("session_id") or "")
    if got != session_id:
        raise RunError(f"session id mismatch: harness minted {session_id}, envelope says {got}")

    files_written = ws.diff(before, after)
    transcripts = sorted(log.with_suffix("").glob("subagents/agent-*"))
    idle = seconds_idle([log, *transcripts], ended_at) if timed_out else None
    try:
        result = ClaudeSessionLog(log, envelope).to_result(workspace, files_written)
    except SubagentMismatch as exc:
        # Billed but unfoldable: hand the cell everything it needs to keep the evidence (ADR 0072).
        evidence = Evidence(
            harness="claude",
            session_id=session_id,
            log=log,
            transcripts=tuple(transcripts),
            workspace=workspace,
            files_written=tuple(files_written),
            exit_code=1 if envelope.get("is_error") else 0,
            envelope=envelope,
            timed_out_after_s=timeout_s if timed_out else None,
            idle_before_timeout_s=idle,
        )
        raise UnfoldedRun(str(exc), evidence) from exc
    if timed_out:
        mark_timed_out(result, timeout_s, idle)
    return result


def timed_out_envelope(session_id: str) -> dict[str, Any]:
    """The envelope a run killed at the wall gets: its minted id, an error, and nothing measured.

    Every figure the real envelope would carry (the CLI's own cost, its usage, its turn count)
    is left out rather than zeroed, so the run is priced and counted from its log alone.
    """
    return {"session_id": session_id, "is_error": True, "result": ""}


# -- the harness -----------------------------------------------------------------------


class ClaudeHarness(Harness):
    """``claude -p``: the session id is minted by the harness, so the log path is derived."""

    dialect = CLAUDE_DIALECT
    efforts = CLAUDE_EFFORTS

    def invoke(self, *, skill: str, task: str) -> str:
        """``/<skill> <task>``: the slash command a Claude Code user types (ADR 0044).

        The skill is registered for the session by :func:`skill_plugin`, so an unresolvable
        name comes back as "Unknown command" having billed nothing -- which the evidence
        gate reads as a failed cell rather than a graded one (ADR 0045).
        """
        return f"/{skill} {task}"

    def effort_args(self, effort: str | None) -> list[str]:
        """``--effort <rung>``: a first-class flag on this CLI, so no config file is touched."""
        return effort_argv(effort)

    def run(
        self,
        *,
        prompt: str,
        model: str,
        workspace: Path,
        effort: str | None = None,
        skill_dir: Path | None = None,
        timeout_s: int = DEFAULT_TIMEOUT_S,
        permissions: Permissions = NO_PERMISSIONS,  # declares none, so the configuration is refused
    ) -> RunResult:  # pragma: no cover - spawns a real CLI (ADR 0002)
        return run_claude(prompt, model, workspace, effort=effort, skill_dir=skill_dir, timeout_s=timeout_s)


CLAUDE = register(ClaudeHarness())

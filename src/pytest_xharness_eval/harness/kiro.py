"""The Kiro harness: how ``kiro-cli chat --v3`` is invoked; its session log folds in the analysis package.

Kiro's V3 engine writes ``$KIRO_HOME/sessions/<workspace>/sess_<uuid>/messages.jsonl``, where
``<workspace>`` is the first 16 hex digits of the SHA-256 of the workspace path, with
``session.json`` beside it naming the session and its model. A subagent's transcript is
``sub-executions/<subSessionId>.jsonl`` in the same directory, named by the parent's
``sub_agent_start`` record. There is no ``--session-id``, so the correlation contract is
isolation, as for Codex (ADR 0005): ``KIRO_HOME`` points at a private per-run directory, and
exactly one session can then exist under it. Authentication lives outside ``KIRO_HOME`` (the
desktop login's store, or ``KIRO_API_KEY``), so nothing needs seeding but the skill.

Kiro bills credits, not tokens (ADR 0078). Each prompt turn closes with a ``usage_summary``
whose ``promptTurnSummaries[].usage`` is the turn's credits, subagents' work included, and no
record carries a provider token count. So one :class:`Call` is folded per metered turn, its
usage is credits alone, and a subagent's ledger meters nothing of its own: its work is already
inside the turn that spawned it.

The log names neither its own session id nor a concrete model (``reasoningModelId`` is the
router's ``qdev::auto``). Both come from ``session.json`` at run time and from the stored
``result.json`` on replay: that pair is the side-channel :class:`KiroSessionLog` carries.

Verified against kiro-cli 3.1.0: interactive V3 sessions, the CLI's help and bundle, and a paid
headless smoke run on claude-haiku-5.5 and claude-opus-5.5 (the session landed under the private
home, `session.json` named the requested model, and the skill loaded through `disclose_context`).
"""

from __future__ import annotations

# Standard Library
import os
import shutil
import time
from typing import TYPE_CHECKING

# Our Libraries
from pytest_xharness_eval.harness.base import (
    DEFAULT_TIMEOUT_S,
    TIMED_OUT,
    Evidence,
    Harness,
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
from xharness_analysis.dialect.kiro import KIRO as KIRO_DIALECT
from xharness_analysis.dialect.kiro import SUB_EXECUTIONS, KiroSessionLog, primary_session, session_meta
from xharness_analysis.dialect.threads import SubagentMismatch

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path

    # Our Libraries
    from pytest_xharness_eval.model.permissions import Permissions
    from xharness_analysis.runresult import RunResult


#: Kiro's reasoning-effort ladder, lowest rung first: ``kiro-cli chat --effort``'s own values
#: (kiro-cli 3.1.0 help, and the agent's ``["low","medium","high","xhigh","max"]`` enum).
#: The order is the ladder, not a set: ``mid`` resolves by index (ADR 0049).
KIRO_EFFORTS = ("low", "medium", "high", "xhigh", "max")

#: The flags that make a run headless, unattended and on the V3 engine whose log this folds.
#: ``--trust-workspace`` skips the trust prompt for this launch without saving the decision.
_HEADLESS = ["--v3", "--no-interactive", "--trust-all-tools", "--trust-workspace", "--wrap", "never"]


# -- invocation ------------------------------------------------------------------------


def effort_argv(effort: str | None) -> list[str]:
    """``--effort <rung>``, or nothing when no rung was asked for (ADR 0049)."""
    return ["--effort", effort] if effort else []


def run_kiro(
    prompt: str,
    model: str,
    workspace: Path,
    effort: str | None = None,
    skill_dir: Path | None = None,
    timeout_s: int = DEFAULT_TIMEOUT_S,
) -> RunResult:  # pragma: no cover - spawns a real CLI (ADR 0002)
    """Run ``kiro-cli chat --v3 --no-interactive`` under a private KIRO_HOME; return the normalised RunResult."""
    run_dir = workspace.parent / f"{workspace.name}.kiro"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    private_home = run_dir / "kiro_home"
    private_home.mkdir(parents=True)
    if skill_dir is not None:
        copy_skill(skill_dir, private_home / "skills" / skill_dir.name)

    env = {**os.environ, "KIRO_HOME": str(private_home), **ancestors_out(workspace)}
    cmd = ["kiro-cli", "chat", *_HEADLESS, "--model", model, *effort_argv(effort), prompt]

    before = ws.snapshot(workspace)
    start = time.monotonic()
    proc = spawn(cmd, cwd=workspace, env=env, timeout_s=timeout_s)
    ended_at = time.time()
    wall_ms = int((time.monotonic() - start) * 1000)
    after = ws.snapshot(workspace)

    session = primary_session(private_home)
    session_id, logged_model = session_meta(session)
    log = session / "messages.jsonl"
    subs = sorted((session / SUB_EXECUTIONS).glob("*.jsonl"))
    files_written = ws.diff(before, after)
    timed_out = proc.returncode == TIMED_OUT
    idle = seconds_idle([log, *subs], ended_at) if timed_out else None
    try:
        result = KiroSessionLog(log, proc.returncode, session_id, logged_model or model, subs).to_result(
            workspace, files_written
        )
    except SubagentMismatch as exc:
        # Billed but unfoldable: the private home goes with the run directory (ADR 0072).
        evidence = Evidence(
            harness="kiro",
            session_id=session_id,
            log=log,
            transcripts=tuple(subs),
            workspace=workspace,
            files_written=tuple(files_written),
            exit_code=proc.returncode,
            timed_out_after_s=timeout_s if timed_out else None,
            idle_before_timeout_s=idle,
        )
        raise UnfoldedRun(str(exc), evidence) from exc
    if not result.duration_ms:
        result.duration_ms = wall_ms
    if timed_out:
        mark_timed_out(result, timeout_s, idle)
    return result


# -- the harness -----------------------------------------------------------------------


class KiroHarness(Harness):
    """``kiro-cli chat --v3``: no ``--session-id``, so a private KIRO_HOME isolates the session."""

    dialect = KIRO_DIALECT
    efforts = KIRO_EFFORTS

    def invoke(self, *, skill: str, task: str) -> str:
        """``/<skill> <task>``: Kiro exposes every skill as a slash command, trailing text passed along.

        Kiro discovers skills under ``$KIRO_HOME/skills/<name>/SKILL.md``, where :func:`run_kiro`
        copies the skill under test, and "a skill named ``pr-review`` becomes the ``/pr-review``
        slash command" (kiro.dev/docs/skills, verified against kiro-cli 3.1.0; ADR 0044).
        """
        return f"/{skill} {task}"

    def effort_args(self, effort: str | None) -> list[str]:
        """``--effort <rung>``: a first-class flag on ``kiro-cli chat``."""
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
        return run_kiro(prompt, model, workspace, effort=effort, skill_dir=skill_dir, timeout_s=timeout_s)


KIRO = register(KiroHarness())

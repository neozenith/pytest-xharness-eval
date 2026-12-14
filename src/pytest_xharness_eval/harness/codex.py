"""The Codex harness: how ``codex exec`` is invoked; its rollout folds in the analysis package.

Codex writes ``$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<ts>-<uuid>.jsonl`` with one
``token_count`` event per model call, carrying ``last_token_usage`` (that call) and
``total_token_usage`` (cumulative). There is no ``--session-id``, so the correlation
contract is isolation instead of derivation: ``CODEX_HOME`` points at a private per-run
directory seeded with the credential files, and exactly one primary rollout can then
exist under it (ADR 0005). A spawned subagent forks its own rollout beside it, so
"exactly one primary" is checked rather than assumed.

A rollout is self-contained -- the session id, model, timing and usage are all in it --
but it records no process exit code. That is the side-channel :class:`CodexSessionLog`
carries, and it is why a replay needs nothing from the stored ``result.json`` but that
one integer.
"""

from __future__ import annotations

# Standard Library
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import TYPE_CHECKING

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
from xharness_analysis.dialect.codex import CODEX as CODEX_DIALECT
from xharness_analysis.dialect.codex import CodexSessionLog, fold, primary_rollout
from xharness_analysis.dialect.normalise import read_jsonl_numbered
from xharness_analysis.dialect.threads import SubagentMismatch

if TYPE_CHECKING:
    # Our Libraries
    from pytest_xharness_eval.model.permissions import Permissions, RulesFile
    from xharness_analysis.runresult import RunResult


# Isolation levers verified against the installed CLI (codex 0.148.0). An empty
# ``project_root_markers`` makes the cwd the project root, so Codex reads the workspace's
# AGENTS.md alone rather than every one from the enclosing repository down (ADR 0084;
# codex 0.174.0).
_ISOLATION = ["--ignore-user-config", "--skip-git-repo-check", "-c", "project_root_markers=[]"]

# Credential material Codex keeps inside CODEX_HOME (ADR 0005, risk accepted).
_CRED_FILES = ["auth.json", ".credentials.json", "config.toml"]


# -- invocation ------------------------------------------------------------------------


def _seed_home(run_dir: Path) -> Path:  # pragma: no cover - reads real credentials (ADR 0002)
    real_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    private = run_dir / "codex_home"
    private.mkdir(parents=True, exist_ok=True)
    seeded = False
    for name in _CRED_FILES:
        src = real_home / name
        if src.is_file():
            shutil.copy2(src, private / name)
            seeded = True
    if not seeded:
        raise RunError(f"no codex credentials found under {real_home} to seed a private home")
    return private


#: codex's reasoning-effort ladder, lowest rung first.
#:
#: Taken from the API's own rejection message rather than from the CLI's enum, which is
#: wider than any model accepts. A paid sweep at ``minimal`` returned, for both gpt-5.6
#: models::
#:
#:     Unsupported value: 'minimal' is not supported with the 'gpt-5.6-sol' model.
#:     Supported values are: 'none', 'low', 'medium', 'high', 'xhigh', and 'max'.
#:
#: So ``minimal`` is not a rung (the run exits 1 having produced nothing) and ``max`` is,
#: which is the opposite of what codex-cli 0.155.1's local ``model_reasoning_effort`` enum
#: suggests -- it also lists ``ultra`` and ``persistent``, neither of which the API offers
#: here. The CLI validates none of this: it forwards the value and the request fails at the
#: provider, which is why the ladder is pinned to the provider's answer. A made-up word ends
#: the same way: on codex-cli 0.174.0 with gpt-6-luna, ``bananas`` and ``minimal`` each
#: exited 1 on a 400 from the provider, with no tokens billed.
#:
#: ``none`` is supported and deliberately omitted: it disables reasoning rather than
#: setting a budget, so including it would put a no-reasoning cell in every default sweep.
#:
#: The order is the ladder, not a set: ``mid`` resolves by index.
CODEX_EFFORTS = ("low", "medium", "high", "xhigh", "max")

#: The config key codex reads its reasoning budget from. ``run_codex`` passes
#: ``--ignore-user-config``, so this ``-c`` override is the only thing that sets it and a
#: developer's own ``~/.codex/config.toml`` cannot leak into a cell.
EFFORT_CONFIG_KEY = "model_reasoning_effort"


def effort_argv(effort: str | None) -> list[str]:
    """``-c model_reasoning_effort=<rung>``, or nothing when no rung was asked for (ADR 0049).

    codex has no first-class flag for this, so the rung rides the same ``-c`` mechanism a
    config file would use. The value is not checked here: the CLI forwards an unrecognised
    one and the provider rejects it, so the check happens at matrix expansion, before the run.
    """
    return ["-c", f"{EFFORT_CONFIG_KEY}={effort}"] if effort else []


def host_skill_roots(home: Path) -> list[Path]:
    """The skill folders Codex reads from the host whatever its CODEX_HOME: user, then admin.

    Codex documents ``$HOME/.agents/skills`` and ``/etc/codex/skills`` as discovery
    locations of their own, beside ``$CODEX_HOME/skills`` where the skill under test is
    copied, and documents no switch for a whole location (ADR 0084).
    """
    return [home / ".agents" / "skills", Path("/etc/codex/skills")]


def host_skills_off_argv(roots: list[Path]) -> list[str]:
    """``-c skills.config=[...]`` disabling every skill under ``roots`` by path (ADR 0084).

    A developer's own skills would otherwise sit in the catalogue beside the skill under
    test, and could answer the task in its place. Each is turned off by the absolute path of
    its ``SKILL.md``, the per-skill rule Codex documents, so the copy under the private
    CODEX_HOME stays on even when a host skill shares its name. Nothing when there is none.
    """
    found = sorted(str(p.resolve()) for root in roots for p in root.glob("*/SKILL.md"))
    if not found:
        return []
    # A JSON string literal is a valid TOML basic string, escapes included.
    rules = ", ".join(f"{{ path = {json.dumps(p)}, enabled = false }}" for p in found)
    return ["-c", f"skills.config=[{rules}]"]


#: The one way a Codex cell can answer its own approval requests: ``--approve-for-me`` (ADR 0086).
AUTO_REVIEW = "auto-review"


def permission_argv(permissions: Permissions) -> list[str]:
    """The sandbox flags: ``--approve-for-me`` under auto-review, else the plain sandbox (ADR 0086).

    Both run in the ``workspace-write`` sandbox. Without a reviewer ``codex exec`` rejects
    every approval request, because nobody is there to answer it.
    """
    return ["--approve-for-me"] if permissions.approval == AUTO_REVIEW else ["--sandbox", "workspace-write"]


def install_rules(rules: tuple[RulesFile, ...], home: Path) -> None:
    """Copy each rules file into ``<CODEX_HOME>/rules/``, where Codex loads user rules from (ADR 0086).

    ``--ignore-user-config`` skips ``config.toml`` only, and an untrusted workspace disables
    only the project's own rules, so these still apply (verified on codex-cli 0.174.0).
    """
    for rule in rules:
        dest = home / "rules" / rule.path.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(rule.path, dest)


def execpolicy_argv(rules: tuple[RulesFile, ...]) -> list[str]:
    """``codex execpolicy check`` over every file at once: Codex's own parser, with no model call.

    The command it judges is irrelevant; a file that does not parse, or whose ``match``
    examples fail, exits non-zero whatever the command.
    """
    return ["codex", "execpolicy", "check", *(a for r in rules for a in ("--rules", str(r.path))), "true"]


def run_codex(
    prompt: str,
    model: str,
    workspace: Path,
    effort: str | None = None,
    skill_dir: Path | None = None,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    permissions: Permissions = NO_PERMISSIONS,
) -> RunResult:  # pragma: no cover - spawns a real CLI (ADR 0002)
    """Run ``codex exec`` under a private CODEX_HOME; return the normalised RunResult."""
    run_dir = workspace.parent / f"{workspace.name}.codex"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    private_home = _seed_home(run_dir)

    if skill_dir is not None:
        dest = private_home / "skills" / skill_dir.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        copy_skill(skill_dir, dest)
    install_rules(permissions.rules, private_home)

    env = {**os.environ, "CODEX_HOME": str(private_home), **ancestors_out(workspace)}
    cmd = [
        "codex",
        "exec",
        prompt,
        "--model",
        model,
        "--json",
        "-C",
        str(workspace),
        *permission_argv(permissions),
        *effort_argv(effort),
        *_ISOLATION,
        *host_skills_off_argv(host_skill_roots(Path.home())),
    ]

    before = ws.snapshot(workspace)
    start = time.monotonic()
    proc = spawn(cmd, cwd=workspace, env=env, timeout_s=timeout_s)
    ended_at = time.time()
    wall_ms = int((time.monotonic() - start) * 1000)
    after = ws.snapshot(workspace)

    rollouts = sorted((private_home / "sessions").rglob("rollout-*.jsonl"))
    if not rollouts:
        raise RunError(f"no rollout under private CODEX_HOME; codex exited {proc.returncode}: {proc.stderr[:2000]}")
    rollout = primary_rollout(rollouts)

    # A run killed at the wall (ADR 0064) folds the same way: codex writes its rollouts as it
    # goes, so what it wrote up to the kill is still the run, and it was billed.
    forks = [r for r in rollouts if r != rollout]
    files_written = ws.diff(before, after)
    timed_out = proc.returncode == TIMED_OUT
    idle = seconds_idle(rollouts, ended_at) if timed_out else None
    try:
        result = CodexSessionLog(rollout, proc.returncode, sub_rollouts=forks).to_result(workspace, files_written)
    except SubagentMismatch as exc:
        # Billed but unfoldable: the private CODEX_HOME is torn down with the run directory, so
        # the cell must copy these rollouts out before it fails (ADR 0072).
        evidence = Evidence(
            harness="codex",
            session_id=fold(read_jsonl_numbered(rollout))[0],
            log=rollout,
            transcripts=tuple(forks),
            workspace=workspace,
            files_written=tuple(files_written),
            exit_code=proc.returncode,
            timed_out_after_s=timeout_s if timed_out else None,
            idle_before_timeout_s=idle,
        )
        raise UnfoldedRun(str(exc), evidence) from exc
    if not result.duration_ms:
        result.duration_ms = wall_ms
    if not result.session_id:
        raise RunError(f"rollout {rollouts[0]} carries no session_meta id")
    if timed_out:
        mark_timed_out(result, timeout_s, idle)
    return result


# -- the harness -----------------------------------------------------------------------


class CodexHarness(Harness):
    """``codex exec``: no ``--session-id``, so a private CODEX_HOME isolates the rollout."""

    dialect = CODEX_DIALECT
    efforts = CODEX_EFFORTS
    approvals = (AUTO_REVIEW,)
    rules_suffix = ".rules"

    def invoke(self, *, skill: str, task: str) -> str:
        """``$<skill> <task>``: the mention Codex's own instructions name as the trigger.

        Codex tells the model "if the user names an available skill (with ``$SkillName`` or
        plain text) ... you must use that skill for that turn", and resolves the name
        against ``$CODEX_HOME/skills/`` -- which :func:`run_codex` seeds with the skill
        under test (ADR 0044; verified against codex-cli 0.151.0).
        """
        return f"${skill} {task}"

    def effort_args(self, effort: str | None) -> list[str]:
        """``-c model_reasoning_effort=<rung>``: codex exposes the budget as config, not a flag."""
        return effort_argv(effort)

    def check_rules(self, rules: tuple[RulesFile, ...]) -> None:
        """Parse the files with Codex's own parser, so a bad one stops collection, not a paid cell."""
        if rules:
            self._parse_rules(rules)

    @staticmethod
    def _parse_rules(rules: tuple[RulesFile, ...]) -> None:  # pragma: no cover - spawns a real CLI (ADR 0002)
        try:
            proc = subprocess.run(execpolicy_argv(rules), capture_output=True, text=True, check=False)
        except FileNotFoundError as exc:
            raise RunError("cannot check the xharness_rules files: the codex CLI is not on PATH") from exc
        if proc.returncode:
            raise RunError(f"codex refused the xharness_rules files: {proc.stderr.strip()}")

    def run(
        self,
        *,
        prompt: str,
        model: str,
        workspace: Path,
        effort: str | None = None,
        skill_dir: Path | None = None,
        timeout_s: int = DEFAULT_TIMEOUT_S,
        permissions: Permissions = NO_PERMISSIONS,
    ) -> RunResult:  # pragma: no cover - spawns a real CLI (ADR 0002)
        return run_codex(
            prompt,
            model,
            workspace,
            effort=effort,
            skill_dir=skill_dir,
            timeout_s=timeout_s,
            permissions=permissions,
        )


CODEX = register(CodexHarness())

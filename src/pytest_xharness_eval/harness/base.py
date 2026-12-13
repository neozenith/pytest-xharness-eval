"""The harness abstraction: one class per agent CLI, and the registry that names them.

*Harness* is the first matrix axis (ADR 0015). This module is where that axis stops
being a bare string: everything a provider does differently lives behind one interface,
so nothing outside this package branches on ``"claude"`` or ``"codex"`` again. Adding a
CLI is a :class:`~xharness_analysis.dialect.base.Dialect` in the analysis package for how
its log is read, plus a :class:`Harness` here for how it is spawned, then :func:`register`.

A harness holds its dialect (ADR 0079): the paid half -- invocation, effort, the spawn --
is this class, and the free half -- folding, classifying, the shell vocabulary -- is the
dialect, reached as :attr:`Harness.dialect` or through ``xharness_analysis.dialect.get``.

Spawning a CLI is never mocked or faked (ADR 0002): :func:`spawn` and every
``Harness.run`` carry ``pragma: no cover`` with that reason, and are exercised only by
paid live evals in a consuming repository.
"""

from __future__ import annotations

# Standard Library
import shutil
import subprocess
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar

# Our Libraries
from pytest_xharness_eval.model import effort as effort_words
from pytest_xharness_eval.model.permissions import NO_PERMISSIONS
from xharness_analysis.dialect import base as dialects
from xharness_analysis.dialect.base import RunError, SessionLog, UnknownHarness

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable
    from pathlib import Path

    # Our Libraries
    from pytest_xharness_eval.model.permissions import Permissions, RulesFile
    from xharness_analysis.dialect.base import Dialect
    from xharness_analysis.runresult import RunResult

__all__ = ["RunError", "SessionLog", "UnknownHarness"]

DEFAULT_TIMEOUT_S = 600


@dataclass(frozen=True, slots=True, kw_only=True)
class Evidence:
    """What a paid run left behind when its logs would not fold: enough to capture and replay it.

    The run was billed, so its logs are kept even though no :class:`RunResult` describes them
    (ADR 0072). ``transcripts`` are every subagent file to copy beside the log, sidecars
    included; ``envelope`` is the CLI's stdout envelope where the dialect has one, and the exit
    code is the one fact a Codex rollout cannot record.
    """

    harness: str
    session_id: str
    log: Path
    transcripts: tuple[Path, ...]
    workspace: Path
    files_written: tuple[str, ...]
    exit_code: int
    envelope: dict[str, Any] = field(default_factory=dict)
    timed_out_after_s: int | None = None
    idle_before_timeout_s: float | None = None


class UnfoldedRun(RunError):
    """A run whose logs exist and were billed, but do not fold: the cell captures them, then fails."""

    def __init__(self, message: str, evidence: Evidence) -> None:
        super().__init__(message)
        self.evidence = evidence


#: The exit code a CLI killed at the wall-clock limit is reported with, as GNU `timeout` does.
#: The kill is not an exception: the session log the CLI wrote up to that moment is still the
#: run's evidence, and it was billed, so each harness folds it like any other (ADR 0064).
TIMED_OUT = 124


def ancestors_out(workspace: Path) -> dict[str, str]:
    """The environment that stops git finding any repository above ``workspace`` (ADR 0084).

    A workspace lives under the cache, which a consuming project keeps inside its own
    repository. Without a ceiling, git -- and every CLI that runs it to describe where it
    is -- walks up into that repository, and the agent sees its branch, commits, author and
    remote: the git context a workspace must not have (ADR 0004). Git still looks in the
    workspace itself; it only refuses to step up into its parent.
    """
    return {"GIT_CEILING_DIRECTORIES": str(workspace.parent)}


def spawn(
    cmd: list[str], cwd: Path, env: dict[str, str], timeout_s: int
) -> subprocess.CompletedProcess[str]:  # pragma: no cover - spawns a real CLI (ADR 0002)
    """Run a CLI to completion, capturing both streams. The one place a subprocess starts.

    At ``timeout_s`` the CLI is killed and :data:`TIMED_OUT` is returned with whatever it had
    printed, rather than an exception that would lose the partial session (ADR 0064).
    """
    try:
        return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as exc:
        out, err = exc.stdout, exc.stderr
        return subprocess.CompletedProcess(
            cmd,
            TIMED_OUT,
            stdout=out.decode(errors="replace") if isinstance(out, bytes) else (out or ""),
            stderr=err.decode(errors="replace") if isinstance(err, bytes) else (err or ""),
        )


def seconds_idle(logs: Iterable[Path], now: float) -> float | None:
    """How long before ``now`` the newest of ``logs`` was last written, or None when none exist.

    A session's logs grow while its agent works, so their newest write is the last sign of
    activity a killed run left behind: what tells a run that ran out of time from one that had
    stalled (ADR 0064).
    """
    written = [p.stat().st_mtime for p in logs if p.is_file()]
    return max(now - max(written), 0.0) if written else None


def mark_timed_out(result: RunResult, timeout_s: int, idle_s: float | None) -> RunResult:
    """Record on ``result`` that its CLI was killed at ``timeout_s``, and how idle it had been."""
    result.timed_out_after_s = timeout_s
    result.idle_before_timeout_s = idle_s
    return result


#: Directories never shipped to the agent under test, whatever a provider's loading path is.
#:
#: The exam -- suites, fixtures and goldens -- lives under the evals root, never inside a
#: skill folder (ADR 0083), so a skill ships whole. ``__pycache__`` is noise from a skill's
#: own scripts having been imported.
NOT_SHIPPED_WITH_A_SKILL = ("__pycache__",)


def copy_skill(skill_dir: Path, dest: Path) -> Path:
    """Copy the skill under test to ``dest``, minus interpreter noise.

    Every loading path goes through here (ADR 0011): Claude's wrapper plugin and Codex's and
    Kiro's private ``skills/`` homes. A provider that copied the tree itself would drift from
    the others the moment it was added, which is why the exclusion is the shared contract's
    rather than each adapter's.
    """
    shutil.copytree(skill_dir, dest, ignore=shutil.ignore_patterns(*NOT_SHIPPED_WITH_A_SKILL))
    return dest


class Harness(ABC):
    """One agent CLI: how it is invoked and spawned, holding the dialect its log is read in."""

    #: How this CLI's session log is read: the free half, in the analysis package (ADR 0079).
    dialect: ClassVar[Dialect]

    #: This CLI's reasoning-effort rungs, lowest first: the third matrix axis (ADR 0049).
    #:
    #: The order is the ladder, not decoration -- the portable aliases ``min``/``mid``/``max``
    #: are resolved by position against this tuple, so a rung inserted in the wrong place
    #: silently redefines what ``mid`` sweeps. An empty ladder means this CLI exposes no
    #: effort control, and a matrix entry that names one for it is a collection error rather
    #: than a flag quietly dropped.
    efforts: ClassVar[tuple[str, ...]] = ()

    #: The words ``xharness_approval`` may name for this CLI: the ways it can answer its own
    #: approval requests (ADR 0086). Empty for a CLI whose cells never ask for one.
    approvals: ClassVar[tuple[str, ...]] = ()

    #: The suffix of the permission rules files this CLI loads, or None when it takes none (ADR 0086).
    rules_suffix: ClassVar[str | None] = None

    @property
    def name(self) -> str:
        """The matrix axis value and the ``harness`` key on every record: its dialect's name (ADR 0015)."""
        return self.dialect.name

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name}>"

    @abstractmethod
    def invoke(self, *, skill: str, task: str) -> str:
        """The prompt a user of *this* CLI would type to run ``skill`` on ``task`` (ADR 0044).

        The shipped dialects do not agree on the syntax -- Claude resolves a skill as a
        slash command, Codex as a ``$`` mention -- and this is the only place either is
        spelled. ``task`` never names the skill or a loading path; wrapping it in the
        provider's own invocation is what this method is for.

        A cell's prompt is therefore harness-specific, which is what makes the arms of a
        matrix the same experiment rather than different ones (ADR 0044).
        """

    def prompt(self, *, skill: str | None, task: str) -> str:
        """What this CLI is sent for a case: the skill's invocation, or a scenario's task verbatim (ADR 0074).

        A scenario case names no skill, so every harness is sent the same words and none
        registers a skill; that sameness is what makes its arms one experiment.
        """
        return task if skill is None else self.invoke(skill=skill, task=task)

    def resolve_effort(self, effort: str) -> str:
        """The rung of *this* CLI's ladder that ``effort`` names (ADR 0049).

        A native rung passes through; a portable alias resolves by position. Called once,
        at matrix expansion, so the resolved rung is what the cell id, the evidence
        directory and the report row all carry.
        """
        return effort_words.resolve(effort, self.efforts, harness=self.name)

    def effort_args(self, effort: str | None) -> list[str]:
        """The argv fragment that asks this CLI for ``effort``; empty when none is set.

        Omitting the flag is not the same as naming a rung: it leaves the CLI on whatever
        default the user's own configuration gives it, which is what a matrix entry with no
        third component asks for. A rung is validated before it gets here, so an
        implementation renders it rather than checking it again.
        """
        raise NotImplementedError

    def check_rules(self, rules: tuple[RulesFile, ...]) -> None:
        """Refuse, at collection and for free, rules files this CLI could not load (ADR 0086).

        A harness with a :attr:`rules_suffix` overrides this with its own CLI's parser.
        """
        if rules:
            raise RunError(f"{self.name} takes no rules files, got {', '.join(r.path.name for r in rules)}")

    @abstractmethod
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
    ) -> RunResult:
        """Invoke the CLI in ``workspace`` and return the normalised result.

        ``prompt`` is what :meth:`invoke` rendered; ``effort`` is the already-resolved rung
        of this CLI's own ladder, or None to leave the CLI on its default (ADR 0049);
        ``skill_dir`` is the skill to register with this CLI so that the rendered
        invocation resolves (ADR 0011, ADR 0044); ``permissions`` is what the project set for
        this harness, already checked against what it declares it takes (ADR 0086).

        Implementations must correlate the run to its own session log without searching
        for it, and raise :class:`RunError` rather than grading a run whose evidence is
        missing or ambiguous.
        """


# -- the registry ---------------------------------------------------------------------

_REGISTRY: dict[str, Harness] = {}


def register(harness: Harness) -> Harness:
    """Add a harness to the registry under its ``name``; the last registration wins.

    Its dialect is registered with it, so a harness is never spawnable but unreadable.
    """
    dialects.register(harness.dialect)
    _REGISTRY[harness.name] = harness
    return harness


def get(name: str) -> Harness:
    """The registered harness called ``name``, or :class:`UnknownHarness`."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownHarness(
            f"unknown harness {name!r}; registered harnesses are {', '.join(names()) or '(none)'}"
        ) from None


def unregister(name: str) -> None:
    """Remove a harness, and its dialect, from the registries; unknown names are ignored.

    The counterpart to :func:`register`, so anything that adds a harness for the duration
    of a scope can take it out again without reaching into the registry itself.
    """
    _REGISTRY.pop(name, None)
    dialects.unregister(name)


def names() -> tuple[str, ...]:
    """Every registered harness name, sorted."""
    return tuple(sorted(_REGISTRY))

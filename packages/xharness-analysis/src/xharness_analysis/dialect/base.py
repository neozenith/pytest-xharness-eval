"""The dialect abstraction: how one agent CLI's session log is read, and the registry that names them.

A *dialect* is the free half of a harness (ADR 0079): everything about a CLI that can be
computed from a session it already wrote. Spawning the CLI is the plugin's paid half and
lives there; a dialect never starts a process.

The shipped dialects differ in what a session log *contains*, not merely in its shape.
Claude's log omits the session id, the cost and the aggregate usage -- those exist only on
the ``-p --output-format json`` stdout envelope -- while a Codex rollout is self-contained
but carries no exit code. That asymmetry is the reason :class:`SessionLog` exists: each
dialect holds its own side-channel, so every caller gets one uniform
:meth:`SessionLog.to_result`, and no caller has to know which dialect needs what.
"""

from __future__ import annotations

# Standard Library
from abc import ABC, abstractmethod
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Self

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Callable

    # Our Libraries
    from xharness_analysis.capture import Captured
    from xharness_analysis.runresult import RunResult


class RunError(RuntimeError):
    """A session that cannot be read faithfully: fail loud, never degrade."""


class UnknownHarness(LookupError):
    """A harness name no registered dialect answers to.

    Raised rather than falling back to a default: a silent default would classify one
    provider's records as another's, which is the failure this registry exists to end.
    """


class SessionLog(ABC):
    """One session in a provider's dialect, plus the side-channel that dialect needs.

    ``path`` is the JSONL log itself. Anything a dialect needs *besides* the log is held
    by the subclass -- Claude's stdout envelope, Codex's exit code and forked rollouts --
    so :meth:`to_result` has the same signature for every harness.
    """

    def __init__(self, path: Path) -> None:
        self.path = path

    @abstractmethod
    def to_result(self, workspace: Path, files_written: list[str]) -> RunResult:
        """Fold this log into a RunResult: one :class:`Call` per model API call (ADR 0019)."""


@dataclass(frozen=True, slots=True)
class NativeSession:
    """A session log found on a machine, and the ``RunResult`` fields it cannot state."""

    log: SessionLog
    unavailable: frozenset[str]


class Dialect(ABC):
    """How one agent CLI's session log is read, and what its records mean."""

    #: The matrix axis value and the ``harness`` key on every record (ADR 0015).
    name: ClassVar[str]
    #: Tool names this CLI uses to run a shell command, for coverage attribution (ADR 0027).
    shell_tools: ClassVar[frozenset[str]] = frozenset()
    #: Of those, the ones whose working directory persists between calls.
    persistent_shells: ClassVar[frozenset[str]] = frozenset()
    #: Tool names this CLI loads a skill with, by name: a call naming the skill under test
    #: counts as loading its ``SKILL.md`` for coverage (ADR 0022). Empty for a CLI that
    #: loads a skill only by reading its files, which coverage already sees.
    skill_tools: ClassVar[frozenset[str]] = frozenset()

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name}>"

    @staticmethod
    def shell_commands(tool_input: Any) -> list[tuple[str, str | None]]:
        """The commands one shell-tool call ran, each with its per-call working directory.

        A ``command`` or ``cmd`` key (a string or an argv list) with an optional ``workdir`` or
        ``cwd``, else the input itself as one command. A CLI whose shell tool wraps its commands
        in something else overrides this, so coverage reads the commands rather than the
        wrapper (ADR 0066).
        """
        if isinstance(tool_input, dict):
            command = tool_input.get("command") or tool_input.get("cmd") or ""
            if isinstance(command, list):
                command = " ".join(str(c) for c in command)
            workdir = tool_input.get("workdir") or tool_input.get("cwd")
            return [(str(command), str(workdir) if workdir else None)]
        return [(str(tool_input or ""), None)]

    @abstractmethod
    def session_from_capture(self, session: Captured, stored: dict[str, Any]) -> SessionLog:
        """Rebuild this dialect's session log from a captured session directory (ADR 0023).

        ``session`` names the captured files rather than spelling them out, so a dialect
        never hardcodes ``log.jsonl`` (ADR 0037). ``stored`` is the previously written
        ``result.json``: a dialect whose log is incomplete recovers its side-channel from
        there; a self-contained one ignores all but the fields it needs. This is the replay
        path, and it must fold to the same result the live run produced.
        """

    # -- native sessions: logs a CLI wrote on its own, never captured by an eval ---------

    #: The environment variable that relocates this CLI's home, and its default under ``~``.
    home_env: ClassVar[str] = ""
    home_default: ClassVar[str] = ""

    def home(self, environ: dict[str, str]) -> Path:
        """Where this CLI keeps its sessions on this machine: its env override, else its default."""
        return Path(environ.get(self.home_env) or Path.home() / self.home_default)

    @abstractmethod
    def native_logs(self, home: Path) -> list[Path]:
        """Every primary session log under ``home``, a CLI home directory (subagent transcripts excluded)."""

    @abstractmethod
    def recognises(self, log: Path, first: dict[str, Any]) -> bool:
        """Whether ``log``, whose first well-formed record is ``first``, is in this dialect."""

    @abstractmethod
    def session_from_native(self, log: Path) -> NativeSession:
        """The session log a CLI wrote on its own, with the side-channel fields it cannot supply.

        A native log has no capture beside it: no stdout envelope, no exit code. What the log
        does not state is named in :attr:`NativeSession.unavailable`, so a reader reports it as
        unknown rather than trusting the placeholder the fold had to put there (ADR 0079).
        """

    def classify(self, rec: dict[str, Any]) -> str:
        """The kind of one log record: ``<harness>/<type>[/<subtype>]`` (ADR 0022); never raises.

        A record that is not even a mapping is this dialect's ``/unknown``: a census must
        describe a malformed log rather than refuse to read it.
        """
        if not isinstance(rec, dict):
            return f"{self.name}/unknown"
        return self.classify_record(rec)

    @abstractmethod
    def classify_record(self, rec: dict[str, Any]) -> str:
        """Classify one well-formed record of this dialect."""

    def census(self, records: list[dict[str, Any]]) -> dict[str, int]:
        """How many records of each kind a log holds, sorted by kind (ADR 0022)."""
        return dict(sorted(Counter(self.classify(r) for r in records).items()))


# -- the registry ---------------------------------------------------------------------

_REGISTRY: dict[str, Dialect] = {}


def register(dialect: Dialect) -> Dialect:
    """Add a dialect to the registry under its ``name``; the last registration wins."""
    _REGISTRY[dialect.name] = dialect
    return dialect


def get(name: str) -> Dialect:
    """The registered dialect called ``name``, or :class:`UnknownHarness`."""
    try:
        return _REGISTRY[name]
    except KeyError:
        raise UnknownHarness(
            f"unknown harness {name!r}; registered harnesses are {', '.join(names()) or '(none)'}"
        ) from None


def unregister(name: str) -> None:
    """Remove a dialect from the registry; unknown names are ignored."""
    _REGISTRY.pop(name, None)


def names() -> tuple[str, ...]:
    """Every registered dialect name, sorted."""
    return tuple(sorted(_REGISTRY))


@dataclass(frozen=True, slots=True, kw_only=True)
class Shells:
    """How one harness runs a shell command: the vocabulary coverage attribution needs.

    ``tools`` are the tool names that mean "ran a shell command"; ``persistent`` are the
    ones of those whose working directory survives into the next call, so a ``cd`` in one
    call is where the next one starts (ADR 0027). ``persistent`` is a subset of ``tools``
    for every shipped dialect, and the default is the empty vocabulary: a CLI that runs no
    shell has no command to attribute, which is a coherent answer rather than a missing
    one. ``commands`` reads the commands out of one call's input, for a CLI whose shell
    tool wraps them (ADR 0066). ``skill_tools`` are the tool names that load a skill by
    name, which coverage counts as loading its ``SKILL.md``.
    """

    tools: frozenset[str] = frozenset()
    persistent: frozenset[str] = frozenset()
    commands: Callable[[Any], list[tuple[str, str | None]]] = Dialect.shell_commands
    skill_tools: frozenset[str] = frozenset()

    @classmethod
    def of(cls, name: str) -> Self:
        """The registered dialect ``name``'s own vocabulary; an unknown name raises (ADR 0034)."""
        dialect = get(name)
        return cls(
            tools=dialect.shell_tools,
            persistent=dialect.persistent_shells,
            commands=dialect.shell_commands,
            skill_tools=dialect.skill_tools,
        )

"""The detection engine: registered detectors, each reading one folded session into facts.

Experimental. A *detector* is one deterministic question asked of one session -- how long
it ran, what it cost, which tools it reached for -- registered by name with ``@detector``.
It is handed a :class:`Session` and returns :class:`Fact` values, each naming the log lines
it was read from, so a surprising number is checked by opening the log.

A detector that cannot answer raises :class:`Unmeasurable` with its reason, and the engine
reports one unavailable fact for it rather than skipping it: a missing answer stays visible.
A detector may name the detectors it ``needs``; the engine runs those first and hands their
facts on, and refuses a cycle or an unknown name.

This is the per-session counterpart to the plugin's Analyzer, which asks a statistical
question across many samples after a sweep (ADR 0075).
"""

from __future__ import annotations

# Standard Library
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Callable, Iterable, Mapping, Sequence

    # Our Libraries
    from xharness_analysis.dialect.base import Dialect
    from xharness_analysis.dialect.normalise import Numbered
    from xharness_analysis.runresult import RunResult

    Detect = Callable[["Session", Mapping[str, list["Fact"]]], Iterable["Fact"]]


class Unmeasurable(Exception):
    """A detector that cannot answer for this session; the message is the reason."""


class DetectorError(ValueError):
    """A detector set that cannot run: an unknown name, a duplicate, or a cycle."""


@dataclass(frozen=True, slots=True)
class Session:
    """One folded session, as every detector sees it."""

    #: The folded run: the ledger, subagents, usage and, where it could be priced, its cost.
    result: RunResult
    #: The dialect that folded it, for its vocabulary (never to branch on its name, ADR 0034).
    dialect: Dialect
    #: The primary log's records, each with its 1-based line number.
    records: Numbered
    #: The ``RunResult`` fields this session's source could not state (ADR 0079).
    unavailable: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class Fact:
    """One deterministic finding about a session, and where in the log it came from."""

    detector: str
    key: str
    value: Any
    unit: str = ""
    #: The primary log's line numbers this fact was read from; empty when it is derived.
    lines: tuple[int, ...] = ()
    #: Why the detector could not measure it; ``value`` is then None.
    unavailable: str | None = None
    version: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "detector": self.detector,
            "version": self.version,
            "key": self.key,
            "value": self.value,
            "unit": self.unit,
            "lines": list(self.lines),
            "unavailable": self.unavailable,
        }


@dataclass(frozen=True, slots=True)
class Detector:
    """A registered detector: its name, version, what it needs first, and the function."""

    name: str
    version: int
    needs: tuple[str, ...]
    fn: Detect
    doc: str = field(default="", compare=False)

    def run(self, session: Session, prior: Mapping[str, list[Fact]]) -> list[Fact]:
        """This detector's facts for ``session``, stamped with its name and version."""
        try:
            facts = list(self.fn(session, prior))
        except Unmeasurable as exc:
            return [Fact(self.name, self.name, None, unavailable=str(exc), version=self.version)]
        return [Fact(self.name, f.key, f.value, f.unit, f.lines, f.unavailable, self.version) for f in facts]


_REGISTRY: dict[str, Detector] = {}


def detector(name: str, *, version: int = 1, needs: Sequence[str] = ()) -> Callable[[Detect], Detect]:
    """Register a function as the detector ``name``; a second registration of one name is refused."""

    def register(fn: Detect) -> Detect:
        if name in _REGISTRY:
            raise DetectorError(f"detector {name!r} is already registered")
        _REGISTRY[name] = Detector(name, version, tuple(needs), fn, (fn.__doc__ or "").strip())
        return fn

    return register


def registered() -> list[Detector]:
    """Every registered detector, by name."""
    return [_REGISTRY[n] for n in sorted(_REGISTRY)]


def unregister(name: str) -> None:
    """Remove a detector; unknown names are ignored."""
    _REGISTRY.pop(name, None)


def plan(only: Sequence[str] = ()) -> list[Detector]:
    """The detectors to run, each after the ones it needs: all of them, or ``only`` and their needs."""
    unknown = [n for n in only if n not in _REGISTRY]
    if unknown:
        raise DetectorError(f"unknown detector(s) {unknown}; registered are {sorted(_REGISTRY)}")
    order: list[Detector] = []
    visiting: list[str] = []

    def visit(name: str) -> None:
        if any(d.name == name for d in order):
            return
        if name in visiting:
            raise DetectorError(f"detectors need each other in a cycle: {' -> '.join([*visiting, name])}")
        if name not in _REGISTRY:
            raise DetectorError(f"detector {visiting[-1]!r} needs {name!r}, which is not registered")
        visiting.append(name)
        for need in _REGISTRY[name].needs:
            visit(need)
        visiting.pop()
        order.append(_REGISTRY[name])

    for name in only or sorted(_REGISTRY):
        visit(name)
    return order


def run(session: Session, only: Sequence[str] = ()) -> list[Fact]:
    """Every planned detector's facts for ``session``, in run order."""
    prior: dict[str, list[Fact]] = {}
    for d in plan(only):
        prior[d.name] = d.run(session, prior)
    return [f for facts in prior.values() for f in facts]

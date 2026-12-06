"""``detect.engine``: detectors run in dependency order, and one that cannot measure says why."""

# Standard Library
from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

# Third Party
import pytest

# Our Libraries
from xharness_analysis import detect, sources
from xharness_analysis.cli import fold
from xharness_analysis.detect import Fact, Session, Unmeasurable

KIRO_CAPTURE = Path(__file__).parents[1] / "fixtures" / "kiro-claude-haiku-5.5"


@pytest.fixture
def session() -> Session:
    return fold(sources.resolve(KIRO_CAPTURE)[0])


@pytest.fixture
def scratch() -> Iterator[list[str]]:
    """Names registered during a test, unregistered after it."""
    names: list[str] = []
    yield names
    for name in names:
        detect.unregister(name)


def _register(names: list[str], name: str, *, needs: tuple[str, ...] = (), version: int = 1) -> None:
    def fn(session: Session, prior: Mapping[str, list[Fact]]) -> Iterable[Fact]:
        if name.endswith("broken"):
            raise Unmeasurable("nothing to read")
        seen = sorted(prior)
        return [Fact("", "saw", seen, lines=(1,))]

    detect.detector(name, needs=needs, version=version)(fn)
    names.append(name)


def test_a_detector_runs_after_what_it_needs_and_is_handed_its_facts(session: Session, scratch: list[str]) -> None:
    _register(scratch, "t.later", needs=("t.first",), version=3)
    _register(scratch, "t.first")
    facts = detect.run(session, ["t.later"])
    assert [(f.detector, f.value, f.version, f.lines) for f in facts] == [
        ("t.first", [], 1, (1,)),
        ("t.later", ["t.first"], 3, (1,)),
    ]
    assert facts[1].to_dict()["detector"] == "t.later"


def test_a_detector_that_cannot_measure_reports_one_unavailable_fact(session: Session, scratch: list[str]) -> None:
    _register(scratch, "t.broken")
    [fact] = detect.run(session, ["t.broken"])
    assert (fact.key, fact.value, fact.unavailable) == ("t.broken", None, "nothing to read")


def test_an_unknown_name_a_duplicate_or_a_cycle_is_refused(scratch: list[str]) -> None:
    with pytest.raises(detect.DetectorError, match="unknown detector"):
        detect.plan(["t.absent"])
    _register(scratch, "t.a", needs=("t.b",))
    _register(scratch, "t.b", needs=("t.a",))
    with pytest.raises(detect.DetectorError, match="cycle: t.a -> t.b -> t.a"):
        detect.plan(["t.a"])
    _register(scratch, "t.c", needs=("t.missing",))
    with pytest.raises(detect.DetectorError, match="'t.c' needs 't.missing'"):
        detect.plan(["t.c"])
    with pytest.raises(detect.DetectorError, match="already registered"):
        _register([], "t.c")


def test_every_registered_detector_runs_when_none_is_named(session: Session) -> None:
    """Every detector is planned; one with nothing to report (no subagents here) yields no fact."""
    assert {d.name for d in detect.plan()} == {d.name for d in detect.registered()}
    ran = {f.detector for f in detect.run(session)}
    assert {d.name for d in detect.registered()} - ran == {"subagents.intervals"}

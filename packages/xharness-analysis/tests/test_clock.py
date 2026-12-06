"""``clock``: an interval is what the log observed, and an unavailable one says why (ADR 0080)."""

# Third Party
import pytest

# Our Libraries
from xharness_analysis.clock import Interval, covered_ms, ms_between, now_iso
from xharness_analysis.runresult import Subagent

START = "2026-10-01T00:00:00.000Z"
END = "2026-10-01T00:00:10.500Z"


def test_an_interval_keeps_its_endpoints_verbatim_and_measures_milliseconds() -> None:
    assert Interval.of(START, END) == Interval(START, END, 10_500)
    assert Interval.of(START, END).to_dict() == {
        "started_at": START,
        "ended_at": END,
        "duration_ms": 10_500,
        "unavailable": None,
    }


@pytest.mark.parametrize(
    ("start", "end", "reason"),
    [
        ("", END, "missing start"),
        (START, None, "missing end"),
        ("yesterday", END, "unparseable timestamp"),
        ("2026-10-01T00:00:00", END, "zoned and unzoned timestamps"),
        (END, START, "end precedes start"),
    ],
)
def test_an_unavailable_interval_is_null_never_zero_and_names_why(start: str, end: str | None, reason: str) -> None:
    interval = Interval.of(start, end)
    assert interval.duration_ms is None and interval.unavailable == reason
    assert ms_between(start, end) is None


def test_a_subagent_reports_its_transcript_span_as_an_interval() -> None:
    sub = Subagent(
        agent="a", id="a1", log="l", spawned_by="t", parent="", depth=1, parent_turn=1, started_at=END, ended_at=START
    )
    assert sub.interval.unavailable == "end precedes start" and sub.duration_ms is None


def test_now_is_utc_to_the_second() -> None:
    assert now_iso().endswith("+00:00") and "." not in now_iso()


def _at(seconds: int) -> str:
    return f"2026-10-01T00:00:{seconds:02d}.000Z"


@pytest.mark.parametrize(
    ("spans", "covered"),
    [
        ([], 0),
        ([(0, 10)], 10_000),
        ([(0, 10), (2, 5)], 10_000),  # nested: counted once
        ([(0, 6), (4, 10)], 10_000),  # overlapping: the union, not 12 s
        ([(0, 3), (5, 9)], 7_000),  # disjoint: the gap is not covered
        ([(5, 9), (0, 3), (3, 4)], 8_000),  # unordered, and touching spans join
    ],
)
def test_parallel_spans_cover_wall_clock_once_never_summed(spans: list[tuple[int, int]], covered: int) -> None:
    assert covered_ms(Interval.of(_at(a), _at(b)) for a, b in spans) == covered


def test_a_union_with_an_unmeasurable_span_is_unknown_not_a_smaller_total() -> None:
    assert covered_ms([Interval.of(_at(0), _at(5)), Interval.of(_at(1), "")]) is None
    assert covered_ms([Interval.of(_at(0), _at(5)), Interval.of("2026-10-01T00:00:01", "2026-10-01T00:00:02")]) is None

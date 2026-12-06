"""The two wall-clock readings this package takes, and the only place it names a clock.

Every ``at``, ``applied_at`` and ``generated_at`` field is :func:`now_iso`, and every
"how long did that take" is :func:`ms_between`. They sit at the bottom of the stack --
depending on nothing, not even on what a run is -- because the layers that need a clock
have nothing else in common: pricing stamps the row it applied, the report stamps the
index it wrote, and a harness adapter measures the gap between two records of a session
log. Each of them used to reach into the folding toolkit for a timestamp, which made the
adapter layer a dependency of the derivation and emission layers for one function (ADR
0037).

Both readings are UTC and both are tolerant of the harnesses' spelling: an ISO-8601
string ending in ``Z`` parses the same as one ending in ``+00:00``.
"""

from __future__ import annotations

# Standard Library
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable


def now_iso() -> str:
    """UTC timestamp, second precision: the form every ``at`` and ``applied_at`` field takes."""
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def ms_between(earlier: str | None, later: str | None) -> int | None:
    """Milliseconds from ``earlier`` to ``later``; None when the interval is unavailable (ADR 0080).

    Unavailable is a missing or unparseable stamp, a zoned stamp paired with an unzoned one,
    or an end before its start. An inverted pair is unknown, never an instant: clamping it to
    zero would report a reading the log never made.
    """
    return Interval.of(earlier, later).duration_ms


@dataclass(frozen=True, slots=True)
class Interval:
    """What a log observed between two timestamps, as it wrote them (ADR 0080).

    ``duration_ms`` is the gap in integer milliseconds, or None with ``unavailable`` saying
    why. The endpoints are kept verbatim, so any aggregation over intervals can be computed
    later from these alone.
    """

    started_at: str
    ended_at: str
    duration_ms: int | None
    unavailable: str | None = None

    @classmethod
    def of(cls, started_at: str | None, ended_at: str | None) -> Interval:
        """The interval between two stamps, or an unavailable one naming the reason."""
        start, end = started_at or "", ended_at or ""
        if not start or not end:
            return cls(start, end, None, "missing start" if not start else "missing end")
        try:
            a, b = _parse(start), _parse(end)
        except ValueError:
            return cls(start, end, None, "unparseable timestamp")
        try:
            delta = b - a
        except TypeError:
            return cls(start, end, None, "zoned and unzoned timestamps")
        millis = int(delta.total_seconds() * 1000)
        if millis < 0:
            return cls(start, end, None, "end precedes start")
        return cls(start, end, millis)

    def to_dict(self) -> dict[str, str | int | None]:
        """The wire form: both endpoints, the duration, and the reason when it is null."""
        return {
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_ms": self.duration_ms,
            "unavailable": self.unavailable,
        }


def covered_ms(intervals: Iterable[Interval]) -> int | None:
    """Milliseconds at least one interval covers, each overlap counted once (ADR 0082).

    Parallel spans are not sequential time: two threads running side by side for ten
    seconds cover ten seconds, not twenty. None when any interval is unavailable, or when
    zoned and unzoned spans cannot be placed on one line, because a union missing a span
    is a reading the logs never made. No intervals cover 0.
    """
    spans = list(intervals)
    if any(s.duration_ms is None for s in spans):
        return None
    try:
        ordered = sorted((_parse(s.started_at), _parse(s.ended_at)) for s in spans)
    except TypeError:
        return None
    covered = timedelta(0)
    current: tuple[datetime, datetime] | None = None
    for start, end in ordered:
        if current is None or start > current[1]:
            covered += current[1] - current[0] if current else timedelta(0)
            current = (start, end)
        else:
            current = (current[0], max(current[1], end))
    if current is not None:
        covered += current[1] - current[0]
    return int(covered.total_seconds() * 1000)


def _parse(stamp: str) -> datetime:
    """An ISO-8601 stamp, reading a trailing ``Z`` as UTC; raises ValueError when unparseable."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))

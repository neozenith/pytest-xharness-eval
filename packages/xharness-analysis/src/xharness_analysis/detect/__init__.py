"""Detectors: deterministic facts read from one folded session (experimental).

Importing this package registers the shipped detectors in :mod:`.builtin`.
"""

from __future__ import annotations

# Our Libraries
from xharness_analysis.detect import builtin as builtin
from xharness_analysis.detect.engine import (
    Detector,
    DetectorError,
    Fact,
    Session,
    Unmeasurable,
    detector,
    plan,
    registered,
    run,
    unregister,
)

__all__ = [
    "Detector",
    "DetectorError",
    "Fact",
    "Session",
    "Unmeasurable",
    "builtin",
    "detector",
    "plan",
    "registered",
    "run",
    "unregister",
]

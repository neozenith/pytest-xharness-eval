"""The shape of one captured session directory: the files a capture writes beside each other.

A capture is ``<session>/log.jsonl`` (the CLI's own log, copied verbatim), ``result.json``
(the folded record) and ``subagents/`` (each thread's transcript). The plugin's cache
places these directories (ADR 0037); this module only names what sits inside one, so the
analysis package can read a capture without knowing where its cache keeps it.
"""

from __future__ import annotations

# Standard Library
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path

LOG_NAME = "log.jsonl"
RESULT_NAME = "result.json"
SUBAGENTS_DIR = "subagents"


class Captured(Protocol):
    """Anything that names a captured session's log: what a dialect's replay reads."""

    @property
    def log(self) -> Path: ...


@dataclass(frozen=True, slots=True)
class CapturedSession:
    """One captured session directory, addressed by its path alone."""

    path: Path

    @property
    def log(self) -> Path:
        """The CLI's own session log, copied verbatim."""
        return self.path / LOG_NAME

    @property
    def result(self) -> Path:
        """The folded record the capture wrote."""
        return self.path / RESULT_NAME

    @property
    def subagents(self) -> Path:
        """The directory holding each subagent's transcript."""
        return self.path / SUBAGENTS_DIR

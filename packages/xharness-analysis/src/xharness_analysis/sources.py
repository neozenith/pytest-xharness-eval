"""Where sessions come from: a path resolved into the session logs under it, each with its dialect.

A path may be any of four things, and is told apart by what it holds, never by its name:

* a captured session directory -- ``result.json`` beside ``log.jsonl`` (ADR 0037);
* a cache root, or any directory above captures -- every ``result.json`` under it;
* a native session log -- one ``.jsonl`` a CLI wrote, recognised by its first record;
* a CLI home directory -- ``~/.claude``, ``~/.codex``, ``~/.kiro`` or a copy of one from
  another machine, recognised by which dialect finds sessions in it.

A captured session folds exactly as replay does, from its stored result. A native one
folds from the log alone, and names the fields the log cannot state (ADR 0079).
"""

from __future__ import annotations

# Standard Library
import json
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Our Libraries
from xharness_analysis import dialect as dialects
from xharness_analysis.capture import LOG_NAME, RESULT_NAME, CapturedSession

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable

    # Our Libraries
    from xharness_analysis.dialect.base import Dialect, SessionLog


class SourceError(ValueError):
    """A path that holds no session this package can read: refused, never skipped."""


class Origin(StrEnum):
    """How a session reached the analysis: captured by an eval, or found where its CLI left it."""

    CAPTURED = "captured"
    NATIVE = "native"


@dataclass(frozen=True, slots=True)
class Source:
    """One session log to analyse: its dialect, where it came from, and how to fold it."""

    dialect: Dialect
    log: Path
    origin: Origin
    #: The stored ``result.json`` of a captured session; empty for a native one.
    stored: dict[str, Any]

    def session_log(self) -> tuple[SessionLog, frozenset[str]]:
        """The dialect's session log, and the result fields it cannot state."""
        if self.origin is Origin.CAPTURED:
            return self.dialect.session_from_capture(CapturedSession(self.log.parent), self.stored), frozenset()
        native = self.dialect.session_from_native(self.log)
        return native.log, native.unavailable

    def workspace_and_files(self) -> tuple[Path, list[str]]:
        """The workspace and written files a capture recorded; a native session has neither."""
        return Path(self.stored.get("workspace") or ""), list(self.stored.get("files_written") or [])

    def to_dict(self) -> dict[str, str]:
        return {"harness": self.dialect.name, "origin": self.origin.value, "log": str(self.log)}


def _first_record(log: Path) -> dict[str, Any]:
    """The first well-formed JSON object in ``log``; empty when it has none."""
    with log.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(rec, dict):
                return rec
    return {}


def _captured(result: Path) -> Source:
    stored = json.loads(result.read_text(encoding="utf-8"))
    log = result.parent / LOG_NAME
    if not log.is_file():
        raise SourceError(f"{result.parent}: a result.json with no {LOG_NAME} beside it")
    return Source(dialects.get(str(stored.get("harness") or "")), log, Origin.CAPTURED, stored)


def native_log(log: Path, harness: str | None = None) -> Source:
    """A single native log, in the dialect named or else the one that recognises its first record."""
    if harness:
        return Source(dialects.get(harness), log, Origin.NATIVE, {})
    first = _first_record(log)
    matches = [d for d in map(dialects.get, dialects.names()) if d.recognises(log, first)]
    if len(matches) != 1:
        found = ", ".join(d.name for d in matches) or "none"
        raise SourceError(
            f"{log}: expected exactly one dialect to recognise it, found {found}; name one with --harness"
        )
    return Source(matches[0], log, Origin.NATIVE, {})


def in_home(home: Path, harness: str | None = None) -> list[Source]:
    """Every native session under a CLI home directory, in every dialect that finds any (or the one named)."""
    names = [harness] if harness else list(dialects.names())
    return [Source(dialects.get(n), log, Origin.NATIVE, {}) for n in names for log in dialects.get(n).native_logs(home)]


def resolve(path: Path, harness: str | None = None) -> list[Source]:
    """The sessions ``path`` holds, whatever kind of path it is; a path that holds none is refused."""
    if path.is_file():
        if path.name == RESULT_NAME:
            return [_captured(path)]
        return [native_log(path, harness)]
    if not path.is_dir():
        raise SourceError(f"{path}: no such file or directory")
    if (path / RESULT_NAME).is_file():
        return [_captured(path / RESULT_NAME)]
    captured = [_captured(r) for r in sorted(path.rglob(RESULT_NAME)) if (r.parent / LOG_NAME).is_file()]
    found = [s for s in captured if harness in (None, s.dialect.name)] or in_home(path, harness)
    if not found:
        raise SourceError(f"{path}: holds no captured session and no session any dialect recognises")
    return found


def local_homes(environ: dict[str, str], harness: str | None = None) -> list[Source]:
    """Every native session on this machine, under each CLI's own home."""
    names = [harness] if harness else list(dialects.names())
    return [s for n in names for s in in_home(dialects.get(n).home(environ), n)]


def latest(sources: Iterable[Source], count: int | None) -> list[Source]:
    """The ``count`` most recently written sources, newest first; all of them, oldest first, when None."""
    ordered = sorted(sources, key=lambda s: s.log.stat().st_mtime)
    return ordered if count is None else ordered[::-1][:count]

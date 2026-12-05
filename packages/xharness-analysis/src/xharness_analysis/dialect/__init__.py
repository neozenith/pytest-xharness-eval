"""The dialects: one per agent CLI, plus the toolkit every dialect folds with.

The layer that turns a provider's session log into a :class:`~xharness_analysis.runresult.RunResult`
and knows nothing about what happens to it afterwards, nor about how the CLI was spawned:

* :mod:`.base` -- the :class:`Dialect` interface, the :class:`SessionLog` it folds, the
  shell vocabulary coverage reads, and the registry that is the only dispatch on a
  harness name (ADR 0034).
* :mod:`.claude`, :mod:`.codex` and :mod:`.kiro` -- the shipped dialects.
* :mod:`.normalise` -- the dialect-free folding toolkit every ledger is built with.
* :mod:`.threads` -- linking each subagent transcript to the record that spawned it (ADR 0072).
* :mod:`.records` -- the catalogue of record kinds and their categories (ADR 0022).

Importing this package registers every shipped dialect, so ``dialect.get("claude")``
works anywhere without the caller naming the provider module.
"""

from __future__ import annotations

# Our Libraries
from xharness_analysis.dialect.base import (
    Dialect,
    RunError,
    SessionLog,
    Shells,
    UnknownHarness,
    get,
    names,
    register,
    unregister,
)
from xharness_analysis.dialect.claude import CLAUDE, ClaudeDialect, ClaudeSessionLog
from xharness_analysis.dialect.codex import CODEX, CodexDialect, CodexSessionLog
from xharness_analysis.dialect.kiro import KIRO, KiroDialect, KiroSessionLog

__all__ = [
    "CLAUDE",
    "CODEX",
    "KIRO",
    "ClaudeDialect",
    "ClaudeSessionLog",
    "CodexDialect",
    "CodexSessionLog",
    "Dialect",
    "KiroDialect",
    "KiroSessionLog",
    "RunError",
    "SessionLog",
    "Shells",
    "UnknownHarness",
    "get",
    "names",
    "register",
    "unregister",
]

"""Analyse and price agent CLI session logs: Claude Code, Codex and Kiro (ADR 0079).

Folds a session log into a :class:`~xharness_analysis.runresult.RunResult`, links its
subagents, prices it from dated records, and attributes its tool and skill use. Nothing
here spawns a CLI or needs pytest; the ``pytest-xharness-eval`` plugin is one consumer,
and the ``xharness-analysis`` command is another.
"""

from __future__ import annotations

__version__ = "0.14.0"

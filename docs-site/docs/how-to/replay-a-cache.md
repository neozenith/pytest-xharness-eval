# Replay a cache

A replay rebuilds every `result.json` and `history.json` from the session logs already in your cache.
No CLI runs and nothing is spent.
You will want it after upgrading the plugin, so old runs gain its new fields and fixes.

## Rebuild everything

```sh
uv run -m pytest_xharness_eval.replay .xharness_eval_cache
```

Output (from a cache of three sessions, ids shortened):

```text
rebuilt results/relay/claude/claude-haiku-5-5/20261214T111831Z/fa6f5409-…: 3 turns, CoverageSummary(files=0, …)
rebuilt results/relay/codex/gpt-6-luna/20261214T111840Z/01a27446-…: 5 turns, CoverageSummary(files=0, …)
rebuilt results/relay/kiro/claude-haiku-5.5/20261214T111859Z/sess_373bd5fa-…: 4 turns, CoverageSummary(files=0, …)
rebuilt 3 result(s) under .xharness_eval_cache
```

For every captured session, it:

- folds `log.jsonl` into a fresh `RunResult`
- re-prices it at the record in effect on its run's day
- re-reads skill coverage against the skill's current tree
- keeps the verdict, the timestamps and the wall clock, and recomputes every metric
- retries every quarantined session, and exits non-zero when one still does not fold

## Add a price or an ignore rule for one replay

| Option | Takes | Repeatable |
| --- | --- | --- |
| `--price` | an `xharness_prices` line | yes |
| `--ignore` | an `xharness_skill_ignore` line | yes |

The project's own pytest config lines apply as well.

## Re-ask the analyzers

Analyzers question every stored sample after a sweep.
A suite has none until you declare one with `@analyzer`; the [grader surface](../reference/grader-surface.md#analyzers-checks-over-every-sample) shows how.
Ask them again, for free:

```sh
uv run -m pytest_xharness_eval.analysis .xharness_eval_cache
```

Output, for the [tutorial](../tutorial/index.md) project, which declares no analyzer:

```text
nothing to analyze: no @analyzer declared in: …/evals/release-notes/eval_notes.py
```

Its exit code says what happened:

| Exit | Means |
| --- | --- |
| 0 | Every analyzer passed |
| 1 | An analyzer failed |
| 2 | Nothing to analyse: no cache, an unknown `--suite`, or no analyzers |

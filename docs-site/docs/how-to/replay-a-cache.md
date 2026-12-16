# Replay a cache

A replay rebuilds your cache's results from the session logs it already holds.
No CLI runs and nothing is spent.
You will want it after upgrading the plugin, so old runs gain its new fields and fixes.

```mermaid
flowchart LR
    L["log.jsonl"] --> RR["fresh RunResult"]
    RR --> PR["priced at its<br/>run day's record"]
    PR --> CV["skill coverage vs<br/>the current tree"]
    CV --> OUT["result.json,<br/>history.json"]
    Q["quarantined session"] -->|retried| L
    classDef input fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef step fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef out fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef warn fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    class L input
    class RR,PR,CV step
    class OUT out
    class Q warn
```

`history.json` keeps the verdict, the timestamps and the wall clock, and recomputes every metric.
A quarantined session that still does not fold makes the replay exit non-zero.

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

## Add a price or an ignore rule for one replay

| Option | Takes | Repeatable |
| --- | --- | --- |
| `--price` | an `xharness_prices` line | yes |
| `--ignore` | an `xharness_skill_ignore` line | yes |

The project's own pytest config lines apply as well.

## Re-ask the analyzers

Analyzers question every stored sample after a sweep.
A suite has none until you declare one with `@analyzer`, as the [grader surface](../reference/grader-surface.md#analyzers-checks-over-every-sample) shows.
Ask them again, for free:

```sh
uv run -m pytest_xharness_eval.analysis .xharness_eval_cache
```

Output, for the [tutorial](../tutorial/index.md) project, which declares no analyzer:

```text
nothing to analyze: no @analyzer declared in: …/evals/release-notes/eval_notes.py
```

| Exit | Means |
| --- | --- |
| 0 | Every analyzer passed |
| 1 | An analyzer failed |
| 2 | Nothing to analyse: no cache, an unknown `--suite`, or no analyzers |

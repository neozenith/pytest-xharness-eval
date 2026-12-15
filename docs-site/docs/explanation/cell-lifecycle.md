# A cell's life

A cell moves through a fixed sequence.
Only one step spends money: the invoke.
Everything before it is free, so a mistake caught there costs nothing.

```mermaid
stateDiagram-v2
    [*] --> Collected
    Collected --> DryRun : --dry-run, no precheck
    Collected --> Materialised : materialise
    Materialised --> Refused : precheck raises
    Materialised --> DryRun : --dry-run, after the precheck
    Materialised --> Invoked : invoke, the paid step
    Invoked --> Quarantined : log will not fold
    Invoked --> Graded : derive, capture
    Graded --> Recorded : pass, fail or error
```

The diagram shows the main path.
A refused or quarantined cell never reaches its grader, so pytest reports it failed and no metrics record is written.
A quarantined cell keeps its logs and an `unfolded.json` saying why.

## The steps

| Step | What happens | Spends? |
| --- | --- | --- |
| Collect | The case is crossed with the matrix. Unknown models and unknown rungs stop the sweep here. A model with no price row is priced live from LiteLLM's feed, and stops the sweep only when the feed lacks it too | No |
| Materialise | The fixture is copied into a fresh workspace, with any treatment over it | No |
| Precheck | Your `precheck=` reads the seed and may refuse it. A dry run stops after this step, and a dry run of a case with no precheck never materialises | No |
| Invoke | The real CLI runs headless, with the case's task inside its harness's own skill invocation | **Yes** |
| Derive | The session log is folded into a `RunResult`, priced, and its skill coverage read | No |
| Capture | The log and the result are written to the cell's evidence directory | No |
| Grade | Your grader runs on the `CaseOutput` | No |
| Record | One metrics record, for every cell that reached its grader or was dry run | No |
| Tidy | The workspace is removed on every exit, unless `xharness_keep_workspaces` is set | No |

## How each exit grades

| Exit | Verdict | Billed? |
| --- | --- | --- |
| Your grader returns | `pass` | Yes |
| Your grader raises `AssertionError` | `fail` | Yes |
| Your grader raises anything else | `error` | Yes |
| The precheck raises | none: pytest reports it failed, and no metrics record is written | No |
| A skill or fixture directory is missing | none: pytest reports it failed, and no metrics record is written | No |
| The harness finds no session log, or one with a mismatched id | none: pytest reports it failed, and no metrics record is written | Yes |
| The session log will not fold | none: the log is quarantined, pytest reports it failed | Yes |
| The CLI exits non-zero without calling the model | `error` | No |
| The CLI is killed at the time limit while still working | `fail` | Yes |
| The CLI is killed at the time limit after five minutes or more of silence, or with no log | `error` | Yes |
| `--dry-run` | skipped | No |

A cell's verdict starts as `error`.
A run that never reached its grader has not passed.

## The time limit

Each cell's CLI may run for `xharness_timeout_s` seconds (default 600) before it is killed.
A killed run is still captured and priced.
It **fails** if its session was active in the last five minutes, because it ran out of time.
It **errors** if it had been silent longer, because it stalled.
The five minutes is fixed, not an ini key: a working agent writes to its log far more often than that ([ADR 0064](../../../docs/adrs/0064-a-run-killed-at-the-wall-fails-if-active-and-errors-if-stalled.md)).

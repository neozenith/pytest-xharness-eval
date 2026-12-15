# A cell's life

A cell moves through a fixed sequence.
Only one step spends money: the invoke.
Everything before it is free, so a mistake caught there costs nothing.

```mermaid
stateDiagram-v2
    [*] --> Collected
    Collected --> DryRun : --dry-run
    Collected --> Materialised : materialise
    Materialised --> Refused : precheck raises
    Materialised --> Invoked : invoke, the paid step
    Invoked --> Quarantined : log will not fold
    Invoked --> Graded : derive, capture
    Graded --> Recorded : pass, fail or error
```

The diagram shows the main path; quarantine and refusal both end the cell as an `error`.

## The steps

| Step | What happens | Spends? |
| --- | --- | --- |
| Collect | The case is crossed with the matrix. Unknown models, unpriced models and unknown rungs stop the sweep here | No |
| Materialise | The fixture is copied into a fresh workspace, with any treatment over it | No |
| Precheck | Your `precheck=` reads the seed and may refuse it | No |
| Invoke | The real CLI runs, headless, with the case's task | **Yes** |
| Derive | The session log is folded into a `RunResult`, priced, and its skill coverage read | No |
| Capture | The log and the result are written to the cell's evidence directory | No |
| Grade | Your grader runs on the `CaseOutput` | No |
| Record | One metrics record is written, and the workspace is removed | No |

## How each exit grades

| Exit | Verdict | Billed? |
| --- | --- | --- |
| Your grader returns | `pass` | Yes |
| Your grader raises `AssertionError` | `fail` | Yes |
| Your grader raises anything else | `error` | Yes |
| The precheck raises | `error` | No |
| The CLI is killed at the time limit while still working | `fail` | Yes |
| The CLI is killed after five minutes of silence | `error` | Yes |
| `--dry-run` | skipped | No |

A cell's verdict starts as `error`.
A run that never reached its grader has not passed.

## The time limit

Each cell's CLI may run for `xharness_timeout_s` seconds (default 600) before it is killed.
A killed run is still captured and priced.
It **fails** if its session was active in the last five minutes, because it simply ran out of time.
It **errors** if it had been silent longer, because it stalled.

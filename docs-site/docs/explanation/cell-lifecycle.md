# A cell's life

A cell moves through a fixed sequence, and only the invoke spends money.
Everything before it is free, so a mistake caught there costs nothing.

```mermaid
flowchart TD
    Collected --> |materialise| Materialised
    Collected --> |"--dry-run, no precheck"| DryRun
    Materialised --> |precheck raises| Refused
    Materialised --> |"--dry-run, after the precheck"| DryRun
    Materialised --> |"invoke, the paid step"| Invoked
    Invoked --> |log will not fold| Quarantined
    Invoked --> |derive, capture| Graded
    Graded --> |"pass, fail or error"| Recorded
    classDef free fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef paid fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    classDef stopped fill:#f2a0cb29,stroke:#f2a0cb,stroke-width:2px
    classDef done fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    class Collected,Materialised,DryRun free
    class Invoked paid
    class Refused,Quarantined stopped
    class Graded,Recorded done
```

A refused or quarantined cell never reaches its grader, so pytest reports it failed and no metrics record is written.
A quarantined cell keeps its logs and an `unfolded.json` saying why.

## The steps

| Step | What happens | Spends? |
| --- | --- | --- |
| Collect | The case is crossed with the matrix. An unknown model or rung stops the sweep. A model with no price row is priced live from LiteLLM's feed, and stops the sweep only when the feed lacks it too | No |
| Materialise | The fixture is copied into a fresh workspace, with any treatment over it | No |
| Precheck | Your `precheck=` reads the seed and may refuse it. A dry run stops here; for a case with no precheck it never materialises | No |
| Invoke | The real CLI runs headless, with the case's task inside its harness's own skill invocation | **Yes** |
| Derive | The session log is folded into a priced `RunResult`, with its skill coverage | No |
| Capture | The log and the result are written to the cell's evidence directory | No |
| Grade | Your grader runs on the `CaseOutput` | No |
| Record | One metrics record, for every cell that reached its grader or was dry run | No |
| Tidy | The workspace is removed on every exit, unless `xharness_keep_workspaces` is set | No |

## How each exit grades

A cell's verdict starts as `error`, because a run that never reached its grader has not passed.
"No verdict" below means pytest reports the cell failed and writes no metrics record.

| Exit | Verdict | Billed? |
| --- | --- | --- |
| Your grader returns | `pass` | Yes |
| Your grader raises `AssertionError` | `fail` | Yes |
| Your grader raises anything else | `error` | Yes |
| The precheck raises | No verdict | No |
| A skill or fixture directory is missing | No verdict | No |
| The harness finds no session log, or one with a mismatched id | No verdict | Yes |
| The session log will not fold | No verdict; the log is quarantined | Yes |
| The CLI exits non-zero without calling the model | `error` | No |
| The CLI is killed at the time limit | `fail` or `error`, [below](#the-time-limit) | Yes |
| `--dry-run` | skipped | No |

## The time limit

Each cell's CLI may run for `xharness_timeout_s` seconds (default 600).
A killed run is still captured and priced, then graded by how recently its session was active:

```mermaid
flowchart LR
    K["killed at<br/>xharness_timeout_s"]:::paid --> Q{"log written in<br/>the last 5 minutes?"}:::free
    Q -->|"yes: it ran out of time"| F["fail"]:::fail
    Q -->|"no, or no log:<br/>it stalled"| E["error"]:::err
    classDef paid fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    classDef free fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef fail fill:#f2a0cb29,stroke:#f2a0cb,stroke-width:2px
    classDef err fill:#c3affd29,stroke:#c3affd,stroke-width:2px
```

The five minutes is fixed, not an ini key: a working agent writes to its log far more often than that ([ADR 0064](../../../docs/adrs/0064-a-run-killed-at-the-wall-fails-if-active-and-errors-if-stalled.md)).

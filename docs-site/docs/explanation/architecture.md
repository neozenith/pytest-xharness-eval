# Architecture

The hard problem in this plugin is **evidence**.
A harness that grades the wrong transcript, or an empty one, prints the same green result as one that works.
Every design choice below makes that silent failure loud.

## One eval, crossed with every harness

You write a case once.
At collection the plugin crosses it with the matrix, and each point is a **cell**:

| Axis | Example | Set by | Narrowed by |
| --- | --- | --- | --- |
| harness | `claude`, `codex`, `kiro` | `xharness_matrix`, a case's `models=`, or the plugin default | `--harness` |
| model | `claude-haiku-5-5` | the same | `--model` |
| effort | `low`, `max` | the third part of a matrix entry | `--effort` |
| treatment | `control`, `terse` | `treatments=`, `xharness_treatments` | `--treatment` |

Each cell is planned once, at collection, into a frozen plan.
Its node id, evidence directory and record carry the values actually sent.

## Every cell is a real run

There is no mock mode and no recording.
A cell with no session log or a mismatched session id stops in the harness and never grades `pass`.
A run that billed neither tokens nor credits fails `check_rollout`, so every grader opens with it.
This founding evidence rule ([ADR 0002](../../../docs/adrs/0002-every-cell-invokes-the-real-cli.md)) shapes the rest.

So a sweep costs real money, and `--dry-run` is the free preview.
It collects every cell, validates its price and runs its precheck, then invokes nothing.

## The CLI's own log is the evidence

Each harness finds **its own run's** session log, never the newest file in a shared folder:

```mermaid
flowchart LR
    C["claude"]:::harness -->|"mints an id,<br/>passes --session-id"| CL["the log path<br/>that id derives"]:::log
    X["codex"]:::harness -->|"private CODEX_HOME"| XL["the one rollout<br/>in that home"]:::log
    K["kiro"]:::harness -->|"private KIRO_HOME"| KL["the one session<br/>in that home"]:::log
    classDef harness fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef log fill:#adca7b29,stroke:#adca7b,stroke-width:2px
```

A log that will not fold is kept with the reason, and a later replay retries it.

## Isolation keeps the score about the skill

Each cell runs in a fresh copy of its fixture under `.xharness_eval_cache/build/`.
The skill under test reaches the CLI through that CLI's own skill path.
User settings, user skills and instruction files in parent folders are scoped out, so the grade measures the skill, not your machine.
A treatment's files are the one deliberate exception: they are copied over the fixture.

## The plugin prices, not the CLI

Only `claude` reports a cost, and the CLIs disagree on whether a subagent's work is in their totals.
So the plugin prices every run, call by call, from its own dated price records at the rates of the run's day.
[Cost and tokens](cost-and-tokens.md) explains why.

## Grading is yours

The plugin does not decide what a good answer is.
It hands your grader the run record and the workspace, with shared checks and a golden comparison to build from.
An `AssertionError` grades `fail`; anything else grades `error`.

## The layers depend one way

The source is two packages in one wheel.
An arrow points from a layer to the next one up, which may import it.
Everything from `model` on is `pytest_xharness_eval`:

```mermaid
flowchart TD
    XA["xharness_analysis<br/>stdlib only"]:::analysis --> M["model"]:::layer --> H["harness"]:::layer
    H --> V["verify"]:::layer --> E["emit"]:::layer --> AN["analyze"]:::layer
    AN --> R["runtime"]:::layer --> PL["plugin"]:::entry
    classDef analysis fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    classDef layer fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef entry fill:#c3affd29,stroke:#c3affd,stroke-width:2px
```

`xharness_analysis` computes everything from a session log without spending.
Each plugin layer imports only those before it.
A ruff rule fails the build when `model/` imports a higher layer.
`model/registry.py` is the one declared exception; the other layers are exempt in `pyproject.toml`'s per-file ignores.

## Where to read more

The full design, with every diagram, is [ARCHITECTURE.md](../../../ARCHITECTURE.md) in the repository.

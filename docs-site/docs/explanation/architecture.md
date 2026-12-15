# Architecture

The hard problem in this plugin is **evidence**.
A harness that grades the wrong transcript, or an empty one, prints the same green result as one that works.
Every design choice below exists to make that silent failure loud.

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
A cell's node id, its evidence directory and its record all carry the values that were actually sent.

## Every cell is a real run

There is no mock mode and no recording.
A cell with no session log or a mismatched session id stops in the harness and never grades `pass`.
A run that billed neither tokens nor credits fails `check_rollout`, so every case opens its grader with it.
This is the plugin's founding evidence rule ([ADR 0002](../../../docs/adrs/0002-every-cell-invokes-the-real-cli.md)), and the rest follow from it.

So the cost of a sweep is real, and `--dry-run` is the free preview.
A dry run collects every cell, validates its price and runs its precheck, then invokes nothing.

## The CLI's own log is the evidence

Each harness finds **its own run's** session log, never the newest file in a shared folder.
The three CLIs give the plugin different levers:

| Harness | How the plugin pins the log to this run |
| --- | --- |
| `claude` | Mints a session id, passes it with `--session-id`, then opens the path that id derives |
| `codex` | Gives the run a private `CODEX_HOME`, so the one rollout in it is this run's |
| `kiro` | Gives the run a private `KIRO_HOME`, so the one session in it is this run's |

A log that will not fold is kept with the reason, rather than lost.
A later replay retries it.

## Isolation keeps the score about the skill

Each cell runs in a fresh copy of its fixture under `.xharness_eval_cache/build/`.
The skill under test reaches the CLI through that CLI's own skill path.
User settings, user skills and instruction files in parent folders are scoped out, so the grade measures the skill rather than your machine.
A treatment's files are the one deliberate exception: they are copied over the fixture on purpose.

## The plugin prices, not the CLI

Only `claude` reports a cost, and the CLIs' own totals do not agree on whether a subagent's work is in them.
So the plugin prices every run from its own dated price records, call by call, at the rates of the day the run happened.
[Cost and tokens](cost-and-tokens.md) explains why.

## Grading is yours

The plugin does not decide what a good answer is.
It hands your grader the run record and the workspace, and ships shared checks and a golden comparison to build from.
An `AssertionError` grades `fail`; anything else grades `error`.

## The layers depend one way

The source is two packages in one wheel:

| Package | Holds | Depends on |
| --- | --- | --- |
| `xharness_analysis` | Everything computed from a session log without spending: the folds, pricing, skill coverage | The standard library alone |
| `pytest_xharness_eval` | The plugin: collection, the harnesses, grading, the analyzers | pytest and `xharness_analysis` |

Inside the plugin, the layers run one way: `model` -> `harness` -> `verify` -> `emit` -> `analyze` -> `runtime` -> `plugin`.
Each imports only the ones before it.
A ruff rule fails the build when `model/` imports a higher layer.
`model/registry.py` is the one declared exception, and the other layers are exempt in `pyproject.toml`'s per-file ignores.

## Where to read more

The full design, with every diagram, is [ARCHITECTURE.md](../../../ARCHITECTURE.md) in the repository.

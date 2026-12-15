# Narrow the matrix

The matrix is the spend dial: every collected cell is a paid run.
Narrow first, and preview with `--dry-run`.

```mermaid
flowchart TD
    C{"case sets models=?"} -->|no| P{"xharness_matrix set?"}
    P -->|no| D["plugin default:<br/>catalogued, output rate<br/>below the limit"]
    C -->|yes| M["matrix entries"]
    P -->|yes| M
    D --> M
    M --> X["cells, each once per<br/>treatment and control"]
    X --> N["--harness, --model,<br/>--effort, --treatment"]
    N --> K["-k"]
    K --> R["collected cells"]
    classDef scope fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    classDef cells fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef filter fill:#63d5bd29,stroke:#63d5bd,stroke-width:2px
    class C,P,D scope
    class M,X,R cells
    class N,K filter
```

## Narrow one sweep from the command line

| To run only | Pass | Example |
| --- | --- | --- |
| One harness | `--harness <name>` | `--harness codex` |
| Models whose id contains a string, or one exact `harness/model` | `--model <text>` | `--model haiku`, `--model claude/claude-sonnet-5` |
| Cells whose matrix entry names a rung | `--effort <rung>` | `--effort high` |
| One arm of a treatment | `--treatment <name>` | `--treatment control` |
| Any slice of cell ids | `-k <expression>` | `-k "haiku or luna"` |

- **The four plugin options are repeatable.**
- **`-k` is stock pytest,** as are node ids, `-x` and `--collect-only -q`.
- **`--effort` only filters:** it never sets a rung, and never matches a cell whose matrix entry names none.
  It matches the *resolved* rung, so `--effort mid` selects each harness's middle rung.
- **Run `pytest evals` for the full matrix, never `pytest skills`.**
  That walks into every skill's `scripts/` directory and collects their unit tests instead of any eval.

```sh
uv run pytest evals/release-notes --harness claude --dry-run   # free
```

Output (abridged, from the [tutorial](../tutorial/index.md) project):

```text
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  total estimated spend: $0.0000 across 1 cell(s)
```

## Set the project's matrix

The first scope set wins: a case's `models=`, then `xharness_matrix`, then the plugin default.
The report header names which one applied.
The [model catalogue](../reference/model-catalogue.md#which-models-the-plugin-default-sweeps) says which models the default sweeps.

```toml
[tool.pytest.ini_options]
xharness_matrix = [
    "claude/claude-haiku-5-5",
    "claude/claude-sonnet-5/low",
    "claude/claude-sonnet-5/max",
    "codex/gpt-6-luna",
]
```

The third component is the **effort** rung.
`claude/claude-sonnet-5/low` and `claude/claude-sonnet-5/max` are two separately graded cells: the cost-versus-quality comparison the axis exists for.
An entry with no rung leaves the CLI on its own configured default.

To override the matrix for one case, name its entries on the case:

```python
@evalcase(..., models=["codex/gpt-5.6-sol"])
```

## Name a rung portably

Each harness declares its own ladder, and three portable aliases name a *position* on it rather than a rung:

| Alias | Position | `claude` | `codex` | `kiro` |
| --- | --- | --- | --- | --- |
| `min` | the first rung | `low` | `low` | `low` |
| `mid` | the middle rung | `high` | `high` | `high` |
| `max` | the last rung | `max` | `max` | `max` |

Every shipped harness declares the same ladder, `low, medium, high, xhigh, max`, so the aliases resolve identically today.
That is a fact about these CLIs, not a rule: another harness may declare any rungs, and the aliases keep working by position.

Resolution happens once, at collection, so a node id, an evidence directory and a report row all carry the rung actually sent.
A rung the harness does not have (`claude/claude-opus-5/minimal`) stops the sweep at collection, before anything is spent.
The check is not theoretical: `codex` forwards an unknown word, the provider answers 400, and the run exits having produced nothing ([ADR 0049](../../../docs/adrs/0049-effort-is-the-third-matrix-axis.md)).

## Give the top rungs time

A cell's CLI is killed after `--xharness-timeout` seconds, 600 by default.
The top rungs think for longer by design, so raise it for them:

```sh
uv run pytest evals/release-notes --effort max --xharness-timeout 1800   # paid
```

A killed run is still captured and priced ([ADR 0064](../../../docs/adrs/0064-a-run-killed-at-the-wall-fails-if-active-and-errors-if-stalled.md)):

- **It fails** if its session was active in the 5 minutes before the limit: it ran out of time.
- **It errors** if it had been silent longer: it stalled.

## Repeat cells for a comparison that can decide

```sh
uv run pytest evals/release-notes --xharness-repeat 5   # paid: five samples of every cell
```

Each repeat is a separate sample of the same cell.
An analyzer reports a cell with fewer than three samples as insufficient by default.
Run five or more per cell, per version, to give a two-sided test a chance to reach p <= 0.05.
Even then, only a large change is detectable.

## Run cells in parallel

The plugin does not throttle providers.
`-n N` (pytest-xdist) runs N cells at once, each isolated: its own workspace, its own `CODEX_HOME` or `KIRO_HOME`, its own Claude session.

```sh
uv run pytest evals -n 2 --dist loadgroup   # paid
```

If a provider rate-limits you, `--dist loadgroup` keeps each harness's cells on one worker: parallel across harnesses, serial within one.

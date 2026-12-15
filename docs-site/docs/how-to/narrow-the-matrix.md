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
The default takes every catalogued model whose output rate is below `xharness_output_rate_limit`.
A credit-metered model (`kiro`) has no output rate, so it runs only when a case or `xharness_matrix` names it.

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
`claude/claude-sonnet-5/low` and `claude/claude-sonnet-5/max` are two separately graded cells.

## Name a rung portably

| Alias | Means on each harness's ladder |
| --- | --- |
| `min` | the first rung |
| `mid` | the middle rung |
| `max` | the last rung |

A rung the harness does not have stops the sweep at collection, before anything is spent.

## Repeat cells for a comparison that can decide

```sh
uv run pytest evals/release-notes --xharness-repeat 5   # paid: five samples of every cell
```

Each repeat is a separate sample of the same cell.
An analyzer reports a cell with fewer than three samples as insufficient by default.
Run five or more per cell, per version, to give a two-sided test a chance to reach p <= 0.05.
Even then, only a large change is detectable.

# Narrow the matrix

The matrix is the spend dial.
Every cell you collect is a real, paid run, so narrow first and preview with `--dry-run`.

## Narrow one sweep from the command line

| To run only | Pass | Example |
| --- | --- | --- |
| One harness | `--harness <name>` | `--harness codex` |
| Models whose id contains a string, or one exact `harness/model` | `--model <text>` | `--model haiku`, `--model claude/claude-sonnet-5` |
| Cells whose matrix entry names a rung | `--effort <rung>` | `--effort high` |
| One arm of a treatment | `--treatment <name>` | `--treatment control` |
| Any slice of cell ids | `-k <expression>` | `-k "haiku or luna"` |

Each of these four plugin options is repeatable.
`--effort` only filters: a cell whose matrix entry names no rung never matches it, and it never sets one.
`-k` is stock pytest, and so are node ids, `-x` and `--collect-only -q`.

```sh
uv run pytest evals/release-notes --harness claude --dry-run   # free
```

Output (abridged, from the [tutorial](../tutorial/index.md) project):

```text
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  total estimated spend: $0.0000 across 1 cell(s)
```

## Set the project's matrix

The matrix has three scopes, highest precedence first:

1. a case's `models=`
2. the project's `xharness_matrix` ini key
3. the plugin default: every catalogued model whose output rate is below `xharness_output_rate_limit`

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

A third component is the **effort** rung; `max` is a portable alias, explained next.
`claude/claude-sonnet-5/low` and `claude/claude-sonnet-5/max` are two separately graded cells.

## Name a rung portably

Three aliases name a position on each harness's own ladder:

| You write | Means |
| --- | --- |
| `min` | the harness's first rung |
| `mid` | its middle rung |
| `max` | its last rung |

A rung the harness does not have stops the sweep at collection, before anything is spent.

## Repeat cells for a comparison that can decide

```sh
uv run pytest evals/release-notes --xharness-repeat 5   # paid: five samples of every cell
```

Each repeat is a separate sample of the same cell.
By default an analyzer reports a cell with fewer than three samples as insufficient.
Run five or more per cell, per version, to give a two-sided test a chance to reach p <= 0.05.
Even then, only a large change is detectable.

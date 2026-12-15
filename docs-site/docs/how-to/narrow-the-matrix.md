# Narrow the matrix

The matrix is the spend dial.
Every cell you collect is a real, paid run, so narrow first and preview with `--dry-run`.

## Narrow one sweep from the command line

| To run only | Pass | Example |
| --- | --- | --- |
| One harness | `--harness <name>` | `--harness codex` |
| Models whose id contains a string | `--model <substring>` | `--model haiku` |
| One rung of reasoning effort | `--effort <rung>` | `--effort max` |
| One arm of a treatment | `--treatment <name>` | `--treatment control` |
| Any slice of cell ids | `-k <expression>` | `-k "haiku or luna"` |

Each plugin option is repeatable.
`-k` is stock pytest, and so are node ids, `-x` and `--collect-only -q`.

```sh
uv run pytest evals/release-notes --harness claude --dry-run   # free
```

## Set the project's matrix

The matrix has three scopes, highest precedence first:

1. a case's `models=`
2. the project's `xharness_matrix` ini key
3. the plugin default: every catalogued model whose output rate is below `xharness_output_rate_limit`

```toml
[tool.pytest.ini_options]
xharness_matrix = [
    "claude/claude-haiku-5-5",
    "claude/claude-sonnet-5/low",
    "claude/claude-sonnet-5/max",
    "codex/gpt-6-luna",
]
```

A third component is the **effort** rung.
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
An analyzer skips a cell with fewer than three samples.
Run five or more per cell, per version, for a two-sided test to reach p <= 0.05.

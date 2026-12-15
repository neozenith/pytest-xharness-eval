# Add a fixture

A fixture is the workspace the agent starts in.
The plugin copies it fresh for every cell, so no run sees another run's output.

## Commit a fixture directory

1. Create `evals/<skill>/fixtures/<name>/` and put the starting files in it.
2. Name it on the case with `fixture="<name>"`.
3. Preview with `uv run pytest evals/<skill> --dry-run`, which prints one `dry-run` line per cell, as in the [tutorial](../tutorial/index.md#5-preview-the-matrix-for-0).

```text
evals/release-notes/
  eval_notes.py
  fixtures/three-changes/
    CHANGES.txt
```

> **NOTE:** never write run output under `fixtures/`.
> Everything there is copied into every later workspace, so it leaks into the next agent's run.

A workspace is a plain copy with **no git history**.
A skill that needs a diff or a log is out of scope for now.

## Generate fixtures from a table

When one task should run on many inputs, give `fixture=` a generator instead.
Each row becomes its own scenario, with its own cells.

```python
from pytest_xharness_eval import evalcase
from pytest_xharness_eval.model.generators import Table
from pytest_xharness_eval.verify import check_rollout

ROWS = Table(
    name="trailing-spaces",
    rows=[{"target": "README.md", "lines": 3}, {"target": "docs/guide.md", "lines": 40}],
    build=lambda row: {row["target"]: "a line  \n" * row["lines"]},
    label="target",
    task="Clear every lint finding in {target} without changing what it says",
)


@evalcase(fixture=ROWS, tracks=["tools/lint"])
def eval_lint_fix(output):
    check_rollout(output)
    assert "  \n" not in output.read(output.params["target"])
```

This case names no `skill=`, so it is a **scenario case**.
Its task goes to every harness verbatim.
`tracks=` names the paths, from the project root, whose digest is recorded as the version under test.
Each must exist.

Each scenario id is a slug plus a digest of its generator's name and `version`, and the row, leaving out any `expect=` keys.
Inserting a row renumbers nothing.

## Refuse a seed before it costs anything

A `precheck=` runs on the seed after the workspace is built and before the paid run.
It runs under `--dry-run` too.

```python
def seed_has_findings(seed):
    assert "  \n" in seed.read(seed.params["target"]), "the seed no longer trips the rule"


@evalcase(fixture=ROWS, tracks=["tools/lint"], precheck=seed_has_findings)
def eval_lint_fix(output): ...
```

A precheck that raises grades the cell `error`, and nothing is billed.

The [grader surface](../reference/grader-surface.md#what-a-case-declares) documents the other generators:

- `Generated`
- `from_dir`
- `Promoted`
- `Adversarial`

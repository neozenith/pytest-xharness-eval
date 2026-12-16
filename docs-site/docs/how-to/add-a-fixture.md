# Add a fixture

A fixture is the workspace the agent starts in.
Every cell gets a fresh copy, so no run sees another run's output:

```mermaid
flowchart LR
    fx["fixtures/three-changes/"] -->|copy| w1["claude cell's workspace"]
    fx -->|copy| w2["codex cell's workspace"]
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef cell fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    class fx author
    class w1,w2 cell
```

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

To run one task on many inputs, give `fixture=` a generator.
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

This case names no `skill=`, so it is a **scenario case**, and every harness gets its task verbatim.
`tracks=` names paths from the project root whose digest is recorded as the version under test.
Each must exist.

The case needs no `task=`, because every row names its own.
A scenario id is a slug plus a digest of the generator's name and `version` and the row.
Inserting a row renumbers nothing.
Each node id is `eval_lint_fix[<scenario id>/<cell id>]`.

`Table(expect=[...])` names row keys that are grader knobs, kept out of the scenario id.
Every scenario is written to `.xharness_eval_cache/scenarios/` before any cell runs.

## Refuse a seed before it costs anything

A `precheck=` gates the built workspace, the seed, before anything spends:

```python
def seed_has_findings(seed):
    assert "  \n" in seed.read(seed.params["target"]), "the seed no longer trips the rule"


@evalcase(fixture=ROWS, tracks=["tools/lint"], precheck=seed_has_findings)
def eval_lint_fix(output): ...
```

```mermaid
flowchart LR
    ws["seed workspace"] --> pc{"precheck"}
    pc -->|raises| err["error, nothing billed"]
    pc -->|passes, --dry-run| sk["skipped"]
    pc -->|passes, live| run["paid run"]
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef broke fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    classDef cell fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    class ws,pc author
    class err broke
    class sk,run cell
```

## Freeze a failure into a fixture

`Adversarial` mutates seed scenarios where the tool already fails.
When a scenario fails, freeze it into `evals/<skill>/fixtures/`:

```sh
uv run -m pytest_xharness_eval.promote <scenario dir> <suite dir>
```

`Promoted` then replays it as a committed fixture ([ADR 0074](../../../docs/adrs/0074-a-case-may-be-a-scenario-and-its-fixtures-may-be-generated.md)).

The [grader surface](../reference/grader-surface.md#what-a-case-declares) documents the other generators:

- `Generated`
- `from_dir`
- `Promoted`
- `Adversarial`

It also covers [writing your own generator](../reference/grader-surface.md#writing-your-own-generator) and the shipped [mutators](../reference/grader-surface.md#mutators).

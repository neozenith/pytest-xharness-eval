# Compare against a golden

A golden is a committed known-good answer.
You compare the agent's file against it **facet by facet**, and each facet declares how much it may vary and still be correct.

## 1. Commit the golden

Mirror the fixture's path under `goldens/`:

```text
evals/<skill>/fixtures/unstyled_diagram/ARCHITECTURE.md   # what the agent starts with
evals/<skill>/goldens/unstyled_diagram/ARCHITECTURE.md    # a correct answer
```

## 2. Declare the facets

```python
from pathlib import Path

from pytest_xharness_eval.verify import Count, Exact, Facet, GoldenCase, Jaccard, facets

EVALS = Path(__file__).parent

GOLDEN = GoldenCase.at(
    EVALS,
    "unstyled_diagram",
    "ARCHITECTURE.md",
    [
        Facet(
            name="fences",
            extract=facets.fence_count,
            tolerance=Exact(),
            why="the fence must be styled, never replaced or duplicated",
        ),
        Facet(
            name="nodes",
            extract=facets.node_ids,
            tolerance=Jaccard(at_least=0.9),
            why="the fixture fixes what exists; only the naming is the agent's",
        ),
        Facet(
            name="unstyled",
            extract=facets.unstyled_nodes,
            tolerance=Count(lo=0, hi=0),
            why="no node may be left on Mermaid's default",
        ),
    ],
)
```

Every facet needs a tolerance.
A facet with no tolerance is an exact match in disguise, and prose almost never matches exactly.

## 3. Assert in the grader

```python
def eval_style_the_diagram(output):
    check_rollout(output)
    GOLDEN.assert_matches(output)
```

A mismatch raises `GoldenMismatch`, an `AssertionError`, so the cell grades `fail`.
Its message has one row per facet, passing ones included, with what was missing and what was extra.

## Never record from a grader

`GOLDEN.record(output)` writes a run's output into the golden, to create or deliberately regenerate one.
Call it by hand, never from a grader.
A run that launders its own output into the reference makes every later comparison vacuous.

The six tolerances and every shipped extractor are in the [grader surface](../reference/grader-surface.md#goldens).

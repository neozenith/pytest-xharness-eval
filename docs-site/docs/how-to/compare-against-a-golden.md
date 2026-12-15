# Compare against a golden

A golden is a committed known-good answer.
Each facet extracts one value from the golden and one from the agent's file, and its tolerance says how far they may differ.

```mermaid
flowchart LR
    G["golden file"] --> EG["extract facet"]
    A["agent's file"] --> EA["extract facet"]
    EG --> T{"within tolerance?"}
    EA --> T
    T -->|every facet| P["cell passes"]
    T -->|any facet outside| F["GoldenMismatch: cell fails"]
    classDef input fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef step fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef pass fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef fail fill:#fba58729,stroke:#fba587,stroke-width:2px
    class G,A input
    class EG,EA,T step
    class P pass
    class F fail
```

## 1. Commit the golden

Mirror the fixture's path under `goldens/`:

```text
evals/<skill>/fixtures/unstyled_diagram/ARCHITECTURE.md   # what the agent starts with
evals/<skill>/goldens/unstyled_diagram/ARCHITECTURE.md    # a correct answer
```

## 2. Declare the facets

```python
from pathlib import Path

from pytest_xharness_eval import CaseOutput, evalcase
from pytest_xharness_eval.verify import Count, Exact, Facet, GoldenCase, Jaccard, check_rollout, facets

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

`tolerance=` is required.
Pick the loosest one that is still correct: `Exact()` on prose almost never holds.

## 3. Assert in the grader

```python
@evalcase(task="style every node", skill="mermaid-styles", fixture="unstyled_diagram")
def eval_style_the_diagram(output: CaseOutput) -> None:
    check_rollout(output)
    GOLDEN.assert_matches(output)
```

`GoldenMismatch` is an `AssertionError`, so the cell grades `fail`.
Its message has one row per facet, passing ones included, with what was missing and what was extra.

## Never record from a grader

Never call `GOLDEN.record(output)` from a grader.
A run that launders its own output into the reference makes every later comparison vacuous.

To create or regenerate a golden, keep a run's workspace:

```sh
uv run pytest evals/mermaid-styles --model claude/claude-sonnet-5 --xharness-keep-workspaces   # paid: one model's cells
```

Read its `ARCHITECTURE.md` under `.xharness_eval_cache/build/`.
Copy it to `evals/mermaid-styles/goldens/unstyled_diagram/` only when it is right.

The six tolerances and every shipped extractor are in the [grader surface](../reference/grader-surface.md#goldens).

# Hill-climb with an analyzer

A case grades one run.
An **analyzer** asks a question across every sample the cache holds for its suite, after the sweep ([ADR 0075](../../../docs/adrs/0075-an-analyzer-is-a-checker-over-every-sample.md)).

## Pick what varies

| Variable | The question | Ask with |
| --- | --- | --- |
| The environment | Which harness, model, tier, effort or treatment does a fixed subject do best under, and at what cost? | `summarise`, `best`, `pareto`, `tiers`, `effects` |
| The subject | Did any matched cell improve or regress between the skill's or tool's `subject_version`s? | `versions`, `compare`, `trend`, `regressions` |
| The scenario | Which generated situations break it, or never get graded? | `fragile`, `broken`, `failures` |

## Declare an analyzer

Put it in the suite, beside its cases:

```python
from pytest_xharness_eval import Analysis, analyzer

@analyzer
def analyze_where_it_works(a: Analysis) -> None:
    a.note("pass_rate_by_tier", a.tiers("verdict"))     # pooled across harnesses
    a.note("front", a.pareto())                         # pass rate against cost
    a.expect_at_least("verdict", 0.5, by=("harness",), bound="point")

@analyzer
def analyze_versions(a: Analysis) -> None:
    a.expect_no_regression("verdict")                   # the current version against the one before
```

- **`a.note(...)` publishes what it found,** pass or fail.
- **`expect_no_regression` never passes on no evidence:** with fewer than two `subject_version`s recorded, it fails until the subject changes and is swept again.

## Climb the hill

```mermaid
flowchart LR
    E["edit the subject"] --> S["sweep the cells<br/>that matter, paid"]
    S --> A["analyzers run,<br/>write analysis.json"]
    A --> Q["ask again, free"]
    Q --> E
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef cell fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    classDef out fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    class E author
    class S cell
    class A,Q out
```

```sh
uv run pytest evals/<skill> --xharness-repeat 5 -n 4   # paid
uv run -m pytest_xharness_eval.analysis .xharness_eval_cache [--suite evals/<skill>/eval_<suite>.py] [--seed N]   # free
```

Analyzers run once the sweep ends, on the xdist controller only, and write `.xharness_eval_cache/report/analysis.json`.

- **A failed analyzer fails the session.**
- **A crashing analyzer becomes an `ERROR` finding,** rather than taking the session down.
- **The free rerun exits 1 when an analyzer fails;** [Replay a cache](replay-a-cache.md#re-ask-the-analyzers) lists its exit codes.

## Read a comparison

A comparison says `improved` or `regressed` only when it clears a Benjamini-Hochberg-corrected test across cells.
Below three samples per arm it is `insufficient`, and at three it cannot reach significance.
So [repeat each cell](narrow-the-matrix.md#repeat-cells-for-a-comparison-that-can-decide) five times for a decision.

The [grader surface](../reference/grader-surface.md#analyzers-checks-over-every-sample) documents every `Analysis` question and its statistics.
To build an `Analysis` from a script over `Samples.stored(...)`, see [scripted hill-climbing](../reference/grader-surface.md#scripted-hill-climbing).

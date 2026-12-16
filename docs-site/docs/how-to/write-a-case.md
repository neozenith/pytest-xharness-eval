# Write a case

A case is one Python function in `evals/<skill>/eval_<suite>.py`.
The plugin crosses it with every cell of the matrix, and hands your grader a `CaseOutput` for each run.

## 1. Declare the case

```python
from pytest_xharness_eval import CaseOutput, evalcase
from pytest_xharness_eval.verify import check_files_written, check_rollout


@evalcase(task="for this release", skill="release-notes", fixture="three-changes")
def eval_every_change_is_noted(output: CaseOutput) -> None:
    check_rollout(output)
    check_files_written(output, "RELEASE_NOTES.md")
```

The file and the function both carry the `eval_` prefix, as `test_` does for pytest.
Pytest skips a misnamed test, but a misnamed `@evalcase` function stops collection.

| Argument | What to give it |
| --- | --- |
| `task` | What a user types *after* naming the skill. Never name the skill, a CLI or a `SKILL.md`. Required, unless a generator gives each scenario its own |
| `skill` | The skill's directory name under `skills/`. Leave it out to test a tool instead |
| `fixture` | A directory under `evals/<skill>/fixtures/`, or a generator. Required |
| `models` | `harness/model` entries, when this case needs its own matrix |
| `treatments` | Treatment names to sweep beside the control |
| `tracks` | Paths whose digest is recorded as the version under test ([add a fixture](add-a-fixture.md)) |
| `precheck` | A function that refuses an unfit seed before the paid run ([add a fixture](add-a-fixture.md)) |

`prompt=` is **not** an alias for `task=`.
It raises a `TypeError`, because the invocation is the harness's job.

## 2. Call `check_rollout` first

`check_rollout(output)` fails the cell when the session is not real or the run is not priced.
So no later check can pass on an empty run.

## 3. Grade what the agent left

Read the workspace through `output`:

| You want to know | Ask |
| --- | --- |
| Did this run create or edit a file? | `output.wrote("NOTES.md")` |
| Is the file there at all? | `output.exists("NOTES.md")` |
| What does it say? | `output.read("NOTES.md")` |
| What did this run bring into being? | `output.added` |

`exists` is **not** `wrote`.
A fixture file the agent never touched exists, but this run did not write it.
A case that checks only `exists` passes a run that did nothing.

## 4. Reach for a shared check first

The `check_*` functions in `pytest_xharness_eval.verify` cover most graders.
The [verifiers](../reference/verifiers.md) page lists each one, generated from the code.
A check two suites need belongs there, never copied between them.

```python
from pytest_xharness_eval.verify import check_cost_within, check_skill_was_loaded

check_cost_within(output, usd=0.50)
check_skill_was_loaded(output, "references/style.md")
```

## 5. Preview, then run

```sh
uv run pytest evals/release-notes --dry-run   # free: collects and prices every cell
uv run pytest evals/release-notes -v          # paid: runs every cell
```

The dry run prints one line per cell, then the total (abridged, from the [tutorial](../tutorial/index.md) project):

```text
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna]
  total estimated spend: $0.0000 across 2 cell(s)
```

The [grader surface](../reference/grader-surface.md) lists every field of `output.run` you can assert on.

## How a cell grades

```mermaid
flowchart LR
    g["your grader"] -->|returns| p["pass"]
    g -->|raises AssertionError| f["fail"]
    g -->|raises anything else| e["error"]
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef pass fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef fail fill:#fba58729,stroke:#fba587,stroke-width:2px
    classDef broke fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    class g author
    class p pass
    class f fail
    class e broke
```

An `error` means the measurement broke, not the agent.
A check that cannot measure raises `Unmeasurable`, from `pytest_xharness_eval.model.verdict`, so it grades `error`, never `fail`.

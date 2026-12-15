# Write a case

A case is one Python function under `evals/<skill>/eval_<suite>.py`.
The plugin crosses it with every cell of the matrix and hands your grader a `CaseOutput` for each run.

## 1. Declare the case

```python
from pytest_xharness_eval import CaseOutput, evalcase
from pytest_xharness_eval.verify import check_files_written, check_rollout


@evalcase(task="for this release", skill="release-notes", fixture="three-changes")
def eval_every_change_is_noted(output: CaseOutput) -> None:
    check_rollout(output)
    check_files_written(output, "RELEASE_NOTES.md")
```

Both the file and the function carry the `eval_` prefix, as `test_` does for pytest.
Unlike pytest, which skips a misnamed function, a misnamed `@evalcase` function stops collection.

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
Passing it raises a `TypeError`, because the invocation is the harness's job.

## 2. Start with the gate every case owes

Call `check_rollout(output)` first.
It fails the cell when the session is not real or the run is not priced.
So no later check can pass on an empty run.

## 3. Grade what the agent left

Read the workspace through `output`:

| You want to know | Ask |
| --- | --- |
| Did this run create or edit a file? | `output.wrote("NOTES.md")` |
| Is the file there at all? | `output.exists("NOTES.md")` |
| What does it say? | `output.read("NOTES.md")` |
| What did this run bring into being? | `output.added` |

`exists` and `wrote` are **not** the same question.
A fixture file the agent never touched exists, but this run did not write it.
A case that only checks `exists` passes for a run that did nothing.

## 4. Reach for a shared check before writing your own

The `check_*` functions in `pytest_xharness_eval.verify` cover what most graders need.
The [verifiers](../reference/verifiers.md) page lists every one, generated from the code.
When two suites need the same check, it belongs there, not copied between suites.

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

| Your grader | The cell grades |
| --- | --- |
| Returns | `pass` |
| Raises `AssertionError` | `fail` |
| Raises anything else | `error` |

An `error` means the measurement broke, not the agent.
A check that cannot measure what it was asked raises `Unmeasurable`, so it grades `error`, never `fail`.
Import it from `pytest_xharness_eval.model.verdict`.

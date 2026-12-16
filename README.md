<div class="hero" align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs-site/docs/assets/logo-wordmark-dark.svg">
    <img class="wordmark" src="docs-site/docs/assets/logo-wordmark-light.svg" alt="XHarnessEval" width="396">
  </picture>
  <p class="badges">
    <a href="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/cicd.yml"><img src="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/cicd.yml/badge.svg?branch=main" alt="CI"></a>
    <a href="https://joshpeak.net/pytest-xharness-eval/"><img src="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/docs.yml/badge.svg?branch=main" alt="Docs"></a>
    <!-- coverage-badge -->
    <img src="https://img.shields.io/badge/coverage-98%25-brightgreen.svg" alt="Coverage">
    <!-- coverage-badge -->
    <a href="https://pypi.org/project/pytest-xharness-eval/"><img src="https://img.shields.io/pypi/v/pytest-xharness-eval.svg" alt="PyPI"></a>
    <a href="https://pypi.org/project/pytest-xharness-eval/"><img src="https://img.shields.io/pypi/pyversions/pytest-xharness-eval.svg" alt="Python"></a>
    <a href="https://github.com/neozenith/pytest-xharness-eval/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/pytest-xharness-eval.svg" alt="License"></a>
  </p>
</div>

Let's be scientific and methodical testing across the **harnesses** for:

- ***Does*** the skill **work**?
- ***Is*** the skill **reliable**?
- ***Is*** the skill **token and time efficient**?

> *One `pytest` run answers **both**.*

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs-site/docs/assets/architecture-dark.svg">
  <img class="architecture" src="docs-site/docs/assets/architecture-light.svg" alt="An eval suite is pivoted into harness rows (claude, codex and kiro) against matrix columns of model, effort and treatment. Each cell where they meet runs the real CLI in a fresh workspace and folds its session log into a priced RunResult. Every sample is graded and measured by turns, cost, tokens, wall clock, tool calls, subagents, skill coverage and its session log. An outer agent reads those findings, edits the skill and sweeps again.">
</picture>

Each **cell** is one harness, one model, one effort rung and one treatment.
Every cell runs the real CLI and **spends real money**, so preview with `--dry-run` first.

## Run it with no install

`uvx` fetches pytest with the plugin beside it, installing nothing into your project:

```sh
uvx --with pytest-xharness-eval pytest evals --dry-run
```

`--with` adds the plugin to the `pytest` tool's environment, where pytest's entry point registers it with no `conftest.py`.
To pin it in a project instead, run `uv add --dev pytest-xharness-eval`.

Name the models to sweep in `pyproject.toml`, or leave it out to sweep the plugin default:

```toml
[tool.pytest.ini_options]
xharness_matrix = ["claude/claude-haiku-5-5", "codex/gpt-6-luna"]
```

## Write a case

A case lives in `evals/<skill>/eval_*.py`.
It names a task, the skill under test and the starting fixture, then grades what the agent left behind:

```python
from pytest_xharness_eval import CaseOutput, evalcase
from pytest_xharness_eval.verify import check_files_written, check_rollout


@evalcase(task="for this release", skill="release-notes", fixture="three-changes")
def eval_every_change_is_noted(output: CaseOutput) -> None:
    check_rollout(output)
    check_files_written(output, "RELEASE_NOTES.md")
    notes = output.read("RELEASE_NOTES.md").lower()
    for word in ("export", "dark mode", "search"):
        assert word in notes, f"RELEASE_NOTES.md never mentions {word!r}"
```

## Preview for $0

```sh
uvx --with pytest-xharness-eval pytest evals --dry-run
```

Output (abridged):

```text
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna]
  total estimated spend: $0.0000 across 2 cell(s)
```

A dry run collects every cell and checks each model is priced, then invokes nothing.

## Run it live

```sh
uvx --with pytest-xharness-eval pytest evals -v
```

Each cell prints its verdict, cost, billed tokens, wall clock and turns.
Its evidence stays on disk, one directory per session:

```mermaid
flowchart LR
    R[".xharness_eval_cache/results/"]:::dir --> K["{skill}/{harness}/"]:::dir
    K --> M["{model}[--{effort}][+{treatment}]/"]:::dir
    M --> S["{run}/{session}/"]:::dir
    S --> L["log.jsonl<br/>the CLI's session log, verbatim"]:::file
    S --> J["result.json<br/>the log as a priced RunResult"]:::file
    S --> H["history.json<br/>one metrics record, with the verdict"]:::file
    classDef dir fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef file fill:#c3affd29,stroke:#c3affd,stroke-width:2px
```

## What it does NOT do

- **It never grades a run that did not happen.**
  A cell with no session log, or a mismatched session id, errors.
  `check_rollout` fails a run with a non-zero exit or zero billed tokens.
- **It never prices an unknown model as zero.**
  A catalogued model with no price row is priced from LiteLLM's feed at collection.
  One the feed lacks stops the sweep before anything is spent.
- **It does not prescribe grading.**
  You write the grader, from the run record and the workspace.
- **It does not give an agent git history.**
  A workspace is a plain copy of the fixture, so a skill that needs a diff is out of scope.

## Find your next page

<div class="grid cards" markdown>

- **[Run your first eval](docs-site/docs/tutorial/index.md)**

    Build a repository with one skill and one case, then preview it for $0.

- **[Write a case](docs-site/docs/how-to/write-a-case.md)**

    Declare a task, grade the workspace, and start from the shared checks.

- **[Look up an option](https://joshpeak.net/pytest-xharness-eval/reference/options/)**

    Every flag and ini key, generated from the plugin itself.

- **[Understand the design](docs-site/docs/explanation/architecture.md)**

    Why every grade stays tied to a real, priced session log.

</div>

To work on the plugin itself, start at [CONTRIBUTING.md](CONTRIBUTING.md).
Agents start at [AGENTS.md](AGENTS.md).

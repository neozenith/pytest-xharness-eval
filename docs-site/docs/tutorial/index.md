# Run your first eval

In this tutorial you build a repository with one skill and one eval, preview it for free, then run it live.
Earlier runs of these two models cost about one cent for both cells, at the bundled rates.
Your run will differ.

You will want these first:

- [`uv`](https://docs.astral.sh/uv/) and Python 3.12 or newer
- the `claude` CLI and the `codex` CLI, each signed in, with access to `claude-haiku-5-5` and `gpt-6-luna`

## 1. Lay out the repository

Create the directories:

```sh
mkdir -p my-skills/skills/release-notes my-skills/evals/release-notes/fixtures/three-changes
```

By the end of the tutorial, `my-skills/` holds these files, plus the `uv.lock` and `.gitignore` that step 2 creates:

<!-- tutorial-tree -->

Three directories matter:

| Directory | Holds | Rule |
| --- | --- | --- |
| `skills/<skill>/` | The skill alone | Copied whole into every cell |
| `evals/<skill>/` | Its suites, named `eval_*.py` | Never inside `skills/` |
| `evals/<skill>/fixtures/<name>/` | The workspace the agent starts in | Copied fresh for every cell |

## 2. Install the plugin

Create `my-skills/pyproject.toml`.
The matrix names one cheap model per harness:

```toml
--8<-- "pyproject.toml"
```

Then install from inside it, and keep the plugin's cache out of git, because it holds every run's evidence:

```sh
cd my-skills
uv sync
echo .xharness_eval_cache/ >> .gitignore
```

## 3. Write the skill

Create `skills/release-notes/SKILL.md`, an ordinary agent skill:

```markdown
--8<-- "skills/release-notes/SKILL.md"
```

Give it a workspace to work in.
Create `evals/release-notes/fixtures/three-changes/CHANGES.txt`:

```text
--8<-- "evals/release-notes/fixtures/three-changes/CHANGES.txt"
```

## 4. Write the eval

Create `evals/release-notes/eval_notes.py`.
A case is a function decorated with `@evalcase`.
Its `task` is what a user types after naming the skill, so it never names the skill or a CLI.
The plugin renders that per harness: `/release-notes for this release` for `claude`, `$release-notes for this release` for `codex`.

```python
--8<-- "evals/release-notes/eval_notes.py"
```

The grader reads like any pytest test:

1. `check_rollout` proves this was a real session, billed and priced.
2. `check_files_written` proves this run wrote the file, rather than finding it there.
3. The loop checks that every change made it into the notes.

## 5. Preview the matrix for $0

```sh
uv run pytest evals --dry-run
```

Output (abridged):

```text
xharness-eval: matrix = xharness_matrix (2 entries); a case's models= overrides it
collected 2 items

evals/release-notes/eval_notes.py ss                                     [100%]
============================== agent eval report ===============================

  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna]
  total estimated spend: $0.0000 across 2 cell(s)
```

One case crossed with two harnesses is two **cells**.
A dry run collects them and validates their pricing, then skips them, so nothing is invoked.

## 6. Run it live

This step **spends money**.
Each cell starts its CLI in a fresh copy of the fixture, then grades what the agent left behind:

```sh
uv run pytest evals -v
```

Each cell prints its verdict, then what it cost, the tokens it was billed, its wall clock, its turns (model calls) and its tool calls.

Output, from an earlier paid run of the same two models on a different suite (abridged):

```text
evals/relay/eval_relay.py::eval_relay[claude/claude-haiku-5-5] PASSED  est $0.0079 (harness $0.0079)  109,874 accumulative_billed_tokens  17,514 baseline_tokens  8.3s  3 turns  2 tools  ctx 2.3%  skill 0/1 loaded 0/0 run
evals/relay/eval_relay.py::eval_relay[codex/gpt-6-luna] PASSED  est $0.0030  105,950 accumulative_billed_tokens  12,888 baseline_tokens  18.3s  5 turns  2 tools  ctx 5.2%  skill 0/1 loaded 0/0 run
```

Only `claude` reports its own cost, shown as `harness`; the `est` figure is the plugin's.
Your figures will differ from run to run, because each one is a new session.

Every cell leaves its evidence in its own directory under `.xharness_eval_cache/results/`:

| File | What it is |
| --- | --- |
| `log.jsonl` | The CLI's own session log, verbatim |
| `result.json` | That log folded into a `RunResult`, priced |
| `history.json` | One metrics record, with the verdict |

## What you built

You have a skill, a fixture, a case that grades the workspace, and two cells across two harnesses.

Where next:

- [Write a case](../how-to/write-a-case.md) with the shared checks.
- [Narrow the matrix](../how-to/narrow-the-matrix.md) to control what you spend.
- Read [a cell's life](../explanation/cell-lifecycle.md) to see what happens between invoke and verdict.

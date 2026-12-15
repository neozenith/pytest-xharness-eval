# Add a treatment

A treatment is a directory of files copied over a case's fixture, such as an `AGENTS.md`.
It answers one question: does this change to the agent's standing instructions change what a cell costs, and how well it does?

## 1. Create the treatment

```text
evals/<skill>/treatments/terse/AGENTS.md          # every harness gets this
evals/<skill>/treatments/terse__claude/CLAUDE.md  # claude also gets this
```

The `__<harness>` directory exists because the CLIs read different files.
`codex` and `kiro` read `AGENTS.md`, and `kiro` also reads `.kiro/steering/`.
`claude` reads `CLAUDE.md`.
The suffix is the harness name, so the `kiro` directory is `terse__kiro`.
A `CLAUDE.md` that holds only `@AGENTS.md` points `claude` at the shared file.

## 2. Name it

On one case:

```python
@evalcase(task=TASK, skill=SKILL, fixture=FIXTURE, treatments=["terse"])
```

Or for every case, in `pyproject.toml`:

```toml
[tool.pytest.ini_options]
xharness_treatments = ["terse"]
```

## 3. Read the two arms

Every treatment is swept beside its **control**: the same cell with no treatment.
So the [tutorial](../tutorial/index.md)'s one case, with a `terse` treatment, collects four cells:

```sh
uv run pytest evals --collect-only -q   # free
```

Output (abridged):

```text
evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna]
evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5+terse]
evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna+terse]
```

Narrow to one arm with `--treatment control` or `--treatment terse`.

## What stops collection

A treatment with no files for a harness the case sweeps stops collection, before anything is spent.
That cell would be its own control, billed twice under a second name.

Two names stop it too:

- a name that is not lowercase words joined by `_` or `-`
- the reserved name `control`

# Add a treatment

A treatment is a directory of files, such as an `AGENTS.md`, copied over a case's fixture.
It answers one question: does this change to the agent's standing instructions change what a cell costs, and how well it does?

## 1. Create the treatment

```text
evals/<skill>/treatments/terse/AGENTS.md          # every harness gets this
evals/<skill>/treatments/terse__claude/CLAUDE.md  # claude also gets this
```

Each harness's workspace is built in layers, the `__<harness>` directory last, so its files win:

```mermaid
flowchart LR
    fx["fixture"] --> cw["claude workspace"]
    tr["terse/"] --> cw
    tc["terse__claude/"] --> cw
    fx --> xw["codex workspace"]
    tr --> xw
    classDef author fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef treat fill:#e9b26a29,stroke:#e9b26a,stroke-width:2px
    classDef cell fill:#c3affd29,stroke:#c3affd,stroke-width:2px
    class fx author
    class tr,tc treat
    class cw,xw cell
```

The `__<harness>` directory exists because the CLIs read different files:

| Harness | Reads |
| --- | --- |
| `claude` | `CLAUDE.md` |
| `codex` | `AGENTS.md` |
| `kiro` | `AGENTS.md` and `.kiro/steering/` |

The suffix is the harness name, so the `kiro` directory is `terse__kiro`.
A `CLAUDE.md` that holds only `@AGENTS.md` points `claude` at the shared file.

Each `claude` and `codex` cell reads its workspace's own file and nothing above it.
For `kiro` that isolation is not yet verified against a genuine log ([ADR 0084](../../../docs/adrs/0084-a-workspace-sees-nothing-of-its-enclosing-repository.md)).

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

Each of these stops collection, before anything is spent ([ADR 0055](../../../docs/adrs/0055-treatment-is-an-opt-in-axis-layered-over-the-fixture.md)):

- a treatment with no files for a harness the case sweeps, because that cell would be its control, billed twice under a second name
- a name that is not lowercase words joined by `_` or `-`
- the reserved name `control`

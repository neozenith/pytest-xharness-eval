---
type: Architecture Decision
schemaVersion: 2
title: Evals are `eval_*.py` modules collected by a directory-scoped hook
group: collection
tags: [collection]
status: accepted
accepted_on: 2026-08-20
last_changed_on: 2026-08-20
relates_to:
  - relation: extended_by
    target: ADR-0016
    note: the record's status line says "refined by"
  - relation: extended_by
    target: ADR-0014
    note: the record's status line says "refined by"
  - relation: superseded_by
    target: ADR-0083
    note: the record's status line says "superseded in part by"
---

# ADR-0008: Evals are `eval_*.py` modules collected by a directory-scoped hook

## Relates to

- Refined by [0016](0016-results-travel-on-the-test-report.md): the `eval_` prefix also applies to case functions.
  The `skills/` root is now the `xharness_skills_dir` ini key ([0014](0014-register-through-the-pytest11-entry-point.md)).
- Superseded in part by [0083](0083-suites-live-under-an-evals-root-and-a-skill-ships-whole.md): suites are collected from `<evals root>/<skill>/`, not from inside the skill folder.

## Decision

### The lens

#### Given

Paid eval cells must never be triggered by an ordinary unit-test run.
pytest's `python_files` option is a single rootdir-level setting, so changing it to `eval_*.py` would stop `test_*.py` collecting across the whole repository.

#### We prefer

Eval modules named `eval_*.py` and collected by a directory-scoped hook, over changing the `python_files` option for the whole repository.

An eval case is a Python module named `eval_*.py` under `skills/<skill>/evals/`, beside its `fixture/` and `captured/` directories.
The plugin collects it through its own `pytest_collect_file` hook scoped to that path shape.
`python_files` is left at its default.

#### Because

Separate paid work from free work by collection scope and name, never by a skip marker that exits green.

#### Unless

Pytest lets `python_files` be set for one directory, so `eval_*.py` can be collected there while `test_*.py` still collects everywhere else.

## Consequences

### Pros

- The `eval_*` prefix separates paid cells from unit tests by name.
- Because a case is an executable module, custom verifiers are ordinary functions and need no second mechanism (ADR 0013).
- A directory that matches the layout but defines no case fails collection loudly rather than contributing zero cells.

### Cons

- None recorded.

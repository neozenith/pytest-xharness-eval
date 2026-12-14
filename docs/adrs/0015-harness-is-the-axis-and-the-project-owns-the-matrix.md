---
type: Architecture Decision
schemaVersion: 2
title: Harness is the axis name, and the project owns the default matrix
group: collection
tags: [collection, harness]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
relates_to:
  - relation: extends
    target: ADR-0010
    note: the record's status line says "refines"
---

# ADR-0015: Harness is the axis name, and the project owns the default matrix

## Relates to

- Refines [0010](0010-matrix-options-and-dry-run.md).

## Decision

### The lens

#### Given

The first design named the first matrix axis "cli", while the package is named for cross-*harness* evaluation.
The name appeared as:

- `--cli`
- `Cell.cli`
- `RunResult.cli`

Two words for one axis is the kind of drift the vocabulary table exists to prevent.
Separately, the only way to change a repository's sweep was to edit the plugin's `DEFAULT_MATRIX` or to repeat `models=` on every case.
There was no project scope between the two.

Visibility was also thin: a six-cell sweep printed as dots.
The verbose line said only `PASSED`, hiding the cost that had just been incurred.

#### We prefer

The axis name harness and a default matrix the project owns, over the name `cli` and a default fixed by the plugin.

The axis is called **harness** everywhere:

- the `--harness` option
- `Cell.harness`
- `RunResult.harness`
- `KNOWN_HARNESSES`
- the `harness` key in `report.json`

Matrix entries stay `harness/model`.

The matrix has three scopes, highest precedence first: a case's `models=`, the project's `xharness_matrix` ini key, and the plugin's `DEFAULT_MATRIX`.
A case that omits `models=` inherits; `EvalCase.models` is `None` in that state so inheritance is distinguishable from an explicit choice.

Two hooks carry the itemised view inside ordinary pytest output.
Before the first cell runs, `pytest_report_collectionfinish` lists every permutation grouped by case.
As each cell lands, `pytest_report_teststatus` replaces the verbose status word with the verdict, USD, token count, and duration, and shows `DRY-RUN` for a dry-run skip.

#### Because

Name an axis once, in the word the package is named for.
Give every configurable default a project scope between the case and the plugin.

#### Unless

A case sets its own `models=`.
That choice takes precedence over the project matrix.

## Consequences

### Pros

- The report header names which matrix scope applied, so a surprising cell count is diagnosable from the first two lines of output.

### Cons

- Captured `.result.json` files written before this change carry a `cli` key; they are git-ignored run artefacts and are not migrated.
- Consumers see `--cli` rejected as an unknown option, which is the loud failure wanted.
- A pivot report was considered and deferred: the requirement was visibility inside pytest's own output, not a second report.

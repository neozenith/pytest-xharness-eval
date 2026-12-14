---
type: Architecture Decision
schemaVersion: 2
title: Global default matrix, per-case override, and --model / --cli / --dry-run
group: collection
tags: [collection]
status: accepted
accepted_on: 2026-08-20
last_changed_on: 2026-08-20
relates_to:
  - relation: extended_by
    target: ADR-0015
    note: the record's status line says "refined by"
---

# ADR-0010: Global default matrix, per-case override, and --model / --cli / --dry-run

## Relates to

- Refined by [0015](0015-harness-is-the-axis-and-the-project-owns-the-matrix.md): `--cli` is `--harness`, and a project-scope `xharness_matrix` sits between the case and the plugin default.

## Decision

### The lens

#### Given

Every cell is paid (ADR 0002), so the matrix is the spend dial.
`-k` string matching against node ids can narrow a run but cannot price one in advance, and hides the cost control behind a substring.

#### We prefer

Explicit options on top of a default matrix, over `-k` string matching against node ids:

- `--model`
- `--cli`
- `--dry-run`

A default matrix lives in `matrix.py`; a case may override it.
The plugin adds three options: `--model` and `--cli` narrow the sweep, and `--dry-run` enumerates the cells that would run, with estimated USD, without invoking anything.

#### Because

Expose spend controls as explicit, discoverable options; never make the cost of a run depend on remembering a substring.

#### Unless

Pytest gains its own way to narrow a sweep by model and to price it before it runs.

## Consequences

### Pros

- Widening the repository-wide sweep is a single edit.
- A sweep can be priced before it is paid for, which stock pytest cannot do.

### Cons

- The plugin owns three options beyond stock pytest, against the spirit of ADR 0001; each exists because pytest has no equivalent.

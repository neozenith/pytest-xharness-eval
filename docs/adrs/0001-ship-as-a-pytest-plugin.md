---
type: Architecture Decision
schemaVersion: 2
title: Ship as a pytest plugin with per-skill opt-in evals
group: packaging
tags: [packaging]
status: accepted
accepted_on: 2026-08-20
last_changed_on: 2026-08-20
relates_to:
  - relation: superseded_by
    target: ADR-0014
    note: the record's status line says "superseded by"
---

# ADR-0001: Ship as a pytest plugin with per-skill opt-in evals

## Relates to

- The in-repository package location named in the Decision is superseded by [0014](0014-register-through-the-pytest11-entry-point.md); the choice of a pytest plugin over a standalone CLI stands.

## Decision

### The lens

#### Given

The brief asked for a lightweight, portable harness that runs both agent CLIs headlessly, across a model matrix, with fixtures, goldens, and custom verifiers.
A standalone CLI would re-implement discovery, selection, and reporting that pytest already provides.
The surrounding toolchain and test conventions were Python-first, with `uv` already the package manager in use.

#### We prefer

A pytest plugin that extends collection, over a standalone CLI that re-implements discovery, selection and reporting.

The harness is a custom pytest plugin, first housed as a package inside the repository whose skills it evaluated.
It supplies shared fixtures and extends collection to find eval structures under `skills/<skill>/evals/`.
A skill opts in by adopting that layout and nothing else.

#### Because

When a capability already lives in pytest, reuse it; add a plugin option only when pytest has no equivalent.

#### Unless

Pytest has no equivalent for the capability. The plugin then adds an option of its own.

## Consequences

### Pros

- Bare pytest mechanics work unmodified: path arguments target one skill, `-k` and node ids select cells, the terminal report is pytest's.
- Rejected: a standalone argparse CLI (second surface to keep in step).
  Also rejected: TypeScript with bun and Go (neither had test conventions to lean on for a pytest-shaped matrix).

### Cons

- The cost is that the harness inherits pytest's collection rules, which forced ADR 0008 and ADR 0009.

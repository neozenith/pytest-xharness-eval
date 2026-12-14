---
type: Architecture Decision
schemaVersion: 2
title: RunResult is a stdlib dataclass serialised to JSON
group: architecture
tags: [architecture]
status: superseded
accepted_on: 2026-08-20
last_changed_on: 2026-11-30
relates_to:
  - relation: superseded_by
    target: ADR-0079
    note: the record's status line says "superseded by"
---

# ADR-0003: RunResult is a stdlib dataclass serialised to JSON

## Relates to

- Superseded by [0079](../0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) on 2026-11-30, which keeps its stdlib dataclass and restates its dependency rule.
- JSON Schema file not yet written.

## Decision

### The lens

#### Given

Two adapters produce one record.
Without a shared contract their shapes drift and parity becomes an assertion nobody can check.
Pydantic would validate but adds a dependency to a harness whose brief is minimal.

#### We prefer

`RunResult` as a standard library dataclass with a committed JSON schema, over a validation library such as Pydantic.

`RunResult` is a `dataclasses.dataclass` serialised to flat JSON, with a committed `runresult.schema.json` that both adapters validate against.

#### Because

Prefer a committed schema over a validation library; a schema is diffable and language-neutral, and it costs nothing at runtime.

#### Unless

Only one adapter produces the record, so there is no parity to check.

## Consequences

### Pros

- The plugin has no runtime dependency beyond pytest.
- The schema is the single source of truth for parity.

### Cons

- Until the schema file ships, parity rests on both adapters returning the same dataclass.
  The type checker enforces that, but a mismatched JSON artefact would not reveal it.

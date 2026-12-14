---
type: Architecture Decision
schemaVersion: 2
title: Custom verifiers are Python modules beside the case
group: grading
tags: [grading]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
---

# ADR-0013: Custom verifiers are Python modules beside the case

## Relates to

- Status note: dynamic import helper not yet built.

## Decision

### The lens

#### Given

Skills need checks the plugin did not anticipate.
A shell command per verifier is portable but loses structured detail on failure.
Declarative assertions in a manifest only cover checks anticipated when the schema was written.

#### We prefer

Verifiers as plain Python callables beside the case, over shell commands, declarative assertions in a manifest, or a plug-in registry.

A verifier is a plain Python callable.
It lives in `skills/<skill>/evals/`, is versioned with the cases that use it, and is imported by the case module like any other code.
A verifier that fails to import fails the case loudly.

#### Because

When extensibility is the goal, prefer the host language's own import mechanism over a plug-in registry.

#### Unless

Every check that a skill needs can be anticipated when a manifest schema is written.

## Consequences

### Pros

- Extensibility uses a mechanism every Python developer already knows.
- No registry, no DSL, no new file format.

### Cons

- Until a dedicated import helper exists, a case imports its verifiers directly.

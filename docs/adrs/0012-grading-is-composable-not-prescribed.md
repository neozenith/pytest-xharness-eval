---
type: Architecture Decision
schemaVersion: 2
title: Grading semantics are not prescribed; the plugin supplies primitives
group: grading
tags: [grading]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
---

# ADR-0012: Grading semantics are not prescribed; the plugin supplies primitives

## Relates to

- Status note: golden-tree and projection primitives not yet shipped.

## Decision

### The lens

#### Given

Agent prose is non-deterministic, so byte-exact comparison of transcripts always fails, while loosening comparison too far produces a grader that cannot fail.
What counts as a correct run differs per skill and is not knowable up front.

#### We prefer

Grading primitives that each case composes with plain `assert`, over one mandated comparison semantic.

No single comparison semantic is mandated.
A case is an ordinary function that composes checks with plain `assert` over the `RunResult` and the workspace.
The plugin's set of grading primitives is curated over time.
An LLM judge may join it later as one optional primitive, never as the house rule.

#### Because

Give case authors tools, not a policy; enforce only that no check can silently pass.

#### Unless

What counts as a correct run becomes the same for every skill and is known up front. Even then, a check that cannot evaluate raises.

## Consequences

### Pros

- New primitives are added without touching existing cases.
- The one invariant that survives: a check that cannot evaluate raises; it never passes.

### Cons

- Today only plain assertions are shipped; the reference case shows the intended layering.

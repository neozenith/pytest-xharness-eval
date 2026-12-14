---
type: Architecture Decision
schemaVersion: 2
title: The default output-rate limit is 40, so the apex tier stays out of the default matrix
group: collection
tags: [collection, pricing]
status: accepted
accepted_on: 2026-12-05
last_changed_on: 2026-12-05
relates_to:
  - relation: supersedes
    target: ADR-0058
    note: the record's status line says "supersedes"
---

# ADR-0081: The default output-rate limit is 40, so the apex tier stays out of the default matrix

## Relates to

- Supersedes the default value of 50 in [0058](0058-the-default-matrix-is-the-catalogue-under-a-cost-limit.md).
  Its rule stands: the default matrix is the catalogue under an output-rate limit a project raises to opt in.

## Decision

### The lens

#### Given

ADR 0058 set the default `xharness_output_rate_limit` to 50 USD per million output tokens.
Every apex model then billed exactly $50, so the limit left out Fable and Astra and kept every other catalogued model.
Claude Fable 5.2 (released 2026-11-09) and GPT-6.2 Astra (released 2026-11-17) bill $40.
Under a limit of 50 both joined every default sweep, which 0058 meant a release never to do silently.
The owner of the project decided that the apex tier stays out of default runs.

#### We prefer

A default `xharness_output_rate_limit` of 40, which keeps the apex tier out of the default matrix, over the earlier default of 50.

**The default `xharness_output_rate_limit` is 40.**
The comparison stays strict, so a model billing exactly $40 per million output tokens is left out.
Today that leaves out every Fable and Astra model and keeps every other catalogued model.

The rest of 0058 is unchanged.
The limit shapes only the plugin default, and a project raises it to opt in.
A model named in `xharness_matrix` or a case's `models=` is never filtered.

#### Because

A cost limit guards a tier, not a price.
When a provider cuts the price of its apex tier, move the limit to keep the tier out.
A price cut should never opt every project in.

#### Unless

An apex model is priced below $40 per million output tokens.
Another record must then move the limit again.

## Consequences

### Pros

- The default sweep keeps 14 of 25 catalogued models: Fable 5.2 and GPT-6.2 Astra stay out with the earlier apex models.

### Cons

- A later apex price cut below $40 needs another record to move the limit again.

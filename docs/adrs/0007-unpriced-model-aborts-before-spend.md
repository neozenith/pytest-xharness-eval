---
type: Architecture Decision
schemaVersion: 2
title: An unpriced model aborts at matrix expansion and never prices as zero
group: pricing
tags: [pricing, collection]
status: accepted
accepted_on: 2026-08-20
last_changed_on: 2026-08-20
---

# ADR-0007: An unpriced model aborts at matrix expansion and never prices as zero

## Decision

### The lens

#### Given

A model missing from the price table could be priced at zero with a warning, recorded as `null`, or treated as an error.
Zero makes an expensive sweep look free; `null` pushes the obligation onto every consumer of the report.

#### We prefer

Stopping the sweep at matrix expansion when a model has no price, over pricing it at zero with a warning or recording `null`.

Price coverage is validated when the matrix expands, before any cell runs.
An unpriced model stops the sweep with the model named. `--dry-run` surfaces the same gap without spending.

#### Because

Validate anything that gates spend before the first paid call, and make the failure name the fix.

#### Unless

Never; this one is unconditional.

## Consequences

### Pros

- The failure lands before money is spent, so fail-loud costs nothing here.

### Cons

- A new model blocks a sweep until a row is added, which is the intended friction.

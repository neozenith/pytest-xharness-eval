---
type: Architecture Decision
schemaVersion: 2
title: A run's subagent time is the union of its subagents' observed spans, unknown when any span is
group: accounting
tags: [accounting, evidence]
status: accepted
accepted_on: 2026-12-06
last_changed_on: 2026-12-06
relates_to:
  - target: ADR-0080
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0072
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0082: A run's subagent time is the union of its subagents' observed spans, unknown when any span is

## Relates to

- Status note: for issue #20.
- Extends [0080](0080-a-subagent-interval-is-its-observed-transcript-span.md), which left each aggregation over intervals to be decided where it is introduced, and [0072](0072-every-subagent-is-linked-to-its-spawn-or-the-fold-stops.md) (each subagent records its span).

## Decision

### The lens

#### Given

Each cell's metrics record carries `subagent_ms` and `subagent_max_ms`.
`subagent_ms` summed every subagent's `duration_ms`, so two threads running side by side for ten seconds reported twenty.
Both figures read an unavailable duration as zero.
The sum then shrank silently, and an unknown span could pass for an instant.
Issue #20 requires that unavailable time is never zero and that overlapping spans are not read as sequential time.

#### We prefer

Reporting `subagent_ms` as the union of the subagents' observed spans, over a sum of their durations that reads an unavailable one as zero.

**`subagent_ms` is the wall-clock time during which at least one subagent ran.**
It is the union of the subagents' observed transcript spans (ADR 0080), in integer milliseconds, so an overlap counts once.
It is not a sum of durations, and not the run's elapsed time.

**One unavailable span makes both figures unknown.**
`subagent_ms` and `subagent_max_ms` are null when any subagent's interval is unavailable.
They are also null when zoned and unzoned spans cannot be placed on one timeline.
A run with no subagents still reports 0 for both, matching `subagents = 0`.

The union is `covered_ms` in `xharness_analysis/clock.py`, beside the interval it aggregates.
The record keeps the key `subagent_ms`, and its type was already a nullable integer.

#### Because

Parallel work does not add up end to end.
Aggregate intervals by the time they cover, and let one unknown interval make the aggregate unknown.

#### Unless

No two subagents of a run can overlap, and no span can be unavailable.
The sum and the union would then be the same figure.

## Consequences

### Pros

- A run with a thread whose span is unknown drops out of the metric's sample count instead of averaging in a smaller figure.

### Cons

- A run whose threads overlap reports less subagent time than before.
  A history line written before this record carries the old sum.
  `replay` rebuilds every line from the captured logs, so a rebuilt cache holds one definition.

---
type: Architecture Decision
schemaVersion: 2
title: A subagent's interval is its observed transcript span
group: accounting
tags: [accounting, evidence]
status: accepted
accepted_on: 2026-11-30
last_changed_on: 2026-11-30
relates_to:
  - target: ADR-0072
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0079
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0080: A subagent's interval is its observed transcript span

## Relates to

- Status note: for issue #20.
- Extends [0072](0072-every-subagent-is-linked-to-its-spawn-or-the-fold-stops.md) (every subagent is linked, with its span) and [0079](0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) (the analysis package that reports it).

## Decision

### The lens

#### Given

Each `Subagent` carries `started_at` and `ended_at`, the earliest and latest timestamps its transcript records.
The fold already stops on a transcript with no timestamp, an unreadable one, or a mix of zoned and unzoned stamps.
`duration_ms` is derived from the two.

Two gaps remain.
`ms_between` clamps a negative gap to zero, so a stored record whose end precedes its start reports a zero-length thread.
A record captured before the span fields existed reports nothing, and nothing says why.

Later analysis will aggregate these intervals in several ways, such as overall wall-clock time, agent time and idle time.
Each of those needs the intervals themselves, defined once and without loss.

#### We prefer

Defining a subagent's interval as the observed span of its transcript, over the time from spawn to start or the whole run's elapsed time.

A subagent's interval is the observed span of its transcript.
It starts at the earliest timestamped record and ends at the latest, both ISO-8601 as the log wrote them.
Its duration is the gap between the two, in integer milliseconds.

The interval is not the time from spawn to start, which is scheduling.
It is not the whole run's elapsed time either.
It includes the thread's tool runs and any wait on its own subagents.

An interval is unavailable when either stamp is missing or unparseable, or the end precedes the start.
Its duration is then null, never zero, and the analysis output carries the reason.

The analysis output reports each subagent's interval, beside its identity and parent, as:

- `started_at`
- `ended_at`
- `duration_ms`

This record defines the interval only.
Aggregations over intervals are separate facts, decided where they are introduced.

#### Because

Extract an interval as exactly what the log observed, with named boundaries, and leave what is computed from intervals to the consumers that need it.
An absent or inverted reading is unknown, never zero.

#### Unless

Either stamp is missing or unparseable, or the end precedes the start.
The interval is then unavailable with a reason, and its duration is null.

## Consequences

### Pros

- `ms_between` returns None for an inverted span instead of zero, so every caller reports unknown rather than an instant.
- A legacy record without span fields reports an unavailable interval with its reason, so replay keeps working.
- Every interval keeps its endpoints, so any later aggregation can be computed from the output without rereading the logs.

### Cons

- None recorded.

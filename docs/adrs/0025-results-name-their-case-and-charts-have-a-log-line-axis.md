---
type: Architecture Decision
schemaVersion: 2
title: A result names the case that produced it, and the per-turn charts have a session-log-line axis
group: report
tags: [report, evidence]
status: accepted
accepted_on: 2026-08-23
last_changed_on: 2026-08-23
relates_to:
  - relation: extends
    target: ADR-0018
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0024
    note: the record's status line says "refines"
---

# ADR-0025: A result names the case that produced it, and the per-turn charts have a session-log-line axis

## Relates to

- Refines [0018](0018-fixtures-directory-and-metrics-history.md) and [0024](0024-context-window-metrics-injected-messages-and-design-tokens.md).

## Decision

### The lens

#### Given

A `SessionView` showed the harness, the model and the node id.
It did not show which suite file and case produced the run, which fixture it started from, or the prompt that was sent.
With one case per skill that was implicit.
With a second suite it is not.

The four per-turn charts answered "what happened on turn 3" but not "what was the state at line 27 of the log".
That is the question a reader has while scrolling the turn's records.

#### We prefer

A result that names its case and charts with a log-line axis, over an implicit case and charts by turn alone.

`RunResult.case` records:

- `suite` (the `eval_*.py` path relative to the rootdir)
- `name`
- `skill`
- `fixture`
- `prompt`

The plugin fills it after a run.
The replay command carries it forward from the previous result, since the log does not know it.
The history line carries these (not the prompt):

- `suite`
- `case`
- `skill`
- `fixture`

The index and `SessionMetaTable` carry all five, and `SessionTable` gains a `suite` column.

Every per-turn chart can be drawn against the session-log line instead of the turn (`ChartAxisToggle`).
A value holds from the line that measured it (the turn's first assistant record on Claude, its `token_count` on Codex) until the next measurement.
It is drawn as a step, and turn starts are marked.
The waterfall becomes a stacked step area of cumulative tokens by category; the output and tier bars sit at their measuring line.
Nothing is interpolated between measurements.

#### Because

Say which question produced the evidence, and draw a measurement where it was taken rather than where it would look smoother.

#### Unless

A harness's session log stops recording a measurement at a line of its own, so a value cannot be placed more finely than its turn.

## Consequences

### Pros

- The per-line charts are honest about granularity: a flat segment means "no new measurement", not "nothing happened".

### Cons

- Results written before this decision show "not recorded" for the suite until replayed, and replay can only carry what an earlier result stored.

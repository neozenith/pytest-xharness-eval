---
type: Architecture Decision
schemaVersion: 2
title: Fixtures live under evals/fixtures/, and every live cell appends to a metrics history
group: collection
tags: [collection, storage]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
relates_to:
  - relation: extends
    target: ADR-0004
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0016
    note: the record's status line says "refines"
  - relation: superseded_by
    target: ADR-0083
    note: the record's status line says "superseded in part by"
---

# ADR-0018: Fixtures live under evals/fixtures/, and every live cell appends to a metrics history

## Relates to

- Status note: revised the same day: `history.jsonl` lives under `captured/` and is not version-controlled.
- Refines [0004](0004-workspace-is-a-plain-copy.md) and [0016](0016-results-travel-on-the-test-report.md).
- Superseded in part by [0083](0083-suites-live-under-an-evals-root-and-a-skill-ships-whole.md): these live under `<evals root>/<skill>/`:
  - a suite
  - its `fixtures/`
  - its `goldens/`
  - its `treatments/`

## Decision

### The lens

#### Given

A fixture was addressed by a path relative to `evals/` and conventionally placed beside a `captured/` directory named for the case.
That tied seed trees to single cases, although several scenarios can start from one seed.
Per-run metrics existed only inside each git-ignored `.result.json`, so there was no history of a skill's evals over time.
The pre-run permutation summary added in 0015 was not needed and xdist's controller never printed it anyway.

#### We prefer

Shared named fixtures and an appended metrics history, over a seed tree per case and metrics kept only in each `.result.json`.

The layout under `<skill>/evals/` is:

```text
eval_<suite>.py            # eval_* functions
fixtures/<name>/           # seed workspaces; @evalcase(fixture="<name>")
captured/<case>/           # each run's session log and .result.json; git-ignored
history.jsonl              # one metrics line per live cell; committed
```

Each live cell appends one flat JSON record to `history.jsonl`:

- timestamp
- node
- harness
- model
- session id
- verdict
- turns
- tool calls (total and by name)
- the agent-reported duration
- the harness wall clock
- USD
- tokens by tier
- files written

The same record rides on `TestReport.user_properties`, with its scalars as individual `xharness_*` properties so `--junitxml` carries them.
It also feeds the verbose status word (`PASSED  $0.1261  573,213 tok  71.0s  12 turns  9 tools`).

The pre-run permutation summary is removed.
`--dist loadgroup` is an option, not a requirement: plain `-n N` is supported; `loadgroup` keeps one harness per worker.

#### Because

Seed data is a pool, evidence is keyed by what produced it, and the metrics worth keeping are the ones small enough to commit.

#### Unless

The detail is richer than one metrics line holds.
It is then derived from the history or from the captured results.

## Consequences

### Pros

- A dry run touches neither `captured/` nor `history.jsonl`.
- `history.jsonl` grows by one line per paid cell and is the committed record of a skill's eval history.
  Anything richer is derived from it or from the captured results.

### Cons

- None recorded.

---
type: Architecture Decision
schemaVersion: 2
title: A catalogued record kind per log line, and skill file coverage per run
group: accounting
tags: [accounting, grading]
status: accepted
accepted_on: 2026-08-22
last_changed_on: 2026-08-22
relates_to:
  - relation: extends
    target: ADR-0019
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0021
    note: the record's status line says "refines"
  - relation: extended_by
    target: ADR-0027
    note: the record's status line says "refined by"
---

# ADR-0022: A catalogued record kind per log line, and skill file coverage per run

## Relates to

- Refines [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md) and [0021](0021-metric-names-carry-unit-and-provenance.md).
  The detection rule is refined by [0027](0027-coverage-follows-the-shells-working-directory.md): shell commands are read at the working directory the shell actually had.

## Decision

### The lens

#### Given

The detailed view from 0021 rendered every raw session-log line as pretty JSON.
That proved to be the part of the report worth keeping.
The summaries beside it (tool calls, results, text, thinking) were re-renderings of the same lines with less information.
Raw JSON, though, gives no visual cue when the kind of information changes from one line to the next.
A 23k-character tool result, a five-token usage event and the user's prompt all look the same.

Separately, a skill is a tree of files an agent loads hierarchically.
The order is `SKILL.md`, then the resources it points at, then the scripts it is told to run.
Nothing measured which of those files a run actually touched.
Whether a skill's decision paths fork the way its author intended was unobservable.

#### We prefer

A catalogued kind for every log line and measured file coverage for every run, over uniform raw JSON and decision paths that nobody can observe.

**Record kinds.**
`records.py` is the catalogue.
`classify(harness, record)` maps a log line to a kind (`harness/type[/subtype]`).
33 kinds were seen in the 2026-08-22 census of 21 logs across claude 2.1.237-2.1.239 and codex 0.148-0.149.

Every kind has a category (prompt, assistant text, thinking, tool call, tool result, tool execution, file change, usage, harness context, harness meta, session meta, lifecycle).
Each category has one pill colour, chosen so white text passes WCAG AA on it.
An unseen shape classifies as `<harness>/unknown` rather than failing.
Every result carries `record_kinds`, a census of its log, so a new kind appearing after a CLI upgrade is visible in the next sweep.

The report mirrors the catalogue in JavaScript.
It has one component per kind that flips between its rendered view and the raw JSON, the pill coloured by category.
The turn detail is those components and nothing else.

**Skill coverage.**
`skillcov.py` catalogues the skill's files at collection time, so every cell of a sweep is measured against the same inventory:

- per file: path, kind, size, hash
- excluded: `evals/`, `node_modules/`, caches and dotfiles
- kinds:
  - `doc`
  - `script`
  - `test`
  - `asset`

After a run it walks the per-turn ledger:

- a tool call whose arguments contain `<skill>/<path>` loads that file
- a shell call that runs a script through an interpreter runs it
- a `Skill` tool invocation loads `SKILL.md`

The result carries `skill_coverage` with per-file `loaded` and `run` turns and the derived `not_loaded` and `not_run` sets.
The history line and the status word carry the counts.

#### Because

Colour the kind of information, not the information; and measure which paths were taken before arguing about which should have been.

#### Unless

A file is read through an alias the harness resolves itself, or a script is run by a wrapper that never names the path.
The raw records are then the evidence, until the detector is extended.

## Consequences

### Pros

- `not_run` excludes tests by construction.
- The census and the coverage are per run, so sweeps over several models can be diffed.
  A resource that one model loads and another never does is a decision fork worth a case of its own.

### Cons

- Detection is textual.
  A file read through an alias the harness resolves itself, or a script run by a wrapper that never names the path, is a miss.
  The raw records are beside the coverage table so such a miss can be seen and the detector extended.

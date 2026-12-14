---
type: Architecture Decision
schemaVersion: 2
title: remark-lint-slopstopper gates the authored records, four rules deferred to issue 33
description: The prose gate reads the authored markdown directly
tags: [docs]
status: accepted
accepted_on: 2026-12-14
enforced_in:
  - make adrs-prose
---

# ADR-0089: remark-lint-slopstopper gates the authored records, four rules deferred to issue 33

## Relates to

- Extends [0088](0088-records-are-authored-as-markdown.md)
- Supersedes [0085](superseded/0085-decision-records-pass-remark-lint-slopstopper.md)

## Decision

### The lens

#### Given

- Records are authored as markdown, so a lint finding points at the line to edit.
- `@jpeakai/remark-lint-slopstopper` checks markdown structure, prose and Mermaid diagrams in one pass.
- The records still fail four of its rules, and issue 33 tracks their fixes.

#### We prefer

Running the linter over every record as authored, with deferred rules switched off by name, over a weaker gate or an untracked exception.

- **`make adrs-prose` lints every record in CI**, current and superseded, with the linter pinned to an exact version.
- **Four rules stay disabled until issue 33 closes**, each named in the Makefile:
  - `sentence-one-per-line`
  - `paragraph-sentence-budget-exceeded`
  - `list-comma-code-run`
  - `list-comma-plain-run`
- **A finding is fixed in the record itself, in shape only.**
  Words may be reflowed, split, re-punctuated or turned into a list.
  Claims, numbers, dates, names, code spans, links and ADR references never change.
  Anything beyond shape is a new record.

#### Because

- One linter for every markdown surface holds a record to the standard of the other documentation.
- A rule disabled by name shows exactly how much weaker the gate is than the linter's default.

#### Unless

A rule's fix would change what an accepted record claims; then that rule stays off and a new record says why.

## Consequences

### Pros

- A finding is fixed where it is reported, with no rebuild.
- Removing four flags is all that is left once issue 33 fixes the findings.

### Cons

- The gate stays weaker than the linter's default until issue 33 closes.

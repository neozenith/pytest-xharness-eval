---
type: Architecture Decision
schemaVersion: 2
title: Decision records pass remark-lint-slopstopper, four rules deferred to issue 33
group: docs
tags: [docs]
status: accepted
accepted_on: 2026-12-09
last_changed_on: 2026-12-09
relates_to:
  - relation: supersedes
    target: ADR-0054
    note: the record's status line says "supersedes"
---

# 0085: Decision records pass remark-lint-slopstopper, four rules deferred to issue 33

Status: accepted, 2026-12-09.
Supersedes [0054](superseded/0054-decision-records-pass-the-prose-gates.md) (decision records pass the prose gates).
Its shape rule carries forward unchanged; only the gate's tool changes.
Enforced by `make adrs-prose` in CI.

## Context

ADR 0054 gated the generated records with `@jpeakai/prose-gates`.
Mermaid diagrams were checked with a separate contrast and complexity tool.
Both are now folded into `@jpeakai/remark-lint-slopstopper`.
It checks markdown structure, prose readability and Mermaid diagrams in one pass.

The records pass the prose gates today.
Run through slopstopper 0.4.0 with its default rules, they carry 441 findings across four rules.
The `sentence-one-per-line` rule has 274 findings.
The `paragraph-sentence-budget-exceeded` rule has 99.
The `list-comma-code-run` rule has 62, and `list-comma-plain-run` has 5.

## Decision

**Every generated record passes remark-lint-slopstopper.**
`make adrs-prose` regenerates the markdown and runs the linter, pinned to an exact version, over `docs/adrs/*.md`.
CI runs it beside `make adrs-check`, so a record that fails either gate fails the build.

**Four rules are disabled until issue 33 closes.**
Each is named in the Makefile with `--disable-rule`:

- `sentence-one-per-line`
- `paragraph-sentence-budget-exceeded`
- `list-comma-code-run`
- `list-comma-plain-run`

Issue 33 fixes their findings and removes the flags.

**The shape rule of ADR 0054 is unchanged.**
A finding is fixed in the `.yml` or in `docs/adrs/templates/`, never in the `.md`.
An accepted record's words may be reflowed, split, re-punctuated or turned into a list.
The claims, numbers, dates, names, code spans, links and ADR references never change.
Anything beyond shape is still a new record.

## Consequences

One tool now gates prose and diagrams across the repository.
The gate is weaker than slopstopper's default until issue 33 closes.
The four flags in the Makefile show exactly how much weaker.
The `.yml` remains the only place a finding is fixed.

## Lens

One linter for every markdown surface, so a record meets the standard the rest of the documentation meets.
A rule the records fail on adoption is switched off by name and tracked, never dropped quietly.

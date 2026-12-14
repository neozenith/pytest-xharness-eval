---
type: Architecture Decision
schemaVersion: 2
title: Decision records are authored as markdown, one file each, with no generated twin
description: Plain files layout for docs/adrs, checked by ADR Validate
tags: [docs]
status: accepted
accepted_on: 2026-12-14
enforced_in:
  - make adrs-check
---

# ADR-0088: Decision records are authored as markdown, one file each, with no generated twin

## Relates to

- Supersedes [0047](superseded/0047-adrs-are-authored-as-data-and-their-markdown-is-generated.md)

## Decision

### The lens

#### Given

- Every decision is read as markdown, by people on GitHub and by agents in the checkout.
- Nothing outside the renderer read the `.yml` records or the typed graph built from them.
- The `adr` skill's ADR Validate checks ids, relations, supersession and the index directly on markdown.

#### We prefer

One hand-authored `docs/adrs/NNNN-slug.md` per decision, over an authored data file with generated markdown beside it.

- **The record is the source of truth.**
  Its fields sit in the Markdown Frontmatter and its argument is the body.
- **Every record has the same shape, in this order:**
  - Given
  - We prefer
  - Because
  - Unless
  - Pros
  - Cons

  Records 0001 to 0087 were reshaped once, on the maintainer's instruction, with their original text moved and kept.
  Only the opening preference, the Unless and any Because a record lacked are new text.
- **A missing consequence stays missing.**
  A record with no recorded pro or con says so.
- **Relations are kept in both forms.**
  The `Relates to` section says it in words, and `relates_to` keeps the typed edge of records 0001 to 0087.
- **The title stays in an H1**, because inbound citations resolve against it.
- **The index is hand-maintained** at `docs/adrs/index.md`, and `make adrs-check` fails when it misses a current record.
- **New records follow `docs/adrs/TEMPLATE.md`** and start as proposed.
  Only the maintainer sets accepted.
- **A superseded record moves to `docs/adrs/superseded/`**, keeping its file name and id.

#### Because

- One file to edit means there is no generated copy to fall out of step, and no rebuild to forget.
- A maintained validator checks the structure, so this repository no longer owns a renderer, a schema and four templates.
- One shape lets a reader compare records clause by clause, and the Unless says when a decision has expired.
- The index carries only the title, domain and status, so it no longer restates each record's relations.

#### Unless

A tool outside `docs/adrs/` needs the records as data, and the Markdown Frontmatter cannot supply it.

## Consequences

### Pros

- A decision is one markdown edit and one index row.
- The structural gate is the same one the `adr` skill runs, pinned to a release.

### Cons

- The typed relation graph and its browsable viewer are gone.
- The closed list of domains is a convention in `docs/CONVENTIONS.md`, no longer a schema check.
- `make adrs-check` downloads the validator, so its first run needs the network.

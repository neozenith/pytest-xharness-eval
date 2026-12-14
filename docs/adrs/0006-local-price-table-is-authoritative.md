---
type: Architecture Decision
schemaVersion: 2
title: A local prices.toml is authoritative, with an optional upstream seed
group: pricing
tags: [pricing]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
relates_to:
  - relation: extended_by
    target: ADR-0050
    note: the record's status line says "refined by"
  - relation: extended_by
    target: ADR-0051
    note: the record's status line says "delivered by"
---

# ADR-0006: A local prices.toml is authoritative, with an optional upstream seed

## Relates to

- Status note: `--seed-prices` not yet built.
  The table is now bundled inside the package and layered with the consumer's optional `xharness_prices` file ([0014](0014-register-through-the-pytest11-entry-point.md)).
  The project-level override moved from a rootdir `prices.toml` into `xharness_prices` ini lines with [0030](0030-price-rows-live-in-the-pytest-config.md); the bundled table is unchanged.
- Refined by [0050](0050-prices-are-dated-records-in-usd-per-mtok-grouped-by-harness.md): the one table became dated `prices-YYYYMMDD.toml` records, grouped by harness, in USD per MTok.
  The upstream seed was built as `make prices` with [0051](0051-long-context-is-a-tier-priced-per-call-and-records-are-curated.md).

## Decision

### The lens

#### Given

Neither CLI's session log carries cost, and Codex reports none anywhere.
The LiteLLM feed was fetched and carries per-token input, output, cache-read, and cache-write rates for Anthropic models.
Its coverage of Codex's aliased model names (for example `gpt-5.6-sol`) is unconfirmed.

#### We prefer

A committed `prices.toml` as the single authority for rates, over reading prices from an upstream feed.

A committed `prices.toml` is the single authority for rates.
A `--seed-prices` command will populate and refresh rows from upstream.
It will never overwrite a row marked as a local override, and will report every model it could not match.

#### Because

Keep the price table owned, not generated.
An upstream is a convenience for filling it, never the thing the harness reads.

#### Unless

Both CLIs start recording cost in their session logs.

## Consequences

### Pros

- Claude rates can be refreshed from a real upstream; Codex aliases stay hand-entered.

### Cons

- Until the seed command exists, every row is maintained by hand, and absolute USD figures lag provider changes.
  Relative comparison across cells stays robust regardless.

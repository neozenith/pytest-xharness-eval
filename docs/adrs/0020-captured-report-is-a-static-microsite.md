---
type: Architecture Decision
schemaVersion: 2
title: "`captured/report.html` is a static microsite over the captured JSON"
group: report
tags: [report]
status: accepted
accepted_on: 2026-08-22
last_changed_on: 2026-08-22
relates_to:
  - relation: extends
    target: ADR-0018
    note: the record's status line says "refines"
---

# ADR-0020: `captured/report.html` is a static microsite over the captured JSON

## Relates to

- Refines [0018](0018-fixtures-directory-and-metrics-history.md).

## Decision

### The lens

#### Given

A sweep leaves `<skill>/evals/captured/` holding one `.result.json` and one session log per cell, plus `history.jsonl`.
Reading them meant a terminal and `jq`, and the per-call ledger introduced by [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md) is too wide for a status word.
The first token audit was built as a one-off page by hand; the shape it needed is the shape every sweep needs.

#### We prefer

A static page that fetches the captured JSON, over reading it with `jq` in a terminal or loading it into a database.

After every sweep that captured at least one cell, the plugin writes into each touched `captured/` directory:

- `index.json`: one summary row per captured cell.
  Each row holds:
  - case, harness, model, session
  - verdict and timestamp from `history.jsonl`
  - cost, baseline / context / billed tokens, turns, tool calls
  - the relative paths of its `.result.json` and log
- `report.html`: one static page that fetches `index.json`.
  It renders the sweep (cost and token charts, a sortable cell table).
  It drills into a cell's `.result.json` to show:
  - its reconciliation against the CLI's own aggregate
  - cost by tier
  - the per-call ledger with each call's tools, tool results, and text

The page is vanilla JavaScript with one pinned CDN chart library and no build step, in the manner of the richdocs skill.
Templated HTML plus relative-path JSON is a microsite.
It reads its theme from the OS, remembers a toggle in `localStorage`, and cache-busts every fetch.
It never embeds data: the JSON files beside it are the source, so re-running a cell and refreshing the page is the whole loop.

The template ships inside the package under `assets/` and is read with `importlib.resources`, the same way the bundled `prices.toml` is found.
It is the second and last bundled resource.

Because the page fetches relative paths it is served over HTTP, never opened from `file://`.
The terminal summary prints the page path and the one-line `python3 -m http.server` command that serves it.

#### Because

Evidence that is already JSON on disk needs a reader, not a database.
A static page over relative paths is the cheapest reader that survives the next run.

#### Unless

The evidence is no longer JSON on disk beside the page.

## Consequences

### Pros

- The plugin's runtime dependencies are still pytest and the standard library (ADR 0003); the chart library loads in the browser.

### Cons

- A dry run writes nothing under `captured/`, so no report appears for it.
- A result written before 0019 lists in the index with its totals and no ledger; the page says so rather than drawing an empty chart.

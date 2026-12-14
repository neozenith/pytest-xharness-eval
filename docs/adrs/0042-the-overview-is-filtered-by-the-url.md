---
type: Architecture Decision
schemaVersion: 2
title: The overview is filtered by the URL, and the summary aggregates the chart's own groups
group: report
tags: [report]
status: accepted
accepted_on: 2026-08-29
last_changed_on: 2026-08-29
relates_to:
  - relation: extends
    target: ADR-0020
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0021
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0028
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0031
    note: the record's status line says "refines"
  - relation: superseded_by
    target: ADR-0071
    note: the record's status line says "superseded by"
---

# ADR-0042: The overview is filtered by the URL, and the summary aggregates the chart's own groups

## Relates to

- Refines [0020](0020-captured-report-is-a-static-microsite.md) (the captured report is a static microsite) and [0021](0021-metric-names-carry-unit-and-provenance.md) (a metric name carries its unit and its source).
  It also refines [0028](0028-report-is-built-from-a-component-workspace.md) (the report page is built from a component workspace) and [0031](0031-plotly-tamagui-and-a-deeplink-permutation-matrix.md) (every state deeplinks, and a Playwright matrix sweeps them all).
  Nothing the Python side emits changes: no new JSON key, no ini key, no CLI option, no metric's value.
  Part 3, the summary's single arithmetic mean, is superseded by [0071](0071-a-cell-is-judged-by-its-important-metrics-over-its-samples.md): each metric is reduced by its own aggregates.

## Decision

### The lens

#### Given

The sweep grew to 24 sessions across 2 skills × 2 harnesses × 4 models, and both overview consumers stopped scaling with it.
`TokenAccumulationChart` draws 16 lines whose legend already overflows its card, and `SessionTable` is 24 rows of 18 columns.
There was no way to ask "just claude" or "just this skill".
There was no aggregate view at all.
Every comparison between two harnesses was done by eye, across 24 rows.

#### We prefer

Overview filters held in the URL and a summary of the chart's own groups, over an unfiltered overview compared by eye.

Three binding parts.

##### 1. The overview's filter state is URL state, like every other interactive state of this page

Three params on the overview route only:

- `skill`
- `harness`
- `model`

They are multi-select, because a reader compares two harnesses far more often than one.
So a facet serialises as a comma-separated list: **OR within a facet, AND across facets**.
An absent param means every value, which keeps these byte-identical to what they were:

- `?`
- `?sort=…`
- `?theme=dark`

A present-but-empty param still means every value, never none.
A value the data does not contain is kept in route state and matches nothing.
So a stale deeplink lands in a visible empty state rather than silently widening.

Changing a facet **replaces** the history entry rather than pushing one, because a filter refines the page you are already on.
It is the same rule the neighbouring `sort` control follows.
`OverviewFiltersClear` is the undo.
Per 0031 the params are enumerated in `lib/permutations.ts` in this same change, including one permutation (`overview--filter-none`) that deliberately selects zero sessions.

##### 2. `SweepOverview` owns the filtering; its children are presentational

The view derives the visible `Cell[]` once and passes it down.
These take the cells they are given and know nothing about facets:

- `TokenAccumulationChart`
- `SessionSummaryTable`
- `SessionTable`

The only concession is a shared `NO_MATCH` sentence all three print when handed nothing.
So a filtered-to-nothing overview says so three times in one voice instead of rendering three empty boxes.

`OverviewFilters` is the producer, not a consumer, so it alone reads and writes the route.
It derives its option lists from the whole sweep, never from the filtered subset.
So the control never moves under the reader's hand.
A value that would select nothing is dimmed rather than removed.

##### 3. `SessionSummaryTable` aggregates the chart's own groups, by mean

Its grouping key (skill × case × harness × model) is deliberately the same partition `accumulationGroups` draws with.
So one summary row is one line of the chart above it, and the two read as a pair.
Every aggregate is named `mean <field>` in full, per 0021: the name carries the operation as well as the unit.

Mean, not median, for three reasons:

- The chart beside it already draws a mean line with a min–max envelope, and a median row would disagree with the picture by construction.
- Cost and tokens are additive, so `mean × runs` is the group's total.
- A median over the group sizes this data produces (1–2) is either the single value or the mean of the two.

A missing value is skipped, never zero-filled, and an aggregate over nothing is null, never zero: a sparse column must read as sparse.
The pass rate's denominator is the runs that carry a verdict, so an ungraded run is never counted as a failure.

#### Because

**An interactive state that changes what the reader is looking at belongs in the URL, and a derived view names its own arithmetic.**
If two views of the same data sit on one page, they group it the same way, or they are not a pair.

#### Unless

The chart beside the summary stops drawing a mean line, so a mean row no longer agrees with the picture.

## Consequences

### Pros

- The three params join the deeplink matrix and the tiered sweep.
  `lib/facets.ts` and `lib/summary.ts` join `lib/series.ts` as pure, unit-tested derivations over `Cell[]`.
  `coverageShare` and the fixed-decimal formatter move into `lib/format.ts`, so the table and the summary compute one number from one place.
- Nothing the Python side emits changes.

### Cons

- None recorded.

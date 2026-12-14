---
type: Architecture Decision
schemaVersion: 2
title: A Kiro run is folded per metered request where its log meters requests
description: Each creditSplit step is one call, so Kiro tools are costed as the other harnesses' are
tags: [accounting, pricing]
status: accepted
accepted_on: 2026-12-14
enforced_in:
  - packages/xharness-analysis/src/xharness_analysis/dialect/kiro.py
---

# ADR-0090: A Kiro run is folded per metered request where its log meters requests

## Relates to

- Extends [0078](0078-a-credit-metered-harness-is-priced-from-its-metered-credits.md) (credits come from the log), whose per-turn fold stays for logs that meter only turns
- Extends [0073](0073-a-tool-call-is-timed-and-costed-as-issued-and-as-carried.md) (a tool is charged the call that issued it)

## Decision

### The lens

#### Given

- ADR 0078 folds one `Call` per prompt turn, because the Kiro logs it read metered nothing smaller.
- kiro-cli 3.10.2 writes a `creditSplit` record after every model request.
- The record holds running totals for the session's own requests, its subagents' requests and the CLI's helper requests.
- It names no request and no subagent.
- The first two totals sum to the turn's `usage_summary`.
- The helper total is outside that sum.

#### We prefer

Folding one `Call` per `creditSplit` step, over dividing a turn's credits evenly across its tools.

- A step of the session's own total bills the request logged before it.
- A step of the subagents' total bills the subagent that was running, request by request, in order.
- Credits the log ties to no one request are billed as a call that holds no tool.
  That covers subagents that ran together, a subagent that spawned its own, and a subagent whose steps and requests differ in number.
- A turn whose steps do not sum to its `usage_summary` stops the fold.
- A turn with no `creditSplit` record is still one `Call`.

#### Because

A tool's cost is the cost of the request that issued it, and that request's credits are now in the log.
An even split charges a cheap file read the price of an expensive first request.

#### Unless

A release names the request or the subagent on each step.
The steps then pair by that name instead of by order.

## Consequences

### Pros

- A tool's issuing cost means the same thing for Claude, Codex and Kiro.
- A Kiro subagent has a bill of its own.
- The run's total is unchanged, and is checked against Kiro's own figure.

### Cons

- A Kiro run's `turns` counts requests on a log that meters them and prompt turns on one that does not.
  Runs from before and after the upgrade do not compare on `turns`.
- The tools of subagents that ran together have no known cost.
- Helper credits are not billed to the run, because the turn's own figure leaves them out.

---
type: Architecture Decision
schemaVersion: 2
title: Subagent transcripts are captured evidence, and their tokens are billed
group: evidence
tags: [evidence, accounting]
status: accepted
accepted_on: 2026-08-28
last_changed_on: 2026-08-28
relates_to:
  - relation: extends
    target: ADR-0019
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0021
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0032
    note: the record's status line says "refines"
---

# ADR-0033: Subagent transcripts are captured evidence, and their tokens are billed

## Relates to

- Refines [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md) (the ledger), [0021](0021-metric-names-carry-unit-and-provenance.md) (nothing is truncated) and [0032](0032-all-run-output-consolidates-under-a-cache-dir.md) (the session directory layout).

## Decision

### The lens

#### Given

Skills that instruct the agent to parallelise (the discovery skill spawns research subagents) produce more than one transcript per session:

- Claude Code writes each spawned agent to `projects/<slug>/<session-id>/subagents/agent-<id>.jsonl`.
  Beside it sits an `agent-<id>.meta.json` sidecar carrying the agent type, the spawn description and the `toolUseId` of the Agent tool call that spawned it.
  The primary session log holds no sidechain records at all.
- Codex forks one rollout file per spawned thread under the same `CODEX_HOME`.
  Its `session_meta` carries `source.subagent.thread_spawn` (nickname, agent path, depth) and `forked_from_id` naming the primary.
  [0005](0005-private-codex-home-per-run.md) already made the private home the place they can all be found.
  `primary_rollout()` already tells them apart.

Before this decision those transcripts were dropped:

- The tokens the spawned threads spent were invisible to the ledger.
- The estimate under-billed the run (a discovery session's real bill was ~1.5–2x what the report said).
- The evidence contract (the verdict is tied to what the agent actually did) had a hole the size of every parallel thread.

#### We prefer

Capturing every subagent transcript and billing its tokens to the run, over dropping those transcripts and counting the primary thread alone.

- **Capture.**
  Every subagent transcript is copied into `<session dir>/subagents/` beside `log.jsonl` (Claude's `.meta.json` sidecars included).
  The runner passes Codex's forked rollouts explicitly; a captured session (and therefore replay) discovers them from the directory alone.
- **Normalise.**
  Each transcript folds through the same ledger machinery as the primary (`claude_ledger` / the Codex fold).
  `RunResult.subagents` lists one `Subagent` per thread: agent name, id, captured log path, its own `Call` ledger and `Usage`, and `parent_turn`.
  `parent_turn` is the primary turn that spawned it (matched by tool-use id on Claude, by spawn timestamp on Codex).
- **Bill.**
  A subagent's usage folds into the run's `usage`: `usage` is the whole bill, priced at the run's own rates, and `accumulative_billed_tokens` covers every thread.
  `turns` and `calls` stay the primary thread's own.
- **Render.**
  The report attributes each thread's bill to its spawning turn:
  - The token waterfall carries a `sub` category (its own design token).
  - The running cost line includes it.
  - The turn table shows a `SubagentBand` (each spawned thread's own per-call ledger) beneath the turn that spawned it.

#### Because

The verdict is tied to what the agent actually did, and that includes every parallel thread.
Leaving those threads out under-billed the run.

#### Unless

A harness reports per-thread models worth splitting.
What is then revisited is pricing a subagent at the primary run's rates.

## Consequences

### Pros

- A discovery-style session's estimate now matches what the provider will actually charge.
  Sweeps re-price historical runs on replay, so cached totals rise once and stay honest.
- Replay derives identical subagent ledgers from the captured directory, so the session directory remains the complete unit of evidence (0032).

### Cons

- A subagent is priced at the primary run's rates.
  If a harness ever spawns subagents on a *different* model, the estimate mis-prices those threads.
  The rates row a thread was priced with is `rates_applied`, so the drift is explainable.
  Revisit when a harness reports per-thread models worth splitting.

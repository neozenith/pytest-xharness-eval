---
type: Architecture Decision
schemaVersion: 2
title: A turn owns its tools' results, skills declare what is not decision surface, and captures replay without spend
group: evidence
tags: [evidence]
status: accepted
accepted_on: 2026-08-22
last_changed_on: 2026-08-22
relates_to:
  - relation: extends
    target: ADR-0019
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0022
    note: the record's status line says "refines"
  - relation: extended_by
    target: ADR-0026
    note: the record's status line says "refined by"
  - relation: extended_by
    target: ADR-0027
    note: the record's status line says "refined by"
---

# ADR-0023: A turn owns its tools' results, skills declare what is not decision surface, and captures replay without spend

## Relates to

- Refines [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md) and [0022](0022-record-kind-catalogue-and-skill-coverage.md).
  The skill-ignore decision is refined by [0026](0026-skill-ignore-lives-in-the-pytest-config.md): `.skillignore` is no longer read.
  Replay re-annotates coverage under [0027](0027-coverage-follows-the-shells-working-directory.md), which follows the shell's working directory.

## Decision

### The lens

#### Given

Three things surfaced from reading the first reports built on 0022.

The per-turn line ranges in a Claude session interleaved (turn 2: lines 12-18, 20, 22; turn 3: 19, 21, 23-29).
Claude Code writes each content block of a message as its own record.
It appends a tool's result record the moment that tool finishes.
So the results of a turn's early tools land between that turn's later blocks.
The ledger attributed every non-assistant record to the *next* call, which was a rule about file order, not about what happened.

The skill coverage table listed 56 files for a skill whose decision surface is a dozen.
Example galleries, lockfiles, linter configs and the skill's own unit tests were all "not loaded".
Which files matter is the skill author's call, and there was nowhere to say it.

Every report change so far was verified by re-running the paid matrix.
A captured cell, though, already holds everything a result is derived from: its session log and the CLI's envelope.

#### We prefer

Evidence attributed to the turn that caused it and replay from captured logs, over attribution by file order and re-running the paid matrix.

**Turn boundaries.**
A record belongs to the turn that caused it:

- a tool result belongs to the turn whose `tool_use` it answers (matched by `tool_use_id`)
- any other record belongs to the turn in progress
- records before the first call belong to the first call

Each turn's `records` is therefore one contiguous, monotonic line range.
`results_in` is unchanged: it still names the results that entered a call's context, which are the previous turn's results.
Codex rollouts already satisfy the rule (a call's items, then its outputs, then its `token_count`).

**Skill ignore.**
A skill may carry a `.skillignore` at its root and a project may set `xharness_skill_ignore` in its pytest config.
Both are gitignore-style globs:

- `**`
- `*`
- `?`
- `{a,b}`
- trailing `/` for a directory
- no-slash patterns match at any depth

Ignored files stay in the catalogue flagged `ignored` and are excluded from every coverage denominator and from `not_loaded` / `not_run`.
The hard exclusions of 0022 (`evals/`, `node_modules/`, caches, dotfiles) still apply first.

**Replay.**
`uv run -m pytest_xharness_eval.replay <captured dir>` rebuilds every `.result.json` from its log and stored envelope.
It also:

- re-prices with the current tables
- re-annotates coverage against the skill's current tree and ignore rules
- rewrites the matching `history.jsonl` lines (verdict, timestamps and wall clock kept; metrics recomputed)
- regenerates the report

It invokes no CLI.
A result whose log is missing is an error, not a skip.

The report's record cards show the kind pill, the log line number, the record's timestamp and its size in every header.
Each renders through one component library built bottom-up (values, blocks, tool payloads, messages, records).
So a command is a highlighted shell block whether it came from Claude's `Bash` tool or Codex's `exec` wrapper.
An edit is a diff, and a JSON payload is JSON.

#### Because

Attribute evidence by cause, not by position.
Let the owner of a surface declare its edges.
And never pay to recompute what is already on disk.

#### Unless

A result needs something that the captured session log and the stored envelope do not hold.

## Consequences

### Pros

- None recorded.

### Cons

- Old results are not rewritten by a sweep; run the replay once after upgrading to bring them onto the current schema.
- Replay re-prices with *today's* table.
  So a dated override (an introductory price) changes historical estimates when it is removed.
  `rates_applied` records which table each estimate used.
- `.skillignore` semantics are a subset of gitignore: no negation, no nested braces.

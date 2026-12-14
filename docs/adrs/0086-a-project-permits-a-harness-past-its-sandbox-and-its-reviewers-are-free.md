---
type: Architecture Decision
schemaVersion: 2
title: A project permits a harness past its sandbox, and its reviewers are free
group: harness
tags: [harness, accounting]
status: accepted
accepted_on: 2026-12-13
last_changed_on: 2026-12-13
relates_to:
  - target: ADR-0065
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0072
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0086: A project permits a harness past its sandbox, and its reviewers are free

## Relates to

- Status note: for issue #35.
- Extends [0065](0065-a-subagent-is-priced-at-its-own-models-rates.md) (which threads a run pays for) and [0072](0072-every-subagent-is-linked-to-its-spawn-or-the-fold-stops.md) (which threads a session may hold).

## Decision

### The lens

#### Given

A Codex cell runs `codex exec --sandbox workspace-write`, and nobody is there to answer an approval request.
Codex rejects each one, so a skill that needs the network fails its cell even when the agent does everything right.

Two probes on codex-cli 0.174.0 with `gpt-6-luna` each asked for one write outside the workspace.
An `allow` rule in the private `CODEX_HOME/rules/` let it through, under `--ignore-user-config` and in an untrusted workspace.
`--approve-for-me` let it through as well, and wrote a second rollout beside the primary.
That rollout is the reviewer: its source is `guardian`, its model is `codex-auto-review`, and no spawn record names it.
The fold took it for a subagent and stopped, so the flag alone would have failed every reviewed cell.

No provider publishes a rate for the reviewer model, and ADR 0007 forbids pricing an unknown model as zero.
The maintainer settled it: reviewer models are free in every harness.

#### We prefer

Letting a project permit a harness past its sandbox with the grant recorded, over failing a cell for an approval nobody can give.

**A project states permissions per harness.** `xharness_approval` names an approval mode and `xharness_rules` names a rules file, each as a `<harness>: <value>` line.
A harness declares the modes and the file suffix it takes.
A value it does not take stops the session, and is never dropped.

**A bad rules file stops before any spend.** A missing file is refused when the session starts.
Its content is checked at collection by the harness's own parser, `codex execpolicy check`, which makes no model call.
Only a sweep with a cell on that harness needs its CLI installed.

**Every record names what was permitted.** The result, the metrics record and the report row carry the approval mode.
They also carry each rules file as its name and a digest of its contents.
A replay carries the stored values forward, as it does the effort.

**A reviewer is recorded, and never billed.** It is a `Reviewer` on the result, not a subagent.
Its usage stays outside the run's usage, so no price is looked up and no total moves.
This is not a zero rate for an unknown model: an unpriced agent or subagent still stops pricing.
A reviewer of a thread the session does not hold stops the fold, as an unlinked subagent does.

#### Because

An eval should measure the skill, not the sandbox, so let a project grant what normal use would grant.
Record what was granted on every run, because a result is only comparable with one that ran under the same permissions.

#### Unless

A provider starts to charge for reviews. A new record must then bring reviewers into the bill.

## Consequences

### Pros

- A cell can pass where its sandbox used to fail it, and the report says under which permissions it did.

### Cons

- An `allow` rule runs matching commands outside the sandbox, with the developer's own access, and the README warns of it.
- Permissions are a project setting, not a matrix axis.
  Samples of one cell taken before and after a change are still pooled, and only each session's own page tells them apart.
- If a provider starts to charge for reviews, a new record must bring reviewers into the bill.
  Their usage is already stored, so a replay could price the old runs.

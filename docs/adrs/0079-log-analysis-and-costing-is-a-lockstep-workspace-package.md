---
type: Architecture Decision
schemaVersion: 2
title: Log analysis and costing is a workspace package released in lockstep with the plugin
group: packaging
tags: [packaging, architecture]
status: accepted
accepted_on: 2026-11-30
last_changed_on: 2026-11-30
relates_to:
  - target: ADR-0003
    relation: supersedes
    note: the record's status line says "supersedes"
  - target: ADR-0017
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0034
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0039
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0079: Log analysis and costing is a workspace package released in lockstep with the plugin

## Relates to

- Status note: for issue #20.
- Supersedes [0003](superseded/0003-runresult-is-a-stdlib-dataclass.md) (its stdlib dataclass stands; its dependency rule is restated here).
- Extends [0017](0017-distributed-through-pypi-with-trusted-publishing.md) (the release), [0034](0034-a-harness-is-a-class-and-the-registry-is-the-only-dispatch.md) (the harness class) and [0039](0039-the-package-listing-is-the-architecture.md) (the layers).

## Decision

### The lens

#### Given

Analysing a captured session today means installing a pytest plugin.
Folding a session log, linking its subagents and pricing its calls never touch pytest.
None of `harness/` or `derive/` imports it.
They are reachable only through the plugin's distribution, which pulls pytest in.

Issue #20 asks for that analysis to stand alone, with its own package metadata, and for the plugin to consume it.
The maintainer also wants it as a CLI for the Claude, Codex and Kiro sessions already on a computer.
That includes sessions no eval spawned, and logs copied from another machine.

Two couplings cross the line today.
A `Harness` class holds both the paid spawn and the free fold.
`RunResult` names the plugin's `EvalCase` and `Scenario` to build its case reference.

#### We prefer

A workspace package for log analysis and costing, released in lockstep with the plugin, over leaving it inside the plugin or releasing the two independently.

The analysis subsystem is a uv workspace member at `packages/xharness-analysis/`, distributed as `xharness-analysis` and imported as `xharness_analysis`.
It owns what is computed from a captured session and never spends:

- the run record:
  - `RunResult`
  - `Usage`
  - `Call`
  - `ToolCall`
  - `Subagent`
  - the clock;
- each CLI's dialect: its `SessionLog` fold, record classifier, shell and skill vocabulary, spawn reader and subagent finder;
- the folding toolkit, the spawn linker and the record-kind catalogue;
- the shape of one captured session directory;
- costing: dated price records, the model catalogue, the feed conversion, tool cost and skill coverage;
- native discovery: where each CLI writes its own sessions on a machine, and how to fold one the plugin never captured;
- an engine of detectors, each computing deterministic facts from one folded session;
- a console script, `xharness-analysis`, its project-local CLI.

A native session lacks what a capture records beside the log, such as Claude's stdout envelope or Codex's exit code.
Its dialect reads what the log itself states, and every side-channel field it cannot read is reported unavailable, never filled with a default.

The CLI runs as `uv run xharness-analysis` inside this repository, and as `uvx xharness-analysis` on any machine.
It takes a path: a captured session, a cache root, a native log, or a CLI's home directory.
Logs copied from another computer analyse the same way as local ones.

The plugin keeps everything that spawns a CLI or needs pytest.
That is:

- invocation
- effort rungs
- the paid `run`
- collection
- grading
- the cache root
- emitted documents
- the report

A `Harness` keeps its name and holds its dialect.
Its paid half stays in the plugin, and the registry still dispatches on the name alone.
The case reference becomes plain data on the record; the plugin builds it from its case and scenario.

Both packages release together at one version.
The plugin pins `xharness-analysis==<its own version>`, and one `vX.Y.Z` release builds and publishes both wheels.

`RunResult` remains a stdlib dataclass serialised to JSON, as 0003 decided.
Neither package takes a third-party runtime dependency.
The analysis package depends on the standard library alone; the plugin depends on pytest and on its lockstep sibling.

#### Because

Given one coherent library whose analysis subsystem is now defined clearly enough to carve out, prefer one version for both packages over independent releases.
We are not yet taking on the complexity of a second library.
That holds until the analysis package gains a consumer that needs it to move at its own pace; a new record then versions it separately.

#### Unless

The analysis package gains a consumer that needs it to move at its own pace.
A new record then versions it separately.

## Consequences

### Pros

- A captured session can be folded and priced with `xharness-analysis` installed and pytest absent.
- Live processing and replay run the same code, so their results stay consistent.
- `result.json` has one compatibility promise, carried by the shared version, so it needs no schema version of its own.
- The analysis package's tests live beside it and run in `make test` with the plugin's.
- The ruff `TID251` layering keeps its rules, and the analysis package may import nothing from the plugin.

### Cons

- A fix in either package releases both.

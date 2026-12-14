---
type: Architecture Decision
schemaVersion: 2
title: One distribution carries the plugin and its analysis module
group: packaging
tags: [packaging, architecture]
status: accepted
accepted_on: 2026-12-13
last_changed_on: 2026-12-13
relates_to:
  - target: ADR-0079
    relation: extends
    note: the record's status line says "extends"
  - target: ADR-0017
    relation: extends
    note: the record's status line says "extends"
---

# ADR-0087: One distribution carries the plugin and its analysis module

## Relates to

- Extends [0079](0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) (its package boundary and shared version stand).
  Its rules on publishing both wheels and pinning the sibling are replaced here.
- Extends [0017](0017-distributed-through-pypi-with-trusted-publishing.md) (the release).

## Decision

### The lens

#### Given

ADR 0079 split session-log analysis into a workspace package, and had each release publish two wheels.
The plugin pinned `xharness-analysis` at its own version.
No release has shipped that way, and `xharness-analysis` is not registered on PyPI.
The maintainer decided it will not be published, and that only the plugin is released.
A plugin that pins a distribution nobody can download cannot be installed.

#### We prefer

One published wheel that carries the plugin and its analysis module, over a second published wheel that the plugin pins.

The `pytest-xharness-eval` wheel carries two import packages, `pytest_xharness_eval` and `xharness_analysis`.
Its only runtime dependency is pytest.
It also installs the `xharness-analysis` command, which runs elsewhere as `uvx --from pytest-xharness-eval xharness-analysis`.

A release builds and publishes that one wheel.
The workspace member carries the `Private :: Do Not Upload` classifier, so PyPI refuses it if it is ever uploaded by mistake.

The plugin builds with `hatchling`, because `uv_build` takes every module from one source root and these two have different roots.
That is a build-time requirement only.

The source boundary of ADR 0079 stands.
The analysis package keeps its folder, its tests, its coverage gate and the lint rule that stops it importing the plugin or pytest.
Both packages still share one version.

#### Because

Publish one name until a consumer needs the second on its own.
A boundary in the source tree does not need a boundary on PyPI.

#### Unless

A consumer needs the analysis package on its own.
A new record then publishes it, and removes the module from the plugin's wheel in the same release.

## Consequences

### Pros

- Code inside `xharness_analysis` still runs without importing pytest.

### Cons

- Analysing a session on another machine installs pytest as well, which ADR 0079 set out to avoid.
- Publishing the analysis package later needs a new record, and must remove the module from the plugin's wheel in the same release.
  Two distributions that both install `xharness_analysis` would overwrite each other's files.

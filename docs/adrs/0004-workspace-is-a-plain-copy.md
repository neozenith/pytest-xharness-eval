---
type: Architecture Decision
schemaVersion: 2
title: A workspace is a plain copy of the fixture tree, with no git context
group: collection
tags: [collection]
status: accepted
accepted_on: 2026-08-20
last_changed_on: 2026-08-20
---

# ADR-0004: A workspace is a plain copy of the fixture tree, with no git context

## Relates to

- The project `tmp/` location is now the `xharness_workdir` ini key, default `tmp/evals` ([0014](0014-register-through-the-pytest11-entry-point.md)).

## Decision

### The lens

#### Given

Several skills a consuming project may want to evaluate reason about diffs and history.
Giving every workspace a git repository costs setup time and forces fixtures to be committed subtrees.
The user ruled git-dependent skills out of scope for this iteration.

#### We prefer

A plain copy of the fixture tree for each cell, over a workspace with its own git repository or worktree.

Each cell's workspace is `shutil.copytree` of the fixture into the project `tmp/`, discarded and rebuilt per cell.
No `git init`, no worktree.
A case that needs git must fail loudly rather than run in a git-less workspace and report a score.

#### Because

Do not give a workspace capabilities no in-scope skill reads; add them at the workspace seam when a skill that needs them enters scope.

#### Unless

A skill that needs git enters scope. The git strategy is then added at the workspace seam.

## Consequences

### Pros

- Materialisation is fast and trivially resettable, and keeps run artefacts under the project's `tmp/`.
- The `workspace` fixture is the seam where a git strategy is added later, without a rewrite.

### Cons

- Code-review, change-walkthrough, refactoring and similar diff-reading skills cannot be evaluated yet.

---
type: Architecture Decision
schemaVersion: 2
title: Suites live under an evals root, and a skill folder ships whole
group: collection
tags: [collection, packaging]
status: accepted
accepted_on: 2026-12-06
last_changed_on: 2026-12-06
relates_to:
  - target: ADR-0008
    relation: supersedes
    note: the record's status line says "supersedes in part"
  - target: ADR-0018
    relation: supersedes
    note: the record's status line says "supersedes in part"
  - target: ADR-0032
    relation: supersedes
    note: the record's status line says "supersedes in part"
  - target: ADR-0040
    relation: see_also
    note: the record's status line says it removes the module 0040 kept deletable
---

# ADR-0083: Suites live under an evals root, and a skill folder ships whole

## Relates to

- Supersedes in part [0008](0008-evals-are-eval-prefixed-modules.md) (the collected path shape), [0018](0018-fixtures-directory-and-metrics-history.md) (the layout under `<skill>/evals/`) and [0032](0032-all-run-output-consolidates-under-a-cache-dir.md) (the legacy capture migration).
  Removes the transitional `runtime/legacy.py` that [0040](0040-the-plugin-is-a-hook-manifest.md) kept deletable in one file.

## Decision

### The lens

#### Given

Until now a suite lived inside the skill it graded, at `<skills root>/<skill>/evals/eval_<suite>.py`, beside its:

- `fixtures/`
- `goldens/`
- `treatments/`

The `xharness_skills_dir` ini key did two jobs: it named where suites were collected from, and where the skill under test was installed from.

A skill folder is the thing a consumer publishes.
Every consumer that ships skills therefore had to filter `evals/` back out of each one.
The plugin filtered it in three places of its own: the copy into each CLI, the coverage catalogue and the version digest.
A skill installed straight from its folder carried its own answer key.
Both example projects already faked a separate tree, by pointing `xharness_skills_dir` at an `evals/` folder and nesting a second `evals/` inside it.

#### We prefer

Suites under their own evals root beside a skill folder that ships whole, over suites inside the skill that every copy must filter out.

Suites live under an evals root, named by the new ini key `xharness_evals_dir`, default `evals`.
A suite is an `eval_*.py` file directly inside `<evals root>/<subject>/`, with these beside it:

- its `fixtures/`
- its `goldens/`
- its `treatments/`

The skill under test is installed from `<skills root>/<skill>/`, and `xharness_skills_dir` names that root alone.
Both roots are ini keys, so either can move without the other.

This is a hard switch to one layout.
A suite at the old `<skills root>/<skill>/evals/` path is not collected, not searched by replay or analysis, and not reported.
No fallback, migration or warning exists for the old layout.

An evals root at or inside the skills root is a usage error at configure time.
Its suites would otherwise ship with the skill.

A skill folder is copied, catalogued and versioned whole.
The `evals/` and `captured/` exclusions are removed from the skill copy, the coverage catalogue and the version digest.

The pre-0032 legacy capture migration is removed with replay's migration mode.
A scenario's subject is the name of its suite's directory under the evals root.

#### Because

Keep the thing that ships and the exam that grades it in separate trees, so nothing has to be filtered out of either.
Support one layout, and let a file outside it simply not exist to the tool.

#### Unless

A skill folder stops being the thing a consumer publishes and installs, so a suite inside it would never ship with the skill.

## Consequences

### Pros

- `pytest evals` runs every suite in the project, and `pytest skills` collects none.

### Cons

- A consuming repository moves each `skills/<skill>/evals/` tree to `evals/<skill>/` before upgrading.
- The breaking change ships in a minor release, since the project is pre-1.0.
- A suite is keyed by its path relative to the project root, so a moved suite has a new key.
  Scenario stores and analyzer history keyed by the old path no longer match, and no migration rewrites them.
  A replay rewrites each result against the suite's new path.
- A consumer that has not moved its suites collects nothing from them, and their files ship into every cell and count towards skill coverage.

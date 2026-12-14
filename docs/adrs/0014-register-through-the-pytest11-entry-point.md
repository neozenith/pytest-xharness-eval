---
type: Architecture Decision
schemaVersion: 2
title: Register through the pytest11 entry point of an extracted package
group: packaging
tags: [packaging]
status: accepted
accepted_on: 2026-08-21
last_changed_on: 2026-08-21
relates_to:
  - relation: supersedes
    target: ADR-0009
    note: the record's status line says "supersedes"
  - relation: extended_by
    target: ADR-0017
    note: the record's status line says "refined by"
  - relation: extended_by
    target: ADR-0026
    note: the record's status line says "refined by"
---

# ADR-0014: Register through the pytest11 entry point of an extracted package

## Relates to

- Supersedes [0009](superseded/0009-register-via-rootdir-conftest.md).
- Refined by [0017](0017-distributed-through-pypi-with-trusted-publishing.md): distribution moved from an editable path dependency to PyPI.
- Also refined by [0026](0026-skill-ignore-lives-in-the-pytest-config.md): the per-skill `.skillignore`, the one location read outside the ini keys, is gone.

## Decision

### The lens

#### Given

The harness began as an uninstalled package inside the repository whose skills it evaluated, registered by a rootdir `conftest.py` (ADR 0009).
That made the plugin and the evals it runs one undifferentiated change set.
It also tied three paths to `__file__`:

- the skills root found by walking up the tree
- the `tmp/evals` work directory
- the `report.json` path inside the package

The brief always named extraction as the end state; the trigger was wanting to review plugin changes apart from eval changes.

#### We prefer

A separate distribution registered through the `pytest11` entry point, over a package inside the evaluated repository registered by a rootdir `conftest.py`.

The plugin is its own distribution, `pytest-xharness-eval`, with the module `pytest_xharness_eval`.
Its `pyproject.toml` declares `[project.entry-points.pytest11] xharness_eval = "pytest_xharness_eval.plugin"`, and installing the package is the whole registration.
During development the consuming repository installs it as an editable path dependency.

Every location the plugin needs is an ini key resolved against pytest's `rootpath`:

- `xharness_skills_dir` (default `skills`)
- `xharness_workdir` (default `tmp/evals`)
- `xharness_prices` (default `prices.toml`, optional, layered over the bundled table)

The single `__file__`-relative path that remains is the bundled `prices.toml`.

#### Because

When a plugin leaves its birthplace, every path it derived from `__file__` becomes a rootdir-relative option, and the registration becomes the entry point.

#### Unless

The path is the bundled `prices.toml`, the one location still found from `__file__`.

## Consequences

### Pros

- Consumers carry no `conftest.py` or `pytest.ini` for the plugin.
- The report header names the resolved skills root and marks it missing when it is not there.
- The plugin's own test suite runs through `pytester` as real nested sessions.
- The functions that spawn a CLI are excluded from coverage with a stated reason rather than faked, which keeps ADR 0002 intact inside the package.

### Cons

- They do need a config file at the repository root (an empty `[tool.pytest.ini_options]` suffices).
  That makes the rootdir the repository and not the common ancestor of the arguments.

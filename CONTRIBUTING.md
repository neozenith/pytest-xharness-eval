# Contributing

How to set up, build, test, and get a change accepted.

## Getting set up

Everything runs from the repository root through `make`. Use `uv`; never `pip install`
and never invoke `python` directly.

Developer contributors install the agent skills `apm.yml` pins, so every harness works
with the same review, docs and decision-record skills:

```sh
apm install
```

It deploys them to `.agents/skills/` (Codex) and `.claude/skills/` (Claude Code), both
git-ignored; `apm.lock.yaml` pins the commits and is checked in.

## Commands

```sh
make format   # ruff format + isort
make check    # repository-wide ruff check + isort --check-only + mypy --strict
make test     # make check, price sync, both packages' suites (no mocks), coverage badge refresh
make build    # make test, then the wheel into dist/
make prices-check # check whether a pricing PR is needed, without writing records
```

Pricing updates start with `make prices-check` (ADR 0070).
It prints `pricing PR needed: yes` or `no`, with the rate changes that justify the answer.
An undecided release reports `catalogue decision required`, names the models, and stops with an error.
Resolve those decisions in `models.toml`, then run `make prices` and `make test` before raising a PR.
The check never creates a PR or issue, and pricing has no GitHub Action.

The functions that spawn a CLI are excluded from coverage with a stated reason rather
than faked: `harness.base.spawn`, each harness's `run` and its `run_claude`, `run_codex`
or `run_kiro`, `plugin.cell.CellRun.invoke` and `execute`, and
`plugin.collect.EvalItem._run_live`. They are exercised by the paid evals in a
consuming repository. Two free Codex steps are excluded as well, because one needs the real
CLI and the other real credentials: `CodexHarness._parse_rules` and `_seed_home`. Never widen a pragma past the call that spends (ADR 0002,
ADR 0040).

Publishing happens from GitHub Releases via `.github/workflows/publish.yml` (PyPI
trusted publishing).

## The report page

`report/report.html` is built from `report-ui/`, a bun workspace (Vite, React,
TypeScript, Tamagui, Plotly, Vitest, Playwright) that emits one
self-contained HTML file (ADR 0028, ADR 0031). bun is needed only to change the
page; the plugin ships the built file.

```sh
make ui-dev CAPTURED=path/to/.xharness_eval_cache      # hot reload against real cached data
make ui-check                                          # tsc + eslint + prettier
make ui-test                                           # vitest unit tests (jsdom)
make ui-ct                                             # Playwright component tests (real Chromium, no capture needed)
make ui-e2e CAPTURED=path/to/.xharness_eval_cache TIER=small  # Playwright permutation sweep
make ui-smoke CAPTURED=path/to/.xharness_eval_cache    # build, populate inline, boot over file://
make ui-promote                                        # ship the build as assets/report.html (CI checks it is current)
```

## Decision records

Design questions are usually already answered. Check
[docs/adrs/README.md](docs/adrs/README.md) before opening one, and record a new binding
decision as a new record rather than editing an accepted one.

Each record is one markdown file, `docs/adrs/NNNN-slug.md`, copied from
[docs/adrs/TEMPLATE.md](docs/adrs/TEMPLATE.md) with a row added to the index (ADR 0088).
A new record starts as proposed, and only the maintainer accepts it.
Run `make adrs-check` and `make adrs-prose` after a change; CI runs both.

## Keep each pull request reviewable

- Aim for under 1000 changed lines and under 20 changed files per pull request.
- When planned work would exceed either limit, split it into a parent issue with sub-issues.
- When a branch grows past either limit, ask whether to split or continue; continuing is the maintainer's call.
- Deliver the sub-issues one pull request at a time, each passing the full gate on its own.

## Naming

Follow [TICKETING.md](TICKETING.md) for issue categories, GitHub identity, branch and PR names, worktrees, and cleanup.

Use the canonical terms in [GLOSSARY.md](GLOSSARY.md) for identifiers, documentation and
conversation. When a new domain term enters the code, add it to the glossary in the same
change.

## Releasing

Bump all four version declarations together (ADR 0079):

- `version` in `pyproject.toml`
- `version` in `packages/xharness-analysis/pyproject.toml`
- `__version__` in `src/pytest_xharness_eval/__init__.py`
- `__version__` in `packages/xharness-analysis/src/xharness_analysis/__init__.py`

Run `make test`, then publish a GitHub Release tagged `vX.Y.Z`.
`.github/workflows/publish.yml` does the rest (ADR 0017).

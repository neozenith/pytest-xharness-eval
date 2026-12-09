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
make test     # pytester-based suite, no mocks, coverage badge refresh
make build    # wheel into dist/
make prices-check # check whether a pricing PR is needed, without writing records
```

Pricing updates start with `make prices-check` (ADR 0070).
It prints `pricing PR needed: yes` or `no`, with the rate changes that justify the answer.
An undecided release reports `catalogue decision required`, names the models, and stops with an error.
Resolve those decisions in `models.toml`, then run `make prices` and `make test` before raising a PR.
The check never creates a PR or issue, and pricing has no GitHub Action.

The functions that spawn a CLI are excluded from coverage with a stated reason rather
than faked: `harness.base.spawn`, `harness.claude.run_claude`,
`harness.codex.run_codex`, `plugin.cell.CellRun.invoke` and
`plugin.collect.EvalItem._run_live`. They are exercised by the paid evals in a
consuming repository. Never widen a pragma past the call that spends (ADR 0002,
ADR 0040).

Publishing happens from GitHub Releases via `.github/workflows/publish.yml` (PyPI
trusted publishing).

## The report page

`report/report.html` is built from `report-ui/`, a bun workspace (Vite, React,
TypeScript, Tamagui, Plotly, Tailwind, Vitest, Playwright) that emits one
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
[docs/adrs/index.md](docs/adrs/index.md) before opening one, and record a new binding
decision as a new record rather than editing an accepted one.

Records are authored as `docs/adrs/NNNN-slug.yml`; every `.md` beside them is generated
by `make adrs` (ADR 0047). Edit the YAML.

## Naming

Follow [TICKETING.md](TICKETING.md) for issue categories, GitHub identity, branch and PR names, worktrees, and cleanup.

Use the canonical terms in [GLOSSARY.md](GLOSSARY.md) for identifiers, documentation and
conversation. When a new domain term enters the code, add it to the glossary in the same
change.

## Releasing

Bump `version` in `pyproject.toml` and `__version__` in
`src/pytest_xharness_eval/__init__.py` together, run `make test`, then publish a GitHub
Release tagged `vX.Y.Z`. `.github/workflows/publish.yml` does the rest (ADR 0017).

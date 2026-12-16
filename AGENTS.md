# AGENTS.md: operating instructions for pytest-xharness-eval

This repository is a pytest plugin that drives paid agent CLIs.
Read this file first.
Check existing decisions before asking a design question: most are already settled in [docs/adrs/README.md](docs/adrs/README.md).
A new binding decision is recorded there as a new ADR, never as a rewrite of an old one.
Write it as `proposed`; only the maintainer accepts a record.

[docs/CONVENTIONS.md](docs/CONVENTIONS.md) says how this repository organises its documentation:

- where a doc belongs
- how an ADR is authored
- what each file's charter is

Consult it before creating, moving or renaming any document.

Follow [TICKETING.md](TICKETING.md) for:

- GitHub identity
- issues
- branches
- PRs
- worktrees
- cleanup

## Commands

Run everything from the repository root.

| Task | Command | Cost |
|------|---------|------|
| Format | `make format` | free |
| Lint and type-check (`ruff`, `isort`, `mypy --strict`) | `make check` | free |
| Run the plugin's and the analysis package's tests, each with its own coverage gate (first runs `make prices-sync`, which curates a price snapshot only when `models.toml` lists an unpriced model, and otherwise exits offline) | `make test` | free |
| Build a wheel | `make build` | free |
| Check the decision records: the surface passes the pinned ADR Validate, and every record passes the pinned `remark-lint-slopstopper` (ADR 0088, ADR 0089) | `make adrs-check`, `make adrs-prose` | free |
| Check `AGENTS.md` and `TICKETING.md` with the same pinned `remark-lint-slopstopper` | `make guides-prose` | free |
| Check the glossary's Mermaid term map for contrast in both themes and for complexity | `make glossary-diagram` | free |
| Build the documentation site strictly, serve it, or lint its pages (`docs-site/`, ADR 0091) | `make site`, `make site-serve`, `make site-prose` | free |
| Curate a new dated price record from LiteLLM's feed (first-party rows of the watched families; writes only on a change; `ARGS="--dry-run"` stages under `tmp/curate-prices/`; stops on a release `models.toml` has not decided, naming it, ADR 0067) | `make prices` | free |
| Detect whether a pricing PR is needed, without staging or writing records; an undecided release asks for a catalogue decision (ADR 0070) | `make prices-check` | free |
| Work on the report page (`report-ui/`, ADR 0028, ADR 0031) | `make ui-dev CAPTURED=<project>/.xharness_eval_cache`, then `make ui-check`, `make ui-test`, `make ui-ct` (Playwright Component Testing: each component mounted alone in Chromium from `report-ui/ct/fixtures.ts`, no capture needed), `make ui-e2e CAPTURED=… TIER=small|medium|large` (Playwright permutation sweep; `small` is the inner loop, `large` the full matrix), `make ui-smoke CAPTURED=…`, and `make ui-promote` to ship the build (CI fails if the asset is stale) | free |
| Release to PyPI | bump `version` and `__version__` together in both packages, `make test`, then publish a GitHub Release tagged `vX.Y.Z`; `publish.yml` does the rest (ADR 0017) | free |

In a consuming repository with the plugin installed:

| Task | Command | Cost |
|------|---------|------|
| List cells without running | `pytest --collect-only -q evals/<skill>` | free |
| Preview cells and validate pricing | `pytest evals/<skill> --dry-run` | free |
| Run one skill's evals, or all | `pytest evals/<skill> -v`, `pytest evals -v` | paid |
| Run cells in parallel | `pytest evals -v -n 4`; add `--dist loadgroup` to keep each harness serial | paid |
| Run one harness, model, effort or treatment only | `pytest evals/<skill> --harness codex`, `--model opus`, `--effort max`, `--treatment control`, `-k "opus or sol"` | paid |
| Sample every cell N times in one sweep, for an analyzer comparison that can decide | `pytest evals/<skill> --xharness-repeat 5` | paid |
| Re-ask every suite's analyzers over the cache (exit 1 on a failed one; ADR 0075) | `uv run -m pytest_xharness_eval.analysis .xharness_eval_cache [--suite <eval_x.py>] [--seed N]` | free |
| Read the last report | `cat .xharness_eval_cache/report/report.json` | free |
| Rebuild results, history and `report.html` from captured logs after a plugin change | `uv run -m pytest_xharness_eval.replay .xharness_eval_cache` | free |

Suites live under `evals/<skill>/`, never inside a skill folder (ADR 0083).
Never `pytest skills` from the root: it collects every skill's `scripts/` unit tests instead of any eval.

Never use `pip install` or invoke `python` directly; use `uv`.

## Layout by purpose

The source is two packages in one uv workspace, at one version (ADR 0079), released as the plugin's one wheel, which bundles both (ADR 0087).
`packages/xharness-analysis/src/xharness_analysis/` is everything computed from a session log without spending:

- **The run record:**
  - `runresult.py`
  - `clock.py`
  - `catalogue.py`
- **Each CLI's `dialect/`:**
  - the folds
  - `normalise.py`
  - the spawn linker `threads.py`
  - the record-kind catalogue `records.py`
  - `base.py`, with the `Dialect` contract, its registry and `Shells`
- **The captured-session shape:** `capture.py`.
- **`derive/`:**
  - pricing
  - the catalogue reader
  - the feed
  - tool cost
  - skill coverage
  - ignore rules
  - the bundled `prices/` records

It imports nothing but the standard library and itself.
A ruff `TID251` rule in its own `pyproject.toml` fails the build on a plugin or pytest import.
Its tests mirror it under `packages/xharness-analysis/tests/`.

The plugin lives under `src/pytest_xharness_eval/`, and the listing is the architecture (ADR 0039, ADR 0075).
The entry-point modules sit at the root because importlib resolves them by name:

- **`plugin/`:** the `pytest11` entry point, a package whose `__init__` is the hook manifest (ADR 0040).
- **The `python -m` modules:** `replay.py`, `promote.py` (ADR 0074) and `analysis.py` (ADR 0075).

The layers each run is pushed through are folders beneath them.
Each depends only on the ones above it in this list:

| Layer | What lives there |
|-------|------------------|
| `model/` | the nouns: `case.py`, `output.py`, `suite.py`, `matrix.py`, `verdict.py`, `effort.py`, `treatment.py`, `metrics.py`, `layout.py`, `workspace.py`, `documents.py`, `scenario.py` (a generated fixture and the generator protocol), `generators.py` (the shipped generators and mutators), `findings.py` (the Analyzer's nouns and `@analyzer`), and `registry.py` -- the one module below `harness/` that names it |
| `harness/` | one adapter class per agent CLI (`base.py`, `claude.py`, `codex.py`, `kiro.py`): how it is invoked and spawned, each holding its `xharness_analysis` dialect |
| `verify/` | what a *grader* is written with: `checks.py` (the shared `check_*` verifiers), `tolerance.py` (`Facet` and the six tolerances), `facets.py` (markdown/mermaid extractors), `golden.py` (`GoldenCase`) |
| `emit/` | the documents that leave: `metrics.py`, `index.py`, `samples.py`, `unfolded.py`, `summary.py`, `tokens.py`, `page.py`, `findings.py` (`report/analysis.json`) |
| `analyze/` | questions asked across every sample after the sweep (ADR 0075): `sampleset.py` (`Samples`, metric resolution from the roles `CellMetrics` fields declare), `stats.py` (Wilson, bootstrap, Fisher, permutation, Benjamini-Hochberg, pass@k), `estimate.py`, `compare.py` (matched-cell comparison), `questions.py` (`Analysis`, `AnalysisFailure`), and `run_one` in `__init__.py`, which turns every outcome into a finding. Its nouns (`Change`, `Estimate`, `Comparison`, `Finding`, `AnalyzerSpec`, `@analyzer`) are `model/findings.py`, its document `emit/findings.py` |
| `runtime/` | how a sweep is wired: `settings.py` (`Settings.suite_ref` names a suite for every record), `pipeline.py`, `plan.py` (`CellPlan`, what collection resolves per cell), and `analyzers.py` (`analyze_suites`, shared by the hook and the CLI) |

A ruff `TID251` rule fails the build when a layer names one above it; the exceptions are the per-file-ignore list in `pyproject.toml` and nowhere else.

| Change you want | Edit |
|-----------------|------|
| How a CLI is invoked or its log is found | `harness/claude.py`, `harness/codex.py` or `harness/kiro.py`; the shared spawn contract is `harness/base.py` (ADR 0034) |
| How a skill is *named* to a CLI, or registered with it | `Harness.invoke` in `harness/<provider>.py` -- `/<skill> <task>` for claude (registered by `skill_plugin`'s `--plugin-dir` wrapper), `$<skill> <task>` for codex (copied into the private `CODEX_HOME/skills/`), `/<skill> <task>` for kiro (copied into the private `KIRO_HOME/skills/`). The one edge from beneath is `model/registry.invocation` (ADR 0044) |
| A whole new agent CLI | two modules. A dialect in `packages/xharness-analysis/src/xharness_analysis/dialect/<provider>.py`: subclass `Dialect`, implement `session_from_capture` and `classify_record`, set `shell_tools` / `persistent_shells` / `skill_tools` (and `shell_commands` if its shell tool wraps commands, ADR 0066), its `SessionLog` fold, and `register()` it in `dialect/__init__.py`. A harness in `harness/<provider>.py`: subclass `Harness` holding that dialect, implement `run`, `invoke`, `efforts` / `effort_args` (an empty ladder is a coherent "no effort control", ADR 0049), then `register()` it in `harness/__init__.py`. Nothing else dispatches on the name (ADR 0034, ADR 0079) |
| How subagent transcripts are found, attributed and billed | `xharness_analysis/dialect/claude.py`, `codex.py` and `kiro.py` (`subagents_of` per dialect), `runtime/pipeline.py`'s `capture_subagents` (capture into `subagents/`) (ADR 0033) |
| What counts as a spawn, or how a subagent is linked to it | the dialect's `spawns_in` in `xharness_analysis/dialect/<provider>.py` reads its dialect's spawn records; `xharness_analysis/dialect/threads.py` (`link`) pairs them with the transcripts one to one and raises `SubagentMismatch` on anything else (ADR 0072) |
| What happens to a billed run whose logs will not fold | the harness wraps the refusal in `UnfoldedRun` with its `Evidence` (`harness/base.py`); `CellRun.quarantine` and `pipeline.quarantine` copy the logs and write `emit/unfolded.py`'s `UnfoldedRecord` as `unfolded.json`; `replay.rebuild` retries it (ADR 0072) |
| How a session log maps to `RunResult` fields | the dialect's `SessionLog.to_result` in `xharness_analysis/dialect/<provider>.py`; the primitives both dialects fold with are `xharness_analysis/dialect/normalise.py` |
| A new field on the run record | `xharness_analysis/runresult.py`, then `xharness_analysis/dialect/claude.py`, `codex.py` and `kiro.py` for every dialect |
| A bundled model price | `xharness_analysis/derive/prices/` only, USD per MTok, rows under their harness's table. A credit-metered harness's row (Kiro) states `credit` in USD per credit instead, hand-curated with `# curate: keep`, since no feed prices it (ADR 0078). A price *change* never edits a closed record: set `effective_to` on the open one and add `prices-<date>.toml` whose `effective_from` is that date. `make prices` does both from LiteLLM's feed; the watched families are `WATCHES` in `.github/scripts/curate_prices.py`, and a row with a comment line starting `# curate: keep` is a local override it never re-prices. A long-context rate is a row's `long_context` sub-table, never a comment. A project overrides with `<harness>/<model>: ...` `xharness_prices` lines, optionally `from=`/`to=` bounded and with `long_context_above` / `long_*` keys (ADR 0030, ADR 0050, ADR 0051) |
| The plugin-default matrix or narrowing | `model/matrix.py` (`catalogued`, `narrow`) and `Settings.default_matrix` in `runtime/settings.py`, which applies the `xharness_output_rate_limit` cost filter; the *known* harnesses are the registry, reached through `model/registry.py` and never a second list (ADR 0034, ADR 0039, ADR 0058) |
| A model released since the last snapshot ("check for new models"), found without being named | run `make prices-check`. It reports whether a pricing PR is needed. A first-party release `models.toml` neither catalogues nor excludes stops it, named with its feed `source` link. Read the source for the release date and whether it is gated, then add it to `[<harness>.models]` (its line from the id, the tier of that line's role, `released`) or to `[<harness>.excluded]` with a reason. Then `make prices` and `make test`, and raise a PR following the `models.toml` row of the change table below. No pricing GitHub Action runs this process (ADR 0067, ADR 0070) |
| The models the plugin supports, or a model's line, family tier or release date | `xharness_analysis/derive/prices/models.toml`, the one config file; `xharness_analysis/derive/catalogue.py` reads it, and the noun and the `xharness_models` line parser are `xharness_analysis/catalogue.py`. A tier is a hand-curated role, frozen at release, never derived from price. `make test` curates a price snapshot for a model added without one (ADR 0057, ADR 0059, ADR 0060) |
| How a model with no price row is priced at collection | `Settings.ensure_priced` in `runtime/settings.py`, which reads the feed at `xharness_price_feed` and writes `<cache>/pricing/` records through `xharness_analysis/derive/feed.py`; the conversion is shared with `.github/scripts/curate_prices.py` (ADR 0060) |
| What a cell may do beyond its sandbox: the approval mode, or the rules files | `runtime/permissions.py` (the `xharness_approval` and `xharness_rules` lines), `model/permissions.py` (the nouns); what a harness takes is its `approvals`, `rules_suffix` and `check_rules` in `harness/<provider>.py` (ADR 0086) |
| How an automatic approval reviewer is recorded, and kept out of the bill | `reviewers_of` in `xharness_analysis/dialect/codex.py` and `Reviewer` in `xharness_analysis/runresult.py` (ADR 0086) |
| How a treatment is named, found under `evals/<skill>/treatments/`, or refused at collection | `model/treatment.py`; the crossing with the control is `matrix.treat`, the overlay copy is `model/workspace.py`'s `materialise`, and how each CLI reads the overlaid instructions file is its harness's isolation lever (ADR 0055) |
| The effort vocabulary, or a portable alias's meaning | `model/effort.py` (`Effort`, `resolve`); a harness's own ladder is `Harness.efforts` in `harness/<provider>.py` and the rendering is its `effort_args`, reached from beneath through `model/registry.py` (ADR 0049) |
| A plugin option or ini key's registration | `plugin/options.py` (which also validates the price and ignore lines at configure time, and prints the header) |
| The collection rule, the cell item, or how one cell runs | `plugin/collect.py` (`EvalFile`, `EvalItem`), which resolves each cell once into `runtime/plan.py`'s frozen `CellPlan`; `plugin/cell.py` (`CellRun`: materialise, invoke, store, grade, record; only `invoke` spends, ADR 0002). Its suite name is `Settings.suite_ref` alone (ADR 0076) |
| How a record reaches the xdist controller, or a cell's status word | `plugin/results.py` (`PROPERTY`, the stash keys, the one dict crossing, ADR 0016) |
| The words a cell may grade to | `model/verdict.py` (`Verdict`); every producer names it from there, and the `.value` -- never the member -- reaches a record (ADR 0041). Which word an exception earns is `Verdict.of_exception`, and a check that cannot measure raises `Unmeasurable` (ADR 0076) |
| The terminal table, `report.json`, or when the combine step runs | `plugin/summary.py` (the hook) and `emit/summary.py` (`RunSummary`, the document, ADR 0040) |
| How an `eval_*.py` suite is imported, or a case found in one | `model/suite.py` (`EvalSuite`, `find_case`) -- one loader for collection and replay alike (ADR 0040) |
| An ini key, or how a location is resolved for a sweep *and* a replay | `runtime/settings.py` (`Settings.from_config` / `from_cache`); `Settings.cache` is the `CacheLayout`, never a bare path (ADR 0034, ADR 0037) |
| What happens to a `RunResult` after the CLI returns (price, coverage, case, evidence, metrics) | `runtime/pipeline.py` -- one sequence, run by both the live cell and a replay (ADR 0034) |
| The Important Metrics a cell is judged by, a metric's kind or aggregates, or what counts as a sample | `model/metrics.py` (`IMPORTANT_METRICS`, `MetricKind`, `summarise`) declares them once; `emit/samples.py` groups each cell's history lines and writes the aggregates into `index.json`'s `important_metrics`; the page renders the declared columns and computes nothing (ADR 0071) |
| The per-cell metrics record or the verbose status word | `emit/metrics.py` (`CellMetrics`; its keys are a wire format, pinned in `tests/emit/test_metrics.py`, ADR 0037). Each numeric field declares its kind and better direction (`measured`) or that it is a fact (`fact`), from `model/metrics.py`, and each concern's fields come from one builder joined by `figures` (ADR 0076) |
| A directory or file name under the cache root, or the `{skill}/{harness}/{model}[--{effort}]/{run}/{session}` shape | `model/layout.py` (`CacheLayout`, `SessionDir`, `LocatedSession`, `model_level`) and nowhere else (ADR 0037, ADR 0038, ADR 0049) |
| `report/index.json` or the aggregated `report/history.jsonl` | `emit/index.py` (`IndexRow`); the combine step that writes the microsite is `emit/page.py`, the design tokens `emit/tokens.py` (ADR 0032, ADR 0039) |
| The browsable `report/report.html` | `report-ui/src/` (the SPA, ADR 0028, ADR 0031: Tamagui base, Plotly charts), then `make ui-promote`; `assets/report.html` is the built artifact, never edited by hand |
| A page component, its id or its data contract | `report-ui/src/components/` or `views/`, `report-ui/src/lib/types.ts` (mirrors the JSON `emit/` writes) |
| The report's colours, fonts or chart palette | `assets/report.tokens.json` (the bundled design tokens); a project overrides them with `xharness_report_design_tokens` |
| Context window, TTFT or tokens-per-second figures | `xharness_analysis/runresult.py` (the properties) and `xharness_analysis/dialect/<provider>.py` (where each harness reports them); the derivation and its provider sources are `docs/token-accounting.md`, update it with them |
| An element id on the report | the element ids in `report-ui/src/`, then the checklist in `report-ui/e2e/inline.spec.ts` |
| A session-log record kind, its category or pill colour | the dialect's `classify_record` in `xharness_analysis/dialect/<provider>.py` for the kind, `xharness_analysis/dialect/records.py` for the catalogue and category, then the mirrored tables in `report-ui/src/lib/records.ts` (and the local map in `report-ui/src/components/panels/helpers.ts`) |
| When a tool call ran and what it cost, or the skill under test's span and cost | the fold stamps `ToolCall.started_at` / `ended_at` in `xharness_analysis/dialect/<provider>.py` (through `normalise.ended`); `xharness_analysis/derive/toolcost.py` attributes `issuing_cost_usd` and `context_cost_usd` per tool call and builds `SkillUse` from `skillcov.accesses`; `runtime/pipeline.py` attaches both last (ADR 0073) |
| Which skill files count as loaded or run | `xharness_analysis/derive/skillcov.py` (`SkillFile` catalogued, `FileCoverage` annotated, `SkillCoverage` derived); the shell vocabulary it attributes with arrives as a `xharness_analysis.dialect.base.Shells` value (ADR 0027, ADR 0039) |
| How `xharness_skill_ignore` lines (`<pattern>` or `<skill>: <pattern>`) select and match | `xharness_analysis/derive/ignorerules.py` (ADR 0035) |
| Rebuilding cached results without a paid run | `replay.py` (`uv run -m pytest_xharness_eval.replay <cache dir>`); re-asking the analyzers is `analysis.py` (ADR 0075) |
| Where suites are collected from, or where the skill under test is installed from | `Settings.evals_root` / `evals_dir` / `suites` and `Settings.skills_root` / `skill_dir` in `runtime/settings.py`; the predicate is `pytest_collect_file` in `plugin/collect.py`, and the configure-time refusal of an evals root inside the skills root is `plugin/options.py` (ADR 0083) |
| How a workspace is built or diffed | `model/workspace.py` |
| The `@evalcase` contract, or what a case declares | `model/case.py` (`task=`, never `prompt=`, ADR 0044; `skill=` optional, `fixture=` a name or a generator, `tracks=`, ADR 0074) |
| A fixture generator or scenario: its id, fingerprint, `Draw`, where it is stored, or an adversary's search | `model/scenario.py` (`Scenario`, `Draw`, `ScenarioStore`, `Provenance`, `FixtureGenerator`), `model/generators.py` (`Table`, `Generated`, `from_dir`, `Promoted`, `Adversarial`, the text mutators); collection's expansion and store is `plugin/collect.py` (`EvalFile._scenarios`), the history an adversary reads is `emit/samples.py`'s `scenario_outcomes`, then `docs/rollout.md` (ADR 0074) |
| Promotion of a failing scenario into a committed fixture | `promote.py` (`uv run -m pytest_xharness_eval.promote <scenario or session dir> <suite dir>`); provenance sits beside the fixture as `<name>.provenance.json`, never inside it (ADR 0074) |
| A scenario case's prompt, or the subject and its version | `Harness.prompt` in `harness/base.py` (the task verbatim when no skill), `EvalItem.subject` and `EvalFile._version` in `plugin/collect.py`, `model/workspace.py`'s `version` (ADR 0074) |
| What a grader is handed, or an accessor over the workspace | `model/output.py` (`CaseOutput`), then the surface table in `docs/rollout.md` (ADR 0045) |
| A precheck, or what it is handed | `model/output.py` (`Seed`), `model/case.py` (`precheck=`), `CellRun.precheck` in `plugin/cell.py` (before the paid invoke, raising `RunError`) and `EvalItem._precheck_free` in `plugin/collect.py` (under `--dry-run`), then `docs/rollout.md` (ADR 0074) |
| A scenario's expectations (`expect`, kept out of its id) | `Scenario.expect` and `merged` in `model/scenario.py`, `Table(expect=)` in `model/generators.py`, then `docs/rollout.md` (ADR 0074) |
| An analyzer, or how one runs | the declaration is `model/findings.py` (`@analyzer`, `AnalyzerSpec`); what it may ask is `analyze/questions.py` (`Analysis`); the `ERROR` finding is `analyze/__init__.py` (`run_one`, through `Verdict.of_exception`); the suite scoping is `runtime/analyzers.py` (`analyze_suites`); the session hook is `plugin/finish.py` (`pytest_sessionfinish`, controller only, sets the exit status); the terminal lines are `plugin/summary.py`; the free rerun is `analysis.py` (`uv run -m pytest_xharness_eval.analysis <cache>`); `report/analysis.json` is `emit/findings.py` and `CacheLayout.analysis`. Then `docs/rollout.md`'s analyzer table (ADR 0075) |
| `--xharness-repeat`, or how a repeat is collected | `plugin/options.py` (the option), `EvalFile.collect` in `plugin/collect.py` (the `#k` node-id suffix and `EvalItem.sample`); a repeat keys its cell the same as a single run, then `tests/test_plugin.py`; the site's options page is generated from the option (ADR 0075, ADR 0091) |
| A shared `check_*` verifier | `verify/checks.py`, then `docs/rollout.md`'s verifier table and `tests/verify/test_checks.py` (ADR 0045). `make site` fails when `docs/rollout.md` stops naming a public verifier |
| A page of the documentation site, its art, or what it generates | `docs-site/docs/` for a hand-written page, `docs-site/tutorial/` for the tutorial's project (then `tests/test_docs_tutorial.py`), `docs-site/art/logo.py` for the logo and wordmarks, `docs-site/art/architecture.py` for the home page's diagram (colours shared in `docs-site/art/palette.py`), `docs-site/hooks.py` for a published or generated page; then `make site` and `make site-prose` (ADR 0091) |
| A golden tolerance, or a markdown/mermaid facet extractor | `verify/tolerance.py` or `verify/facets.py`, then `docs/rollout.md` (ADR 0046) |
| A behaviour of the plugin | `tests/<layer>/test_<module>.py`, mirroring `src/pytest_xharness_eval/<layer>/<module>.py` (shared builders in `tests/support.py`); whole-plugin sessions in `tests/test_plugin.py` (pytester). `tests/test_suite_shape.py` fails the build on a module that mirrors nothing or outgrows its budget (ADR 0053) |

Evals themselves do not live here.
They live in a tree beside the skills they grade, in the consuming repository (ADR 0046, ADR 0083):

- **Suites:** `evals/<skill>/eval_<suite>.py`.
- **Seed trees:** `evals/<skill>/fixtures/<name>/`.
- **Known-good outputs:** `evals/<skill>/goldens/<name>/`, mirroring the seed trees.

The skill folder `skills/<skill>/` holds the skill alone and is copied whole.
Run output never lands in either tree (ADR 0032).
Each session's evidence is in `.xharness_eval_cache/results/{skill}/{harness}/{model}[--{effort}]/{run}/{session}/`:

- `log.jsonl`
- `result.json`
- `history.json`

All three are git-ignored by the `.*_cache` convention.
The aggregated report is `.xharness_eval_cache/report/`.
Per-cell metrics are built in `emit/metrics.py`.

## Hard boundaries

- Never import inside a function or class.
  Put imports in the top import section, with type-only imports in its `TYPE_CHECKING` block.
  Ruff `PLC0415` and `E402` enforce import placement across the repository in `make check` (ADR 0068).
- Never mock, patch, or fake a CLI, its subprocess, or its session log.
  Not in evals, not in unit tests.
  The functions that spawn a CLI carry `pragma: no cover` with a stated reason instead (ADR 0002).
- Never widen a `pragma: no cover` past the call that spends.
  If free steps sit inside it, push the paid call down into its own method until the pragma fits it exactly.
  Test the rest (ADR 0040).
  `plugin/cell.py` is the worked example.
- Never author a serialised document as a literal inside a pytest hook or a CLI entry point.
  Every emitted format is a type in `emit/` with `to_dict` on it.
  It has `write` too when it is a whole file rather than a part of one (`IndexRow`).
  A reader (and `report-ui/src/lib/types.ts`) then has one definition to look at (ADR 0037, ADR 0040).
- Never spell a word from a shared vocabulary as a literal.
  A vocabulary two layers use is a `StrEnum` in `model/`, where every layer above may import it.
  Its `.value` is what reaches a record that crosses execnet (ADR 0041).
- Never re-export an internal from `plugin/__init__.py`.
  It binds the eight hooks pluggy discovers plus the five compatibility names, and a test pins that set.
  Everything else stays addressable at `plugin.<module>.<name>` (ADR 0041).
- Never make a cell pass without a real session log.
  A missing log, a mismatched session id, or zero tokens is a failure, not a skip.
- Never price an unknown model as zero or `None` and continue.
  Do one of these instead (ADR 0007, ADR 0030, ADR 0060):
  - Add the bundled row or an `xharness_prices` ini line.
  - Price it live from the feed into `<cache>/pricing/`.
  - Let the sweep stop at collection.

  Live pricing matches an exact first-party id only; it never guesses from a host's spelling or a neighbouring model.
  The same holds for a *day* no record covers: never borrow a neighbouring record's rates (ADR 0050).
- Never edit the rates in a closed price record.
  Never re-price a run at a rate other than the one in effect on its `{run}` day.
  A price change is a new `xharness_analysis/derive/prices/prices-YYYYMMDD.toml`, and history stays reproducible (ADR 0050).
- Never reduce a published rate to a comment, and never price a threshold against a run's summed usage.
  A provider's long-context tier is data on the row, applied call by call from the per-call ledgers.
  A cost field the curator does not model stops curation rather than being dropped (ADR 0051).
- Never write a prompt that explains the harness to the agent.
  A case declares a `task`.
  The invocation (`/<skill> ...`, `$<skill> ...`) is `Harness.invoke`'s to render.
  A `prompt=` reaching `@evalcase` is a `TypeError`, never an alias (ADR 0044).
- Never copy a `check_*` block between suites.
  If two cases want it, it belongs in `verify/checks.py`.
  That layer exists to end what came before it: four drifted copies, two of them asserting nothing (ADR 0045).
- Never give a golden facet no tolerance, and never call `GoldenCase.record` from a grader.
  A run that laundered its own output into the reference makes every later comparison vacuous (ADR 0046).
- Never write run output under `evals/<skill>/fixtures/`.
  A fixture is copied into every workspace, so anything placed there leaks into the next agent's working directory.
- Never add a third-party runtime dependency.
  The plugin depends on pytest alone and bundles `xharness_analysis`, which depends on the standard library alone (ADR 0079, ADR 0087).
- Never derive a path from `__file__` except for the bundled `xharness_analysis/derive/prices/` records and the model catalogue beside them (`models.toml`, ADR 0059).
  Every other location is an ini key resolved against `config.rootpath` (ADR 0014, ADR 0050).
- Never register the plugin through a `conftest.py` or `-p` flag.
  The `pytest11` entry point in `pyproject.toml` is the one registration (ADR 0014).
- Never let an effort rung reach a CLI unvalidated, and never round one to the nearest rung a harness does have.
  Claude warns at most and bills a full run at its default.
  Codex forwards the word and the provider rejects it, so the cell exits 1 with nothing to grade.
  So the vocabulary closes in `model/effort.py` and resolves at matrix expansion.
  What a `Cell` carries is the resolved native rung, never the word the author typed (ADR 0049).
- Never branch on a harness name (`if harness == "claude"`, a dict keyed by it, a set unioning both providers' vocabularies).
  Reach a provider through `harness.get(name)` and put the difference on the class.
  A ruff `TID251` rule fails the build if anything outside `harness/` imports `harness.claude` or `harness.codex` by name (ADR 0034).
- Never put a dataclass on `TestReport.user_properties`.
  execnet serialises builtins only.
  The metrics record is `to_dict()`-ed at the `pytest_runtest_makereport` hook and `from_dict()`-ed on the controller.
  It is a type everywhere else (ADR 0016, ADR 0037).
- Never spell a cache path by hand (`cache / "results"`, `session_dir / "log.jsonl"`, a `*/*/*/*/*` glob).
  Go through `CacheLayout` / `SessionDir` (ADR 0037).
  A report link or a session key needs a `LocatedSession`, which only `CacheLayout` builds (ADR 0038).
- Never give a field a default that exists only because one constructor cannot fill it.
  Never let a boundary reader (`from_dict`) return a value its own declaration does not describe.
  Drop the value and keep the type honest (ADR 0038).
- Never import a layer from beneath it.
  The order is `model/` -> `harness/` -> `derive/` -> `emit/` -> `runtime/` -> the two entry points, one direction only.
  A lookup the domain genuinely needs from the registry goes through `model/registry.py`, the one declared exception.
  A ruff `TID251` rule fails the build on the rest (ADR 0039).
- Never change an accepted ADR's argument.
  Write a new one that supersedes it and update the index.
  Its shape may change to pass `make adrs-prose` (reflow, split a sentence, replace an em-dash, promote a disguised list), with every claim unchanged (ADR 0089).

## Vocabulary

Use the terms in [GLOSSARY.md](GLOSSARY.md) for identifiers, docs, and conversation:

- *case*
- *cell*
- *harness*
- *matrix*
- *effort*
- *rung*
- *alias*
- *fixture*
- *treatment*
- *control*
- *workspace*
- *session log*
- *RunResult*
- *captured*
- *skills root*
- *evals root*

Three matrix axes have words to avoid:

- **The first axis is *harness*,** never *cli* (ADR 0015).
- **The third is *effort*.**
  One level of a harness's ladder is a *rung*, never a "level" or a "thinking budget" (ADR 0049).
- **The fourth is *treatment*.**
  The untreated cell is the *control*, never a "baseline" or a "null treatment" (ADR 0055).

When a new domain term enters the code, add it to the glossary in the same change.

## When you change one thing, update the other

| If you change | Also update |
|---------------|-------------|
| A CLI flag in `harness/<provider>.py` | The isolation-levers table in `ARCHITECTURE.md` |
| `RunResult` fields | `xharness_analysis/dialect/claude.py`, `codex.py` and `kiro.py`, and the vocabulary table |
| A term in [GLOSSARY.md](GLOSSARY.md) | The "How the terms relate" diagram beneath it; lint it with `make glossary-diagram` (runs in CI), which checks Mermaid contrast and complexity |
| A plugin option or ini key | `tests/test_plugin.py`; the site's options page is generated from `plugin/options.py`, so only a how-to page that names the option needs a hand edit (ADR 0091) |
| A `RunResult` field, a `CaseOutput` accessor, or a bundled verifier | `docs/rollout.md` -- it is the published grader surface, so a field a suite may assert on and cannot find there does not exist |
| The default matrix, or `xharness_analysis/derive/prices/models.toml` | `docs-site/docs/reference/model-catalogue.md` (never a quickstart output listing: the header test in `tests/test_plugin.py` pins the counts, and a copy only drifts), `GLOSSARY.md`'s family tier row, `tests/test_plugin.py`'s `DEFAULT_CELLS`, and a price row for every catalogued model (`make test` curates one; `tests/model/test_catalogue.py` fails the build without one) |
| A harness's `efforts` ladder, or a word in `model/effort.py` | the alias table in `docs-site/docs/how-to/narrow-the-matrix.md`, `GLOSSARY.md`, `ARCHITECTURE.md`'s isolation-levers table, and `tests/model/test_effort.py` -- the ladder is ordered, so adding a rung moves what `mid` resolves to |
| A decision recorded in an ADR | Write a new ADR that supersedes it; do not change the old one's argument (shape-only prose fixes are allowed, ADR 0089) |
| Any ADR in `docs/adrs/` | Its row in `docs/adrs/README.md`, then `make adrs-check` and `make adrs-prose` (both run in CI) |
| `IMPORTANT_METRICS` in `model/metrics.py` | `XHARNESS_UPDATE_GOLDEN=1 uv run pytest tests/model/test_metrics.py` (rewrites the page's fixture `report-ui/src/__tests__/important-metrics.json`; then `report-ui/node_modules/.bin/prettier --write` it, or the `report-ui` CI job's format check fails), and `GLOSSARY.md`'s Important Metrics row |
| A key `emit/index.py` or `emit/metrics.py` writes | `report-ui/src/lib/types.ts`, the frozen key lists in `tests/emit/test_metrics.py` and `tests/emit/test_index.py`, and the `SessionTable` column definitions if it is shown |
| `report-ui/src/` | `make ui-check`, `make ui-test`, `make ui-ct` (and the component's `report-ui/ct/<Component>.spec.tsx`); a `TIER=small` sweep while iterating, `TIER=medium` before shipping, `large` when the change ripples wide |
| A route param in `report-ui/src/lib/route.ts` | `report-ui/src/lib/permutations.ts` in the same change, or the e2e matrix silently stops covering it |

## Out of scope this iteration

Skills that need git history or a diff (ADR 0004).
A case for such a skill must fail loudly rather than run in a git-less workspace and report a score.

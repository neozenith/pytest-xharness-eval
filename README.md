# pytest-xharness-eval 🧪🤖

<p align="center">
    <!-- CICD / Publishing Health -->
    <a href="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/cicd.yml"><img src="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/cicd.yml/badge.svg" alt="CICD Checks"></a>
    <a href="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/publish.yml"><img src="https://github.com/neozenith/pytest-xharness-eval/actions/workflows/publish.yml/badge.svg" alt="Build Status"></a>
    <!-- coverage-badge -->
    <img src="https://img.shields.io/badge/coverage-98%25-brightgreen.svg" alt="Coverage">
    <!-- coverage-badge -->
</p>
<p align="center">
    <!-- project development health -->
    <a href="https://github.com/neozenith/pytest-xharness-eval/graphs/commit-activity"><img alt="GitHub commit activity" src="https://img.shields.io/github/commit-activity/m/neozenith/pytest-xharness-eval"/></a>
    <a href="https://github.com/neozenith/pytest-xharness-eval/issues"><img alt="GitHub open issues" src="https://img.shields.io/github/issues/neozenith/pytest-xharness-eval"/></a>
    <a href="https://github.com/neozenith/pytest-xharness-eval/pulls"><img alt="GitHub open pull requests" src="https://img.shields.io/github/issues-pr/neozenith/pytest-xharness-eval"/></a>
</p>
<p align="center">
    <!-- License and latest info -->
    <a href="https://github.com/neozenith/pytest-xharness-eval/blob/main/LICENSE"><img alt="License" src="https://img.shields.io/github/license/neozenith/pytest-xharness-eval"/></a>
    <a href="https://github.com/neozenith/pytest-xharness-eval/releases"><img src="https://img.shields.io/github/release/neozenith/pytest-xharness-eval" alt="Latest Release"></a>
    <a href="https://pypi.org/project/pytest-xharness-eval/"><img src="https://img.shields.io/pypi/v/pytest-xharness-eval" alt="PyPI"></a>
</p>

<p align="center">pytest plugin for <b>cross</b> AI agent <b>harness eval</b>uation.</p>
<p align="center"><i>Write the eval once. Run it against every harness and every model.</i></p>

<!--TOC-->

- [pytest-xharness-eval 🧪🤖](#pytest-xharness-eval-)
  - [What it does](#what-it-does)
  - [Quickstart](#quickstart)
  - [Narrow a run](#narrow-a-run)
  - [Configuration](#configuration)
  - [How it works](#how-it-works)
  - [What it does not do](#what-it-does-not-do)
  - [Development](#development)
  - [Read next](#read-next)

<!--TOC-->

## What it does

A pytest plugin that runs the `claude`, `codex` and `kiro-cli` CLIs headlessly against a fixture
workspace, captures each run's own session log, prices it, and grades what the agent
left behind. A skill opts in when a suite for it exists at
`evals/<skill>/eval_<suite>.py`; pytest does the rest.

Every eval cell is live and costs money; none is served from a recording. Preview the
spend with `--dry-run` before a sweep. The design rationale lives in
[ARCHITECTURE.md](ARCHITECTURE.md) and the decision log in
[docs/adrs/](docs/adrs/README.md); agents start at [AGENTS.md](AGENTS.md).

----

## Quickstart

1. Install the plugin into the repository that holds your skills. The `pytest11`
   entry point registers it; no `conftest.py` wiring is needed:

   ```sh
   uv add --dev pytest-xharness-eval
   ```

2. Pin pytest's rootdir to the repository root, so the plugin finds `skills/` and
   `evals/` from any argument path. An empty `[tool.pytest.ini_options]` table is enough:

   ```toml
   [tool.pytest.ini_options]
   ```

3. Add an eval for the skill in the evals tree, which sits beside the skills tree and
   never inside it (ADR 0083). Files and functions both carry the `eval_` prefix, as
   `test_` does for pytest. Fixtures are seed workspaces copied fresh for every cell;
   every run output lands under one git-ignored cache root, never in the skills or
   evals tree (ADR 0032):

   ```text
   skills/<skill>/                                      # the skill alone, copied whole into a cell
     SKILL.md
   evals/<skill>/
     eval_<suite>.py
     fixtures/<name>/
     goldens/<name>/                                    # optional known-good output (ADR 0046)
     treatments/<name>[__<harness>]/                    # optional overlays swept beside the control (ADR 0055)
   .xharness_eval_cache/
     build/                                             # per-cell workspaces
     pricing/prices-YYYYMMDD.toml                       # rates priced live at collection (ADR 0060)
     scenarios/                                         # generated fixtures (ADR 0074)
     results/{skill}/{harness}/{model}[--{effort}][+{treatment}]/{run}/{session}/  # log.jsonl, result.json, history.json
     report/                                            # report.json + the aggregated microsite
   ```

   ```python
   from pytest_xharness_eval import CaseOutput, evalcase
   from pytest_xharness_eval.verify import check_files_written, check_rollout

   @evalcase(task="...", skill="<skill>", fixture="<name>")
   def eval_<case>(output: CaseOutput) -> None:
       check_rollout(output)                     # real session, billed, priced
       check_files_written(output, "OUTPUT.md")  # this run is what produced it
       assert "the thing" in output.read("OUTPUT.md")
   ```

   `task` is what a user types *after* naming the skill, it never names the skill, a
   CLI, or where a `SKILL.md` lives. Each harness renders its own invocation around it:
   `/<skill> <task>` for `claude` and `kiro`, `$<skill> <task>` for `codex` (ADR 0044). The full
   grader surface, every field you can assert on, the bundled verifiers, and the goldens
   convention, is [docs/rollout.md](docs/rollout.md).

4. Preview the matrix. Nothing is invoked:

   ```sh
   uv run pytest evals/<skill> --dry-run
   ```

   The header names the skills root, the evals root, the cache and the matrix in effect.
   Each cell is then listed as `dry-run` with its `harness/model`, and the total spend is $0.

5. Run it live, with `-v` so every cell reports its verdict, USD, context, wall
   clock, turns, and tool calls as it lands. To run cells in parallel, install
   pytest-xdist (`uv add --dev pytest-xdist`) and add `-n 2`. This spends money:

   ```sh
   uv run pytest evals/<skill> -v
   ```

   ```text
   evals/<skill>/eval_<suite>.py::eval_<case>[claude/claude-opus-5] PASSED  est $0.5762 (harness $0.5773)  352,451 accumulative_billed_tokens  23,898 baseline_tokens  76.0s  9 turns  8 tools  ctx <n>%  skill <loaded>/<files> loaded <run>/<scripts> run
   ```

   Read the status word as: this plugin's estimate from its price table (and the
   harness CLI's own figure, where it reports one), every billed token summed over
   all turns (the cached prefix is re-read each turn), the harness's own prompt on
   turn 1, wall clock, model calls, tool calls, the peak prompt as a share of the
   context window, and how much of the skill was loaded and run. Every estimate records
   the rates it used and where they came from (`rates_applied`).

   Each cell leaves its verbatim session log (`log.jsonl`), a normalised
   `result.json` with a per-turn ledger, and one `history.json` metrics record in
   its own `results/{skill}/{harness}/{model}[--{effort}][+{treatment}]/{run}/{session}/` directory, no two
   cells share a file, so parallel workers never contend (ADR 0032). At session end
   the one combine step aggregates everything under `results/`, every skill, every
   run, into `report/`: `report.json`, the accumulated `history.jsonl`, and a
   browsable `report.html`. Serve it with `python3 -m http.server --directory .xharness_eval_cache`
   and open `/report/report.html`; it fetches the JSON beside it.

   The page leads with each cell's **Important Metrics**: cost, tokens, peak context,
   subagent delegation, compactions, turns, skill coverage, thinking share, throughput,
   wall clock and the pass rate. Every graded run of a cell is one **sample** of it, so
   run the sweep again to add samples; each metric is then reduced by its own aggregate,
   a median for a cost and a pass rate with its interval for the verdict (ADR 0071).

`output.run` is a `RunResult`: session id, log path, token usage by tier, tool calls, files
written, and USD cost. The reference case, with its assertions written as a tutorial,
is `eval_palette_mandate.py`, kept under `evals/<skill>/` in the consuming repository.

----

## Narrow a run

The matrix is the spend dial. These options are the plugin's own; everything else is
stock pytest (`-k`, `-x`, `-m eval`, node ids).

| Option | Effect | Example |
|--------|--------|---------|
| path | One skill or all of them | `pytest evals/x`, `pytest evals` |
| `--harness <name>` | Only cells for that harness (`claude`, `codex` or `kiro`), repeatable | `pytest evals/x --harness codex` |
| `--model <substring>` | Only cells whose model id contains the string, or one exact `harness/model`, repeatable | `pytest evals/x --model opus` |
| `--effort <rung>` | Only cells at that reasoning rung, repeatable. Matches the *resolved* rung, so `--effort mid` selects each harness's middle rung. A cell that named no rung never matches | `pytest evals/x --effort max` |
| `--treatment <name>` | Only cells under that treatment, repeatable. `control` names the untreated cell (ADR 0055) | `pytest evals/x --treatment control` |
| `-k <expr>` | Boolean slices over cell ids and case names (stock pytest) | `-k "opus or sol"`, `-k "codex and not sol"` |
| `--xharness-timeout <s>` | Seconds one cell's CLI may run before it is killed (default 600). Raise it for the top effort rungs, which think for longer by design | `pytest evals/x --xharness-timeout 1800` |
| `--xharness-repeat <n>` | Run every cell `n` times in this sweep, each a separate sample, node ids suffixed `#1` to `#n` (default 1). An analyzer comparing versions needs five per cell to reach significance (ADR 0075) | `pytest evals/x --xharness-repeat 5` |
| `--xharness-keep-workspaces` | Leave each finished cell's build workspace in `.xharness_eval_cache/build/` for inspection. By default it is removed once its evidence is captured and graded | `pytest evals/x --xharness-keep-workspaces` |
| `--xharness-report-design-tokens <file>` | Theme `report/report.html` with this design tokens JSON | `pytest evals/x --xharness-report-design-tokens tokens.json` |
| `--xharness-report-inline` | Embed every result, log and the tokens into `report/report.html`, so it opens over `file://` | `pytest evals/x --xharness-report-inline` |
| `--dry-run` | Enumerate cells and validate pricing, invoke nothing | `pytest evals/x --dry-run` |
| `--collect-only -q` | List cell node ids (stock pytest) | `pytest --collect-only -q evals/x` |

Run `pytest evals` for the full matrix. Do not run `pytest skills`: it walks into every
skill's `scripts/` directory and collects their unit tests instead of any eval.

A case overrides the matrix with `@evalcase(..., models=["codex/gpt-5.6-sol"])`.

### The effort axis

A matrix entry may name a third component, the reasoning budget the CLI is asked for:

```toml
[tool.pytest.ini_options]
xharness_matrix = """
claude/claude-opus-5/low
claude/claude-opus-5/max
codex/gpt-5.6-sol/mid
"""
```

Each line is a separately graded cell, so one model at two rungs is the cost-versus-quality
comparison the axis exists for. An entry with no third component is unchanged: it leaves
the CLI on whatever default its own configuration gives it.

Each harness declares its own ladder, and three portable aliases name a *position* on it
rather than a level:

| You write | Position | On `claude` | On `codex` | On `kiro` |
|-----------|----------|-------------|------------|-----------|
| `min` | first rung | `low` | `low` | `low` |
| `mid` | middle rung | `high` | `high` | `high` |
| `max` | last rung | `max` | `max` | `max` |

Every shipped CLI happens to declare the same rungs (`low, medium, high, xhigh, max`),
so the aliases resolve identically on each today. That is a fact about these CLIs and
not a rule: the ladder lives on the harness class, so another CLI may declare any rungs it
likes and the aliases keep working by position.

Resolution happens once, at collection, so a node id, an evidence directory and a report
row all carry the rung that was actually sent. A rung no harness has
(`claude/claude-opus-5/minimal`) stops the sweep at collection, before anything is spent.
That check is not theoretical: `minimal` appears in codex-cli's own local enum, and a paid
sweep found that no gpt-5.6 model accepts it — the CLI forwards it, the API answers 400,
and the run exits having produced nothing (ADR 0049).

### The treatment axis

A treatment is a directory of files copied over a case's fixture: an `AGENTS.md`, a
`CLAUDE.md`, anything the agent should find in its workspace. It answers "does this change
to the agent's standing instructions change what the same cell costs and how well it does?"

```text
evals/<skill>/treatments/cheap_eval_subagents/AGENTS.md          # every harness gets this
evals/<skill>/treatments/cheap_eval_subagents__claude/CLAUDE.md  # claude also gets this: "@AGENTS.md"
```

Name it on the case, or for every case with the `xharness_treatments` ini key:

```python
@evalcase(task=TASK, skill=SKILL, fixture=FIXTURE, treatments=["cheap_eval_subagents"])
```

The axis is opt-in, and every treatment is swept beside its *control*, the same cell with
no treatment. So the case above collects `claude/claude-sonnet-5` and
`claude/claude-sonnet-5+cheap_eval_subagents` as two separately graded cells.
`--treatment control` or `--treatment cheap_eval_subagents` narrows to one arm.

The `__<harness>` directory exists because the CLIs read different files: codex and kiro read
`AGENTS.md`, claude reads `CLAUDE.md`. Each claude and codex cell reads its workspace's own file
and nothing above it; for kiro that isolation is not yet verified (ADR 0084). A treatment with no
files for a harness the case sweeps stops collection, because
that cell would be its control billed twice under a second name (ADR 0055).

### Scenario cases and generated fixtures

A case that names no `skill=` is a *scenario case*: its task is sent verbatim to every
harness and no skill is registered, so it measures a tool rather than a skill. Its fixture
may be a *generator* instead of a committed directory, and every scenario it yields becomes
its own cells:

```python
from pytest_xharness_eval import evalcase
from pytest_xharness_eval.model.generators import Table
from pytest_xharness_eval.verify import check_rollout

ROWS = Table(
    name="trailing-spaces",
    rows=[{"target": "README.md", "lines": 3}, {"target": "docs/guide.md", "lines": 40}],
    build=lambda row: {row["target"]: "a line  \n" * row["lines"]},
    label="target",
    task="Clear every lint finding in {target} without changing what it says",
)

def seed_has_findings(seed):
    assert "  \n" in seed.read(seed.params["target"]), "the seed no longer trips the rule"

@evalcase(fixture=ROWS, tracks=["tools/lint"], precheck=seed_has_findings)
def eval_lint_fix(output):
    check_rollout(output)
    assert "  \n" not in output.read(output.params["target"])
```

The node ids are `eval_lint_fix[<scenario id>/<cell id>]`, each id a slug plus a digest of
the row, so inserting a row renumbers nothing. The case needs no `task=` because every row
names its own. Every scenario is written to `.xharness_eval_cache/scenarios/` before any
cell runs, and `tracks=` records which version of the tool ran. The `precheck` gates each
seed before the paid run, and `--dry-run` runs it for free. `Table(expect=[...])` names
row keys that are grader knobs, kept out of the scenario id. `Adversarial` mutates seed
scenarios where the tool already fails, and
`uv run -m pytest_xharness_eval.promote <scenario dir> <suite dir>` freezes a failure into
`evals/<skill>/fixtures/` for `Promoted` to replay. The whole surface is
[docs/rollout.md](docs/rollout.md#what-a-case-declares) (ADR 0074), including
[writing your own generator](docs/rollout.md#writing-your-own-generator) and the
shipped mutators.

### Analyzers and hill-climbing

A case grades one run. An *analyzer* asks a question across every sample the cache holds
for its suite, after the sweep, in either of two modes:

- **The environment as the variable.** The subject is fixed: which harness, model, tier,
  effort or treatment does it do best under, and at what cost?
- **The subject as the variable.** The skill or tool changed: did any matched cell improve
  or regress between its `subject_version`s?

```python
from pytest_xharness_eval import Analysis, analyzer

@analyzer
def analyze_where_it_works(a: Analysis) -> None:
    a.note("pass_rate_by_tier", a.tiers("verdict"))     # pooled across harnesses
    a.note("front", a.pareto())                         # pass rate against cost
    a.expect_at_least("verdict", 0.5, by=("harness",), bound="point")

@analyzer
def analyze_versions(a: Analysis) -> None:
    a.expect_no_regression("verdict")                   # the current version against the one before
```

`expect_no_regression` fails rather than passing on no evidence: with fewer than two
`subject_version`s recorded it stays red until the subject changes and is swept again.

Analyzers run once the sweep ends, on the xdist controller only, and write
`.xharness_eval_cache/report/analysis.json`. A failed one fails the session; one that
crashes is reported as an `ERROR` finding rather than taking the session down. Each
publishes what it found with `a.note(...)`, pass or fail. The hill-climbing loop is: edit
the subject, sweep the cells that matter, then ask again for free:

```bash
pytest evals/x --xharness-repeat 5 -n 4
uv run -m pytest_xharness_eval.analysis .xharness_eval_cache [--suite evals/x/eval_x.py] [--seed N]
```

The CLI exits 1 when an analyzer fails. A comparison says `improved` or `regressed` only
when it clears a Benjamini-Hochberg-corrected test across cells; below three samples per
arm it is `insufficient`, and at three it cannot reach significance, so repeat each cell
five times for a decision. The `Analysis` surface and its statistics are
[docs/rollout.md](docs/rollout.md#analyzers-checks-over-every-sample) (ADR 0075), and an
`Analysis` built from a script over `Samples.stored(...)` is
[scripted hill-climbing](docs/rollout.md#scripted-hill-climbing).

----

## Configuration

The matrix has three scopes, highest precedence first: a case's `models=`, the
project's `xharness_matrix` ini key, and the plugin's bundled default. The report
header names which one applied.

The bundled default is every model in the **model catalogue** whose output rate is below
`xharness_output_rate_limit` (default `40` USD per million tokens). Today that keeps every
catalogued `claude` and `codex` model except the apex ones, Fable and Astra. Raise the limit to
opt in to their cost, or name them in `xharness_matrix` or a case's `models=`, which the limit
never filters (ADR 0058, ADR 0081). Kiro's models are metered in credits and state no output
rate, so they run only when `xharness_matrix` or a case's `models=` names them (ADR 0078).
Preview the default with `--dry-run` before a first paid run.

### The model catalogue

Every supported model is listed in one config file,
[`packages/xharness-analysis/src/xharness_analysis/derive/prices/models.toml`](packages/xharness-analysis/src/xharness_analysis/derive/prices/models.toml),
beside the dated price records. Each model carries three facts that every record stores
(ADR 0057, ADR 0059):

| Fact | Example | Meaning |
|------|---------|---------|
| `line` | `opus`, `sol` | The provider's own product line |
| `family_tier` | `3` | The model's role in its lineup, 1 the smallest, curated by hand. A number rather than a name, so it survives a lineup change, and frozen at release, so history stays comparable |
| `released` | `2026-07-24` | The release date |

The Terra line includes `gpt-6.1-terra`, released on 2026-10-26 at family tier 2.

Today's tiers: 1 is Haiku and Luna, 2 is Sonnet and Terra, 3 is Opus and Sol, 4 is Fable
and Astra. A tier is a role, never a price, which is what lets a report compare every tier 3
model across providers.

A matrix entry naming a model the catalogue does not list stops collection before anything
is spent. Add a new model before a plugin release with one ini line:

```ini
xharness_models =
    codex/gpt-6.3-sol: line=sol tier=3 released=2027-01-20
```

The `claude` and `codex` `excluded` tables name the priced models the catalogue leaves out on
purpose, each with a reason, such as gated, a previous generation, a specialty configuration, or
another spelling of a catalogued id. In
this repository, `make prices-check` reports whether a pricing PR is needed without writing records.
A first-party release that is neither catalogued nor excluded stops the check and asks for a catalogue decision (ADR 0067, ADR 0070).

### Live pricing

A catalogued model with no bundled price row is **priced live** at collection. Its rates are
looked up in LiteLLM's price feed by exact first-party id, and saved as a dated record under
`.xharness_eval_cache/pricing/`. The sweep and every later replay read that record, so a run
priced live is re-priced identically. A model the feed does not price either still stops
collection, and nothing is guessed (ADR 0060). With every model priced, nothing is fetched.

The bundled records are the offline default. In this repository, `make test` first curates a
new bundled snapshot (`make prices`) whenever `models.toml` lists a model they do not price.

The ini keys, paths relative to pytest's rootdir:

| Key | Default | Purpose |
|-----|---------|---------|
| `xharness_matrix` | (plugin default) | Project matrix: `harness/model` or `harness/model/effort` entries every case sweeps unless it sets `models=` |
| `xharness_output_rate_limit` | `40` | The plugin default matrix sweeps only catalogued models whose output rate, in USD per million tokens, is below this. Raise it to opt in to apex models (ADR 0058, ADR 0081) |
| `xharness_price_feed` | LiteLLM's feed | Where a model with no price row is priced live from at collection: a URL, or a local path relative to rootdir (ADR 0060) |
| `xharness_models` | (none) | Model catalogue rows that add or correct a model before a plugin release: `<harness>/<model>: line=<line> tier=<n> released=YYYY-MM-DD [effort=false]`; `effort=false` marks a model whose CLI ignores a reasoning rung, so a matrix entry naming one is refused (ADR 0057, ADR 0063) |
| `xharness_treatments` | (none) | Treatment names under each suite's `treatments/` (`evals/<skill>/treatments/`), swept beside the untreated control unless a case sets `treatments=` (ADR 0055) |
| `xharness_skills_dir` | `skills` | Directory holding the skills under test, `<skill>/`, each copied whole into a cell |
| `xharness_evals_dir` | `evals` | Directory holding each skill's suites, `<skill>/eval_*.py`, with its `fixtures/`, `goldens/` and `treatments/`. Must not be the skills dir or sit inside it (ADR 0083) |
| `xharness_cache_dir` | `.xharness_eval_cache` | The git-ignored root for build workspaces, results and the report (ADR 0032) |
| `xharness_skill_ignore` | (none) | gitignore-style patterns for skill files that are not decision surface; a bare pattern applies to every skill, `<skill>: <pattern>` to the skills matching the selector (ADR 0026) |
| `xharness_report_design_tokens` | bundled | design tokens JSON that themes `report/report.html` (flag: `--xharness-report-design-tokens FILE`) |
| `xharness_report_inline` | `false` | embed every result, log and the tokens into `report/report.html` so it opens over `file://` (flag: `--xharness-report-inline`) |
| `xharness_timeout_s` | `600` | Seconds one cell's CLI may run before it is killed (flag: `--xharness-timeout SECONDS`). A killed run is captured and priced: it **fails** if its session was still active in the 5 minutes before the limit (it ran out of time), and **errors** if it had been silent longer (it stalled) (ADR 0064) |
| `xharness_approval` | (none) | How a harness answers its own approval requests, as `<harness>: <mode>` lines. `codex: auto-review` runs Codex cells with `--approve-for-me`. Reviewer models are free, so their tokens are recorded and never costed (ADR 0086) |
| `xharness_rules` | (none) | Permission rules files a harness loads, as `<harness>: <path>` lines relative to the project root. A Codex `allow` rule runs matching commands **outside the sandbox** (ADR 0086) |
| `xharness_keep_workspaces` | `false` | Leave each finished cell's build workspace in place for inspection instead of removing it once its evidence is captured and graded (flag: `--xharness-keep-workspaces`, ADR 0062) |
| `xharness_prices` | (none) | Price rows that add to or override the bundled price records: `<harness>/<model>: input=<usd/MTok> output=<usd/MTok> [cache_read=..] [cache_write=..] [cache_write_1h=..] [cache_write_12h=..] [credit=<usd/credit>] [long_context_above=<prompt tokens> long_input=.. long_output=.. [long_cache_read=..] [long_cache_write=..] [long_cache_write_1h=..] [long_cache_write_12h=..]] [from=YYYY-MM-DD] [to=YYYY-MM-DD]` (ADR 0030, ADR 0050, ADR 0051, ADR 0077). A credit-metered harness's row states `credit` instead of, or beside, `input`/`output` (ADR 0078) |

```toml
[tool.pytest.ini_options]
xharness_matrix = [
    "claude/claude-opus-5",
    "claude/claude-sonnet-5",
    "claude/claude-haiku-4-5-20251001",
    "codex/gpt-5.6-luna",
    "codex/gpt-5.6-terra",
    "codex/gpt-5.6-sol",
]
```

### Let a Codex cell leave its sandbox

Codex cells run in the `workspace-write` sandbox, with no network and no writes outside the
workspace. Nobody is there to answer an approval request, so Codex rejects every one. Two keys
change that:

```toml
[tool.pytest.ini_options]
xharness_approval = ["codex: auto-review"]
xharness_rules = ["codex: evals/playwright.rules"]
```

- **`xharness_approval`** keeps the sandbox and sends each request to Codex's automatic reviewer.
- **`xharness_rules`** preapproves commands by prefix, with no review:

```python
# evals/playwright.rules
prefix_rule(pattern=["npx", "playwright"], decision="allow", match=["npx playwright test"])
```

> **Warning:** a command that matches an `allow` rule runs outside the sandbox, with your own
> file and network access. Keep each pattern as narrow as the skill needs.

A missing file stops the session. A file Codex cannot parse stops collection, because
`codex execpolicy check` reads it first. Both happen before any spend, and under `--dry-run` too.
Every record names the approval mode and each rules file with a digest of its contents, and the
session page shows them.

An unpriced model stops the sweep at collection, before any spend. Add a price row
to the same ini block, naming the harness that runs the model, in USD per million
tokens (ADR 0030, ADR 0050). A row with `from=`/`to=` applies only to runs stamped
inside `[from, to)`:

```toml
xharness_prices = [
    "codex/gpt-5.6-luna: input=0.20 output=1.20 cache_read=0.02 long_context_above=272000 long_input=0.40 long_output=1.80",
    "claude/claude-sonnet-5: input=3.00 output=15.00 from=2026-10-01",
]
```

Some providers bill a long prompt at higher rates: OpenAI prices a call whose prompt
exceeds 272K tokens (cached input included) at the long-context rates for the whole
call. State that tier with `long_context_above` and the `long_*` keys. Every call is
priced on its own prompt, from the per-call ledger, so one long call in a run is billed
correctly beside many short ones (ADR 0051).

The bundled rates are dated records, one `xharness_analysis/derive/prices/prices-YYYYMMDD.toml` per
interval, curated from LiteLLM's feed with `make prices`. Every run is priced from the
record in effect on the day it ran, so a replay reproduces the bill it had then. Each
estimate's `rates_applied` names the record, its interval and any long-context tier,
and `long_context_calls` counts the calls billed at that tier.

----

## How it works

```mermaid
flowchart LR
    CASE["eval_*.py case"]
    PLUG["plugin/<br/>collect, expand matrix"]
    WS["model/workspace.py<br/>pristine copy"]
    RUN["harness/<br/>ClaudeHarness | CodexHarness | KiroHarness"]
    LOG["session log<br/>this run's own"]
    NORM["SessionLog.to_result<br/>RunResult"]
    PRICE["runtime/pipeline.derive<br/>price, coverage, case"]
    GRADE["case assertions"]
    REP["report.json"]

    CASE --> PLUG --> WS --> RUN --> LOG --> NORM --> PRICE --> GRADE --> REP

    classDef new fill:#7c3aed,color:#fff
    classDef data fill:#0f766e,color:#fff
    classDef good fill:#047857,color:#fff
    class CASE,PLUG,WS,RUN new
    class LOG,NORM data
    class PRICE,GRADE,REP good
```

One cell flows left to right: a case is expanded into cells, each cell gets a fresh
workspace, the CLI runs, its own log is located and normalised, priced, graded, and
reported. The hard part is the middle: the CLIs need different contracts to tie a
verdict to the right log. [ARCHITECTURE.md](ARCHITECTURE.md) explains each.

### Analysing sessions without running evals

Folding, pricing and analysing a session log never needs pytest. That code lives in its
own package, [`xharness-analysis`](packages/xharness-analysis/README.md), which ships inside
this plugin's wheel and is not published separately (ADR 0087). Its `xharness-analysis` command reads
captured sessions and the sessions Claude Code, Codex and Kiro leave on any machine:

```sh
uvx --from pytest-xharness-eval xharness-analysis analyse --latest 1 --pretty
```

Upgrading from a release before the split changes nothing on disk:
`result.json`, `history.json` and the report keep their shape, and a cache built before it
replays unchanged. The names `pytest_xharness_eval` exports at its top level (`RunResult`,
`Usage`, `pricing`, `skillcov`, `normalise`, `records` and the rest) still resolve. Only
imports of the moved modules by their old path change:

| Before | After |
|---|---|
| `pytest_xharness_eval.model.runresult`, `.model.clock`, `.model.catalogue` | `xharness_analysis.runresult`, `.clock`, `.catalogue` |
| `pytest_xharness_eval.derive.*` | `xharness_analysis.derive.*` |
| `pytest_xharness_eval.harness.normalise`, `.threads`, `.records` | `xharness_analysis.dialect.normalise`, `.threads`, `.records` |
| a harness's `session_from_capture`, `classify`, `census`, `shell_tools` | the same on `harness.get(name).dialect` |
| `CaseRef.of(case, ...)` | `case.ref(...)` |

----

## What it does not do

- It does not replay recorded runs. Every cell invokes the real CLI (ADR 0002).
- It does not give the agent a git repository. The workspace is a plain copy of the
  fixture, so skills that read git history are out of scope (ADR 0004).
- It does not mock any CLI, in tests or in evals.
- It does not price an unknown model as zero. It refuses to run (ADR 0007).
- It does not throttle providers. `-n N` runs N cells at once; each cell is
  isolated (own workspace, own `CODEX_HOME` or `KIRO_HOME`, own Claude session). If a provider
  rate-limits you, `-n 2 --dist loadgroup` keeps each harness's cells on one
  worker (parallel across harnesses, serial within one).

----

## Development

Build, test and release instructions live in [CONTRIBUTING.md](CONTRIBUTING.md).

----

## Read next

- [The documentation site](https://neozenith.github.io/pytest-xharness-eval/): a tutorial, how-to guides, generated reference pages and the design explained. Build it locally with `make site`, or serve it with `make site-serve`; its source is `docs-site/` (ADR 0091)
- [docs/rollout.md](docs/rollout.md): what a rollout leaves you, the `CaseOutput` a grader is handed, every `RunResult` field it can assert on, the bundled `check_*` verifiers, and the goldens convention
- [docs/token-accounting.md](docs/token-accounting.md): how `accumulative_billed_tokens` (billed across turns) and `peak_context_tokens` (the largest prompt) are derived from what each provider reports, with a worked session
- [ARCHITECTURE.md](ARCHITECTURE.md): why the CLIs need different capture
  contracts, how pricing works, and the vocabulary the code uses.
- [AGENTS.md](AGENTS.md): operating instructions and hard boundaries for agents.
- [docs/adrs/README.md](docs/adrs/README.md): the decision index.

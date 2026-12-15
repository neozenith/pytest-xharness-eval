---
hide:
  - navigation
  - toc
---

<div class="hero" markdown>

# XHarnessEval { .visually-hidden }

<img class="wordmark" src="assets/logo-wordmark-light.svg#only-light" alt="XHarnessEval">
<img class="wordmark" src="assets/logo-wordmark-dark.svg#only-dark" alt="XHarnessEval">

<p class="lead">Write an agent eval once. Run it against <code>claude</code>, <code>codex</code> and <code>kiro-cli</code>, across the models you name, and grade what each one left behind.</p>

[Run your first eval](tutorial/index.md){ .md-button .md-button--primary } [Browse the how-to guides](how-to/index.md){ .md-button }

</div>

`pytest-xharness-eval` is a pytest plugin.
*XHarness* is short for **cross harness**: one eval, crossed with every harness you sweep.
It drives three agent CLIs headlessly:

- `claude`
- `codex`
- `kiro-cli`

<img class="architecture" src="assets/architecture-light.svg#only-light" alt="An eval suite expands into a matrix of cells. Each cell runs claude, codex or kiro-cli in a fresh workspace. Its own session log is folded into a RunResult, priced, graded pass, fail or error, and kept for the analyzers.">
<img class="architecture" src="assets/architecture-dark.svg#only-dark" alt="An eval suite expands into a matrix of cells. Each cell runs claude, codex or kiro-cli in a fresh workspace. Its own session log is folded into a RunResult, priced, graded pass, fail or error, and kept for the analyzers.">

Each **cell** of the matrix is one harness, one model, one effort rung and one treatment.
Every cell runs the real CLI and **spends real money**.
No cell is graded from a recording.
Preview the cells with `--dry-run` first: it checks every model is priced and invokes nothing.

## What you get from one run

| You get | Where it comes from |
| --- | --- |
| A verdict per cell: `pass`, `fail` or `error` | Your grader, a plain Python function with `assert`s |
| The cost in USD | The plugin's own dated price records, not the CLI's claim |
| Tokens by tier, per model call | The CLI's own session log, folded into a `RunResult` |
| Which skill files the agent loaded and ran | Skill coverage, read from the same log |
| Evidence you can re-read for free | `.xharness_eval_cache/results/`, one directory per session |

## Find your next page

<div class="grid cards" markdown>

- **[Run your first eval](tutorial/index.md)**

    Install the plugin, write a skill and one case, then preview it for $0.

- **[Write a case](how-to/write-a-case.md)**

    Declare a task, grade the workspace, and start from the shared checks.

- **[Look up an option](reference/options.md)**

    Every flag and ini key, generated from the plugin itself.

- **[Understand the design](explanation/architecture.md)**

    Why every grade stays tied to a real, priced session log.

</div>

## What it does NOT do

- **It never grades a run that did not happen.**
  A cell with no session log, or a mismatched session id, errors.
  `check_rollout` fails a run with a non-zero exit or zero billed tokens.
- **It never prices an unknown model as zero.**
  A catalogued model with no price row is priced from LiteLLM's feed at collection.
  One the feed lacks stops the sweep before anything is spent.
- **It does not prescribe grading.**
  You write the grader; the plugin hands you the run record and the workspace.
- **It does not give an agent git history.**
  A workspace is a plain copy of the fixture, so a skill that needs a diff is out of scope.

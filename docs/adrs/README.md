# Architecture decision records

One file per decision, numbered in the order they were settled.
Records 0001 to 0013 were settled while the plugin was still a package inside the first project that used it.
Records from 0014 on were made after it became the standalone `pytest-xharness-eval` package.

Each record is authored by hand as `NNNN-slug.md`, copied from [TEMPLATE.md](TEMPLATE.md).
Add a row here in the same change: `make adrs-check` fails when a current record is missing from this index.

- **Accepted** records hold now.
  An accepted argument is never rewritten; a later record supersedes it.
- **Proposed** records settle nothing until the maintainer reads and accepts them.
- **Superseded** records live in [superseded/](superseded/) and are listed last, each with its successor.

A record's own status line and `relates_to` field say what it refines or supersedes.

## Current records

| ADR | Decision | Domain | Status |
| --- | --- | --- | --- |
| [0001](0001-ship-as-a-pytest-plugin.md) | Ship as a pytest plugin with per-skill opt-in evals | packaging | accepted |
| [0002](0002-every-cell-invokes-the-real-cli.md) | Every eval cell always invokes the real CLI | evidence | accepted |
| [0004](0004-workspace-is-a-plain-copy.md) | A workspace is a plain copy of the fixture tree, with no git context | collection | accepted |
| [0005](0005-private-codex-home-per-run.md) | A private per-run CODEX_HOME, seeded with the credential files | harness | accepted |
| [0006](0006-local-price-table-is-authoritative.md) | A local prices.toml is authoritative, with an optional upstream seed | pricing | accepted |
| [0007](0007-unpriced-model-aborts-before-spend.md) | An unpriced model aborts at matrix expansion and never prices as zero | pricing | accepted |
| [0008](0008-evals-are-eval-prefixed-modules.md) | Evals are `eval_*.py` modules collected by a directory-scoped hook | collection | accepted |
| [0010](0010-matrix-options-and-dry-run.md) | Global default matrix, per-case override, and --model / --cli / --dry-run | collection | accepted |
| [0011](0011-inject-skill-through-each-cli-path.md) | The skill under test loads through each CLI's own skill path | harness | accepted |
| [0012](0012-grading-is-composable-not-prescribed.md) | Grading semantics are not prescribed; the plugin supplies primitives | grading | accepted |
| [0013](0013-verifiers-are-python-beside-the-case.md) | Custom verifiers are Python modules beside the case | grading | accepted |
| [0014](0014-register-through-the-pytest11-entry-point.md) | Register through the pytest11 entry point of an extracted package | packaging | accepted |
| [0015](0015-harness-is-the-axis-and-the-project-owns-the-matrix.md) | Harness is the axis name, and the project owns the default matrix | collection | accepted |
| [0016](0016-results-travel-on-the-test-report.md) | Results travel on the test report, and cells group by harness | collection | accepted |
| [0017](0017-distributed-through-pypi-with-trusted-publishing.md) | Distribute through PyPI with trusted publishing, released from a GitHub Release | packaging | accepted |
| [0018](0018-fixtures-directory-and-metrics-history.md) | Fixtures live under evals/fixtures/, and every live cell appends to a metrics history | collection | accepted |
| [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md) | Every run carries a per-call ledger, tokens are reported as context and billed, and cache writes price by TTL | accounting | accepted |
| [0020](0020-captured-report-is-a-static-microsite.md) | `captured/report.html` is a static microsite over the captured JSON | report | accepted |
| [0021](0021-metric-names-carry-unit-and-provenance.md) | Metric names carry their unit and their source; the report has a named vocabulary and addressable ids | accounting | accepted |
| [0022](0022-record-kind-catalogue-and-skill-coverage.md) | A catalogued record kind per log line, and skill file coverage per run | accounting | accepted |
| [0023](0023-turn-boundaries-skill-ignore-and-replay.md) | A turn owns its tools' results, skills declare what is not decision surface, and captures replay without spend | evidence | accepted |
| [0024](0024-context-window-metrics-injected-messages-and-design-tokens.md) | Context window consumption and timing are first-class metrics, injected messages are not prompts, and the report is design-token themed and can be written standalone | accounting | accepted |
| [0025](0025-results-name-their-case-and-charts-have-a-log-line-axis.md) | A result names the case that produced it, and the per-turn charts have a session-log-line axis | report | accepted |
| [0026](0026-skill-ignore-lives-in-the-pytest-config.md) | What is not decision surface is declared in the project's pytest config, not in a dotfile beside the skill | storage | accepted |
| [0027](0027-coverage-follows-the-shells-working-directory.md) | Skill coverage follows the shell's working directory | accounting | accepted |
| [0028](0028-report-is-built-from-a-component-workspace.md) | The report page is built from a component workspace and shipped as one file | report | accepted |
| [0029](0029-the-billed-sum-is-named-accumulative-billed-tokens.md) | The billed sum is named `accumulative_billed_tokens` | accounting | accepted |
| [0030](0030-price-rows-live-in-the-pytest-config.md) | Project price rows live in the pytest config, not in a prices.toml beside it | pricing | accepted |
| [0031](0031-plotly-tamagui-and-a-deeplink-permutation-matrix.md) | The report draws with Plotly on a Tamagui base, every state deeplinks, and a Playwright matrix sweeps them all | report | accepted |
| [0032](0032-all-run-output-consolidates-under-a-cache-dir.md) | All run output consolidates under `.xharness_eval_cache/`, and the report is one combine step | storage | accepted |
| [0033](0033-subagent-transcripts-are-captured-and-billed.md) | Subagent transcripts are captured evidence, and their tokens are billed | evidence | accepted |
| [0034](0034-a-harness-is-a-class-and-the-registry-is-the-only-dispatch.md) | A harness is a class, the registry is the only dispatch, and the layers are named | harness | accepted |
| [0035](0035-the-nouns-carry-their-own-invariants.md) | The nouns carry their own invariants | architecture | accepted |
| [0036](0036-a-folding-constructor-declares-its-keyword-fields.md) | A folding constructor declares its keyword fields | architecture | accepted |
| [0037](0037-the-emitted-records-are-types-and-the-cache-tree-has-one-owner.md) | The emitted records are types, and the cache tree has one owner | storage | accepted |
| [0038](0038-a-tolerant-reader-still-honours-its-declaration.md) | A tolerant reader still honours its declaration | architecture | accepted |
| [0039](0039-the-package-listing-is-the-architecture.md) | The package listing is the architecture | architecture | accepted |
| [0040](0040-the-plugin-is-a-hook-manifest.md) | The plugin is a hook manifest, and each job behind it is a module | architecture | accepted |
| [0041](0041-the-vocabulary-is-a-domain-noun-and-the-manifest-is-a-manifest.md) | A shared vocabulary is a domain noun, and a manifest exports nothing of its own | architecture | accepted |
| [0042](0042-the-overview-is-filtered-by-the-url.md) | The overview is filtered by the URL, and the summary aggregates the chart's own groups | report | accepted |
| [0043](0043-the-overview-tables-are-budgeted-to-one-screen.md) | The overview's tables are budgeted to one screen, and the aggregate has a decomposition as well as an accumulation | report | accepted |
| [0044](0044-a-skill-is-invoked-the-way-its-user-invokes-it.md) | A skill is invoked the way its user invokes it, in each harness's own syntax | harness | accepted |
| [0045](0045-the-verifiers-ship-with-the-plugin.md) | The verifiers ship with the plugin, and a rollout has one documented surface | grading | accepted |
| [0046](0046-a-golden-is-compared-facet-by-facet-within-a-declared-tolerance.md) | A golden is compared facet by facet, and every facet declares its tolerance | grading | accepted |
| [0048](0048-coverage-reads-the-command-the-shell-ran.md) | Coverage reads the command the shell ran, and expands what only the shell knew | accounting | accepted |
| [0049](0049-effort-is-the-third-matrix-axis.md) | Effort is the third matrix axis, and a bad rung stops the sweep before it spends | collection | accepted |
| [0050](0050-prices-are-dated-records-in-usd-per-mtok-grouped-by-harness.md) | Prices are dated records in USD per MTok, grouped by harness, and a run is priced on the day it ran | pricing | accepted |
| [0051](0051-long-context-is-a-tier-priced-per-call-and-records-are-curated.md) | Long context is a price tier billed per call, and price records are curated from LiteLLM | pricing | accepted |
| [0052](0052-scope-is-a-boundary-not-a-roster.md) | Scope is a boundary, not a roster, so a new release arrives without an edit | pricing | accepted |
| [0053](0053-the-test-suite-mirrors-the-system-it-tests.md) | The test suite is concise and mirrors the structure of the system it tests | architecture | accepted |
| [0055](0055-treatment-is-an-opt-in-axis-layered-over-the-fixture.md) | Treatment is an opt-in axis layered over the fixture, and every treatment is swept beside its control | collection | accepted |
| [0056](0056-a-run-is-credited-with-its-subagents-work.md) | A run is credited with its subagents' work, at the turn that spawned them | accounting | accepted |
| [0057](0057-each-harness-declares-a-model-catalogue.md) | Each harness declares a model catalogue, with a hand-curated family tier frozen at release | collection | accepted |
| [0058](0058-the-default-matrix-is-the-catalogue-under-a-cost-limit.md) | The default matrix is the catalogue under an output-rate limit that a project raises to opt in | collection | accepted |
| [0059](0059-the-model-catalogue-is-one-config-file-beside-the-prices.md) | The model catalogue is one config file beside the price records, not a list on each harness class | collection | accepted |
| [0060](0060-an-unpriced-model-is-priced-live-into-the-cache.md) | An unpriced model is priced live from LiteLLM's feed into a cached dated record, and only then refused | pricing | accepted |
| [0061](0061-the-session-table-scrolls-and-the-reader-picks-its-columns.md) | The session table scrolls sideways, and the reader picks which columns it shows | report | accepted |
| [0062](0062-a-finished-cell-removes-its-workspace.md) | A finished cell removes its workspace, and a project can keep them for inspection | storage | accepted |
| [0063](0063-a-run-that-never-reached-the-model-is-an-error.md) | A run that never reached the model is an error, and a model that ignores effort refuses a rung | grading | accepted |
| [0064](0064-a-run-killed-at-the-wall-fails-if-active-and-errors-if-stalled.md) | A run killed at the timeout keeps its evidence, fails if it was still working, and errors if it had stalled | grading | accepted |
| [0065](0065-a-subagent-is-priced-at-its-own-models-rates.md) | A subagent is priced at its own model's rates, from the final usage of each call | pricing | accepted |
| [0066](0066-a-harness-says-what-commands-a-shell-call-ran.md) | A harness says which commands a shell call ran | accounting | accepted |
| [0067](0067-a-priced-release-is-catalogued-or-excluded-before-it-is-curated.md) | A priced first-party release is catalogued or excluded before the curator writes it | pricing | accepted |
| [0068](0068-imports-stay-in-the-top-import-section.md) | Imports stay in the top import section and Ruff checks the whole repository | architecture | accepted |
| [0069](0069-decisions-endpoint-rates-do-not-price-agent-runs.md) | Decisions endpoint rates do not price agent runs | pricing | accepted |
| [0070](0070-pricing-updates-start-with-a-manual-check.md) | Pricing updates start with a manual Makefile check | pricing | accepted |
| [0071](0071-a-cell-is-judged-by-its-important-metrics-over-its-samples.md) | A cell is judged by its Important Metrics, each reduced over the cell's samples by its own aggregates | report | accepted |
| [0072](0072-every-subagent-is-linked-to-its-spawn-or-the-fold-stops.md) | Every subagent is linked to the record that spawned it, or the fold stops | harness | accepted |
| [0073](0073-a-tool-call-is-timed-and-costed-as-issued-and-as-carried.md) | A tool call is timed, and costed both as issued and as carried in context, and so is the skill under test | accounting | accepted |
| [0074](0074-a-case-may-be-a-scenario-and-its-fixtures-may-be-generated.md) | A case may be a scenario with no skill, and its fixtures may be generated, hunted for and promoted | collection | accepted |
| [0075](0075-an-analyzer-is-a-checker-over-every-sample.md) | An analyzer is a checker over every sample, run after the sweep and on demand | grading | accepted |
| [0076](0076-a-cell-is-planned-once-and-every-check-is-classified-by-one-rule.md) | A cell is planned once at collection, and every check is classified by one rule | architecture | accepted |
| [0077](0077-published-cache-lifetime-rates-are-preserved.md) | Published cache lifetime rates are preserved without inventing usage | pricing | accepted |
| [0078](0078-a-credit-metered-harness-is-priced-from-its-metered-credits.md) | A credit-metered harness is priced from the credits its session log meters | pricing | accepted |
| [0079](0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) | Log analysis and costing is a workspace package released in lockstep with the plugin | packaging | accepted |
| [0080](0080-a-subagent-interval-is-its-observed-transcript-span.md) | A subagent's interval is its observed transcript span | accounting | accepted |
| [0081](0081-the-default-output-rate-limit-is-40.md) | The default output-rate limit is 40, so the apex tier stays out of the default matrix | collection | accepted |
| [0082](0082-subagent-time-is-the-union-of-observed-spans.md) | A run's subagent time is the union of its subagents' observed spans, unknown when any span is | accounting | accepted |
| [0083](0083-suites-live-under-an-evals-root-and-a-skill-ships-whole.md) | Suites live under an evals root, and a skill folder ships whole | collection | accepted |
| [0084](0084-a-workspace-sees-nothing-of-its-enclosing-repository.md) | A workspace sees nothing of the repository that encloses it | harness | accepted |
| [0086](0086-a-project-permits-a-harness-past-its-sandbox-and-its-reviewers-are-free.md) | A project permits a harness past its sandbox, and its reviewers are free | harness | accepted |
| [0087](0087-one-distribution-carries-the-plugin-and-its-analysis-module.md) | One distribution carries the plugin and its analysis module | packaging | accepted |
| [0088](0088-records-are-authored-as-markdown.md) | Decision records are authored as markdown, one file each, with no generated twin | docs | accepted |
| [0089](0089-slopstopper-gates-the-authored-records.md) | remark-lint-slopstopper gates the authored records, four rules deferred to issue 33 | docs | accepted |
| [0090](0090-kiro-folds-per-metered-request.md) | A Kiro run is folded per metered request where its log meters requests | accounting | accepted |
| [0091](0091-docs-site-on-github-pages.md) | The documentation site is MkDocs Material, built strictly and published to GitHub Pages | docs | proposed |

## Superseded records

| ADR | Decision | Superseded by |
| --- | --- | --- |
| [0003](superseded/0003-runresult-is-a-stdlib-dataclass.md) | RunResult is a stdlib dataclass serialised to JSON | [0079](0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) |
| [0009](superseded/0009-register-via-rootdir-conftest.md) | Register the plugin from the rootdir conftest.py | [0014](0014-register-through-the-pytest11-entry-point.md) |
| [0047](superseded/0047-adrs-are-authored-as-data-and-their-markdown-is-generated.md) | ADRs are authored as data, and the argument travels verbatim | [0088](0088-records-are-authored-as-markdown.md) |
| [0054](superseded/0054-decision-records-pass-the-prose-gates.md) | Decision records pass the prose gates, and their shape may change while their argument does not | [0085](superseded/0085-decision-records-pass-remark-lint-slopstopper.md) |
| [0085](superseded/0085-decision-records-pass-remark-lint-slopstopper.md) | Decision records pass remark-lint-slopstopper, four rules deferred to issue 33 | [0089](0089-slopstopper-gates-the-authored-records.md) |

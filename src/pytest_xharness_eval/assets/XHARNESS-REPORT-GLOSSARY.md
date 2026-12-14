# xharness report glossary

The names on this page are the vocabulary for talking about `report.html`. Every
element carries its CamelCase name in the page (the small monospace tag beside a
heading, or the element's `id`), every metric keeps its `snake_case` JSON key, and
every session and turn has an id you can copy from the page and paste into a URL.

## Ids

| Id | Form | Example | Where to find it |
|----|------|---------|------------------|
| `SessionId` | the harness-minted session UUID (Claude `--session-id`; Codex rollout id) | `87c58138-7c63-4c22-8eed-337d1b7cbd12` | the dashed badge in `SessionTitle`; click to copy. `SessionRow` carries it as `data-sid` but no longer prints it: the row opens the `SessionView` that does |
| `SessionTurnId` | `<SessionId>/t<N>`, `N` = 1-based model call | `87c58138-7c63-4c22-8eed-337d1b7cbd12/t3` | the dashed badge in `SessionTurnRow`; click to copy |
| `RecordCard` anchor | `L<line>` | `#L42` (element id inside the page) | each record card's `id`; the card header says `line 42` |

A unique prefix of a `SessionId` is accepted everywhere a full one is (`87c58138`).
Shorthand in conversation: `S:87c58138` for a session, `S:87c58138/t3` for a turn,
`S:87c58138/t3/L42` for one record of that turn.

## URL routes (stateful deep links)

```text
report.html                                           SweepOverview
report.html?sort=turns&dir=desc                       SweepOverview, SessionTable sorted by that column
report.html?ssort=cost&sdir=desc                      SweepOverview, SessionSummaryTable sorted by that column (a metric id, or a key column)
report.html?skill=discovery                           SweepOverview, only that skill
report.html?harness=claude,codex                      SweepOverview, either harness (comma-separated multi-select)
report.html?effort=high,xhigh                         SweepOverview, either effort rung (ADR 0049)
report.html?treatment=control,lean-ci                SweepOverview, the control beside one treatment (ADR 0055)
report.html?tier=3                                    SweepOverview, every family tier 3 model, whichever harness ran it (ADR 0057)
report.html?skill=discovery&harness=claude&model=claude-opus-5   several at once (OR within a facet, AND across facets)
report.html?session=<SessionId>                       SessionView, summary view
report.html?session=<SessionId>&view=detailed         every SessionTurnDetails expanded
report.html?session=<SessionId>&turn=3                turn 3 expanded and scrolled into view
report.html?session=87c58138&turn=3&view=detailed     prefix form, both at once
report.html?session=<SessionId>&axis=line             the four charts on the session-log-line axis
report.html?session=<SessionId>&rec=raw               every RecordCard as raw JSON
report.html?session=<SessionId>&line=17               log line 17's RecordCard, its turn opened, flashed
report.html?…&theme=dark                              forced theme, on any route
```

Full History-API routes, no fragment router: navigating pushes a real history entry
(back/forward walk the pages you visited) and in-place controls rewrite the current
entry, so the address bar is always a link to what you are looking at. Query
strings, not path segments, because this one static file must route with zero
server rewrites and over `file://` (ADR 0020, ADR 0031). A param absent from the
URL means its default — the URL alone reproduces the whole state — and a legacy
`#session=…` fragment link is upgraded to its query form on load.
`lib/permutations.ts` enumerates the covering matrix of these states for the
Playwright sweep, one deterministic slug per state, including the two empty states a
real sweep produces (a harness × model pair and a harness × effort pair that match no
session), one family tier that more than one harness ran, and on a treated sweep the control beside one treatment. An absent `skill`, `harness`,
`model`, `effort`, `treatment` or `tier` means **every** value of that facet, and so does a present-but-empty one
(`?skill=`); a value the sweep does not contain matches nothing, so a stale filter
deeplink lands in a visible empty state rather than silently showing everything
(ADR 0042). A rung-less cell can never be selected by `effort`, but a control can be by `treatment`: the
untreated arm is a measured baseline, not an absence, so it is selected by the reserved word
`control` (`?treatment=control`), exactly like a named treatment (ADR 0055). `tier` takes a
`family_tier` as its digits (`?tier=3`, `?tier=3,4`) and cuts across providers; like a missing
rung, a model the catalogue never described has no tier, so it is never an option and never
selected by one (ADR 0057).

## Turn boundaries

A `SessionTurn` is one model API call. Its `records` (the log lines shown under
`TurnRawRecords`) are, by cause rather than by file order:

- the call's own records (Claude: every content block of that `message.id`; Codex:
  everything between the previous `token_count` and its own);
- the results of the tools **that turn issued**, matched by `tool_use_id`, even when
  Claude Code wrote them between the turn's later blocks;
- the harness records written while that turn was in progress; records before the
  first call belong to the first call.

So each turn's lines are one contiguous range, shown in `SessionTurnRow` and in the
`TurnRawRecords` heading. `results in` keeps its own meaning: what entered the
turn's context, which is the previous turn's results.

## Design tokens and standalone reports

`report.tokens.json` sits beside `report.html` and is the page's palette: per-theme
colours (`bg`, `panel`, `ink`, `muted`, `line`, `accent`, `good`, `bad`, `warn`,
`code`, `grid`, `axis`, `plot`), the chart `series`, the `waterfall` colours, the
highlight.js style, the `fonts`, and the `categories` pill colours. Edit it and
refresh. To brand every report, point the project at your own file:

```toml
[tool.pytest.ini_options]
xharness_report_design_tokens = "branding/xharness.tokens.json"
xharness_report_inline = false
```

or per run: `pytest ... --xharness-report-design-tokens FILE`, `make evals-replay`
with `--design-tokens FILE`. A missing or malformed file is an error.

`--xharness-report-inline` (ini `xharness_report_inline`, replay `--inline`) writes a
standalone `report.html` with the index, every result and log, and the tokens
embedded; it opens over `file://` and needs no server, at the cost of size and of
going stale when a cell re-runs. The CDN libraries (Plotly, highlight.js, ansi_up)
are still fetched.

## Replay (no spend)

```text
uv run -m pytest_xharness_eval.replay .xharness_eval_cache
make evals-replay SKILL=<skill>
```

Rebuilds every `.result.json` from its captured log and stored envelope, re-prices,
re-annotates skill coverage against the current tree and ignore rules, rewrites the
matching `history.jsonl` lines (verdict, timestamps, wall clock kept), and regenerates
`index.json` and `report.html`. Use it after a plugin change or an `xharness_skill_ignore` edit.

## Metrics

| Metric (JSON key) | Definition | Calculation |
|-------------------|------------|-------------|
| `estimated_cost_usd` | this plugin's price-table estimate | `Σ over calls Σ tier_tokens × rate ÷ 1e6` using `rates_applied` (USD per MTok), where each call uses the `long_context` rates if its prompt (input + cache read + cache write) exceeds `long_context.above_prompt_tokens`, else the base rates; cache writes tagged `ephemeral_1h` at `cache_write_1h`, the rest at `cache_write` |
| `long_context_calls` | calls billed at the long-context tier | count of calls whose prompt exceeded the row's threshold; `0` when the row has no tier; null while unpriced |
| `harness_reported_cost_usd` | what the harness CLI itself said the run cost | Claude: `total_cost_usd` from the stdout envelope (includes a ~$0.001 session-title side call); Codex: none |
| `rates_applied` | provenance of the estimate | per-tier USD per million tokens (`unit: usd_per_mtok`), the `harness` and `model` the row is keyed by, its source (`xharness_prices` for an ini row, the bundled `prices-YYYYMMDD.toml` record otherwise), the `effective_from` / `effective_to` interval the row held over (null when open), the `long_context` tier (`above_prompt_tokens` and its published rates, or null), and when it was applied. `credit` is USD per metered credit (`credit_unit: usd_per_credit`), or null where the row prices no credits (ADR 0078). `cache_write_12h` retains the published 12-hour rate, or null when unstated; Codex captures do not report a write-lifetime split, so this rate does not imply observed 12-hour usage (ADR 0077). A result written before ADR 0050 has no `unit` and states its rates per token; the page shows both per MTok |
| `accumulative_billed_tokens` | every billed token | `Σ over turns (input + output + cache_read + cache_write)`; the cached prefix counts once per turn that re-read it, so on a long run this exceeds the context window many times over; it is a spend figure, never a context figure |
| `baseline_tokens` | the harness's own prompt before the agent acts | `input + cache_read + cache_write` of turn 1 |
| `turns` | model API calls | Claude: distinct `message.id`; Codex: `token_count` events. `reported_turns` is the CLI's own count (Claude: tool calls + 1; Codex: tasks, always 1) |
| `tool_calls` | tool invocations issued | Claude: `tool_use` blocks; Codex: completed `CommandExecution` / `FileChange` / `Extension` items |
| `treatment` | the named treatment layered over the case's fixture (ADR 0055) | null on an `index.json` row and a `result.json` for the **control** (the untreated arm every treated case also sweeps), `""` on a history line; an index written before the axis has no key, and the page folds all three to the control. The page names the control `control` wherever a label is needed, sorts it before every treatment (then treatments alphabetically), and appends `+<treatment>` to a treated arm's label, as the cache's `{model}[--{effort}][+{treatment}]` directory does |
| `line` | the model's product line, from the model catalogue (ADR 0057) | `haiku`, `sonnet`, `opus`, `fable` (claude); `luna`, `terra`, `sol`, `astra` (codex). Null on a model the catalogue never described and on every session captured before it; the page folds an absent key or `""` to null |
| `family_tier` | the model's numbered role in its provider's lineup (ADR 0057) | hand-curated, `1` the smallest: 1 = haiku/luna, 2 = sonnet/terra, 3 = opus/sol, 4 = fable/astra. A number, never a name, because lineup names get reassigned while the numbers keep sliding; the number is what compares providers ("every tier 3 model"). Null exactly where `line` is. The page filters by it (`?tier=`), marks it `T<n>` (`TierBadge`) inside the `model` cell of both tables, and never groups by it: it is a property of the model, not a partition |
| `released` | the model's release date (ADR 0057) | ISO `YYYY-MM-DD`; null when the catalogue does not say. Shown on `TierBadge`'s title and in the `SessionMetaTable` |
| `approval` | how the harness answered its own approval requests (ADR 0086) | `auto-review` for Codex's `--approve-for-me`; null when the project set no mode, `""` on a history line. Shown in the `SessionMetaTable` |
| `rules` | the permission rules files the harness was given (ADR 0086) | one `<name>@<digest>` per file, the digest over its contents, so an edited file reads as a different one; empty when none |
| `approval reviews` | what the automatic reviewer used (ADR 0086) | from the result's `reviewers`: completed reviews, the model, and its tokens. Reviewer models are free, so these tokens are in no other figure on the page |
| `wall_ms` | harness wall clock around the subprocess | `time.monotonic()`; `duration_ms` is the CLI's self-reported figure |
| `case` (on the result) | which question produced the run | `suite` (the `eval_*.py` path), `name`, `skill`, `fixture`, `task`, `prompt`; history carries all but the two strings |
| `task` | what the case declared, in the words a user would use *after* naming the skill | identical on every arm of a case; the case's `@evalcase(task=...)` (ADR 0044) |
| `prompt sent` | what actually reached the CLI | the harness's own invocation rendered around `task` — `/<skill> <task>` for claude, `$<skill> <task>` for codex. Differs per arm by design (ADR 0044) |
| per-turn `context_tokens` | the prompt that one turn processed | `input + cache_read + cache_write` of that turn (shown only in `SessionTurnRow`) |
| `context_window` | the model's context window as the harness reported it | Claude: `modelUsage[<model>].contextWindow`; Codex: `model_context_window` |
| per-turn `context_pct` | how full the window was for that turn | `context_tokens / context_window`; measured by the provider, so earlier thinking the server kept or dropped is already inside it |
| `peak_context_tokens` | the largest prompt any one turn processed | `max(context_tokens)` over turns; the token figure behind `context_window_pct`, on the history line and the index. The full derivation, with provider quotations and a worked session, is `docs/token-accounting.md` in the plugin repository |
| `context_window_pct` | peak consumption, the top-level figure | `peak_context_tokens / context_window`; always read with `context_window` |
| `final_context_pct` | where the run ended | `(last turn's context_tokens + its output_tokens) / context_window` |
| `ttft_ms` | time to first token | Claude: envelope `ttft_ms`; Codex: `task_complete.time_to_first_token_ms` |
| `output_tokens_per_sec` | generation rate | output tokens over `api_duration_ms` (Claude `duration_api_ms`; Codex `task_complete.duration_ms`), else agent `duration_ms` |
| per-turn `latency_ms`, `output_tokens_per_sec` | how long a turn took | wall time from the previous log record to the turn's first record (request + generation; on Claude this includes harness time between tool result and request), and output over it |
| `record_kinds` | census of the session log | count of log lines per record kind (see the catalogue below) |
| `compactions` | how many times the run compacted its context (ADR 0071) | the records of the `compaction` category in `record_kinds`: Claude's `system` record with `subtype: compact_boundary`, Codex's `compacted` record. Primary thread only. Null on a history line written before it |
| `reasoning_share` | how much of the output was reasoning (ADR 0071) | `reasoning_tokens / output_tokens` over the whole run, in `[0, 1]`; both providers bill reasoning inside output. Claude reports it as `usage.output_tokens_details.thinking_tokens`, Codex as `reasoning_output_tokens`. Null when nothing was generated |
| `subagents` | spawned threads, at any depth | the count of `subagents` in `result.json`; on the history line since ADR 0071. Each is linked one to one to its spawn record, or the run fails with `SubagentMismatch` (ADR 0072) |
| `subagents[].spawned_by`, `.parent`, `.depth` | where a thread sits in the spawn tree (ADR 0072) | the spawn record's id (Claude `tool_use.id`; Codex `call_id` or `CollabAgentToolCall` item id), the spawning thread's id (empty for the primary), and 1 for a thread the primary spawned |
| `subagents[].started_at`, `.ended_at`, `.duration_ms` | when a thread ran (ADR 0072) | the earliest and latest `timestamp` of its own transcript records (a fork's replay of its parent is excluded), and the milliseconds between them |
| `subagents[].output_tokens_per_sec` | a thread's generation speed (ADR 0072) | its output tokens over the summed `latency_ms` of its calls that measured one; not over `duration_ms`, which includes tool runs and waiting on its own subagents |
| `subagents[].estimated_cost_usd` | what a thread cost (ADR 0065) | its own calls priced at the rates of the model that answered it |
| `calls[].tools[].started_at`, `.ended_at`, `.duration_ms` | when a tool ran and how long it took (ADR 0073) | the log record that issued it and the record of its result, matched by tool-use id; no end when its result was never logged |
| `tool_costs[].issuing_cost_usd` | what asking for a tool cost (ADR 0073) | the billed cost of the call that issued it, in tokens or credits, over the number of tools that call issued; null when the log does not say what that call billed (Kiro subagents that ran together, ADR 0090) |
| `tool_costs[].result_tokens` | how much a tool's result added to the context (ADR 0073) | its characters over 4, bounded by the prompt growth at the call that first read it, net of the previous call's output; an estimate |
| `tool_costs[].context_cost_usd`, `.trace`, `.cache_rereads` | what keeping a tool's result cost (ADR 0073) | at every call from the one that first read it until the prompt shrank below where it entered: `result_tokens / context_tokens` of that call's prompt cost; the trace lists each call's share, and `cache_rereads` counts the later calls that read it from cache. An attribution, never added to `estimated_cost_usd`; the cost is null when the log records no prompt tokens (Kiro) |
| `skill_use` | when the skill under test was in use, and what its tool calls cost (ADR 0073) | from its first trigger (the run's own invocation of it, else the first tool call touching a skill file) to its last touch; the costs sum each touching tool call once; `{}` when nothing triggered it |
| `skill_triggered` | whether the skill under test triggered at all | `1` when `skill_use` is set, `0` on a skill case where nothing triggered it; null on a scenario case and on history lines written before it |
| `skill_cost_share`, `skill_context_cost_share` | the skill's share of the run's cost (ADR 0073) | `skill_issuing_cost_usd` and `skill_context_cost_usd` over `estimated_cost_usd`: issuing is what the calls that touched the skill cost, context what carrying their results cost; attributions inside the estimate |
| `cache_read_share` | how well the run reused its context | `cache_read / (input + cache_read + cache_write)` over the whole run, subagents included; the same figure on `result.json`; null with no prompt tokens |
| `tool_calls_by_name_all` | tool calls per name, every thread | counted off every thread's ledger, the same calls `tool_ms_by_name` and the tool cost maps sum over; `tool_calls` and `tool_calls_by_name` stay the primary thread's harness count |
| `tool_issuing_cost_usd`, `tool_context_cost_usd`, `cache_rereads` | every tool call's attributed cost, summed (ADR 0073) | `0` on a priced run that called no tool; null while unpriced, and when any tool call's cost is unknown: a Kiro run has no context cost or re-reads |
| `exit_code`, `attempted` | how the CLI ended (ADR 0063) | the CLI's exit code, and `1` when it exited cleanly or made a model call, else `0` |
| `timed_out_after_s`, `idle_before_timeout_s` | a run killed at the wall (ADR 0064) | the limit it ran into and how long its logs had been silent; null on a run that finished on its own |
| `api_duration_ms` | harness-reported API time | Claude `duration_api_ms`; Codex `task_complete.duration_ms`; null when not reported |
| `final_context_tokens`, `cache_write_5m_tokens` | where the context ended; the 5-minute cache-write tier | the last call's prompt plus its output; the 5-minute TTL part of `cache_write_tokens` where the harness reports the split |
| `credits` | what a credit-metered harness billed (ADR 0078) | the metered credits its session log records per turn (Kiro's `usage_summary`); `0` for Claude and Codex, which bill tokens. A credit-metered run carries no token counts, so its token figures are `0` and its token-derived ratios null, never estimated |
| `subagent_ms`, `subagent_max_depth`, `subagent_max_ms` | the subagents' spans (ADR 0072, ADR 0082) | wall-clock milliseconds at least one subagent ran (overlapping threads counted once, never summed), deepest `depth`, longest `duration_ms`; each `0` with no subagents, like `subagents`; both spans `null` when any thread's span is unavailable |
| `subagent_max_cost_usd`, `subagent_peak_context_pct` | the costliest and fullest thread | the largest per-thread `estimated_cost_usd` (`0` with no subagents; null while unpriced or when a thread has no estimate); each thread's largest prompt over the run's `context_window` (null without a window) |
| `subagent_token_share` | how much of the work was delegated (ADR 0071) | the subagents' `accumulative_billed_tokens` over the run's, in `[0, 1]`; `0` with no subagents; null on an empty bill |
| `subagent_cost_share` | how much of the cost was delegated (ADR 0071) | the subagents' `estimated_cost_usd`, each at its own model's rates (ADR 0065), over the run's; null while unpriced, when the run cost nothing, or when a subagent carries no estimate |
| `output_tokens_per_sec_by_model` | throughput per model that answered (ADR 0071) | per model: the output tokens of its calls that have a measured `latency_ms` over the sum of those latencies; a subagent naming no model counts under its parent's. Shown in the `SessionMetaTable` |
| `important_metrics` (on `index.json`) | every cell's samples reduced (ADR 0071) | `metrics`: the declared set, each with `id`, `label`, `field` (and `per` for a ratio), `kind`, `unit`, `why` and its `aggregates`; `cells`: per cell, its six key fields, `samples`, and each metric's aggregates by id. Written by the combine step from every session's history line; see "How `SessionSummaryTable` aggregates" |
| `skill_coverage` | which skill files the run touched | per file: `ignored` flag, `loaded` turns, `run` turns; derived `not_loaded` and `not_run` sets (ignored files excluded); `summary` counts incl. `ignored`. History carries `skill_files`, `skill_files_loaded`, `skill_scripts`, `skill_scripts_run`, `skill_not_loaded`, `skill_not_run` |

### How skill coverage is detected

The skill's files are catalogued when the suite is collected (path, kind, bytes,
sha256), excluding `node_modules/`, caches and dotfiles. Kinds: `doc`
(markdown, text), `script` (`.py .ts .js .sh .mjs`, `Makefile`), `test`
(`test_*.py`, `*.test.ts`, `conftest.py`; never expected to run), `asset` (the rest).
A tool call **loads** a file when its arguments contain `<skill>/<path>`; a shell
call **runs** a script when an interpreter (`bun`, `uv`, `python`, `node`, `bash`,
`sh`, `npx`, `./`) precedes that path; a `Skill` tool invocation loads `SKILL.md`.
Shell commands are read at the working directory the shell actually had (ADR
0027): a `cd` in a Claude `Bash` call persists into later calls until the
harness reports `Shell cwd was reset to …`, Codex execs run at their `workdir`,
and a relative path in a command running under the skill directory (`cd <skill>
&& cat SKILL.md`, then `bun run scripts/gate.ts`) counts as that skill file.

### What is not decision surface: `xharness_skill_ignore`

Files that live in the skill directory but are not part of what an agent decides
over (example galleries, lockfiles, linter configs, the skill's own tests) are
declared in the project's `xharness_skill_ignore` pytest ini key (ADR 0026), one
gitignore-style glob per line. A bare line applies to every skill; `<skill>: <glob>`
applies to the skills whose directory name matches the `fnmatch` selector, the way
pytest's `markers` lines pair a name with its text. Supported: `**`, `*`, `?`,
`{a,b}`, a trailing `/` for a directory, `#` comments; a pattern with no `/`
matches at any depth. Not supported: `!` negation, nested braces. Ignored files stay
in the catalogue flagged `ignored` (toggle "show ignored files" in
`SkillCoveragePanel`) and are excluded from every denominator and from
`not_loaded` / `not_run`.

```toml
[tool.pytest.ini_options]
xharness_skill_ignore = [
    "README.md",
    "mermaidjs-diagrams: resources/examples/**",
    "mermaidjs-diagrams: scripts/{Makefile,CLAUDE.md}",
    "mermaidjs-diagrams: scripts/*.json",
    "mermaidjs-diagrams: scripts/*.test.ts",
]
```

## Elements

| Element | Contains | Purpose |
|---------|----------|---------|
| `Report` | `ReportHeader`, `NavSidebar`, `SweepOverview`, `SessionView` | the page |
| `NavSidebar` | `NavToggle`, an Overview link, then skill → suite → harness → model (one branch per effort rung, `model · rung`, in ladder order; a cell that named no rung keeps the bare model; a treated arm is its own branch, `model · rung +treatment`, directly after its control) → one entry per session (verdict dot, case, short id); the open session lists section jump-links | the collapsible left navigation; every tree level starts collapsed (the reader opts in, and the active session's ancestors open themselves); collapse is remembered locally, never routed |
| `ReportHeader` | `ReportTitle`, `ReportMeta`, `ThemeToggle` | sticky chrome; `ReportTitle` is the report's name on the sweep and the `eval · session · harness · model [· effort]` tuple inside a `SessionView`, the rung (`ReportTitleEffort`) only when the cell was sent one, and `+treatment` (`ReportTitleTreatment`) only when it ran under one; the browser tab keeps the page's fixed title |
| `SweepOverview` | `OverviewFilters`, `SessionSummaryTable` (titled **Important Metrics**), `OverviewCharts`, `SessionTable` | every captured session at a glance, leading with how each cell did across its samples (ADR 0071); the header meta names every skill the sweep spans; the view owns the filtering and hands the same filtered cells to all three consumers |
| `OverviewCharts` | `TokenAccumulationChart` and `TokenWaterfallAggregateChart`, side by side | the pair is one question asked two ways over the same filtered population — how fast the bill grows, and where it went — so they are read against each other rather than one at a time. A `repeat(auto-fit, minmax(460px, 1fr))` grid: side by side from ~1150px, stacked below it rather than squeezed to a width their axes cannot carry, and each chart's legend wraps beneath its own plot once its column is narrower than plot + legend rail. Both notes reserve four lines so the two plots start on the same line at every width the pair is a row |
| `OverviewFilters` | one chip row per facet — skill, harness, model, effort, treatment (only on a sweep with a treated cell; `control` first, then the treatments alphabetically), tier (only on a sweep the model catalogue described; chips read `tier 3`, ascending by number) — each chip carrying its cross-filtered session count, and a status cluster holding `OverviewFiltersClear` and, set to the card's right edge, `OverviewFilterCount` | the one global filter on the overview, held in the URL, rippling through all three consumers. It is chrome, not a panel: an eyebrow heading in the page's eyebrow voice — 12/600/0.5 uppercase, muted, the same spec the `NavSidebar` sets — rather than a card title, so the data below it is not pushed down the page. `OverviewFilterCount` reads `N of M sessions` while a filter is on and `M sessions` when none is, so the selection is legible without reading the chips; a selected chip carries a mark as well as the accent, so lit and unlit are told apart at a glance and a chip is the same width either way; a facet with one distinct value says so; a chip that would select nothing is hollowed out, not hidden, and stays clickable; a *selected* value the sweep does not contain — what a stale deeplink leaves behind — still renders as a chip, lit, dashed and counting 0, so a selection is never invisible. Nothing in the bar changes size when it lights up, at any width: the chip mark is always in the DOM; `OverviewFiltersClear` is always rendered and merely hidden (`aria-hidden`, out of the tab order) while nothing is selected, so its box is reserved in both states; `OverviewFilterCount` holds a hidden sizer printing the widest sentence it can ever say, so its box is too; and each facet key holds a fixed column outside the wrapping chip box, so a wrapped chip line starts where every other chip line starts. The undo sits before the count so the count, the one part always present, holds the right edge in both states. `OverviewFilterCount` is a `role="status"` live region, so a chip toggle announces the new N of M; `OverviewFiltersClear` hands focus to the first chip as it unmounts |
| `SessionSummaryTable` | one row per cell, skill × case × harness × model × effort × treatment (two rungs of one model are two experiments, never one blended row; a control and its treated twin are two adjacent rows, the control first), with its `samples` and one column per Important Metric showing that metric's headline aggregate, every aggregate on the cell's `title`; `SummaryCount` in the title says how many groups, as `SessionCount` says how many sessions | the Important Metrics of exactly the runs `SessionTable` lists, one row per line of `TokenAccumulationChart` (ADR 0071); its measure columns are the metrics `index.json` declares, in declaration order, each head named by its headline's operation and the field it reduces (`median estimated_cost_usd`). Sortable on its OWN param pair (`ssort=`/`sdir=`), because a reader ranks groups by mean cost while ranking sessions by when they ran, and a shared pair would make every click here silently reorder the table below. Unsorted, rows come out in a fixed key order and are banded by skill, and a value repeating the row above's recedes to the muted ink so the first row of each band leads; **both the banding and the repeat muting switch off the moment a column is sorted**, because under any other order "the row above" is whatever the reader last clicked and a band would be drawing a grouping the table is no longer in. A cell that did not pass clean takes `bad` ink on its `pass rate` fraction (`passes/n`), which is this table's answer to the `VerdictBadge` rail one table below. Its rows are a readout, not links: unlike `SessionTable`'s they take no hover wash and go nowhere, which is the whole of the altitude difference between the pair. Its heads are the same `ColumnHead` component `SessionTable`'s are, so the pair's heads are one object rather than two that happen to agree: the printed label is the short form, the accessible name keeps the canonical field name beside it, and the definition reaches a pointer through the tooltip and a screen reader through `aria-describedby` on a visually-hidden span (the tooltip alone opens for pointer events only, which left the only spelling-out of `median output_tokens_per_sec` unreachable by keyboard). Nothing in its *body* is focusable, so its scroll box is itself the tab stop — `role="region"`, labelled, and focusable only while columns are actually clipped — or the data past its right edge would be reachable by pointer alone |
| `SessionTable` | one `SessionRow` per session | sortable (`sort=`/`dir=`); a row opens its `SessionView`. **Scrolls sideways inside its card when wider than it**, with no pinned column, and `SessionTableColumns` above it lets the reader turn columns off (ADR 0061). Every metric is present, but the session id is no longer a column (the row opens the view that prints it beside a `CopyId`; `data-sid` still carries it), `estimated_cost_usd` and `harness_reported_cost_usd` are one `cost` column reading the estimate with the harness's own figure as a muted signed drift from it, token counts are abbreviated (`1.5M`, `29.4k`) with the exact figure on the cell's `title`, `model` drops its vendor prefix and `case` the `eval_` every case shares, `model` prints its whole id and is followed by its own sortable `tier` column (`family_tier`), each cell a `TierBadge` (`T3`) with the line and release date on its `title` (a collapsed model's caption reads `opus-5 (tier 3)`), `effort` is the reasoning rung the CLI was asked for on that harness's own ladder and reads `–` for a cell that named none and sorts by ladder position (`low` before `max`, a rung-less cell last), `treatment` (head `treat.`) sits beside it on a treated sweep only, reading `control` for the untreated arm and sorting it first and printing its full name, and each head prints the shortest form that still reads while keeping the canonical field name in its tooltip and accessible name. `accumulative_billed_tokens (billed)` is the cross-turn billed sum and `peak ctx` reads `peak_context_tokens · context_window_pct` (the window itself on the title), two different quantities; the `coverage` column reads `loaded/files · run/scripts` |
| `SessionView` | in order: `SessionHeader`, `TokenWaterfallChart`, `ContextWindowChart`, `ReconciliationPanel`, `CostByTierPanel`, `OutputPerTurnChart`, `TurnTiersChart`, `SkillCoveragePanel`, `RecordKindsPanel`, `SessionTurnTable`, `FinalMessagePanel` | one session |
| `SessionTableColumns` | a `columns n/m` disclosure above `SessionTable`: one checkbox per column (`data-k`), with **Select all** (`data-action="select-all"`) and **Deselect all** (`data-action="deselect-all"`) | the reader's own choice of which `SessionTable` columns to show (ADR 0061). `verdict` and `case` are always shown and their boxes are locked. The choice is a per-browser preference in `localStorage` (`xharness.sessionTable.hiddenColumns.v1`), not part of a shared link; blocked storage shows every column |
| `TierBadge` | `T<family_tier>` (`.tier-badge`, `data-tier`), its `title` the catalogue's `line`, `family_tier` and `released` | the model's family tier as a compact mark: the cell of `SessionTable`'s `tier` column, and a qualifier after the model name in `SessionSummaryTable` (ADR 0057); absent for a model the catalogue never described |
| `SessionHeader` | `SessionTitle` (with the `SessionId` badge), `SessionMetaTable` | identity, verdict, the suite file / case / skill / fixture under test, the declared `task` and the `prompt sent`, the model's `line`, `family_tier` and `released`, its `approval` and `rules` (ADR 0086), (each a muted "not in the model catalogue" when unknown), evidence links, workspace, context window and peak / final consumption, time to first token, output tokens per second, timings, in one key/value table |
| `ChartAxisToggle` | `per turn` / `per session-log line` | the x-axis of the four charts below (`axis=` in the fragment); per line, a value holds from the record that measured it until the next measurement (a step), turn starts are marked, nothing is interpolated |
| `ChartLegend` | one chip per series, coloured by the design tokens | the charts' legend: a right-hand column beside the plot, scrolling past the chart height; a chip toggles its series |
| `ContextWindowChart` | per turn: one point per turn plus `final_context_pct`; per line: a step of the latest measured `context_pct` | how close the run came to the window, qualified by the window size in the axis title |
| `ReconciliationPanel` | ledger versus harness aggregate, per tier | proves the ledger matches the CLI's own totals |
| `CostByTierPanel` | USD per tier, harness per-model estimate, `RatesApplied` | how `estimated_cost_usd` was built and from which rates |
| `TokenWaterfallAggregateChart` | the same six categories and total as `TokenWaterfallChart`, averaged over every run in view: one column per turn index plus `baseline` and `total`, with a min–max whisker per column | where the tokens went, across many runs rather than one — the decomposition to `TokenAccumulationChart`'s accumulation, over the same filtered population. Each column is the arithmetic mean over the runs that *reached* that turn (a short run is missing from a late turn, never zero in it), so the stack's top is the mean running total and the whisker brackets the real runs behind it; the hover reports how many runs each column averages. It pools every arm in the filtered set (harness × model × effort rung × treatment) into that one mean, unlike the accumulation chart beside it, which draws one line per arm; when more than one arm is in view its note says so, with the count, and that filtering to one arm reads a single experiment. The `total` column is each run's own final total, so on runs of unequal length it sits above the last turn's column rather than level with it |
| `TokenWaterfallChart` | per turn: `baseline_tokens`, then per turn cache read, new context, thinking, visible output and the whole bill of any subagents that turn spawned, ending at `accumulative_billed_tokens`; per line: the same categories as a stacked step area of cumulative tokens; the right-hand axis carries the running `estimated_cost_usd` as a line | where the tokens (and dollars) went |
| `OutputPerTurnChart` | thinking and visible output stacked, per turn or at each turn's measuring line | how much of each turn's output was reasoning |
| `TurnTiersChart` | the four billing tiers stacked, per turn or at each turn's measuring line | what each turn was billed for |
| `SkillUsePanel` | the skill's `trigger`, `triggered` and `last used` turn and time, `duration_ms`, `tool_calls`, `issuing_cost_usd`, `context_cost_usd` and `cache_rereads`, then one `SkillUseEvent` per file access with its tool call's figures | when the skill under test came into use, for how long, and what its tool calls cost (`skill_use` in `result.json`, ADR 0073); an access shows its tool call's figures, so the totals count each call once |
| `ToolCostTable` | one `ToolCostRow` per tool call of every thread: thread, turn, tool, `started`, `duration_ms`, `issuing_cost_usd`, `result_tokens`, `context_cost_usd`, `cache_rereads`, and a folded `ToolCostTrace` (`t<turn>` per later call, `c` when re-read from cache) | when each tool ran, how long it took, what asking for it cost and what keeping its output cost (`tool_costs` in `result.json`, ADR 0073) |
| `SkillCoveragePanel` | `SkillCoverageSummary` chips (the `files`, `loaded`, `run`, `not_loaded`, `not_run`, `ignored` chips are filters; click again to clear), one row per catalogued skill file with its loaded / run turns and status | which decision paths the run took through the skill |
| `RecordKindsPanel` | one pill per record kind with its count | the census of this session's log |
| `SessionTurnTable` | `ViewToggle`, `RecordViewToggle`, one `SessionTurnRow` per turn, each with a `SessionTurnDetails`; a turn that spawned subagents is followed by a `SubagentBand` | the ledger; Summary shows rows, Detailed expands every turn. Harness-specific: `SessionTurnTableClaude` carries the explicit cache-write tiers (`cache_write`, `1h`), `SessionTurnTableCodex` drops them (implicit caching) and shows `cached input` / `input (uncached)`; the panel carries `data-harness` |
| `SubagentBand` | per spawned thread: an agent pill in the waterfall's `sub` colour, its id, the spawn description, its turn/billed-token totals, a `SubagentSpan`, and one `SubagentTurnRow` per call of its own ledger | the parallel threads a turn spawned (`subagents` in `result.json`); each thread's transcript is captured under `subagents/` beside `log.jsonl` and its bill is folded into the session's `usage` and `estimated_cost_usd`, attributed to the primary turn it descends from (`parent_turn`) |
| `SubagentSpan` | per thread: `started`, `ended`, `duration_ms`, `output_tokens_per_sec`, `estimated_cost_usd`, `model`, `depth`, `spawned_by` (and the parent thread for a nested one) | when the thread ran, how fast it generated, what it cost and what spawned it (ADR 0072); a result written before ADR 0072 says its span is not recorded |
| `SessionTurnDetails` | `TurnRawRecords` | the session-log records attributed to that turn, untruncated |
| `TurnRawRecords` | the turn's line range, then one `RecordCard` per log line (`records` in the ledger) | the evidence itself, line-numbered |
| `RecordCard` | header: category-coloured kind pill, `L<line>`, the record's timestamp (`HH:MM:SS.mmm`), size, a context annotation (`ctx 7.2%` = the turn's measured prompt; `→ t4 7.5%` on a tool result = the next turn's prompt it became part of), a `raw`/`nice` flip and a permalink button (sets `line=` in the fragment and copies the URL); body: the rendered view or the raw JSON | one log line; `RecordViewToggle` flips every card at once. Harness-specific bases: `RecordCardClaude` renders the `claude/*` catalogue, `RecordCardCodex` the `codex/*` one; the card carries `data-harness` |

### How `SessionSummaryTable` aggregates

The grouping key is **skill × case × harness × model × effort × treatment** — the very key
`accumulationGroups` draws with (one function, not two spellings of it), so one summary
row is one line of the `TokenAccumulationChart` above it and the two read as a pair. A
chart line is labelled by its suite file; when two lines would share that label (two
cases of one suite, or one suite name under two skills) both are qualified as
`skill/suite::case`. A run with no per-call ledger has a summary row but no line.
A capture from before ADR 0049 (no `effort` key) and a row whose `effort` is empty both
read as no rung: the page folds them to null when it loads `index.json`. Rows come out in that
key order ascending (a null skill last; effort by ladder position, `low` before `max`,
a group that named no rung after every rung). Effort is in the key because two rungs of
one model are two experiments (ADR 0049): averaged into one row they would print a mean
cost neither arm paid. Treatment is in it for the same reason (ADR 0055): a control and its treated twin are
the comparison the axis exists to measure, so they are two adjacent rows (the control
first, then treatments alphabetically), never one blended mean. A control's key is the key
it had before the axis; a treated group's appends `+<treatment>`. The family tier (ADR 0057) is
**not** in the key: it is a property of the model, every run of a group ran the same model, and
the group's `model` cell carries its `TierBadge`.

**A sample is one graded session of a cell** (ADR 0071): its verdict is `pass`, `fail` or
`error`. A dry run, and a session whose history line names no verdict, is listed by
`SessionTable` but is no sample, and the `samples` cell counts it as `not graded`.

**Each Important Metric declares its own aggregates**, by the shape of its distribution,
and Python reduces every cell once (`emit/samples.py`, written into `index.json`): the page
looks the numbers up and computes none. This supersedes the single arithmetic mean of
ADR 0042: a mean of a heavy-tailed cost lets one runaway session drag the whole row.

| Kind | Aggregates, headline first | For |
|------|----------------------------|-----|
| `spread` | `median`, `p25`, `p75`, `n` | heavy-tailed measures: cost, tokens, turns, throughput, wall clock |
| `fraction` | `mean`, `min`, `max`, `n` | shares of a whole and percentages of the window |
| `rare` | `mean`, `share` (of samples with at least one), `n` | counts of rare events: subagents, compactions |
| `rate` | `pass_rate`, `ci_low`, `ci_high` (Wilson 95%), `n` | the verdict, read as the share of samples graded the metric's `counts` word: `pass` for the pass rate, `error` for the error rate, whose headline is stored as `error_rate` in place of `pass_rate` |

`n` is the samples that **recorded** the metric. A sample that did not (an unpriced run, a
capture written before the field existed) drops out of `n`, never zero-filled, and an
aggregate over nothing is `–`. The quartiles are the inclusive method; a single sample is
its own median and quartiles. The Wilson interval is honest at every `n`: at one sample it
is simply wide.

| Column | Metric | Aggregates over the samples of |
|--------|--------|--------------------------------|
| `skill`, `case`, `harness`, `model`, `effort`, `treatment` | | the cell's key; `model` carries its `TierBadge` when the catalogue describes it; `effort` reads `–` for a cell that named no rung; `treatment` reads `control` for the untreated arm and is shown only when a cell in view is treated |
| `samples` | | graded sessions of the cell, with how many listed sessions were not graded |
| `cost` | `cost` (spread) | `estimated_cost_usd` |
| `billed tokens` | `tokens` (spread) | `accumulative_billed_tokens` |
| `peak context` | `context` (fraction) | `context_window_pct` |
| `cache reads` | `cache` (fraction) | `cache_read_share`; higher is better |
| `subagents` | `subagents` (rare) | `subagents` |
| `subagent tokens` | `subagent_tokens` (fraction) | `subagent_token_share` |
| `subagent cost` | `subagent_cost` (fraction) | `subagent_cost_share` |
| `compactions` | `compactions` (rare) | `compactions` |
| `turns` | `turns` (spread) | `turns` |
| `triggered` | `skill_triggered` (fraction) | `skill_triggered`: 1 when the skill under test triggered, 0 on a skill case where it did not; a scenario case records none |
| `files loaded` | `skill_loaded` (fraction) | `skill_files_loaded / skill_files` |
| `scripts run` | `skill_run` (fraction) | `skill_scripts_run / skill_scripts` |
| `thinking share` | `thinking` (fraction) | `reasoning_share` |
| `tok/s` | `throughput` (spread) | `output_tokens_per_sec` |
| `first token` | `ttft` (spread) | `ttft_ms`; lower is better |
| `wall clock` | `wall` (spread) | `wall_ms` |
| `pass rate` | `verdict` (rate) | the verdict, `pass` as 1 and `fail` as 0, printed `passes/n`. An `error` never attempted the task (ADR 0063), so it is no sample of the pass rate: `n` counts passes and fails only |
| `error rate` | `errors` (rate) | the verdict, `error` as 1 and `pass` or `fail` as 0, over every graded sample; lower is better |

### How a `RecordCard` is rendered

One component library, composed bottom-up, so every record reuses the same parts.
Every renderer wraps its output in `<div class="comp" data-el="<name>">` and the name
is drawn in the corner, so the HTML of a `RecordCard` reads in this table's vocabulary:
`RecordCard` › `R.claude/assistant/tool_use` › `claudeMessage` › `B.tool_use` › `T.Bash`
› `V.bash`. The names are `V.<value>`, `T.<tool>`, `B.<block type>`, `claudeMessage` /
`codexItem`, `R.<kind>`, with `T.fallback`, `B.fallback` and `R.fallback` for shapes no
renderer claims.

| Level | Components | Examples |
|-------|-----------|----------|
| values | `text`, `kvs`, `code(lang)`, `json`, `bash`, `diff`, `output` (sniffs JSON / diff / plain), `ansi`, `xmlish` (one titled block per top-level XML element), `listing` (`- name: description` lines as a table), `flag`, `usage`, `envelope` | a highlighted shell command; an `<environment_context>` block; the skill listing as a table; a token usage grid; the collapsible record envelope |
| tool payloads | one renderer per tool: `Bash`, `Read`, `Edit` (old/new as a diff), `MultiEdit`, `Write` (content by file type), `Skill`, `Glob`, `Grep`, Codex `exec` (the `cmd` inside `tools.exec_command({...})` as a shell block, `apply_patch` bodies as diffs; full JavaScript collapsed) | `claude/assistant/tool_use`, `codex/response_item/custom_tool_call` |
| blocks | one renderer per content block type: `text`, `thinking`, `tool_use`, `tool_result`, `input_text`, `output_text`, `Text` | Claude message content, Codex item content |
| messages | `claudeMessage` (blocks + model + stop reason + usage), `codexItem` | assistant records, `item_completed` events |
| records | one renderer per kind in the catalogue below, plus a JSON fallback for unseen kinds | the `RecordCard` body |

Highlighting is highlight.js, bundled into the page with a github-style token palette
that follows the theme (nothing is fetched at view time, ADR 0028). Tool output that
carries terminal colour codes renders in colour through `ansi_up`, also bundled;
nothing is stripped, so the raw JSON and the rendered view carry the same bytes. Scripts whose output is captured into logs should still default to
plain text and take a `--color` flag, as the mermaid gate scripts do.
| `FinalMessagePanel` | the agent's final message | what the harness returned as the result |

## Record kinds

Every session-log line has a **kind** (`harness/type[/subtype]`) and every kind a
**category**. The pill on a `RecordCard` is coloured by category, so the colour
changes exactly when the category of information changes. The catalogue lives in
`records.py` and is mirrored in the page; an unseen shape shows as `<harness>/unknown`.

| Category | Pill | Carries |
|----------|------|---------|
| `prompt` | `#1d4ed8` | what the user (or the harness, as the user) said |
| `assistant_text` | `#065f46` | what the model said in prose |
| `thinking` | `#6d28d9` | reasoning blocks (text usually omitted or encrypted by the CLI) |
| `tool_call` | `#4338ca` | a tool the model asked to run, with its full arguments |
| `tool_result` | `#0f766e` | what came back from a tool and entered the context |
| `tool_exec` | `#9a3412` | the harness's record of actually executing a command |
| `file_change` | `#be185d` | a diff the harness applied |
| `usage` | `#b45309` | token accounting events |
| `harness_context` | `#3f6212` | context the harness injected: skill and agent listings, deferred tools, developer messages |
| `harness_meta` | `#475569` | bookkeeping: titles, reminders, queue operations, world state |
| `session_meta` | `#1e3a8a` | session and turn configuration: cwd, model, sandbox, base instructions |
| `lifecycle` | `#b91c1c` | task started / completed |
| `compaction` | `#7c2d12` | the harness summarised the conversation to free the window; counted into `compactions` (ADR 0071) |
| `unknown` | `#374151` | a shape not in the catalogue |

| Kind | Category | Rendered view shows |
|------|----------|---------------------|
| `claude/user/prompt` | prompt | the prompt text |
| `claude/user/injected` | harness_context | a user-role message that opens with an XML tag: harness-injected, not the prompt under test; rendered as titled blocks per element |
| `claude/user/tool_result` | tool_result | per block: `tool_use_id`, `is_error`, the full content; `toolUseResult` collapsed |
| `claude/assistant/text` | assistant_text | the text, model, stop reason, usage |
| `claude/assistant/thinking` | thinking | the thinking text (or that it was omitted), signature size, usage |
| `claude/assistant/tool_use` | tool_call | tool name, id, full input JSON, model, stop reason, usage |
| `claude/assistant/synthetic` | harness_meta | a message Claude Code wrote itself (`model: "<synthetic>"`, zero usage), e.g. `API Error: The response stopped arriving`; not a turn |
| `claude/attachment/total_tokens_reminder` | harness_meta | the reminder text |
| `claude/attachment/deferred_tools_delta` | harness_context | added and removed tool names |
| `claude/attachment/agent_listing_delta` | harness_context | added agent types and their listing lines |
| `claude/attachment/skill_listing` | harness_context | the full skill listing |
| `claude/attachment/auto_mode` | harness_meta | the mode flags |
| `claude/attachment/task_reminder` | harness_meta | item count |
| `claude/ai-title` | harness_meta | the generated session title |
| `claude/atis-latch` | harness_meta | the latch value |
| `claude/last-prompt` | harness_meta | the last prompt text |
| `claude/queue-operation` | harness_meta | operation, time, content |
| `codex/session_meta` | session_meta | cwd, CLI version, provider, source, context window; base instructions collapsed |
| `codex/turn_context` | session_meta | model, cwd, approval and sandbox policy, network, personality |
| `codex/response_item/message/user` | prompt | the prompt text |
| `codex/response_item/message/user/injected` | harness_context | `<environment_context>`, `<recommended_plugins>`: harness-injected user-role messages, rendered as titled blocks per element |
| `codex/response_item/message/developer` | harness_context | the injected developer message (`<permissions>`, `<skills_instructions>`, `<multi_agent_mode>`, ...), as titled blocks per element |
| `codex/response_item/message/assistant` | assistant_text | the text and phase |
| `codex/response_item/reasoning` | thinking | the summary (or that it is encrypted), encrypted size |
| `codex/response_item/custom_tool_call` | tool_call | tool, call id, status, full input |
| `codex/response_item/custom_tool_call_output` | tool_result | call id, full output |
| `codex/event_msg/task_started` | lifecycle | turn id, context window, mode |
| `codex/event_msg/task_complete` | lifecycle | duration, time to first token, last message |
| `codex/event_msg/token_count` | usage | this call's and the cumulative usage |
| `codex/event_msg/item_completed/AgentMessage` | assistant_text | the text and phase |
| `codex/event_msg/item_completed/CommandExecution` | tool_exec | command, cwd, status, exit code, output |
| `codex/event_msg/item_completed/FileChange` | file_change | per file: change type and unified diff |
| `codex/event_msg/item_completed/Reasoning` | thinking | the reasoning summary |
| `codex/event_msg/item_completed/UserMessage` | prompt | the prompt text |
| `codex/event_msg/item_completed/UserMessage/injected` | harness_context | the event mirror of an injected user-role message |
| `codex/world_state` | harness_meta | whether the snapshot is full, then each state flag as ✓ / ✗ |
| `claude/system/compact_boundary` | compaction | Claude Code's compaction marker: the trigger and the token counts before and after |
| `codex/compacted` | compaction | Codex's replacement history after compacting the thread |
| `kiro/user` | prompt | the prompt text (a skill case opens with `/<skill>`) |
| `kiro/assistant/say`, `kiro/assistant/reasoning` | assistant_text, thinking | a streamed chunk of prose or reasoning; a turn joins its chunks |
| `kiro/tool_call`, `kiro/tool_result` | tool_call, tool_result | the tool name, its arguments and status; the result keyed by `toolCallId` |
| `kiro/usage_summary` | usage | the turn's credits, request ids and elapsed time: the call record of a credit-metered run (ADR 0078) |
| `kiro/sub_agent_start`, `kiro/sub_agent_complete` | lifecycle | a subagent's spawn, naming its `sub-executions/<subSessionId>.jsonl` transcript, and its outcome |
| `kiro/tombstone/summarization` | compaction | Kiro's marker that it summarised the history |

Also catalogued without a live example yet: `claude/system`,
`codex/response_item/message/system`, `codex/response_item/function_call`,
`codex/response_item/function_call_output`.

## Containment

```mermaid
treemap-beta
"Report":::page
    "ReportHeader":::chrome
        "ReportTitle":::chrome
        "ReportMeta":::chrome
        "ThemeToggle":::chrome
    "SweepOverview":::overview
        "OverviewFilters":::overview
        "OverviewCharts":::overview
            "TokenAccumulationChart":::overview
            "TokenWaterfallAggregateChart":::overview
        "SessionSummaryTable":::overview
        "SessionTable":::overview
            "SessionRow":::overview
    "SessionView":::session
        "SessionHeader":::session
            "SessionMetaTable":::session
        "ChartAxisToggle":::session
        "ReconciliationPanel":::session
        "CostByTierPanel":::session
        "TokenWaterfallChart":::session
        "ContextWindowChart":::session
        "OutputPerTurnChart":::session
        "TurnTiersChart":::session
        "SkillCoveragePanel":::session
        "SkillUsePanel":::session
        "RecordKindsPanel":::session
        "ToolCostTable":::session
        "FinalMessagePanel":::session
        "SessionTurnTable":::turns
            "ViewToggle":::turns
            "RecordViewToggle":::turns
            "SessionTurnRow":::turns
                "SessionTurnDetails":::details
                    "TurnRawRecords":::details
                        "RecordCard":::details
                "SubagentBand":::turns
                    "SubagentSpan":::turns
                    "SubagentTurnRow":::turns
classDef page fill:#1e3a8a,stroke:#bfdbfe,color:#fff
classDef chrome fill:#475569,stroke:#e2e8f0,color:#fff
classDef overview fill:#7c3aed,stroke:#ddd6fe,color:#fff
classDef session fill:#065f46,stroke:#a7f3d0,color:#fff
classDef turns fill:#b45309,stroke:#fde68a,color:#fff
classDef details fill:#b91c1c,stroke:#fecaca,color:#fff
```

Colour encodes nesting level: page, chrome, overview, session, turns, turn details.

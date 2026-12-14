---
type: Architecture Decision
schemaVersion: 2
title: Context window consumption and timing are first-class metrics, injected messages are not prompts, and the report is design-token themed and can be written standalone
group: accounting
tags: [accounting, report]
status: accepted
accepted_on: 2026-08-23
last_changed_on: 2026-08-23
relates_to:
  - relation: extends
    target: ADR-0019
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0020
    note: the record's status line says "refines"
  - relation: extends
    target: ADR-0022
    note: the record's status line says "refines"
---

# ADR-0024: Context window consumption and timing are first-class metrics, injected messages are not prompts, and the report is design-token themed and can be written standalone

## Relates to

- Refines [0019](0019-per-call-ledger-and-ttl-priced-cache-writes.md), [0020](0020-captured-report-is-a-static-microsite.md) and [0022](0022-record-kind-catalogue-and-skill-coverage.md).

## Decision

### The lens

#### Given

Three gaps in the report after 0023.

Nothing said how close a run came to its model's context window.
Yet both harnesses report the window (Claude: `modelUsage[<model>].contextWindow`; Codex: `model_context_window` on `task_started` and every `token_count`).
Both also time their runs (Claude: `ttft_ms`, `duration_api_ms`; Codex: `time_to_first_token_ms`, `duration_ms`).

Thinking complicates the question of "how full is the context".
The provider withholds thinking text server-side and may drop earlier turns' thinking from later prompts.
So a reader cannot add up what they see.

Codex writes its environment and plugin notes as *user*-role messages (`<environment_context>`, `<recommended_plugins>`).
It writes its policies as developer messages (`<permissions>`, `<skills_instructions>`, ...).
The catalogue of 0022 coloured the user-role ones as the prompt under test; they are harness context.

The page's colours lived in its CSS.
There was no way to brand a report, and no way to hand one file to someone without a web server.

#### We prefer

Measured context and timing figures and a palette the project can replace, over estimated figures and colours fixed in the page.

**Context window.**
`RunResult.context_window` is the window the harness reported for the model.
Per turn, `context_tokens` (`input + cache_read + cache_write`) is the prompt the provider says it processed, and `context_pct` is that over the window.
These are *measured*.
Whatever the server retained or dropped of earlier thinking is already inside the provider's count, so no estimate is layered on top.

`context_window_pct` (peak turn) and `final_context_pct` (last prompt plus its output) are top-level metrics, always qualified by the window size.
They appear on the history line, the status word (`ctx 7.2%`), the session table and `SessionMetaTable`.

A line of the log is annotated with the measured figure of the turn it belongs to.
A tool result is annotated with the next turn's figure, because that is the prompt it became part of.
When the harness reports no window, percentages are `null`, never guessed.

**Timing.**
`ttft_ms` and `api_duration_ms` come from the harness; `output_tokens_per_sec` is output tokens over API time (else agent time).
Per turn, `latency_ms` is the wall time from the previous log record to the turn's first record (request plus generation) and `output_tokens_per_sec` follows.

**Injected messages.**
A user-role message whose text opens with an XML-style tag classifies as `.../injected` (category `harness_context`):

- `codex/response_item/message/user/injected`
- `codex/event_msg/item_completed/UserMessage/injected`
- `claude/user/injected`

The report renders every tagged message, whatever its role, as titled blocks per top-level element rather than as prose.

**Design tokens.**
The page's palette (per-theme colours, chart series, waterfall colours, category pill colours, fonts, highlight style) lives in `report.tokens.json`.
It is bundled with the package and copied beside every report so it can be edited in place and refreshed.
A project points at its own file with the ini key `xharness_report_design_tokens` or the flag `--xharness-report-design-tokens FILE` (the replay command takes `--design-tokens`).

A missing or malformed file is an error, not a fallback.
The CSS keeps a fallback palette only for the moment before the tokens load.

**Standalone report.**
`xharness_report_inline` / `--xharness-report-inline` (replay: `--inline`) writes `report.html` with the index, every result, every session log and the tokens embedded on `window.__XH_DATA__`.
So the one file opens over `file://` and can be attached or mailed.
`</` inside embedded data is written `<\/` so a log cannot terminate the script.

#### Because

Report what the provider measured, qualify every percentage by its denominator, and let the owner of the report own its palette.

#### Unless

The harness reports no context window.
The percentages are then `null`, never guessed.

## Consequences

### Pros

- None recorded.

### Cons

- Results and history written before this decision have no window or timing fields; the replay command fills them from the captured logs and envelopes.
- Inline reports are large (they carry every log) and go stale the moment a cell re-runs; the fetching form stays the default.
- Per-turn latency on Claude includes the harness's own time between receiving a tool result and sending the next request.
  It is an upper bound on model time.
  That is why the session-level figure uses the harness's `duration_api_ms` where available.

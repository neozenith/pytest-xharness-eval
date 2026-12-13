/**
 * The data every component spec builds on: one `Cell`, one `RunResult` with a real ledger, a
 * multi-arm sweep across the effort axis, and the inline payload that serves them to the data
 * hooks. Plain values only — they cross from the Node test runner into the browser as props.
 *
 * Shapes follow `src/lib/types.ts`, which mirrors what `emit/` writes. A field a spec needs to
 * vary is an override, never a second fixture that drifts from this one.
 */
import type { Page } from "@playwright/test";
import type {
  Aggregates,
  Call,
  Cell,
  DesignTokens,
  ImportantMetric,
  ImportantMetricsDoc,
  Index,
  InlineData,
  RunResult,
  Subagent,
  Usage,
} from "../src/lib/types";
import { groupKey } from "../src/lib/summary";
import tokens from "../../src/pytest_xharness_eval/assets/report.tokens.json" with { type: "json" };
import declared from "../src/__tests__/important-metrics.json" with { type: "json" };

export const SID = "1feb573f-ba51-4e77-845f-12c4bcb08252";

export const cell = (over: Partial<Cell> = {}): Cell => ({
  case: "eval_dual_density",
  suite: "skills/mermaidjs-diagrams/evals/eval_mermaid.py",
  skill: "mermaidjs-diagrams",
  fixture: "small-repo",
  task: "draw the architecture",
  prompt: "/mermaidjs-diagrams draw the architecture",
  harness: "claude",
  model: "claude-opus-5",
  effort: null,
  treatment: null,
  // Null by default: the shape of every session captured before the model catalogue (ADR 0057).
  line: null,
  family_tier: null,
  released: null,
  approval: null,
  rules: [],
  session_id: SID,
  verdict: "pass",
  at: "2026-09-23T07:18:05.537Z",
  node: null,
  wall_ms: 83_000,
  result: `${SID}.result.json`,
  log: `${SID}.jsonl`,
  estimated_cost_usd: 1.0276,
  harness_reported_cost_usd: 1.0288,
  rates_applied: {},
  accumulative_billed_tokens: 1_504_090,
  baseline_tokens: 35_599,
  context_window: 1_000_000,
  peak_context_tokens: 120_245,
  context_window_pct: 12.02,
  final_context_pct: 12.06,
  ttft_ms: 1_400,
  output_tokens_per_sec: 61.2,
  turns: 3,
  reported_turns: 23,
  subagents: 0,
  tool_calls: 14,
  duration_ms: 80_000,
  files_written: ["ARCHITECTURE.md"],
  has_ledger: true,
  record_kinds: { "claude/assistant/tool_use": 6, "claude/user/tool_result": 6 },
  skill_coverage: { files: 5, ignored: 1, docs: 2, scripts: 2, tests: 1, assets: 0, loaded: 2, run: 1 },
  ...over,
});

export const usage = (over: Partial<Usage> = {}): Usage => ({
  input_tokens: 2,
  output_tokens: 264,
  cache_read_tokens: 35_865,
  cache_write_tokens: 4_234,
  cache_write_1h_tokens: 4_234,
  cache_write_5m_tokens: 0,
  reasoning_tokens: 42,
  ...over,
});

export const call = (n: number, over: Partial<Call> = {}): Call => ({
  n,
  at: `2026-09-23T07:12:${String(10 + n).padStart(2, "0")}.549Z`,
  usage: usage({ cache_read_tokens: 35_000 * n, output_tokens: 200 * n }),
  tools: [
    { name: "Bash", input: { command: "ls" }, id: `toolu_${n}a` },
    { name: "Read", input: { file_path: "SKILL.md" }, id: `toolu_${n}b` },
  ],
  text: n === 3 ? "Both gates pass clean." : "",
  thinking: n === 1 ? "Plan the diagram first." : "",
  stop_reason: n === 3 ? "end_turn" : "tool_use",
  latency_ms: 1_716,
  context_tokens: 40_000 * n,
  context_pct: 4 * n,
  output_tokens_per_sec: 150,
  records: [3 * n - 2, 3 * n - 1, 3 * n],
  results_in: n === 1 ? [] : [{ tool: "Bash", chars: 31, content: "(Bash completed with no output)" }],
  ...over,
});

export const result = (over: Partial<RunResult> = {}): RunResult => ({
  harness: "claude",
  model: "claude-opus-5",
  effort: null,
  treatment: null,
  session_id: SID,
  turns: 3,
  reported_turns: 23,
  usage: usage({ input_tokens: 32, output_tokens: 37_009, cache_read_tokens: 1_371_238, cache_write_tokens: 95_811, cache_write_1h_tokens: 95_811 }),
  calls: [call(1), call(2), call(3)],
  context_window: 1_000_000,
  peak_context_tokens: 120_245,
  final_context_tokens: 120_631,
  context_window_pct: 12.02,
  final_context_pct: 12.06,
  baseline_tokens: 35_599,
  estimated_cost_usd: 1.027646,
  long_context_calls: 0,
  harness_reported_cost_usd: 1.0287836,
  rates_applied: {
    input: 5,
    output: 25,
    cache_read: 0.5,
    cache_write: 6.25,
    cache_write_1h: 10,
    unit: "usd_per_mtok",
    harness: "claude",
    model: "claude-opus-5",
    source: "prices/prices-20260820.toml",
    effective_from: "2026-08-20",
    effective_to: null,
    long_context: null,
  },
  final_text: "Both gates pass clean.",
  files_written: ["ARCHITECTURE.md"],
  tool_calls: { Bash: 10, Read: 4 },
  record_kinds: { "claude/assistant/tool_use": 6, "claude/user/tool_result": 6 },
  skill_coverage: {},
  case: { name: "eval_dual_density", suite: "skills/mermaidjs-diagrams/evals/eval_mermaid.py", task: "draw the architecture" },
  cost_by_tier: { cache_read: 0.685, cache_write_1h: 0.958, cache_write_5m: 0, input: 0.00016, output: 0.925 },
  ...over,
});

/** A session log whose line numbers match `call(n).records`: nine JSON lines. */
export const log = (): string[] =>
  Array.from({ length: 9 }, (_, i) =>
    JSON.stringify(
      i % 3 === 1
        ? { type: "assistant", message: { model: "claude-opus-5", content: [{ type: "text", text: `line ${i + 1}` }], usage: { input_tokens: 1 } } }
        : { type: "user", message: { content: [{ type: "tool_result", content: `result ${i + 1}` }] } },
    ),
  );

/** What the model catalogue (ADR 0057) says of each fixture model: line, family tier, release date. */
export const CATALOGUE: Record<string, Pick<Cell, "line" | "family_tier" | "released">> = {
  "claude-opus-5": { line: "opus", family_tier: 3, released: "2026-05-14" },
  "claude-sonnet-5": { line: "sonnet", family_tier: 2, released: "2026-04-02" },
  "gpt-5.6-sol": { line: "sol", family_tier: 3, released: "2026-06-10" },
  "gpt-5.6-luna": { line: "luna", family_tier: 1, released: "2026-06-10" },
};

/** A cell whose model the catalogue describes: its `line`, `family_tier` and `released` filled in. */
const catalogued = (over: Partial<Cell>): Cell => cell({ ...CATALOGUE[over.model ?? "claude-opus-5"], ...over });

/**
 * A sweep across every axis: two harnesses, three models, and one model at three rungs plus a
 * rung-less (pre-ADR 0049) session, so ordering, grouping and the null case all show. Every
 * session but that old one carries the catalogue's facts (ADR 0057), so tier 3 spans both
 * harnesses and the old capture's null tier shows beside them.
 */
export const sweep = (): Cell[] => [
  catalogued({ session_id: "aaaaaaaa-0001", effort: "max", estimated_cost_usd: 3.1, verdict: "pass" }),
  catalogued({ session_id: "aaaaaaaa-0002", effort: "low", estimated_cost_usd: 0.4, verdict: "fail" }),
  catalogued({ session_id: "aaaaaaaa-0003", effort: "high", estimated_cost_usd: 1.2, verdict: "pass" }),
  cell({ session_id: "aaaaaaaa-0004", effort: null, estimated_cost_usd: 1.0, verdict: null }),
  catalogued({ session_id: "bbbbbbbb-0001", model: "claude-sonnet-5", effort: "medium", estimated_cost_usd: 0.6 }),
  catalogued({ session_id: "cccccccc-0001", harness: "codex", model: "gpt-5.6-sol", effort: "xhigh", estimated_cost_usd: 0.9 }),
  catalogued({ session_id: "cccccccc-0002", harness: "codex", model: "gpt-5.6-luna", effort: "low", skill: "discovery", case: "eval_map" }),
];

/**
 * The sweep with the treatment axis switched on (ADR 0055): the `high` rung's control
 * (`aaaaaaaa-0003`, untreated as every `sweep()` cell is) gains a treated twin, run twice, and a
 * second treatment run once — so a control and its twins sit side by side in every view, and the
 * control-first, then-alphabetical order shows. `sweep()` itself stays untreated, which is the
 * shape of every capture made before the axis.
 */
export const treatedSweep = (): Cell[] => [
  ...sweep(),
  catalogued({ session_id: "dddddddd-0001", effort: "high", treatment: "lean-ci", estimated_cost_usd: 0.8, verdict: "pass" }),
  catalogued({ session_id: "dddddddd-0002", effort: "high", treatment: "lean-ci", estimated_cost_usd: 0.6, verdict: "pass" }),
  catalogued({ session_id: "dddddddd-0003", effort: "high", treatment: "agents-md", estimated_cost_usd: 1.4, verdict: "fail" }),
];

// ---- the Important Metrics a fixture sweep's index carries (ADR 0071) ----------------------

/** The plugin's real declaration, held to `model/metrics.py` by `tests/model/test_metrics.py`. */
export const IMPORTANT_METRICS = declared as ImportantMetric[];

/** A session row as its `history.json` record would name its fields: the shape a metric's `field` reads. */
const asRecord = (c: Cell): Record<string, unknown> => ({
  ...c,
  skill_files: c.skill_coverage.files,
  skill_files_loaded: c.skill_coverage.loaded,
  skill_scripts: c.skill_coverage.scripts,
  skill_scripts_run: c.skill_coverage.run,
});

const valueOf = (metric: ImportantMetric, record: Record<string, unknown>): number | null => {
  const raw = record[metric.field];
  if (metric.kind === "rate") return raw === "pass" ? 1 : raw === "fail" || raw === "error" ? 0 : null;
  if (typeof raw !== "number") return null;
  if (!metric.per) return raw;
  const per = record[metric.per];
  return typeof per === "number" && per ? raw / per : null;
};

const quantile = (sorted: number[], q: number): number => {
  const at = (sorted.length - 1) * q;
  const lo = Math.floor(at);
  return sorted[lo]! + (sorted[Math.ceil(at)]! - sorted[lo]!) * (at - lo);
};

/**
 * A FIXTURE's stand-in for `emit/samples.py`, so a component test states sessions and reads the
 * aggregates they imply. The page itself never reduces anything; the arithmetic that ships is
 * Python's and is tested there. The Wilson interval is left out: no rendering test reads it.
 */
const reduce = (metric: ImportantMetric, values: number[]): Aggregates => {
  const n = values.length;
  const out: Aggregates = Object.fromEntries(metric.aggregates.map((a) => [a, null]));
  out.n = n;
  if (!n) return out;
  const sorted = [...values].sort((a, b) => a - b);
  const mean = values.reduce((sum, v) => sum + v, 0) / n;
  if (metric.kind === "spread") return { ...out, median: quantile(sorted, 0.5), p25: quantile(sorted, 0.25), p75: quantile(sorted, 0.75) };
  if (metric.kind === "fraction") return { ...out, mean, min: sorted[0]!, max: sorted[n - 1]! };
  if (metric.kind === "rare") return { ...out, mean, share: values.filter((v) => v >= 1).length / n };
  return { ...out, pass_rate: mean };
};

/** The `important_metrics` an index of `cells` carries: one aggregated cell per group of graded sessions. */
export const metricsFor = (cells: Cell[]): ImportantMetricsDoc => {
  const groups = new Map<string, Cell[]>();
  for (const c of cells.filter((c) => c.verdict === "pass" || c.verdict === "fail" || c.verdict === "error")) {
    groups.set(groupKey(c), [...(groups.get(groupKey(c)) ?? []), c]);
  }
  return {
    metrics: IMPORTANT_METRICS,
    cells: [...groups.values()].map((group) => ({
      skill: group[0]!.skill,
      case: group[0]!.case,
      harness: group[0]!.harness,
      model: group[0]!.model,
      effort: group[0]!.effort,
      treatment: group[0]!.treatment,
      samples: group.length,
      metrics: Object.fromEntries(
        IMPORTANT_METRICS.map((m) => [
          m.id,
          reduce(
            m,
            group.map((c) => valueOf(m, asRecord(c))).filter((v): v is number => v != null),
          ),
        ]),
      ),
    })),
  };
};

export const index = (cells: Cell[] = sweep()): Index => ({
  generated_at: "2026-09-24T01:00:00Z",
  captured: ".xharness_eval_cache",
  inline: true,
  cells,
  important_metrics: metricsFor(cells),
});

/** The inline payload: every cell served the same result (its identity overridden) and log. */
export const inline = (cells: Cell[] = sweep()): InlineData => ({
  index: index(cells),
  results: Object.fromEntries(
    cells.map((c) => [c.session_id, result({ session_id: c.session_id, harness: c.harness, model: c.model, effort: c.effort, treatment: c.treatment })]),
  ),
  logs: Object.fromEntries(cells.map((c) => [c.session_id, log().join("\n")])),
  tokens: tokens as unknown as DesignTokens,
});

// ---- session-log records, as the two harnesses write them (records.*.spec.tsx) --------------

type LogRec = Record<string, unknown>;

/** A Claude `user` line around `content` (a string or a list of blocks). */
export const claudeUser = (content: unknown, over: LogRec = {}): LogRec => ({
  type: "user",
  timestamp: "2026-08-23T07:18:05.537Z",
  uuid: "u-1",
  parentUuid: "u-0",
  sessionId: SID,
  cwd: "/w",
  version: "2.1.90",
  gitBranch: "main",
  isSidechain: false,
  message: { role: "user", content },
  ...over,
});

/** A Claude `assistant` line: one API message with its content blocks and usage. */
export const claudeAssistant = (content: unknown, model = "claude-opus-5", over: LogRec = {}): LogRec => ({
  type: "assistant",
  timestamp: "2026-08-23T07:18:06.000Z",
  requestId: "req_011",
  uuid: "a-1",
  sessionId: SID,
  effort: "high",
  message: {
    id: "msg_011",
    model,
    role: "assistant",
    stop_reason: "tool_use",
    content,
    usage: {
      input_tokens: 2,
      cache_read_input_tokens: 35_865,
      cache_creation_input_tokens: 4_234,
      cache_creation: { ephemeral_1h_input_tokens: 4_234, ephemeral_5m_input_tokens: 0 },
      output_tokens: 264,
    },
  },
  ...over,
});

/** A Claude `tool_use` line for `name` with `input`. */
export const claudeToolUse = (name: string, input: unknown, id = "toolu_01"): LogRec => claudeAssistant([{ type: "tool_use", id, name, input }]);

/** A Claude `tool_result` line answering `id`. */
export const claudeToolResult = (content: unknown, over: LogRec = {}, id = "toolu_01"): LogRec =>
  claudeUser([{ type: "tool_result", tool_use_id: id, content, ...over }], { toolUseResult: { stdout: String(content), stderr: "", interrupted: false } });

/** A Claude `attachment` line of attachment type `type`. */
export const claudeAttachment = (type: string, attachment: LogRec = {}): LogRec => ({
  type: "attachment",
  timestamp: "2026-08-23T07:18:04.000Z",
  uuid: "at-1",
  attachment: { type, ...attachment },
});

/** A Codex line: `{timestamp, type, payload}`. */
export const codexLine = (type: string, payload: LogRec): LogRec => ({ timestamp: "2026-08-23T07:20:00.000Z", type, payload });

export const codexResponse = (payload: LogRec): LogRec => codexLine("response_item", payload);
export const codexEvent = (payload: LogRec): LogRec => codexLine("event_msg", payload);
export const codexCompleted = (item: LogRec): LogRec => codexEvent({ type: "item_completed", thread_id: "th_1", turn_id: "turn_1", item });

/** A Codex `turn_context` as codex-cli writes it: the rung is `effort`, echoed in `collaboration_mode`. */
export const codexTurnContext = (effort = "xhigh"): LogRec =>
  codexLine("turn_context", {
    turn_id: "turn_1",
    cwd: "/w",
    current_date: "2026-08-23",
    timezone: "Australia/Melbourne",
    approval_policy: "never",
    sandbox_policy: { type: "workspace-write", network_access: false },
    model: "gpt-5.6-sol",
    personality: "pragmatic",
    collaboration_mode: { mode: "default", settings: { model: "gpt-5.6-sol", reasoning_effort: effort } },
    effort,
    summary: "auto",
  });

/** A Codex `token_count` event: the measurement record of a turn. */
export const codexTokenCount = (): LogRec =>
  codexEvent({
    type: "token_count",
    info: {
      last_token_usage: { input_tokens: 10_000, cached_input_tokens: 8_000, output_tokens: 120, reasoning_output_tokens: 64, total_tokens: 10_120 },
      total_token_usage: { input_tokens: 30_000, cached_input_tokens: 24_000, output_tokens: 400, reasoning_output_tokens: 200, total_tokens: 30_400 },
      model_context_window: 258_400,
    },
    rate_limits: { primary: { used_percent: 12.5, window_minutes: 300 } },
  });

/** Terminal output with colour codes, as a CLI writes it. */
export const ANSI_TEXT = "\u001b[31mFAILED\u001b[0m tests/test_x.py::test_y\n\u001b[32mPASSED\u001b[0m tests/test_x.py::test_z";

/** One token longer than any viewport: no space, no hyphen, nothing to break on. */
export const UNBROKEN = "x".repeat(4_000);

// ---- subagents and page probes (shared by the panels.*.spec.tsx files) ------------------------

/** One spawned thread (`result.subagents[]`) with its own small bill and no per-call ledger. */
export const subagent = (over: Partial<Subagent> = {}): Subagent => ({
  agent: "Explore",
  id: "abcdef12-3456-7890-abcd-ef1234567890",
  log: "subagents/agent-abcdef12.jsonl",
  parent_turn: 1,
  turns: 1,
  description: "",
  usage: usage({
    input_tokens: 100,
    output_tokens: 50,
    cache_read_tokens: 0,
    cache_write_tokens: 0,
    cache_write_1h_tokens: 0,
    reasoning_tokens: 0,
    accumulative_billed_tokens: 150,
  }),
  calls: [],
  ...over,
});

/** The computed `color` a CSS colour expression resolves to on this page, e.g. `var(--xh-good)`. */
export const resolveColour = (page: Page, expr: string): Promise<string> =>
  page.evaluate((e) => {
    const probe = document.createElement("span");
    probe.style.color = e;
    document.body.append(probe);
    const c = getComputedStyle(probe).color;
    probe.remove();
    return c;
  }, expr);

/** How far the document scrolls sideways: 0 when nothing pushes the page past the viewport. */
export const pageOverflowX = (page: Page): Promise<number> => page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

/** The phone width the page must hold at without scrolling sideways. */
export const PHONE = { width: 375, height: 800 };

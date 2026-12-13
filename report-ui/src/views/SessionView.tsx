import { useEffect, useMemo, useState } from "react";
import { Text, View, XStack } from "tamagui";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { ChartAxisToggle, ContextWindowChart, OutputPerTurnChart, TokenWaterfallChart, TurnTiersChart } from "@/components/charts";
import { CopyId } from "@/components/CopyId";
import { El } from "@/components/El";
import {
  CostByTierPanel,
  FinalMessagePanel,
  ReconciliationPanel,
  RecordKindsPanel,
  SessionTurnTable,
  SkillCoveragePanel,
  SkillUsePanel,
  ToolCostTable,
  type SkillCoverage,
  type TurnView,
} from "@/components/panels";
import { RecordViewToggle, TurnRawRecords, turnId, type RecordView } from "@/components/records";
import { VerdictBadge } from "@/components/VerdictBadge";
import { useLog } from "@/hooks/useLog";
import { useResult } from "@/hooks/useResult";
import { NOT_CATALOGUED, tierLabel } from "@/lib/catalogue";
import { armLabel, EFFORT_DEFAULT } from "@/lib/effort";
import { TREATMENT_CONTROL } from "@/lib/treatment";
import { dec, fmt, pct, secs, usd, when, windowLabel } from "@/lib/format";
import { navigateOnClick, replaceRoute, type SessionRoute } from "@/lib/route";
import type { AxisMode } from "@/lib/series";
import type { Cell, Reviewer } from "@/lib/types";

interface Props {
  cell: Cell | undefined;
  route: SessionRoute;
}

/** One captured session: metadata, the per-turn charts, the panels, the turn table and its records (glossary: `SessionView`). */
/** Said where a capture predates an Important Metric (ADR 0071): replaying it recovers the figure. */
const NOT_RECORDED = "not recorded on this capture; replay to recover it (ADR 0071)";

/** The count, then the subagents' shares of the billed tokens and of the cost, where known. */
const subagentsText = (cell: Cell): React.ReactNode => {
  const n = cell.subagents ?? 0;
  if (!n) return "none";
  const shares = [
    cell.subagent_token_share != null ? `${pct(100 * cell.subagent_token_share)} of billed tokens` : null,
    cell.subagent_cost_share != null ? `${pct(100 * cell.subagent_cost_share)} of cost` : null,
  ].filter(Boolean);
  return `${fmt(n)}${shares.length ? ` · ${shares.join(" · ")}` : ""}`;
};

/** One `model tok/s` pair per model that answered, so a subagent on a cheaper model shows its own speed. */
const throughputText = (cell: Cell): React.ReactNode => {
  const byModel = Object.entries(cell.output_tokens_per_sec_by_model ?? {});
  if (!byModel.length) return <span className="muted">{NOT_RECORDED}</span>;
  return byModel.map(([model, tps]) => `${model} ${dec(tps, 1)}`).join(" · ");
};

/** A cell whose project named no approval mode (ADR 0086): said in words, as an unnamed rung is. */
const APPROVAL_UNSET = "not set: the harness's default";

/** The automatic reviewers in one line: how many reviews, on which model, over how many tokens, at no cost. */
const reviewsText = (reviewers: Reviewer[]): string => {
  const reviews = reviewers.reduce((n, r) => n + r.reviews, 0);
  const tokens = reviewers.reduce((n, r) => n + r.usage.input_tokens + r.usage.output_tokens + r.usage.cache_read_tokens + r.usage.cache_write_tokens, 0);
  const models = [...new Set(reviewers.map((r) => r.model).filter(Boolean))].join(", ");
  return `${fmt(reviews)} by ${models || "an unnamed model"} · ${fmt(tokens)} tokens, free and not in the cost`;
};

export function SessionView({ cell, route }: Props) {
  const { sessionId } = route;
  const { result, error } = useResult(cell);
  const { lines } = useLog(cell);
  const [axis, setAxis] = useState<AxisMode>(route.axis ?? "turn");
  const [view, setView] = useState<TurnView>(route.turnView ?? "summary");
  const [openTurn, setOpenTurn] = useState<number | null>(route.turn);
  const [recordView, setRecordView] = useState<RecordView>(route.rec ?? "nice");

  // The hash is the source of truth for every control here: when the route changes, the
  // local state resets to it (state derived from props, reset during render).
  const [seen, setSeen] = useState(route);
  if (seen !== route) {
    setSeen(route);
    setOpenTurn(route.turn);
    // an absent param means its default: the hash alone reproduces the whole state
    setView(route.turnView ?? "summary");
    setAxis(route.axis ?? "turn");
    setRecordView(route.rec ?? "nice");
  }

  // Every control writes the whole route back, so a copied URL reproduces exactly this state.
  const write = (next: Partial<SessionRoute>) => {
    replaceRoute({
      view: "session",
      sessionId,
      // The turn the reader is *looking at*: one a `line=` deeplink opened is shown without being
      // stored, and writing only the stored one closed it on the next control click.
      turn: shownTurn,
      turnView: view,
      axis: axis === "turn" ? null : axis,
      rec: recordView === "nice" ? null : recordView,
      line: null,
      theme: route.theme,
      ...next,
    });
  };

  // Scroll to the opened turn once its details row (and the log it renders) exist.
  useEffect(() => {
    if (openTurn == null || route.line != null || !cell || !lines) return;
    const el = document.getElementById(turnId(cell.session_id, openTurn));
    if (el && typeof el.scrollIntoView === "function") el.scrollIntoView({ block: "start", behavior: "smooth" });
  }, [openTurn, route.line, cell, lines, result]);

  // `line=` targets one record: its owning turn opens (derived, not stored), and once the
  // card exists it is scrolled to and flashed.
  const lineOwner = useMemo(
    () => (route.line != null && result ? (result.calls.find((k) => (k.records ?? []).includes(route.line!))?.n ?? null) : null),
    [route.line, result],
  );
  const shownTurn = openTurn ?? lineOwner;
  useEffect(() => {
    if (route.line == null || !result || !lines) return;
    const el = document.getElementById(`L${route.line}`);
    if (!el) return;
    if (typeof el.scrollIntoView === "function") el.scrollIntoView({ block: "center" });
    el.classList.add("xh-target");
    const timer = setTimeout(() => el.classList.remove("xh-target"), 2400);
    return () => clearTimeout(timer);
  }, [route.line, result, lines, shownTurn]);

  if (!cell) {
    return (
      <View render="section" id="SessionView" gap={16} data-el="SessionView">
        <Text render="p" color="$bad" fontFamily="$body" fontSize={14}>
          No captured session <code>{sessionId}</code> in this index.
        </Text>
        <Button render={<a href="?" onClick={navigateOnClick("?")} />} variant="outline">
          ← all sessions
        </Button>
      </View>
    );
  }

  const rows: [string, React.ReactNode][] = [
    ["verdict", <VerdictBadge key="v" verdict={cell.verdict} />],
    ["suite", <code key="s">{cell.suite ?? "–"}</code>],
    ["case", cell.case],
    ["skill", cell.skill ?? "–"],
    ["fixture", cell.fixture ?? "–"],
    [
      "task",
      cell.task ? (
        <span key="t" style={{ whiteSpace: "pre-wrap" }}>
          {cell.task}
        </span>
      ) : (
        "not recorded on this result; replay to recover it (ADR 0025, ADR 0044)"
      ),
    ],
    [
      "prompt sent",
      cell.prompt ? (
        <span key="p" style={{ whiteSpace: "pre-wrap" }}>
          {cell.prompt}
        </span>
      ) : (
        "not recorded on this result; replay to recover it (ADR 0025)"
      ),
    ],
    ["harness / model", `${cell.harness} / ${cell.model}`],
    // Its own row, not a third slash: "none named" is a fact about the run worth stating in words,
    // and it would read as a missing value if it were a blank tail on the identity above.
    ["effort", cell.effort ? <code key="e">{cell.effort}</code> : <span className="muted">{EFFORT_DEFAULT}</span>],
    // A row of its own for the same reason (ADR 0055): a control is a measured arm, worth saying in
    // words, and a session captured before the axis is one.
    ["treatment", cell.treatment ? <code key="t">{cell.treatment}</code> : <span className="muted">{TREATMENT_CONTROL}</span>],
    // What the harness was permitted beyond its sandbox (ADR 0086), and what a reviewer used: free, so never in the cost below.
    ["approval", cell.approval ? <code key="ap">{cell.approval}</code> : <span className="muted">{APPROVAL_UNSET}</span>],
    ["rules", cell.rules.length ? <code key="ru">{cell.rules.join(", ")}</code> : <span className="muted">none</span>],
    ...(result?.reviewers?.length ? [["approval reviews", reviewsText(result.reviewers)] as [string, React.ReactNode]] : []),
    // What kind of model ran, from the model catalogue (ADR 0057): one row per fact, each stated in
    // words when the catalogue never described the model (and on every capture before it).
    ["line", cell.line ? <code key="l">{cell.line}</code> : <span className="muted">{NOT_CATALOGUED}</span>],
    ["family_tier", cell.family_tier != null ? tierLabel(cell.family_tier) : <span className="muted">{NOT_CATALOGUED}</span>],
    ["released", cell.released ?? <span className="muted">{NOT_CATALOGUED}</span>],
    ["started", when(cell.at)],
    ["wall", secs(cell.wall_ms)],
    ["estimated_cost_usd", usd(cell.estimated_cost_usd)],
    ["harness_reported_cost_usd", usd(cell.harness_reported_cost_usd)],
    ["accumulative_billed_tokens", fmt(cell.accumulative_billed_tokens)],
    ["baseline_tokens", fmt(cell.baseline_tokens)],
    ["peak_context_tokens", `${fmt(cell.peak_context_tokens)} · ${pct(cell.context_window_pct)} of ${windowLabel(cell.context_window)}`],
    ["context window", cell.context_window ? `${fmt(cell.context_window)} tokens (harness-reported)` : "not reported"],
    ["turns", `${fmt(cell.turns)}${cell.reported_turns != null ? ` (harness reported ${fmt(cell.reported_turns)})` : ""}`],
    ["tool_calls", fmt(cell.tool_calls)],
    // The Important Metrics a session carries beyond the rows above (ADR 0071). Each is stated in
    // words when the capture predates it, never as a zero it did not measure.
    ["subagents", subagentsText(cell)],
    ["compactions", cell.compactions != null ? fmt(cell.compactions) : <span className="muted">{NOT_RECORDED}</span>],
    ["reasoning_share", cell.reasoning_share != null ? pct(100 * cell.reasoning_share) : <span className="muted">{NOT_RECORDED}</span>],
    ["output_tokens_per_sec by model", throughputText(cell)],
    ["files written", cell.files_written.length ? cell.files_written.join(", ") : "none"],
  ];

  const changeView = (v: TurnView) => {
    setView(v);
    write({ turnView: v });
  };
  const changeOpenTurn = (n: number | null) => {
    setOpenTurn(n);
    write({ turn: n });
  };
  const changeAxis = (a: AxisMode) => {
    setAxis(a);
    write({ axis: a === "turn" ? null : a });
  };
  const changeRecordView = (r: RecordView) => {
    setRecordView(r);
    write({ rec: r === "nice" ? null : r });
  };

  return (
    <View render="section" id="SessionView" gap={16} data-el="SessionView">
      <XStack render={<header id="SessionHeader" />} flexWrap="wrap" alignItems="center" gap={12}>
        <Button render={<a href="?" onClick={navigateOnClick("?")} />} variant="ghost" size="sm">
          ← all sessions
        </Button>
        <Text render={<h2 id="SessionTitle" />} fontFamily="$body" fontSize={16} fontWeight="600" margin={0}>
          {cell.case} · {armLabel(cell.harness, cell.model, cell.effort, cell.treatment)} <CopyId id={cell.session_id} />
          <El name="SessionView" />
        </Text>
      </XStack>

      <Card>
        <CardHeader>
          <CardTitle>
            Session metadata
            <El name="SessionMetaTable" />
          </CardTitle>
          {error ? <CardDescription className="text-destructive">{error}</CardDescription> : null}
        </CardHeader>
        <CardContent>
          <Table id="SessionMetaTable">
            <TableBody>
              {rows.map(([k, v]) => (
                <TableRow key={k}>
                  <TableCell className="key">{k}</TableCell>
                  <TableCell style={{ whiteSpace: "normal" }}>{v}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {result ? (
        <>
          <ChartAxisToggle mode={axis} onChange={changeAxis} />
          <View style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(min(560px, 100%), 1fr))", gap: 16 }}>
            <View style={{ gridColumn: "1 / -1" }}>
              <Card>
                <CardContent>
                  <TokenWaterfallChart result={result} lines={lines} mode={axis} />
                </CardContent>
              </Card>
            </View>
            <View style={{ gridColumn: "1 / -1" }}>
              <Card>
                <CardContent>
                  <ContextWindowChart result={result} lines={lines} mode={axis} />
                </CardContent>
              </Card>
            </View>
            <Card>
              <CardContent>
                <OutputPerTurnChart result={result} lines={lines} mode={axis} />
              </CardContent>
            </Card>
            <Card>
              <CardContent>
                <TurnTiersChart result={result} lines={lines} mode={axis} />
              </CardContent>
            </Card>
            <ReconciliationPanel result={result} />
            <CostByTierPanel result={result} />
            <View style={{ gridColumn: "1 / -1" }}>
              <SkillCoveragePanel coverage={result.skill_coverage as unknown as SkillCoverage} />
            </View>
            <View style={{ gridColumn: "1 / -1" }}>
              <SkillUsePanel result={result} />
            </View>
            <View style={{ gridColumn: "1 / -1" }}>
              <RecordKindsPanel recordKinds={result.record_kinds} />
            </View>
          </View>
          <SessionTurnTable
            result={result}
            view={view}
            onViewChange={changeView}
            openTurn={shownTurn}
            onOpenTurn={changeOpenTurn}
            recordView={recordView}
            onRecordViewChange={changeRecordView}
            toolbarExtra={<RecordViewToggle view={recordView} onChange={changeRecordView} />}
            renderTurnRecords={(call) => <TurnRawRecords result={result} call={call} lines={lines} view={recordView} />}
          />
          <ToolCostTable result={result} />
          <FinalMessagePanel text={result.final_text} />
        </>
      ) : error ? null : (
        <Text render="p" color="$muted" fontFamily="$body" fontSize={14} data-xh-loading="result">
          loading result…
        </Text>
      )}
    </View>
  );
}

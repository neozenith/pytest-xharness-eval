/**
 * Where the page's data comes from (ADR 0020, ADR 0024): the inline payload when
 * `report.py --inline` embedded one, otherwise fetched from beside the page. Every
 * accessor goes through here so a component never knows which mode it is in.
 */
import { lineOf, releasedOf, tierOf } from "./catalogue";
import { rungOf } from "./effort";
import { treatmentOf } from "./treatment";
import type { Cell, DesignTokens, Index, RunResult } from "./types";

const inline = () => (typeof window === "undefined" ? undefined : window.__XH_DATA__);

/**
 * In-flight load counter, exposed as `window.__XH_PENDING__` so an end-to-end test can
 * wait for "every fetch this route started has settled" instead of guessing with sleeps.
 */
function track<T>(p: Promise<T>): Promise<T> {
  if (typeof window === "undefined") return p;
  window.__XH_PENDING__ = (window.__XH_PENDING__ ?? 0) + 1;
  return p.finally(() => {
    window.__XH_PENDING__ = (window.__XH_PENDING__ ?? 1) - 1;
  });
}

async function getJSON<T>(path: string): Promise<T> {
  return track(
    (async () => {
      const res = await fetch(path, { cache: "no-store" });
      if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
      return (await res.json()) as T;
    })(),
  );
}

async function getText(path: string): Promise<string> {
  return track(
    (async () => {
      const res = await fetch(path, { cache: "no-store" });
      if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
      return res.text();
    })(),
  );
}

/**
 * The boundary reader for `index.json`: each row's `effort`, `treatment` and model-catalogue keys
 * (`line`, `family_tier`, `released`) are folded to what `Cell` declares (`rungOf`, `treatmentOf`,
 * `lib/catalogue.ts`), so an absent key (a capture from before ADR 0049, ADR 0055 or ADR 0057) or
 * the empty string never reaches a consumer as a value its type does not describe (ADR 0038).
 */
export const fromWire = (index: Index): Index => ({
  ...index,
  /*
   * An index written before ADR 0071 has no aggregates. It reads as a declared set of nothing over
   * no cells, so the summary table shows its groups with every metric absent, never a guess. A
   * cell's rung and treatment are folded exactly as a session row's are, so `groupKey` spells both alike.
   */
  important_metrics: {
    metrics: index.important_metrics?.metrics ?? [],
    cells: (index.important_metrics?.cells ?? []).map((c) => ({ ...c, effort: rungOf(c.effort), treatment: treatmentOf(c.treatment) })),
  },
  cells: index.cells.map((c) => ({
    ...c,
    effort: rungOf(c.effort),
    treatment: treatmentOf(c.treatment),
    line: lineOf(c.line),
    family_tier: tierOf(c.family_tier),
    released: releasedOf(c.released),
    approval: c.approval || null,
    rules: c.rules ?? [],
  })),
});

export const loadIndex = (): Promise<Index> => {
  const d = inline();
  return d ? Promise.resolve(fromWire(d.index)) : getJSON<Index>("index.json").then(fromWire);
};

export const loadTokens = (): Promise<DesignTokens> => {
  const d = inline();
  return d ? Promise.resolve(d.tokens) : getJSON<DesignTokens>("report.tokens.json");
};

const resultCache = new Map<string, Promise<RunResult>>();

export const loadResult = (cell: Cell): Promise<RunResult> => {
  const d = inline();
  if (d) {
    const r = d.results[cell.session_id];
    return r ? Promise.resolve(r) : Promise.reject(new Error(`no inline result for ${cell.session_id}`));
  }
  let p = resultCache.get(cell.result);
  if (!p) {
    p = getJSON<RunResult>(cell.result);
    resultCache.set(cell.result, p);
  }
  return p;
};

export const loadLog = (cell: Cell): Promise<string> => {
  const d = inline();
  if (d) return Promise.resolve(d.logs[cell.session_id] ?? "");
  return cell.log ? getText(cell.log) : Promise.resolve("");
};

export const isInline = () => Boolean(inline());

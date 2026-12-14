# Architecture: how a graded verdict stays tied to a real run

The hard problem in this plugin is not orchestration but evidence.
A harness that grades the wrong transcript, or an empty one, produces the same green output as one that works.
Every design choice below exists to make that silent failure impossible, for CLIs whose session-log identity mechanisms differ at the root.

This page explains the design.
The other documents hold what this one leaves out:

- **Commands:** [README.md](README.md).
- **The decisions as records:** [docs/adrs/](docs/adrs/README.md).
- **The words:** [GLOSSARY.md](GLOSSARY.md).

Every section leads with a diagram pair: a small overview that is always visible, and a detailed reference collapsed beneath it.
Colours mean the same thing in every diagram:

| Colour | Means |
|--------|-------|
| Blue | an entry point (`plugin/`, `replay.py`, `promote.py`, `analysis.py`), or a state in progress |
| Slate | the domain nouns (`model/`) |
| Violet | an agent CLI adapter (`harness/`), its dialect's fold (`xharness_analysis/dialect/`), or the CLI itself |
| Teal | the analysis package (`xharness_analysis`, chiefly its `derive/`), or a store on disk (pale teal) |
| Amber | a check a grader is written with (`verify/`) |
| Green | a document that leaves (`emit/`), or a good outcome |
| Indigo | the Analyzer (`analyze/`) |
| Orange | sweep wiring (`runtime/`) |
| Red | a refusal or an `error`: the run fails loudly |
| Grey, dashed | skipped, discarded, or not counted |

## Contents

1. [The system at a glance](#the-system-at-a-glance)
2. [The package listing is the architecture](#the-package-listing-is-the-architecture)
3. [The event model: pytest hooks](#the-event-model-pytest-hooks)
4. [One live cell](#one-live-cell)
5. [Three CLIs, two capture contracts](#three-clis-two-capture-contracts)
6. [Isolation keeps the score about the skill](#isolation-keeps-the-score-about-the-skill)
7. [Data models](#data-models):
   - [cases, scenarios and plans](#cases-scenarios-and-plans)
   - [the run record](#the-run-record)
   - [the documents](#the-documents)
   - [the cache tree](#the-cache-tree)
8. [State machines](#state-machines): [a cell's verdict](#a-cells-verdict), [a session capture](#a-session-capture), [an adversarial scenario](#an-adversarial-scenario), [a comparison's outcome](#a-comparisons-outcome)
9. [Session end: analyze and combine](#session-end-analyze-and-combine), [replay](#replay), [promote](#promote)
10. [Pricing is the plugin's job, not the CLI's](#pricing-is-the-plugins-job-not-the-clis)
11. [Grading and analysis are not prescribed](#grading-and-analysis-are-not-prescribed)
12. [Interfaces](#interfaces)
13. [Paths come from the rootdir, not from the package](#paths-come-from-the-rootdir-not-from-the-package)
14. [Known limits](#known-limits)

## The system at a glance

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    SUITE["eval_*.py suite"]
    PLAN["collect and plan<br/>CellPlan"]
    GEN["generate scenarios<br/>FixtureGenerator"]
    MAT["materialise, precheck<br/>model/workspace.py"]
    INV["invoke CLI<br/>harness/"]
    FOLD["fold session log<br/>SessionLog.to_result"]
    DER["derive and capture<br/>runtime/pipeline.py"]
    GRADE["grade<br/>case fn + verify/"]
    REC["record<br/>CellMetrics"]
    ANA["analyze<br/>runtime/analyzers.py"]
    COMB["combine<br/>emit/page.py"]

    SUITE --> GEN --> PLAN --> MAT --> INV --> FOLD --> DER --> GRADE --> REC --> ANA --> COMB

    classDef entry fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef runtime fill:#c2410c,stroke:#fed7aa,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    class SUITE entry
    class GEN,PLAN,MAT domain
    class INV,FOLD adapter
    class DER runtime
    class GRADE verify
    class REC,COMB emit
    class ANA analyze
```

A suite's cases are collected, and each generator's scenarios are written once.
Every (case, scenario, cell, repeat) point is planned into one frozen `CellPlan` and one pytest item.
Each item gets a fresh workspace that the case's `precheck` may refuse before anything spends.
Then the harness runs its CLI, and the run's own log is folded into a `RunResult`.
That result is priced, captured, graded and recorded.

At session end the controller runs every analyzer of the suites it graded and writes `report/analysis.json`.
The combine step then rebuilds the report over every run in the cache.

Deriving, capturing and recording a `RunResult` are `runtime/pipeline.py`, for a live cell and a replay alike.
A replay rejoins the flow at the session log rather than repeating the spend, and keeps the live verdict rather than grading again (ADR 0034).

<details>
<summary>Detailed pipeline (26 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart TB
    subgraph COLLECT["Collection: plugin/collect.py EvalFile.collect"]
        LOAD["EvalSuite.load<br/>model/suite.py"]
        MATRIX["Settings.matrix_for"]
        PRICED["ensure_priced, validate_matrix,<br/>catalogue.require"]
        INV0["skillcov.catalog,<br/>ws.version"]
        TREAT["treatment.validate<br/>ADR 0055"]
        GENS["generator.scenarios<br/>GenerationContext"]
        WRITE["ScenarioStore.write"]
        CELLS["expand, treat, narrow<br/>model/matrix.py"]
        ITEM["CellPlan + EvalItem per<br/>case x scenario x cell x repeat"]
    end
    subgraph CELL["One cell: plugin/cell.py CellRun.execute"]
        MATER["materialise<br/>fixture + treatment"]
        PRE["precheck of Seed<br/>nothing billed"]
        INVOKE["invoke<br/>the one paid step"]
        QUAR["quarantine<br/>UnfoldedRun"]
        DERIVE["pipeline.derive<br/>price, coverage, case,<br/>tool costs, skill use"]
        CAPT["pipeline.capture"]
        GRADE["grade<br/>Verdict.of_exception"]
        RECORD["record_metrics"]
        TIDY["tidy"]
    end
    subgraph END["Session end, controller only"]
        FIN["pytest_sessionfinish<br/>analyze_suites"]
        SUMM["pytest_terminal_summary<br/>RunSummary.write"]
        PAGE["page.write<br/>combine step"]
    end
    subgraph STORE["cache root"]
        SCN[("scenarios/")]
        PRC[("pricing/")]
        BLD[("build/")]
        RES[("results/")]
        REP[("report/")]
    end

    LOAD --> MATRIX --> PRICED --> TREAT --> CELLS --> INV0 --> GENS --> WRITE --> ITEM
    PRICED -.->|live feed rows| PRC
    WRITE -.-> SCN
    ITEM --> MATER --> PRE --> INVOKE
    MATER -.-> BLD
    INVOKE -->|RunResult| DERIVE --> CAPT --> GRADE --> RECORD --> TIDY
    INVOKE -->|log will not fold| QUAR
    QUAR -.->|unfolded.json| RES
    CAPT -.->|log, result.json| RES
    RECORD -.->|history.json| RES
    RECORD -->|user_properties| FIN --> SUMM --> PAGE
    FIN -.->|analysis.json| REP
    SUMM -.->|report.json| REP
    PAGE -.->|index.json, history.jsonl, report.html| REP

    classDef entry fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef derive fill:#0f766e,stroke:#99f6e4,color:#fff,stroke-width:2px
    classDef runtime fill:#c2410c,stroke:#fed7aa,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    classDef store fill:#99f6e4,stroke:#0f766e,color:#1e293b,stroke-width:1px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef sg fill:#7180960d,stroke:#475569
    class LOAD,MATRIX,TREAT,GENS,WRITE,CELLS,MATER,TIDY domain
    class ITEM entry
    class PRICED,INV0 derive
    class INVOKE adapter
    class QUAR danger
    class DERIVE,CAPT runtime
    class PRE,GRADE verify
    class RECORD,SUMM,PAGE emit
    class FIN analyze
    class SCN,PRC,BLD,RES,REP store
    class COLLECT,CELL,END,STORE sg
```

Every refusal on the left stops collection before any cell spends.
Most are a `pytest.UsageError` naming the suite and case:

- an uncatalogued model
- a rung the model ignores
- a treatment that copies nothing for a harness
- a rules file the harness's own CLI refuses (ADR 0086)
- a generator that raises
- a scenario with no task to run
- two scenarios under one id

An unpriced model surfaces as a `PricingError`, and an unknown harness or rung as a `ValueError`.
A generator that yields nothing stops collection too, unless it declares `may_be_empty` (`Promoted`, `Adversarial`).
In that case collection warns by name and collects no cell for that case.

</details>

## The package listing is the architecture

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart TB
    PLUG["plugin/<br/>pytest11"]
    REPLAY["replay.py"]
    PROMO["promote.py"]
    ANCLI["analysis.py"]
    RT["runtime/"]
    AN["analyze/"]
    EM["emit/"]
    VE["verify/"]
    DE["xharness_analysis<br/>dialect/, derive/, run record"]
    HA["harness/"]
    MO["model/"]
    REG["model/registry.py"]

    PLUG & REPLAY & ANCLI --> RT
    PROMO --> EM
    RT --> AN --> EM --> VE --> HA --> MO --> DE
    REG -.->|the one edge up| HA

    classDef entry fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef derive fill:#0f766e,stroke:#99f6e4,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    classDef runtime fill:#c2410c,stroke:#fed7aa,color:#fff,stroke-width:2px
    class PLUG,REPLAY,PROMO,ANCLI entry
    class RT runtime
    class AN analyze
    class EM emit
    class VE verify
    class DE derive
    class HA adapter
    class MO,REG domain
```

An arrow reads "may import".
A layer may name any layer beneath it, never one above.

The source is two packages in one workspace, shipped in one wheel (ADR 0079, ADR 0087).
`packages/xharness-analysis/` holds `xharness_analysis`: the run record, each CLI's dialect and every derivation, importing the standard library alone.
The plugin is `src/pytest_xharness_eval/`, and it is not a flat list of modules.

Four entry points sit at the root because something outside the package resolves them by name:

- **Through the `pytest11` entry point:** `plugin/` (ADR 0014).
- **Through `python -m`:**
  - `replay.py`
  - `promote.py`
  - `analysis.py`

The six layers each run is pushed through are folders beneath them.
`plugin/` is itself a package, and its `__init__` is the hook manifest.
Each hook's job is a module beside it (ADR 0040):

- options
- collection
- the per-cell run
- the record's crossing
- the session-end analysis
- the summary

| Layer | Answers | Depends on |
| --- | --- | --- |
| `xharness_analysis` | the run record, how each CLI's session log folds (`dialect/`), and what a folded run cost and which of the skill it reached (`derive/`) | the standard library |
| `model/` | what a case, a scenario, a cell, a finding, a workspace and a cache tree *are* | `xharness_analysis` (and `harness/`, through `model/registry.py` alone) |
| `harness/` | how one agent CLI is invoked and spawned, holding the dialect its log is read in | `model/`, `xharness_analysis` |
| `verify/` | the shared `check_*` verifiers and the golden comparison a grader is written with | `model/`, `xharness_analysis` |
| `emit/` | the documents that leave: the metrics record, the report microsite, `analysis.json` | `model/`, `harness/`, `xharness_analysis` |
| `analyze/` | questions asked across cells, runs and subject versions | `model/`, `emit/` |
| `runtime/` | how a sweep is wired: settings, permissions, the cell plan, the steps after the CLI returns, the analyzer run | everything below |

The order is a rule, not a description (ADR 0039, ADR 0045).
A ruff `TID251` rule in `pyproject.toml` bans these layers from every module beneath them:

- `harness`
- `verify`
- `emit`
- `analyze`
- `runtime`

The per-file-ignore list there is the one place an exception is written.

The one edge that points up is `model/registry.py`.
It answers which harnesses exist, which effort rungs one has, and how one names a skill.
All are lookups by registered name, because the registry is the only dispatch on a harness (ADR 0034).

A second `TID251` rule bans each provider's module outside `harness/`:

- `harness.claude`
- `harness.codex`
- `harness.kiro`

So adding a CLI stays a two-module job: a dialect in `xharness_analysis/dialect/` and a harness in `harness/` (ADR 0079).
The analysis package's own `TID251` rule bans any import of the plugin or pytest.

<details>
<summary>Detailed layer stack with the real import edges (20 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart TB
    subgraph ENTRY["Entry points"]
        P_CELL["plugin/collect.py,<br/>cell.py"]
        P_FIN["plugin/finish.py,<br/>analysis.py"]
        P_SUM["plugin/summary.py"]
        P_REP["replay.py"]
        P_PRO["promote.py"]
    end
    subgraph RUNTIME["runtime/"]
        R_PIPE["pipeline, plan,<br/>settings, permissions"]
        R_AN["analyzers.py"]
    end
    subgraph ANALYZE["analyze/"]
        A_AN["questions, sampleset,<br/>compare, stats"]
    end
    subgraph EMIT["emit/"]
        E_MET["metrics, summary,<br/>findings"]
        E_PAGE["page.py, index.py"]
        E_SAM["samples.py"]
        E_UNF["unfolded.py"]
    end
    subgraph VERIFY["verify/"]
        V_CHK["checks, conduct, content, tool,<br/>combine, golden, facets"]
    end
    subgraph ANALYSIS["xharness_analysis"]
        D_COV["derive: pricing, feed,<br/>catalogue, skillcov, toolcost"]
        D_DIA["dialect: base, threads,<br/>claude, codex, kiro"]
        D_RUN["runresult, clock,<br/>catalogue"]
    end
    subgraph HARNESS["harness/"]
        H_BASE["base, claude,<br/>codex, kiro"]
    end
    subgraph MODEL["model/"]
        M_CASE["case, scenario,<br/>generators, matrix, findings"]
        M_RUN["output, verdict, layout,<br/>metrics, workspace, permissions"]
        M_REG["registry.py"]
    end

    P_CELL --> R_PIPE
    P_CELL --> E_SAM
    P_FIN --> R_AN
    P_SUM --> E_PAGE
    P_REP --> R_PIPE
    P_PRO --> E_MET
    R_PIPE --> D_COV & E_UNF
    R_AN --> A_AN --> E_MET
    E_UNF --> H_BASE
    V_CHK --> D_COV
    D_COV --> D_DIA --> D_RUN
    H_BASE --> D_DIA
    M_RUN --> D_RUN
    H_BASE --> M_RUN
    M_REG -.->|registry lookup| H_BASE
    M_CASE --> M_RUN

    classDef entry fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef derive fill:#0f766e,stroke:#99f6e4,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    classDef runtime fill:#c2410c,stroke:#fed7aa,color:#fff,stroke-width:2px
    classDef sg fill:#7180960d,stroke:#475569
    class P_CELL,P_FIN,P_SUM,P_REP,P_PRO entry
    class R_PIPE,R_AN runtime
    class A_AN analyze
    class E_MET,E_PAGE,E_SAM,E_UNF emit
    class V_CHK verify
    class D_COV,D_DIA,D_RUN derive
    class H_BASE adapter
    class M_CASE,M_RUN,M_REG domain
    class ENTRY,RUNTIME,ANALYZE,EMIT,VERIFY,ANALYSIS,HARNESS,MODEL sg
```

`runtime/analyzers.py` is the one module that runs `analyze/`; the package root only re-exports its public names.
Both the session-end hook and the free command line go through it.
`emit/unfolded.py` names `harness/base.py` for the `Evidence` a quarantined run carries, which is why `emit/` sits above `harness/`.
The module names follow ADR 0076:

- `model/findings.py`
- `analyze/questions.py` holds `Analysis`
- `analyze/sampleset.py` holds `Samples`
- `emit/findings.py` holds `AnalysisReport`

</details>

## The event model: pytest hooks

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant PY as pytest
    participant OPS as plugin/options.py
    participant COL as plugin/collect.py
    participant CELL as EvalItem / CellRun
    participant RES as plugin/results.py
    participant FIN as plugin/finish.py
    participant SUM as plugin/summary.py

    PY->>OPS: pytest_addoption
    PY->>OPS: pytest_configure
    PY->>OPS: pytest_report_header
    PY->>COL: pytest_collect_file
    COL-->>PY: EvalFile, then EvalItems
    PY->>CELL: runtest, one per item
    PY->>RES: pytest_runtest_makereport
    PY->>RES: pytest_runtest_logreport
    PY->>RES: pytest_report_teststatus
    PY->>FIN: pytest_sessionfinish
    PY->>SUM: pytest_terminal_summary
```

The plugin binds eight hooks in `plugin/__init__.py`, plus one more through the `ResultCollector` it registers at configure.
The record makes exactly one crossing from a worker to the controller, as a plain mapping on `TestReport.user_properties`.
It is a mapping because execnet serialises builtins only (ADR 0016, ADR 0037).
The analyzers run once, on the controller, after every cell (ADR 0075).

<details>
<summary>Detailed event flow with the worker/controller split and files written</summary>

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    box rgba(37,99,235,0.12) controller
        participant PY as pytest
        participant OPS as options.py
        participant RC as ResultCollector
        participant FIN as finish.py
        participant SUM as summary.py
    end
    box rgba(124,58,237,0.12) xdist worker, or the same process
        participant COL as collect.py
        participant CELL as cell.py
        participant RES as results.py
    end
    participant FS as cache root

    PY->>OPS: pytest_addoption
    PY->>OPS: pytest_configure
    OPS->>OPS: mint XHARNESS_EVAL_RUN_TS, validate evals root, ignore, price, treatment, model, approval, rules lines
    OPS->>RC: register, RESULTS_KEY stash
    PY->>OPS: pytest_report_header
    PY->>COL: pytest_collect_file
    COL->>FS: scenarios/suite path/case/id, pricing/ records
    PY->>CELL: runtest
    CELL->>FS: build/cell_id, then results/.../session/
    CELL->>CELL: stash RECORD_KEY
    PY->>RES: pytest_runtest_makereport, wrapper
    RES->>RES: CellMetrics.to_dict onto user_properties
    RES-->>RC: TestReport via execnet
    RC->>RC: pytest_runtest_logreport, record_of
    PY->>RES: pytest_report_teststatus
    PY->>FIN: pytest_sessionfinish, skipped on a worker
    FIN->>FS: report/analysis.json, exit status
    PY->>SUM: pytest_terminal_summary
    SUM->>FS: report/report.json
    SUM->>FS: report/index.json, history.jsonl, report.html
```

</details>

| Hook | Module | Consumes | Emits | Files written |
|------|--------|----------|-------|---------------|
| `pytest_addoption` | `plugin/options.py` | the parser | every `--` option (including `--xharness-repeat`) and `xharness_*` ini key | none |
| `pytest_configure` | `plugin/options.py` | ini lines | the run stamp in `XHARNESS_EVAL_RUN_TS` (inherited by xdist workers), the `RESULTS_KEY` stash, a registered `ResultCollector`; a `UsageError` on a malformed line, an evals root inside the skills root (ADR 0083), or an approval mode or rules file a harness does not take (ADR 0086) | none |
| `pytest_report_header` | `plugin/options.py` | `Settings` | the skills root, the evals root (marked `(missing)` when absent), cache root, matrix and treatment source, and the permissions when any are set (ADR 0086) | none |
| `pytest_collect_file` | `plugin/collect.py` | an `eval_*.py` in `<evals root>/<skill>/` (ADR 0083) | an `EvalFile`, whose `collect` yields one `EvalItem` per `CellPlan`: case, scenario, cell and repeat (`#k` under `--xharness-repeat`) | `<cache>/scenarios/<suite path>/<case>/<id>/` and `<id>.provenance.json`; `<cache>/pricing/` rows priced live |
| `runtest` (pytest's own call) | `plugin/collect.py`, `plugin/cell.py` | the item's plan | a `CellMetrics` in the item's `RECORD_KEY` stash; under `--dry-run` a free precheck and a skip | `<cache>/build/<cell>/`; `results/.../{session}/log.jsonl`, `result.json` or `unfolded.json`, `subagents/`, `history.json` |
| `pytest_runtest_makereport` | `plugin/results.py` | the stashed record | `("xharness_eval", dict)` plus flat `xharness_*` scalars on the call report (JUnit sees them too) | none |
| `pytest_runtest_logreport` | `ResultCollector` in `plugin/results.py` | a call report | the decoded record into `RESULTS_KEY`, by node id | none |
| `pytest_report_teststatus` | `plugin/results.py` | a call report | `PASSED`, `FAIL`, `ERROR` or `DRY-RUN` with the metrics status word | none |
| `pytest_sessionfinish` | `plugin/finish.py` | `RESULTS_KEY` (controller only; an xdist worker returns at once) | the `AnalysisReport` in `ANALYSIS_KEY`; `TESTS_FAILED` exit status if a finding failed and the session was otherwise OK | `report/analysis.json`, only when a graded suite declares an analyzer |
| `pytest_terminal_summary` | `plugin/summary.py` | `RESULTS_KEY`, `ANALYSIS_KEY` | the per-cell table, total spend, and the "agent eval analysis" section | `report/report.json`; then, if evidence was written, `index.json`, `history.jsonl`, `report.html`, `report.tokens.json`, the glossary |

## One live cell

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant PY as pytest
    participant IT as EvalItem
    participant RUN as CellRun
    participant H as Harness
    participant PL as runtime/pipeline.py
    participant G as case grader
    participant C as controller

    PY->>IT: runtest
    IT->>RUN: CellRun of plan, settings
    RUN->>RUN: materialise, precheck
    RUN->>H: invoke, the paid step
    H-->>RUN: Attempt with RunResult
    RUN->>PL: derive, capture
    RUN->>G: grade CaseOutput
    G-->>RUN: verdict
    RUN->>PL: record_metrics
    RUN-->>C: CellMetrics via user_properties
```

A cell is a (case, scenario, harness, model, effort, treatment) point.
It is planned once at collection into a frozen `CellPlan` (`runtime/plan.py`, ADR 0076) that the `EvalItem` holds.
`CellRun` is that plan plus the settings.
Its only mutable state is the verdict and the failure line recorded with it.

Running it is always the same steps in `plugin/cell.py`.
Exactly one, `CellRun.invoke`, spawns a paid process; it carries `pragma: no cover`, as do the two callers that only sequence it (`CellRun.execute`, `EvalItem._run_live`).
Every other step is exercised from captured logs in `tests/plugin/test_cell.py` (ADR 0002, ADR 0040).

The record is written in a `finally`, so a failing cell still emits its metrics; the workspace is tidied in an outer `finally` (ADR 0062).
Under `--xharness-repeat N` each cell is planned N times as separate samples, named `#k`.
Each runs in its own `-r{k}` workspace, and all are keyed as the same cell in every record (ADR 0075).

<details>
<summary>Detailed: collection, then the run</summary>

Collection runs once per suite, before any cell spends:

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant PY as pytest
    participant EF as EvalFile
    participant ST as Settings
    participant SU as EvalSuite
    participant GEN as FixtureGenerator
    participant SS as ScenarioStore
    participant MX as model/matrix.py

    PY->>EF: collect
    EF->>SU: load, cases named eval_*
    loop each case
        EF->>ST: matrix_for, ensure_priced, validate_matrix
        EF->>MX: expand
        EF->>ST: catalogue.require, treatments_for, suite_ref
        EF->>EF: treatment.validate
        EF->>MX: treat, narrow
        EF->>EF: skillcov.catalog, ws.version, check_rules
        alt fixture is a FixtureGenerator
            EF->>SS: scenario_store of suite path and case
            EF->>GEN: scenarios of GenerationContext with outcomes and store
            GEN-->>EF: Scenario list, unique ids
            EF->>SS: write, atomic and idempotent
        end
        EF-->>PY: EvalItem per CellPlan, scenario x cell x repeat
    end
```

Then each item runs:

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant IT as EvalItem
    participant RUN as CellRun
    participant WS as model/workspace.py
    participant H as harness.get
    participant CLI as agent CLI
    participant PL as runtime/pipeline.py
    participant G as case.fn
    participant RS as results.py

    IT->>IT: skill and fixture dirs exist, else RunError
    alt --dry-run
        IT->>WS: materialise, precheck of Seed, discard
        IT->>RS: CellMetrics.dry_run, then skip
    else live
        IT->>RUN: execute stash
        RUN->>WS: materialise fixture + overlays into build/
        RUN->>RUN: precheck of Seed, any raise is RunError
        rect rgba(220,38,38,0.12)
            RUN->>H: run prompt, model, effort, skill_dir, timeout, permissions
            H->>CLI: spawn in workspace
            CLI-->>H: exit, session log
            H-->>RUN: Attempt result, started_at, wall_ms
        end
        alt UnfoldedRun
            RUN->>PL: quarantine, unfolded.json
        else folded
            RUN->>PL: derive, then capture
            RUN->>RUN: check_completed, attempted
            RUN->>G: CaseOutput run, workspace, seeded, scenario
            G-->>RUN: return, AssertionError or other
            RUN->>PL: record_metrics, history.json
            RUN->>RS: stash RECORD_KEY
        end
        RUN->>WS: discard unless keep_workspaces
    end
```

</details>

## Three CLIs, two capture contracts

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant RUN as CellRun
    participant H as harness/
    participant CLI as agent CLI
    participant LOG as session log

    RUN->>H: run
    alt claude
        H->>H: mint session UUID
        H->>CLI: claude -p --session-id UUID
        CLI->>LOG: projects/slug/UUID.jsonl
        H->>LOG: open by the derived path
    else codex
        H->>H: private CODEX_HOME
        H->>CLI: codex exec --json
        CLI->>LOG: sessions/.../rollout-*.jsonl
        H->>LOG: the one primary rollout
    else kiro
        H->>H: private KIRO_HOME
        H->>CLI: kiro-cli chat --v3
        CLI->>LOG: sessions/.../sess_*/messages.jsonl
        H->>LOG: the one session
    end
    H-->>RUN: RunResult
```

The Claude branch derives the log path before the process starts.
The Codex and Kiro branches make only one primary log possible.
All three end in the same `RunResult`.

<details>
<summary>Detailed capture, including subagents and the unfolded path</summary>

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant H as harness/claude.py, codex.py or kiro.py
    participant WS as workspace
    participant CLI as agent CLI
    participant LOG as log store
    participant TH as xharness_analysis/dialect/threads.py

    alt claude
        H->>H: uuid4, plugin wrapper of skill dir in workspace.claude
        H->>WS: snapshot before
        H->>CLI: claude -p --output-format json --session-id UUID
        CLI->>LOG: CLAUDE_CONFIG_DIR/projects/slug/UUID.jsonl
        CLI->>LOG: UUID/subagents/agent-*.jsonl
        CLI-->>H: stdout JSON envelope
        H->>H: envelope session_id equals UUID, else RunError
        H->>LOG: log at derived path, else RunError
    else codex
        H->>H: workspace.codex home seeded with auth.json, .credentials.json, config.toml
        H->>H: copy skill into CODEX_HOME/skills/skill
        H->>H: copy xharness_rules files into CODEX_HOME/rules
        H->>WS: snapshot before
        H->>CLI: codex exec --json -C workspace, CODEX_HOME private
        CLI->>LOG: CODEX_HOME/sessions/Y/M/D/rollout-*.jsonl, one per thread
        H->>LOG: primary_rollout, exactly one, else RunError
    else kiro
        H->>H: workspace.kiro home, nothing seeded
        H->>H: copy skill into KIRO_HOME/skills/skill
        H->>WS: snapshot before
        H->>CLI: kiro-cli chat --v3 --no-interactive, KIRO_HOME private
        CLI->>LOG: KIRO_HOME/sessions/hash/sess_id/messages.jsonl
        CLI->>LOG: sess_id/sub-executions/*.jsonl
        H->>LOG: primary_session, exactly one, else RunError
    end
    H->>WS: snapshot after, diff is files_written
    H->>TH: link spawns to transcripts one to one
    alt SubagentMismatch
        TH-->>H: refusal
        H-->>H: raise UnfoldedRun with Evidence
    else linked
        H-->>H: SessionLog.to_result, RunResult
    end
```

A run killed at the wall still folds: what the CLI wrote up to the kill is the run, and it was billed.
The harness marks it `timed_out_after_s`, with how long the logs had been idle (ADR 0064).

</details>

The three CLIs give the harness different levers.
So the correlation between a run and its log is established in two different ways: derivation for Claude, isolation for Codex and Kiro.

| Concern | Claude (`claude` 2.1.237) | Codex (`codex` 0.148.0) | Kiro (`kiro-cli` 3.1.0) |
|---------|---------------------------|-------------------------|-------------------------|
| Headless invocation | `claude -p --output-format json` | `codex exec --json` | `kiro-cli chat --v3 --no-interactive --trust-all-tools --trust-workspace --wrap never` |
| Log location | `~/.claude/projects/<cwd-slug>/<session-id>.jsonl` | `$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<ts>-<id>.jsonl` | `$KIRO_HOME/sessions/<sha256(workspace)[:16]>/sess_<id>/messages.jsonl`, `session.json` beside it |
| Subagent transcripts | `<session-id>/subagents/agent-*.jsonl` beside the log | one more rollout per spawned thread, under the same `CODEX_HOME`; an automatic reviewer's rollout sits there too and is recorded as a `Reviewer`, not a subagent (ADR 0086) | `sub-executions/<subSessionId>.jsonl` beside the log, named by `sub_agent_start` |
| Caller-chosen id | `--session-id <uuid>` | none | none |
| Correlation contract | derive the path from the UUID the harness minted | point `CODEX_HOME` at a private directory so exactly one primary rollout can exist | point `KIRO_HOME` at a private directory so exactly one session can exist; auth lives outside it |
| Cost in output | `total_cost_usd` on stdout, absent from the log | absent everywhere | credits per turn in `usage_summary` (ADR 0078), and per request in `creditSplit` on 3.10.2 (ADR 0090) |
| Token accounting | per assistant message `usage` block, repeated on every content-block record of that message | one `token_count` event per model call: `last_token_usage` for the call, `total_token_usage` cumulative | none: credits only, one `creditSplit` step per model call, or one `usage_summary` per prompt turn on a log without it (ADR 0090) |
| Cache-write TTL | `usage.cache_creation.ephemeral_1h_input_tokens` / `ephemeral_5m_input_tokens` | no lifetime split: `cache_write_input_tokens` is one total, priced at `cache_write` | not reported |

Two facts were learned from live runs and are encoded in the analysis package's `dialect/claude.py` and `dialect/codex.py`, each beside the dialect it belongs to.
First, Claude's cwd slug replaces every non-alphanumeric character with `-`, including underscores.
Second, Codex's `input_tokens` already includes `cached_input_tokens` and `cache_write_input_tokens`, so both shares are subtracted before pricing.

The Codex contract carries an accepted risk: `CODEX_HOME` is also where Codex keeps its credentials (ADR 0005).
So the private directory is seeded before the run with:

- `auth.json`
- `.credentials.json`
- `config.toml`

Subagents are linked, not guessed: each dialect's `spawns_in` (`xharness_analysis/dialect/<provider>.py`) reads its spawn records, and `xharness_analysis/dialect/threads.py` pairs them with transcripts one to one.
Anything else raises `SubagentMismatch`, which the harness wraps in `UnfoldedRun` with the `Evidence` the cell needs to keep the billed logs (ADR 0072).

## Isolation keeps the score about the skill

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    AMB["user settings,<br/>user skills, ancestors"]
    SKILL["skill under test"]
    FIX["fixture or scenario"]
    TRT["treatment overlay"]
    WS["workspace<br/>cache/build/cell"]
    CLI["agent CLI"]
    BLOCK["scoped out"]

    AMB --> BLOCK
    FIX --> WS
    TRT --> WS
    WS --> CLI
    SKILL --> CLI

    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef external fill:#cbd5e1,stroke:#475569,color:#1e293b,stroke-width:1px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    class CLI adapter
    class SKILL,FIX,TRT,WS domain
    class AMB external
    class BLOCK danger
```

If the developer's own user-level skills or `CLAUDE.md` answer the prompt, the score describes the developer's machine, not the skill under test.
Each adapter therefore scopes ambient configuration out and the skill under test in.
A scenario case names no skill, so nothing is registered and every harness is sent the same words (ADR 0074).

<details>
<summary>Detailed: each lever per harness (19 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    subgraph CL["claude"]
        C1["--setting-sources empty"]
        C2["--add-dir workspace +<br/>ADDITIONAL_DIRECTORIES_CLAUDE_MD=1"]
        C3["--plugin-dir wrapper"]
        C4["--permission-mode<br/>bypassPermissions"]
        C5["--effort rung"]
    end
    subgraph CX["codex"]
        X1["--ignore-user-config"]
        X2["-C workspace,<br/>reads AGENTS.md"]
        X3["copy to<br/>CODEX_HOME/skills"]
        X4["--sandbox workspace-write<br/>or --approve-for-me"]
        X5["-c model_reasoning_effort"]
    end
    subgraph KI["kiro"]
        K1["private KIRO_HOME"]
        K2["cwd +<br/>--trust-workspace"]
        K3["copy to<br/>KIRO_HOME/skills"]
        K4["--trust-all-tools"]
        K5["--effort rung"]
    end
    AMB["ambient config"]
    INSTR["workspace instructions"]
    SK["skill under test"]
    BUD["reasoning budget"]

    AMB -.->|off| C1 & X1 & K1
    INSTR --> C2 & X2 & K2
    SK --> C3 & X3 & K3
    BUD --> C5 & X5 & K5

    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef sg fill:#7180960d,stroke:#6d28d9
    class C1,C2,C3,C4,C5,X1,X2,X3,X4,X5,K1,K2,K3,K4,K5 adapter
    class AMB,INSTR,SK,BUD domain
    class CL,CX,KI sg
```

</details>

| Lever | Claude | Codex | Kiro |
|-------|--------|-------|------|
| Ambient settings off | `--setting-sources ""` | `--ignore-user-config` | a private `KIRO_HOME` (no user settings, agents or steering) |
| Working directory | process cwd, plus `--add-dir` | `-C <workspace>`, with `--skip-git-repo-check` (the workspace is no repository) | process cwd |
| Skill under test in | `--plugin-dir <wrapper of skill dir>` | copied to `$CODEX_HOME/skills/<skill>` | copied to `$KIRO_HOME/skills/<skill>`, invoked as `/<skill>` |
| Workspace instructions in, ancestors out | `--add-dir <workspace>` with `CLAUDE_CODE_ADDITIONAL_DIRECTORIES_CLAUDE_MD=1`: reads the workspace's `CLAUDE.md` alone | `-c project_root_markers=[]`: the cwd is the project root, so it reads the workspace's `AGENTS.md` alone (ADR 0084) | reads the workspace's `AGENTS.md` and `.kiro/steering/`, and no ancestor's `AGENTS.md` (verified on kiro-cli 3.2.1); `--trust-workspace` for this launch only |
| Enclosing repository out | `GIT_CEILING_DIRECTORIES=<workspace parent>`, plus `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` and `CLAUDE_CODE_DISABLE_GIT_INSTRUCTIONS=1`: no git snapshot, no project memory (ADR 0084) | `GIT_CEILING_DIRECTORIES=<workspace parent>`: no commit, branch or remote in `session_meta` (ADR 0084) | `GIT_CEILING_DIRECTORIES=<workspace parent>` (ADR 0084) |
| Host skills out | `--setting-sources ""` | each `SKILL.md` under `~/.agents/skills` and `/etc/codex/skills` disabled by path through `-c skills.config` (ADR 0084) | a private `KIRO_HOME` |
| Permissions | `--permission-mode bypassPermissions` | `--sandbox workspace-write`, or `--approve-for-me` under `xharness_approval`; `xharness_rules` files are copied to `$CODEX_HOME/rules/`, which `--ignore-user-config` does not skip (ADR 0086) | `--trust-all-tools` |
| Reasoning budget | `--effort <rung>` | `-c model_reasoning_effort=<rung>` | `--effort <rung>` |

The reasoning-budget lever is the one that is *not* purely isolation: it is the third matrix axis.
A cell either names a rung, or deliberately names none and inherits the CLI's own default.
Claude accepts a rung it does not recognise and runs at that default anyway; Codex forwards it and the provider rejects the request.
So the rung is validated at collection rather than trusted at the flag (ADR 0049).

The workspace itself is a plain copy of the fixture tree (or a generated scenario's stored tree) under `<cache>/build/`.
It is rebuilt for every cell.
Once the cell's evidence is captured and graded, it is removed, with the run directories its harness made beside it.
`--xharness-keep-workspaces` leaves it for inspection (ADR 0062).

No git repository is created, which puts git-dependent skills out of scope for now (ADR 0004).

A treated cell then has its treatment's directories copied over that copy.
The instructions lever above is what makes each CLI actually read the overlaid file (ADR 0055).
`--setting-sources ""` alone reads no `CLAUDE.md` at all, and `project` would also read the user's and every ancestor's.

## Data models

### Cases, scenarios and plans

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    EvalCase ||--|| CaseKind : "kind"
    EvalCase |o--o| FixtureGenerator : "fixture="
    FixtureGenerator ||--o{ Scenario : "yields"
    FixtureGenerator }o--|| GenerationContext : "reads"
    GenerationContext |o--o| ScenarioStore : "store"
    ScenarioStore ||--o{ Scenario : "stores"
    EvalCase ||--|{ CellPlan : "planned as"
    CellPlan }o--|| Cell : "matrix point"
    CellPlan }o--o| Scenario : "runs on"
    EvalItem ||--|| CellPlan : "holds"
    CellPlan ||--o| Seed : "prechecked as"
    CellPlan ||--|| CaseOutput : "graded as"

    classDef domain fill:#47556933,stroke:#64748b,stroke-width:2px
    classDef entry fill:#2563eb33,stroke:#3b82f6,stroke-width:2px
    classDef runtime fill:#c2410c33,stroke:#ea580c,stroke-width:2px
    class EvalCase,CaseKind,FixtureGenerator,Scenario,GenerationContext,ScenarioStore,Cell,Seed,CaseOutput domain
    class EvalItem entry
    class CellPlan runtime
```

A case is either a *skill* case or a *scenario* case: `skill=None` sends the task verbatim to every harness (ADR 0074).
Its `fixture=` is a committed directory name or a `FixtureGenerator`, whose scenarios each multiply the cells.
A scenario's id is a slug plus a digest of generator, version and canonical params, so it never renumbers.
Its `expect` carries grader knobs that stay out of the id.
A case's optional `precheck=` is handed a `Seed` (the materialised workspace before anything runs) and gates the input, not the agent.

<details>
<summary>Detailed: fields, the store, and the shipped generators (17 entities)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    EvalCase {
        callable fn "the grader, named eval_*"
        str task "None if every scenario names one"
        str fixture "or a FixtureGenerator"
        str skill "None for a scenario case"
        list models "None inherits xharness_matrix"
        list treatments "None inherits xharness_treatments"
        tuple tracks "subject version paths"
        callable precheck "of a Seed"
    }
    CaseKind {
        enum value "skill or scenario"
    }
    FixtureGenerator {
        str name
        bool may_be_empty "class var"
        method scenarios "of GenerationContext"
    }
    GenerationContext {
        path evals_dir
        str case
        map outcomes "id to failed, sampled"
        ScenarioStore store
    }
    Scenario {
        str generator
        map params "JSON-able, in the id"
        map expect "grader knobs, not in the id"
        map files "path to text or bytes"
        int version
        str label
        str task "per-scenario override"
        str id "slug--8 hex of key"
        str fingerprint "digest of the bytes"
    }
    Provenance {
        str generator
        int version
        str id
        map params
        map expect
        str fingerprint
        map promoted_from "session facts"
    }
    ScenarioStore {
        path root "cache/scenarios/suite/case or evals/skill/fixtures"
    }
    Table {
        str name
        list rows
        callable build
    }
    Generated {
        str name
        callable build "of a Draw"
        int count
        int seed
    }
    Promoted {
        str name
        str source "generator filter"
    }
    Adversarial {
        str name
        list mutators
        int budget
        int seed
        int depth
        callable oracle
    }
    Draw {
        int seed "from a digest, never hash"
    }
    Cell {
        str harness
        str model
        str effort "resolved native rung"
        str treatment "None is the control"
    }
    CellPlan {
        str node "id without xdist suffix"
        str suite "relative to rootpath"
        str subject "skill or tool dir"
        path fixture_dir
        path skill_dir
        tuple overlays
        str subject_version
        int sample "repeat k, or None"
    }
    EvalItem {
        CellPlan plan
    }
    Seed {
        path workspace
        Scenario scenario
    }
    CaseOutput {
        RunResult run
        path workspace
        set seeded "fixture + overlay paths"
        Scenario scenario
    }

    EvalCase ||--|| CaseKind : "kind"
    EvalCase |o--o| FixtureGenerator : "fixture="
    Table ||--|| FixtureGenerator : "is a"
    Generated ||--|| FixtureGenerator : "is a"
    Promoted ||--|| FixtureGenerator : "is a"
    Adversarial ||--|| FixtureGenerator : "is a, seeds"
    Generated ||--o{ Draw : "one per index"
    FixtureGenerator }o--|| GenerationContext : "reads"
    GenerationContext |o--o| ScenarioStore : "store"
    FixtureGenerator ||--o{ Scenario : "yields"
    ScenarioStore ||--o{ Scenario : "tree per id"
    Scenario ||--|| Provenance : "id.provenance.json"
    Promoted ||--|| ScenarioStore : "reads evals/skill/fixtures"
    EvalCase ||--|{ CellPlan : "scenario x cell x repeat"
    CellPlan }o--|| Cell : "matrix point"
    CellPlan }o--o| Scenario : "runs on"
    EvalItem ||--|| CellPlan : "holds"
    CellPlan ||--o| Seed : "prechecked as"
    CellPlan ||--|| CaseOutput : "graded as"

    classDef domain fill:#47556933,stroke:#64748b,stroke-width:2px
    classDef entry fill:#2563eb33,stroke:#3b82f6,stroke-width:2px
    classDef runtime fill:#c2410c33,stroke:#ea580c,stroke-width:2px
    class EvalCase,CaseKind,FixtureGenerator,GenerationContext,Scenario,Provenance,ScenarioStore,Table,Generated,Promoted,Adversarial,Draw,Cell,Seed,CaseOutput domain
    class EvalItem entry
    class CellPlan runtime
```

Sources:

- `model/case.py`
- `model/scenario.py`:
  - `Scenario`
  - `Provenance`
  - `ScenarioStore`
  - `GenerationContext`
  - `FixtureGenerator`
- `model/generators.py`
- `model/matrix.py`
- `model/output.py` (`Seed`, `CaseOutput`)
- `runtime/plan.py` (`CellPlan`)
- `plugin/collect.py`

A store is keyed by the suite path relative to the project root (`Settings.suite_ref`), so two skills' `eval_main.py` never share one.
`ScenarioStore` is the one owner of the tree-plus-provenance layout, for the cache and for a suite's promoted `evals/<skill>/fixtures/` alike.

</details>

### The run record

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    RunResult ||--|| Usage : "usage"
    RunResult ||--o{ Call : "calls"
    Call ||--o{ ToolCall : "tools"
    Call ||--o{ ToolResult : "results_in"
    RunResult ||--o{ Subagent : "subagents"
    RunResult ||--o{ Reviewer : "reviewers"
    Subagent ||--o{ Call : "calls"
    RunResult ||--o{ ToolCost : "tool_costs"
    RunResult |o--o| SkillUse : "skill_use"
    RunResult |o--o| SkillCoverage : "skill_coverage"
    RunResult |o--o| CaseRef : "case"
    RunResult |o--o| AppliedRates : "rates_applied"

    classDef adapter fill:#7c3aed33,stroke:#8b5cf6,stroke-width:2px
    classDef derive fill:#0f766e33,stroke:#0d9488,stroke-width:2px
    class RunResult,Usage,Call,ToolCall,ToolResult,Subagent,Reviewer,CaseRef adapter
    class ToolCost,SkillUse,SkillCoverage,AppliedRates derive
```

The harness's dialect folds the violet half from the session log, all but `CaseRef`.
`runtime/pipeline.derive` attaches that and the teal half, for a live cell and a replay alike (ADR 0034, ADR 0073, ADR 0086).
Its order is fixed:

1. price
2. coverage
3. case
4. effort
5. treatment
6. approval and rules
7. catalogue facts
8. tool costs and skill use

Written as `result.json`.

<details>
<summary>Detailed: fields (18 entities)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    RunResult {
        str harness
        str model
        str session_id
        str session_log
        str workspace
        int exit_code
        int duration_ms
        int turns
        str final_text
        float estimated_cost_usd
        enum cost_status
        float harness_reported_cost_usd
        int compactions
        int context_window
        int ttft_ms
        str effort
        str treatment
        str approval
        list rules "name@digest"
        str line
        int family_tier
        str released
        int timed_out_after_s
        float idle_before_timeout_s
    }
    Usage {
        int input_tokens
        int output_tokens
        int cache_read_tokens
        int cache_write_tokens
        int reasoning_tokens
        float credits "Kiro only, ADR 0078"
    }
    Call {
        int n
        str at
        str stop_reason
        int latency_ms
    }
    ToolCall {
        str id
        str name
        str summary
        str started_at
        str ended_at
    }
    ToolResult {
        str id
        str tool
        int chars
    }
    ExecutedCommand {
        str tool
        str command
        str cwd
    }
    Subagent {
        str agent
        str id
        str log "subagents/ copy"
        str spawned_by
        str parent
        int depth
        int parent_turn
        str model
        float estimated_cost_usd
    }
    Reviewer {
        str id
        str log "subagents/ copy"
        str parent
        str model
        int reviews
        Usage usage "never billed, ADR 0086"
    }
    CaseRef {
        str suite
        str name
        str subject "wire key skill"
        str fixture
        str task
        str prompt
        enum kind "CaseKind"
        str scenario
        str scenario_fingerprint
        map scenario_params
        str subject_version
    }
    AppliedRates {
        float input
        float output
        float cache_read
        float cache_write
        float cache_write_1h
        float credit "USD per credit, or None"
        str effective_from
        str source
    }
    LongContext {
        int above_prompt_tokens
    }
    ToolCost {
        str thread
        int turn
        str name
        int duration_ms
        float issuing_cost_usd
        float context_cost_usd
        int cache_rereads
    }
    ToolCharge {
        int turn
        bool cached
        float usd
    }
    SkillUse {
        str skill
        str trigger
        int triggered_turn
        int duration_ms
        int tool_calls
        float issuing_cost_usd
        float context_cost_usd
    }
    SkillEvent {
        str thread
        int turn
        str path
        enum access "loaded or run"
    }
    SkillCoverage {
        str skill
        list not_loaded
        list not_run
    }
    FileCoverage {
        str path
        enum kind
        list loaded "call numbers"
        list run
    }
    CoverageSummary {
        int files
        int loaded
        int run
    }

    RunResult ||--|| Usage : "usage"
    RunResult ||--o{ Call : "calls"
    Call ||--|| Usage : "usage"
    Call ||--o{ ToolCall : "tools"
    Call ||--o{ ExecutedCommand : "executed"
    Call ||--o{ ToolResult : "results_in"
    RunResult ||--o{ Subagent : "subagents"
    RunResult ||--o{ Reviewer : "reviewers"
    Subagent ||--o{ Call : "calls"
    RunResult |o--o| CaseRef : "case"
    RunResult |o--o| AppliedRates : "rates_applied"
    AppliedRates |o--o| LongContext : "long_context"
    RunResult ||--o{ ToolCost : "tool_costs"
    ToolCost ||--o{ ToolCharge : "trace"
    RunResult |o--o| SkillUse : "skill_use"
    SkillUse ||--o{ SkillEvent : "events"
    RunResult |o--o| SkillCoverage : "skill_coverage"
    SkillCoverage ||--o{ FileCoverage : "files"
    SkillCoverage ||--|| CoverageSummary : "summary"

    classDef adapter fill:#7c3aed33,stroke:#8b5cf6,stroke-width:2px
    classDef derive fill:#0f766e33,stroke:#0d9488,stroke-width:2px
    class RunResult,Usage,Call,ToolCall,ToolResult,ExecutedCommand,Subagent,Reviewer,CaseRef adapter
    class AppliedRates,LongContext,ToolCost,ToolCharge,SkillUse,SkillEvent,SkillCoverage,FileCoverage,CoverageSummary derive
```

Sources:

- `xharness_analysis/runresult.py`
- `xharness_analysis/derive/pricing.py`
- `xharness_analysis/derive/toolcost.py`
- `xharness_analysis/derive/skillcov.py`

`CaseRef.subject` is the skill under test or a scenario case's tool directory.
It is written under the wire key `skill`, which every record has carried since before a subject could be anything else.
A scenario case has no skill under test, so `skill_coverage` and `skill_use` are `None` (ADR 0074).
Every field a grader may assert on is listed in [docs/rollout.md](docs/rollout.md).

</details>

### The documents

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    RunSummary ||--|{ CellMetrics : "this session"
    IndexRow }o--|| CellMetrics : "joins"
    HistoryJsonl ||--|{ CellMetrics : "every session"
    ImportantMetrics ||--|{ CellSamples : "cells"
    CellSamples }o--|{ CellMetrics : "reduces"
    UnfoldedRecord ||--|| CaseRef : "case"
    AnalysisReport ||--o{ Finding : "findings"
    Finding ||--o{ Comparison : "comparisons"
    Comparison ||--|{ Estimate : "estimates"

    classDef emit fill:#065f4633,stroke:#059669,stroke-width:2px
    classDef analyze fill:#4f46e533,stroke:#6366f1,stroke-width:2px
    class CellMetrics,RunSummary,IndexRow,HistoryJsonl,ImportantMetrics,CellSamples,UnfoldedRecord,CaseRef emit
    class AnalysisReport,Finding,Comparison,Estimate analyze
```

Every emitted format is a type in `emit/` with `to_dict` on it.
So a reader (and `report-ui/src/lib/types.ts`) has one definition to look at (ADR 0037, ADR 0040).
A type that is a whole file also has `write`.
These are parts of `index.json`, so they have none:

- `IndexRow`
- `CellSamples`
- `ImportantMetrics`

The files are:

- **`history.json`:** the per-session record, one `CellMetrics`.
- **`history.jsonl`:** every `CellMetrics`, sorted by `at`.
- **`index.json`:** one `IndexRow` per captured session and, under `important_metrics`, the per-cell samples (ADR 0071).
- **`analysis.json`:** one `AnalysisReport` of every finding.

<details>
<summary>Detailed: fields and files (13 entities)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
erDiagram
    CellMetrics {
        str at
        str node
        str suite
        str case
        str skill "the subject"
        str harness
        str model
        str effort
        str treatment
        int family_tier
        str session_id
        str verdict
        str failure
        str kind "skill or scenario"
        str scenario
        str scenario_fingerprint
        str subject_version
        int wall_ms
        float estimated_cost_usd
        int peak_context_tokens
        float skill_cost_share
        str cache "the cache root"
    }
    Outcome {
        str node
        enum verdict
        int wall_ms
        str started_at
        str failure
    }
    RunSummary {
        tuple cells "report.json"
        float total_usd
    }
    IndexRow {
        str case
        str run
        str harness
        str model
        str session_id
        str verdict
        str result "../results/... path"
        str log
    }
    HistoryJsonl {
        list records "report/history.jsonl"
    }
    ImportantMetrics {
        tuple declared "IMPORTANT_METRICS"
    }
    CellSamples {
        str case
        str harness
        str model
        str effort
        str treatment
        int samples
        map metrics "aggregates per metric"
    }
    UnfoldedRecord {
        str harness
        str session_id
        str error "why it would not fold"
        int exit_code
        map envelope
    }
    CaseRef {
        str name
        str suite
        str scenario
    }
    AnalysisReport {
        str generated_at "report/analysis.json"
        bool passed
    }
    Finding {
        str analyzer "suite path::analyze_*"
        bool passed
        str message "ERROR prefix if it broke"
        map details
    }
    Comparison {
        str metric
        map scope "one matched cell"
        str baseline
        str candidate
        enum change
        enum direction
        float p_better
        float q_value
        int seed
    }
    Estimate {
        float point
        float low
        float high
        int n
        str method
    }

    CellMetrics ||--|| Outcome : "of result + outcome"
    RunSummary ||--|{ CellMetrics : "this session"
    IndexRow }o--|| CellMetrics : "result.json + history.json"
    HistoryJsonl ||--|{ CellMetrics : "sorted by at"
    ImportantMetrics ||--|{ CellSamples : "index.json important_metrics"
    CellSamples }o--|{ CellMetrics : "groups samples"
    UnfoldedRecord ||--|| CaseRef : "case"
    AnalysisReport ||--o{ Finding : "findings"
    Finding ||--o{ Comparison : "comparisons"
    Comparison ||--|{ Estimate : "baseline, candidate, diff"

    classDef emit fill:#065f4633,stroke:#059669,stroke-width:2px
    classDef analyze fill:#4f46e533,stroke:#6366f1,stroke-width:2px
    class CellMetrics,Outcome,RunSummary,IndexRow,HistoryJsonl,ImportantMetrics,CellSamples,UnfoldedRecord,CaseRef emit
    class AnalysisReport,Finding,Comparison,Estimate analyze
```

Sources: `emit/metrics.py` (its keys are a wire format, pinned in `tests/emit/test_metrics.py`):

- `emit/summary.py`
- `emit/index.py`
- `emit/samples.py`
- `emit/unfolded.py`
- `emit/findings.py`
- `model/findings.py`

Each numeric `CellMetrics` field declares its role: its metric kind and which direction is better.
The role is dataclass field metadata under `ROLE_KEY` (`model/metrics.py`), so the Analyzer reads one declaration.
An `error` is never a sample of the pass rate, neither a pass nor a fail.
It is counted by the separate `errors` rate, where every graded sample counts.

</details>

### The cache tree

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    ROOT[(".xharness_eval_cache")]
    BUILD["build/<br/>workspaces"]
    PRICING["pricing/<br/>live price rows"]
    SCN["scenarios/<br/>generated inputs"]
    RES["results/<br/>skill/harness/model/run/session"]
    REP["report/<br/>the microsite, analysis.json"]

    ROOT --> BUILD & PRICING & SCN & RES & REP

    classDef store fill:#99f6e4,stroke:#0f766e,color:#1e293b,stroke-width:1px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    class ROOT,BUILD,PRICING,SCN,RES store
    class REP emit
```

Every path under the cache root is named in `model/layout.py` and nowhere else (ADR 0037, ADR 0038), by:

- `CacheLayout`
- `SessionDir`
- `LocatedSession`

Only `CacheLayout` builds a `LocatedSession`, which is what a report link or a session key needs.
`CacheLayout.holding(session_dir)` finds the cache a session directory sits in.
A cell writes only inside its own `{run}/{session}/`, so parallel workers never contend (ADR 0032).

<details>
<summary>Detailed tree with the type that writes each file (25 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    ROOT[(".xharness_eval_cache<br/>CacheLayout")]
    BUILD["build/cell_id/<br/>+ cell_id.claude, .codex, .kiro"]
    PRICING["pricing/<br/>xharness_analysis/derive/feed.py"]
    SCN["scenarios/suite path/case/<br/>ScenarioStore"]
    SID["id/ tree"]
    SPROV["id.provenance.json<br/>Provenance"]
    RES["results/"]
    SK["skill/"]
    HA["harness/"]
    MO["model[--effort][+treatment]/<br/>model_level"]
    RUN["run/<br/>YYYYMMDDTHHMMSSZ"]
    SES["session/<br/>LocatedSession"]
    LOG["log.jsonl"]
    RESULT["result.json<br/>RunResult"]
    UNF["unfolded.json<br/>UnfoldedRecord"]
    HIST["history.json<br/>CellMetrics"]
    SUBS["subagents/"]
    REP["report/"]
    SUMJ["report.json<br/>RunSummary"]
    IDX["index.json<br/>IndexRow + CellSamples"]
    HJL["history.jsonl"]
    PAGE["report.html"]
    TOK["report.tokens.json"]
    GLO["XHARNESS-REPORT-GLOSSARY.md"]
    ANJ["analysis.json<br/>AnalysisReport"]

    ROOT --> BUILD & PRICING & SCN & RES & REP
    SCN --> SID & SPROV
    RES --> SK --> HA --> MO --> RUN --> SES
    SES --> LOG & RESULT & UNF & HIST & SUBS
    REP --> SUMJ & IDX & HJL & PAGE & TOK & GLO & ANJ

    classDef store fill:#99f6e4,stroke:#0f766e,color:#1e293b,stroke-width:1px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    class ROOT,BUILD,PRICING,SCN,SID,SPROV,RES,SK,HA,MO,RUN,SES,REP store
    class LOG,RESULT,SUBS adapter
    class HIST,SUMJ,IDX,HJL,PAGE,TOK,GLO emit
    class UNF danger
    class ANJ analyze
```

`{skill}` is the *subject*: the skill under test, or the tool directory a scenario case exercises.
Effort and treatment are coordinates but not levels: they join the model in the level they share.
So the five-level shape the report fetches by is unchanged (ADR 0049, ADR 0055).
A repeat is not a coordinate either: each sample is its own session.
A session directory holds `result.json` or `unfolded.json`, never both.

</details>

## State machines

### A cell's verdict

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Collected
    Collected --> DryRun : --dry-run, free precheck
    Collected --> Materialised : materialise
    Materialised --> Refused : precheck raises
    Materialised --> Invoked : invoke
    Invoked --> Quarantined : UnfoldedRun
    Invoked --> Graded : derive, capture
    Graded --> Recorded : pass, fail or error
    Refused --> [*] : error, nothing billed
    Quarantined --> [*] : error, no record
    DryRun --> [*] : skipped
    Recorded --> [*] : tidied

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Collected,Materialised,Invoked,Graded active
    class Refused,Quarantined bad
    class Recorded done
    class DryRun skip
```

`CellRun.verdict` starts at `error`, because a run that has not reached its grader has not passed.
The words are `Verdict` in `model/verdict.py` (ADR 0041):

- `pass`
- `fail`
- `error`
- `dry-run`

One rule classifies a grader and an analyzer: `Verdict.of_exception` makes an `AssertionError` a `fail` and anything else, an `Unmeasurable` included, an `error` (ADR 0076).
A precheck is the exception: whatever it raises, an assertion included, becomes a `RunError`.
So the cell is an `error` and nothing is billed (ADR 0074).

<details>
<summary>Detailed: every exit, and which one emits a record (18 states)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Collected
    Collected --> Missing : skill or fixture dir missing
    Collected --> DryRun : --dry-run, materialise, precheck, discard
    Collected --> Materialised : CellRun.materialise
    Materialised --> PrecheckRefused : precheck of Seed raises
    Materialised --> Invoked : invoke
    Invoked --> Refused : RunError, no envelope or log
    Invoked --> Quarantined : UnfoldedRun
    Invoked --> Stored : derive, capture
    Stored --> TimedOutActive : killed, active under 300s
    Stored --> Stalled : killed, idle 300s or more
    Stored --> NotAttempted : no model call
    Stored --> Grading : completed and attempted
    Grading --> Pass : grader returns
    Grading --> Fail : AssertionError
    Grading --> Error : anything else, Unmeasurable included
    TimedOutActive --> Fail
    Stalled --> Error
    NotAttempted --> Error
    Missing --> [*] : RunError, no record
    Pass --> Recorded
    Fail --> Recorded
    Error --> Recorded
    Recorded --> Tidied : discard workspace
    PrecheckRefused --> Tidied : RunError, nothing billed
    Refused --> Tidied
    Quarantined --> Tidied
    DryRun --> [*] : CellMetrics.dry_run, skip
    Tidied --> [*]

    note right of Recorded
        history.json written and
        RECORD_KEY stashed in a finally
    end note

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef warn fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Collected,Materialised,Invoked,Stored,Grading active
    class Missing,PrecheckRefused,Refused,Quarantined,Stalled,NotAttempted,Error bad
    class TimedOutActive,Fail warn
    class Pass,Recorded,Tidied done
    class DryRun skip
```

A cell refused before `store` raises without a metrics record, and pytest reports it as an error:

- a missing skill or fixture directory from `EvalItem.runtest`
- a precheck that refused the seed (whatever it raised, an assertion included, is the fixture's fault, so it is a `RunError` and nothing is billed)
- a CLI that left no envelope or log, or a log that would not fold, from `CellRun.execute`

A killed run that was still active is a `fail` (a longer `xharness_timeout_s` might pass it).
One silent for `STALLED_AFTER_S` is an `error` to investigate (ADR 0064).
A run that never reached the model is an `error`, never graded (ADR 0063).

</details>

### A session capture

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Spawned
    Spawned --> Folded : to_result
    Spawned --> Unfolded : SubagentMismatch
    Folded --> Captured : result.json, history.json
    Unfolded --> Quarantined : unfolded.json
    Captured --> Captured : replay rebuild
    Quarantined --> Captured : replay folds it
    Quarantined --> Quarantined : still refused

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    class Spawned,Folded active
    class Unfolded,Quarantined bad
    class Captured done
```

A billed run is never lost (ADR 0072).
A log the harness will not fold is kept with its transcripts and the reason, and a later replay retries it.

<details>
<summary>Detailed: what each state holds on disk (9 states)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Spawned
    Spawned --> Folded : SessionLog.to_result
    Spawned --> Unfolded : UnfoldedRun with Evidence
    Folded --> Derived : pipeline.derive
    Derived --> Captured : capture, log.jsonl, subagents/, result.json
    Captured --> Recorded : record_metrics, history.json
    Unfolded --> Quarantined : log.jsonl, subagents/, unfolded.json
    Recorded --> Indexed : page.write reads it
    Quarantined --> Skipped : the report ignores a partial capture
    Indexed --> Recorded : replay rewrites result and history
    Skipped --> Indexed : replay folds, unfolded.json deleted, no history.json
    Skipped --> Skipped : replay still refuses, raises after the rest

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Spawned,Folded,Derived active
    class Unfolded,Quarantined bad
    class Captured,Recorded,Indexed done
    class Skipped skip
```

A quarantined capture has no `history.json`.
So a replay that folds it writes the `result.json` but has no live verdict to rebuild a metrics record around.

</details>

### An adversarial scenario

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Mutant : explore, drawn from a seed
    Mutant --> Discarded : taken, duplicate or screened out
    Mutant --> Stored : kept
    Stored --> Run
    Run --> Passed
    Run --> Failed
    Failed --> Confirming : next sweep
    Confirming --> Promoted : promote CLI
    Promoted --> Regression : Promoted generator

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Mutant,Stored,Run,Confirming active
    class Failed bad
    class Promoted,Regression,Passed done
    class Discarded skip
```

`Adversarial` in `model/generators.py` spends a small paid budget where the subject already breaks.
A free oracle decides which mutants are worth a run at all (ADR 0074).
Promotion writes bytes, not parameters, so a regression fixture never drifts with the generator that found it.

<details>
<summary>Detailed: confirm, explore, screen, promote (13 states)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Seed : seeds.scenarios
    Seed --> Mutant : explore, parent weighted f+1 over n+2 by lineage
    Mutant --> Discarded : id already sampled or confirmed
    Mutant --> Discarded : same fingerprint as parent or a kept mutant
    Mutant --> Discarded : oracle signals empty or seen this sweep
    Mutant --> Stored : ScenarioStore.write, params plus mutation record
    Stored --> Run : one cell per matrix point
    Run --> Passed : verdict pass
    Run --> Failed : verdict fail
    Run --> Uncounted : verdict error, says nothing
    Failed --> Confirming : stored and failed, up to half the budget, worst first
    Confirming --> Failed : fails again
    Confirming --> Passed : passes
    Failed --> Promoted : python -m pytest_xharness_eval.promote
    Promoted --> Regression : Promoted yields it from evals/skill/fixtures
    Regression --> Broken : bytes no longer match fingerprint
    Regression --> Run : every sweep
    Seed --> Exhausted : nothing new, nothing failed
    Exhausted --> [*] : may_be_empty, collection warns

    note right of Promoted
        evals/skill/fixtures/name/ plus
        name.provenance.json beside it
    end note

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Seed,Mutant,Stored,Run,Confirming active
    class Failed,Broken bad
    class Passed,Promoted,Regression done
    class Discarded,Uncounted,Exhausted skip
```

Each sweep yields at most `budget` scenarios.
It confirms first: past mutants that failed and are still stored, re-run from their bytes.
Then it explores with what is left.

Explore draws are salted with the number of mutants already sampled (the generation), so each sweep searches somewhere new.
A parent's weight counts the samples of every stored mutant bred from it (`ScenarioStore.lineage`).
A mutant's `params` are its parent's plus a `mutation` record (parent, mutators, generation, attempt), and its `expect` is its parent's.

The search is deterministic for a given history, seed and generator code: every `Draw` seeds from a digest, never `hash()`.
History reaches the generator as `GenerationContext.outcomes`, built by `emit/samples.scenario_outcomes`, which counts a `fail` as failed and ignores an `error`.
When to promote is a human decision; the confirm pass exists so one unlucky sample is not promoted as a regression.

</details>

### A comparison's outcome

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Matched : same cell in both arms
    Matched --> Insufficient : n below min_n
    Matched --> Tested : enough samples
    Tested --> Inconclusive : not clear
    Tested --> Improved : clear, better
    Tested --> Regressed : clear, worse

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Matched,Tested active
    class Regressed bad
    class Improved done
    class Insufficient,Inconclusive skip
```

`Change` in `model/findings.py` has four words and no fifth.
A tiny sample is `insufficient`, never a coin-flip "improved"; anything the evidence does not settle is `inconclusive`, which is the default.

<details>
<summary>Detailed: the tests, the correction and the gate (11 states)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622", "noteBkgColor": "#fef3c7", "noteTextColor": "#1e293b"}}}%%
stateDiagram-v2
    [*] --> Versions : expect_no_regression, no sides named
    Versions --> GateFailed : fewer than 2 subject versions
    Versions --> Grouped : baseline, candidate = last two versions
    Grouped --> Matched : key present in both arms, by CELL_FIELDS
    Matched --> Insufficient : either arm under min_n, default 3
    Matched --> Tested : Fisher exact for a rate, permutation otherwise
    Tested --> Corrected : Benjamini-Hochberg q across all scopes
    Corrected --> Inconclusive : q over alpha or the diff CI spans 0
    Corrected --> Improved : clear, in the metric's direction
    Corrected --> Regressed : clear, against it
    Regressed --> GateFailed : any cell regressed
    Insufficient --> GateFailed : every cell insufficient
    Inconclusive --> GatePassed
    Improved --> GatePassed
    GateFailed --> [*] : AnalysisFailure, a failed finding
    GatePassed --> [*] : comparisons returned

    classDef active fill:#2563eb,stroke:#bfdbfe,color:#fff,stroke-width:2px
    classDef bad fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef done fill:#10b98122,stroke:#059669,stroke-width:2px
    classDef skip fill:#e4e4e7,stroke:#52525b,color:#52525b,stroke-width:1px,stroke-dasharray:5 5
    class Versions,Grouped,Matched,Tested,Corrected active
    class Regressed,GateFailed bad
    class Improved,GatePassed done
    class Insufficient,Inconclusive skip
```

Sources: `analyze/compare.py` (`compare`, `_decide`), `analyze/stats.py`, `analyze/questions.py` (`expect_no_regression`).
A gate that cannot see a regression must not report that there was none.
So it fails on a single recorded version, and when no matched cell had `min_n` samples on both sides.
Alpha is `1 - confidence` (default 0.95), every draw is seeded, and a comparison is only ever made between samples of the same cell.
`--xharness-repeat` is how a sweep reaches `min_n`.

</details>

## Session end: analyze and combine

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant PY as pytest
    participant FIN as plugin/finish.py
    participant RA as runtime/analyzers.py
    participant SUM as plugin/summary.py
    participant PG as emit/page.py

    PY->>FIN: pytest_sessionfinish, controller only
    FIN->>RA: analyze_suites of the graded suites
    RA-->>FIN: AnalysisReport, or None
    FIN->>FIN: write analysis.json, fail the session on a failed finding
    PY->>SUM: pytest_terminal_summary
    SUM->>SUM: table, report.json
    SUM->>PG: write for each cache root
    SUM->>SUM: agent eval analysis section
```

The analyzers run once per session, on the controller, over every stored record plus this sweep's (ADR 0075).
Only suites that graded a live cell this session are analyzed, and a session whose suites declare no `analyze_*` writes no `analysis.json`.
A failed finding turns an otherwise passing session into `TESTS_FAILED`.
The same run is free from the command line: `python -m pytest_xharness_eval.analysis <cache> [--suite ...] [--seed N]`.
It calls the same `analyze_suites` over every suite under the evals root, and exits 1 on a failed finding.

The combine step is per cache root, not per cell.
It rebuilds one browsable report over everything under `results/`: every subject and every run, not only this session's (ADR 0032).
A session that wrote no evidence names no root and combines nothing, which is how `--dry-run` stays free.

<details>
<summary>Detailed: the analyzer run and the combine step</summary>

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant FIN as finish.py
    participant RA as analyzers.py
    participant SU as EvalSuite
    participant AN as analyze.run_one
    participant SUM as summary.py
    participant PG as page.write
    participant FS as report/

    FIN->>FIN: return on an xdist worker
    FIN->>FIN: live records with a cache and a suite, else return
    FIN->>RA: settings, suite paths, live records
    RA->>SU: load each suite, its AnalyzerSpecs
    RA->>RA: Samples.stored of the cache, Samples.of current
    loop each suite, each analyze_*
        RA->>AN: spec over Analysis scoped to the suite
        AN-->>RA: Finding, passed, failed, or ERROR for a broken analyzer
    end
    RA-->>FIN: AnalysisReport, findings named suite::analyzer
    FIN->>FS: analysis.json
    FIN->>FIN: ANALYSIS_KEY, exit status
    SUM->>FS: report.json
    SUM->>PG: cache, design tokens, inline
    PG->>FS: index.json with important_metrics, history.jsonl
    PG->>FS: report.html, report.tokens.json, glossary
    SUM->>SUM: print finding_lines
```

A broken analyzer is one that raises anything but a failed assertion.
It is reported as a failed finding whose message starts `ERROR` and names the exception: never swallowed, never an `INTERNALERROR`.
The other analyzers and the combine step still run.

</details>

## Replay

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant U as developer
    participant RP as replay.py
    participant H as harness.get(name).dialect
    participant PL as runtime/pipeline.py
    participant PG as emit/page.py

    U->>RP: python -m pytest_xharness_eval.replay cache
    loop every session under results/
        RP->>H: session_from_capture, to_result
        RP->>PL: derive, same order as live
        RP->>PL: record_metrics, keeps the live verdict
    end
    RP->>PG: write, the combine step
```

`replay.py` rebuilds every `result.json` and `history.json` from the captured `log.jsonl`.
It re-prices each at the record in effect on its `{run}` day (ADR 0050), and runs the combine step.
No CLI runs and nothing is spent.

<details>
<summary>Detailed replay, including the quarantine retry</summary>

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant RP as replay.rebuild
    participant ST as Settings.from_cache
    participant CL as CacheLayout.sessions
    participant H as Harness.dialect
    participant PL as pipeline
    participant FS as session dir

    RP->>ST: prices, ignore lines, catalogue
    RP->>CL: walk results/
    loop each LocatedSession
        alt result.json
            RP->>FS: read stored result
        else only unfolded.json
            RP->>FS: read unfolded record, retrying
        end
        RP->>H: session_from_capture, to_result
        RP->>RP: carry case, effort, treatment, approval, rules, timeout forward
        RP->>PL: derive at run_date, scenario case has no skill
        alt SubagentMismatch while retrying
            RP->>RP: note it, continue
        else folded
            RP->>FS: write result.json, delete unfolded.json
            RP->>PL: record_metrics with the stored Outcome
        end
    end
    RP->>RP: page.write
    RP->>RP: raise RunError if any capture still refuses
```

What the log cannot say is carried forward from the stored result:

- the case, or recovered from the suite by `model/suite.find_case` (ADR 0025)
- the effort rung (ADR 0049)
- the treatment (ADR 0055)
- the approval mode and rules files (ADR 0086)
- the catalogue facts (ADR 0057)
- a kill at the wall (ADR 0064)

</details>

## Promote

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant U as developer
    participant PR as promote.py
    participant SS as ScenarioStore
    participant FX as evals/skill/fixtures

    U->>PR: python -m pytest_xharness_eval.promote source evals/skill
    PR->>SS: Scenario.promoted, fingerprint checked
    PR->>FX: copy bytes to fixtures/name/
    PR->>FX: name.provenance.json beside it
```

`promote.py` freezes a generated scenario into a committed regression fixture (ADR 0074).
The provenance file sits *beside* the fixture, never inside it, because anything inside a fixture is copied into every workspace (ADR 0018).

<details>
<summary>Detailed: promoting from a failed session</summary>

```mermaid
%%{init: {"themeVariables": {"actorLineColor": "#718096", "signalColor": "#718096"}}}%%
sequenceDiagram
    participant PR as promote.promote
    participant SD as results/.../session
    participant CL as CacheLayout
    participant SS as ScenarioStore
    participant FX as evals/skill/fixtures

    alt source holds result.json
        PR->>SD: read CaseRef from result.json
        SD-->>PR: suite, case name, scenario id
        PR->>SD: CellMetrics.stored, history.json
        SD-->>PR: verdict, failure
        PR->>CL: holding of the session dir
        PR->>SS: scenario_store of suite and case, stored by id
    end
    PR->>SS: Scenario.promoted, tree and Provenance
    SS-->>PR: ValueError if the bytes changed
    PR->>FX: FileExistsError if name exists
    PR->>FX: write tree to fixtures/name/
    PR->>FX: Provenance with promoted_from session facts
```

A session that ran on a committed fixture has nothing to promote, and says so.
A suite then runs every promoted fixture through the `Promoted` generator.
A regression case is declared before its first promotion, so `Promoted` may yield nothing.
Collection then warns by name rather than collecting a silent green case.

</details>

## Pricing is the plugin's job, not the CLI's

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    RR["RunResult<br/>per-call ledgers"]
    TBL["PriceTable<br/>harness, model, day"]
    TIER["tier per call<br/>long_context?"]
    COST["estimated_cost_usd<br/>cost_by_tier"]
    STOP["unpriced model<br/>stops collection"]

    RR --> TIER
    TBL --> TIER --> COST
    TBL -.->|no row| STOP

    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef derive fill:#0f766e,stroke:#99f6e4,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    class RR adapter
    class TBL,TIER derive
    class COST emit
    class STOP danger
```

No session log carries a cost in USD.
Claude reports `total_cost_usd` on its stdout envelope, Codex reports nothing, and Kiro's log meters credits (ADR 0078, ADR 0090).
The plugin therefore prices every run itself (`xharness_analysis/derive/pricing.py`), and an unpriced model stops the sweep at collection, before any money is spent (ADR 0007).
The `--dry-run` option exercises the same check without a CLI.

<details>
<summary>Detailed: where rates come from, and how a call is priced (12 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart TB
    subgraph SRC["Rate sources, layered"]
        BUND["xharness_analysis/derive/prices/<br/>prices-YYYYMMDD.toml"]
        INI["xharness_prices<br/>ini lines"]
        LIVE["cache/pricing/<br/>ensure_priced from the feed"]
    end
    TABLE["PriceTable.resolve<br/>harness, model, run day"]
    REFUSE["PricingError<br/>never zero, never a neighbour"]
    PRIM["primary calls<br/>at the run's model"]
    SUB["subagent calls<br/>at their own model"]
    THR["prompt over<br/>above_prompt_tokens?"]
    BASE["base rates"]
    LONG["long_context rates"]
    TIERS["5 token tiers: input, output,<br/>cache_read, write 5m, write 1h;<br/>or credits (Kiro)"]
    OUT["estimated_cost_usd,<br/>cost_by_tier, rates_applied"]

    BUND & INI & LIVE --> TABLE
    TABLE -.->|no row for that day| REFUSE
    TABLE --> PRIM & SUB --> THR
    THR -->|no| BASE --> TIERS
    THR -->|yes| LONG --> TIERS
    TIERS --> OUT

    classDef derive fill:#0f766e,stroke:#99f6e4,color:#fff,stroke-width:2px
    classDef store fill:#99f6e4,stroke:#0f766e,color:#1e293b,stroke-width:1px
    classDef adapter fill:#7c3aed,stroke:#ddd6fe,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef sg fill:#7180960d,stroke:#0f766e
    class BUND,INI,LIVE store
    class TABLE,THR,BASE,LONG,TIERS derive
    class PRIM,SUB adapter
    class OUT emit
    class REFUSE danger
    class SRC sg
```

</details>

The bundled records are `xharness_analysis/derive/prices/prices-YYYYMMDD.toml`, one per interval.
Each states `effective_from` (and `effective_to` once superseded) and groups its rows by harness.
It states every token rate in USD per million tokens, the unit providers publish.
A credit-metered harness's row (Kiro) states `credit` instead, in USD per credit (ADR 0078).

A row is found by `(harness, model, day)`, where the day is the session's `{run}` stamp.
So a live cell and a replay of it choose the same row, and an old capture is never re-priced at today's rate (ADR 0050).

A project layers its own `xharness_prices` lines over them.
A model with no row at all is priced live from LiteLLM's feed into `<cache>/pricing/` at collection, exact first-party ids only (ADR 0060).

A token-priced row carries five billed tiers:

- input
- output
- cache read
- cache write (five-minute)
- cache write (one-hour)

A row that states no one-hour rate gets the five-minute rate times 1.6.
A row may also carry a `long_context` tier: a threshold in prompt tokens and five higher rates.
They are billed for the whole call once that call's prompt (input plus both cache tiers) exceeds it.
The threshold belongs to one request, so pricing walks the per-call ledgers, primary and subagent.
It prices each call at the tier its own prompt selects, and never compares a run's summed usage with it (ADR 0051).

Each subagent's calls are priced at the rates of the model that answered them, not the parent's (ADR 0065).
The records are curated by `.github/scripts/curate_prices.py` (`make prices`) from LiteLLM's feed, first-party rows only, with every published rate modelled or the run refused.
A row marked `# curate: keep` is hand-curated and never re-priced; every Kiro credit row is one, since no feed prices it (ADR 0078).

Keeping the cache tiers separate matters.
In one early Codex run, whose capture is not in this repository, 174,336 of 202,639 tokens were cache reads.
Priced flat at the input rate the run would report about USD 0.25; priced by tier it reports USD 0.07.
The `Usage` dataclass keeps the tiers apart for that reason.

Claude's own `total_cost_usd` is kept as `harness_reported_cost_usd`, a reconciliation oracle.
Treat absolute figures as approximate and relative comparison across cells as robust; the derivation and its provider sources are [docs/token-accounting.md](docs/token-accounting.md).

## Grading and analysis are not prescribed

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart LR
    SEED["Seed"]
    PRE["precheck"]
    OUT["CaseOutput"]
    CHK["verify/ checkers<br/>check_*, check_all"]
    GOLD["verify/golden.py<br/>facets + tolerances"]
    VER["cell verdict<br/>Verdict.of_exception"]
    REC["stored records"]
    ANA["Analysis<br/>analyze/"]
    FIND["Finding"]

    SEED --> PRE
    OUT --> CHK --> VER
    OUT --> GOLD --> VER
    VER --> REC --> ANA --> FIND

    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    class SEED,OUT domain
    class PRE,CHK,GOLD verify
    class VER,REC emit
    class ANA,FIND analyze
```

The plugin does not decide what a correct run looks like.
A case is an ordinary Python function that receives one `CaseOutput` and composes whatever checks it needs with plain `assert` (ADR 0045).
The `CaseOutput` holds:

- the run record
- the workspace the agent wrote
- the seeded paths
- the scenario, if one was generated

A `precheck=` does the same for the input.
It is handed the `Seed` before the run, and refuses a fixture that no longer reproduces what the case is about.
The checks every case was writing for itself ship as `verify/`, and a case still writes its own beside it (ADR 0012, ADR 0013).
Where a correct answer can be written down, `verify/golden.py` compares against a committed one facet by facet.
Each facet declares how much variation is still correct (ADR 0046).

<details>
<summary>Detailed: the checker modules, and the Analyzer's API (17 nodes)</summary>

```mermaid
%%{init: {"themeVariables": {"lineColor": "#718096", "edgeLabelBackground": "#71809622"}}}%%
flowchart TB
    OUT["CaseOutput<br/>model/output.py"]
    subgraph VERIFY["verify/: one cell"]
        CHECKS["checks.py<br/>check_rollout, files, skill loaded"]
        CONDUCT["conduct.py<br/>cost, wall, context, tools, skill, subagents"]
        CONTENT["content.py<br/>kept, length, hidden, fences, ids"]
        TOOL["tool.py<br/>run_tool, check_tool_clean, require_seed_fails"]
        COMB["combine.py<br/>check_all, every failure"]
        GOLD["golden.py, tolerance.py, facets.py"]
    end
    FAIL["AssertionError<br/>fail"]
    ERR["Unmeasurable<br/>error"]
    subgraph ANALYZE["analyze/: across cells and runs"]
        SAM["sampleset.py Samples<br/>where, group, latest"]
        AN["questions.py Analysis<br/>history + current"]
        ENV["summarise, effects,<br/>best, pareto, tiers, reliability"]
        SUBJ["compare, trend, regressions,<br/>fragile, broken"]
        EXP["expect_no_regression,<br/>expect_at_least, at_most,<br/>pareto_contains"]
        STATS["stats.py<br/>Wilson, bootstrap,<br/>permutation, BH"]
    end
    FIND["Finding"]
    REPORT["AnalysisReport<br/>analysis.json"]

    OUT --> CHECKS & CONDUCT & CONTENT & TOOL & GOLD
    COMB --> CHECKS & CONDUCT & CONTENT & TOOL
    CHECKS & CONDUCT & CONTENT & TOOL & GOLD --> FAIL
    TOOL & CONDUCT --> ERR
    SAM --> AN --> ENV & SUBJ
    ENV & SUBJ --> STATS
    SUBJ --> EXP --> FIND --> REPORT

    classDef domain fill:#475569,stroke:#cbd5e1,color:#fff,stroke-width:2px
    classDef verify fill:#92400e,stroke:#fde68a,color:#fff,stroke-width:2px
    classDef analyze fill:#4f46e5,stroke:#c7d2fe,color:#fff,stroke-width:2px
    classDef danger fill:#dc2626,stroke:#fecaca,color:#fff,stroke-width:2px
    classDef emit fill:#065f46,stroke:#a7f3d0,color:#fff,stroke-width:2px
    classDef sgv fill:#7180960d,stroke:#b45309
    classDef sga fill:#7180960d,stroke:#4338ca
    class OUT domain
    class CHECKS,CONDUCT,CONTENT,TOOL,COMB,GOLD verify
    class SAM,AN,ENV,SUBJ,EXP,STATS analyze
    class FAIL,ERR danger
    class FIND,REPORT emit
    class VERIFY sgv
    class ANALYZE sga
```

`tool.py` runs the *tool under test* on the workspace, never the agent CLI.
A checker that cannot measure what it was asked to raises `Unmeasurable`, a `RuntimeError` (ADR 0076).
Examples are a tool that did not start, a report that did not parse, or a harness that logged no context window.
It grades `error`, never `fail`: it is a fact about the host, not the agent.

</details>

The reference case grades in four layers, in order:

1. The run is real evidence and priced.
2. The right file changed and nothing else appeared.
3. The skill's own material was reached.
4. The artifact itself.

For the annotated version read `eval_palette_mandate.py`, the reference case kept beside the skill it grades in the consuming repository; the whole grader surface is [docs/rollout.md](docs/rollout.md).

An analyzer asks the questions one cell cannot:

- **The environment as the variable:** which environment does the subject do best in?
- **The subject as the variable:** did a new version of the subject improve or regress on the cells both versions ran?

The subject's version is the digest of the paths a case `tracks=`, recorded on every record as `subject_version` (ADR 0074).
By default that is the skill's directory for a skill case; a scenario case that tracks nothing records none.
Two records of one scenario id with different fingerprints measured different inputs, and the Analyzer never pools them.

One invariant holds regardless of how a case or analyzer grades: a check that cannot evaluate raises, it never passes.
A grader that cannot fail produces a permanently green suite that proves nothing.

## Interfaces

The public surfaces a consuming repository writes against.
Names are importable from the module listed; the package root re-exports the case decorator and the record types.

| Surface | Where | Contract |
|---------|-------|----------|
| `@evalcase(fixture=, task=, skill=, models=, treatments=, tracks=, precheck=)` | `model/case.py` | a `task`, never `prompt=` (a `TypeError`, ADR 0044); `skill=None` makes a scenario case; `task` may be omitted when every scenario names its own (ADR 0074) |
| `Seed` | `model/output.py` | what a `precheck` is handed: the materialised `workspace` and the `scenario`; whatever it raises refuses the cell before it spends (ADR 0074) |
| `CaseOutput` | `model/output.py` | what a grader is handed: `run`, `workspace`, `seeded`, `scenario`; accessors are listed in [docs/rollout.md](docs/rollout.md) (ADR 0045) |
| `RunResult` and its parts | `xharness_analysis/runresult.py` | the run record, `result.json`; a field a suite may assert on is listed in `docs/rollout.md` |
| `Verdict`, `Verdict.of_exception`, `Unmeasurable` | `model/verdict.py` | an assertion is a `fail`, anything else an `error`; raise `Unmeasurable` for what cannot be measured (ADR 0076) |
| `check_*` verifiers, `check_all`, `Checker` | `verify/checks.py`, `conduct.py`, `content.py`, `tool.py`, `combine.py` | `(CaseOutput, ...) -> None`, raise `AssertionError` with evidence (ADR 0045) |
| `GoldenCase`, `Facet`, the tolerances, facet extractors | `verify/golden.py`, `tolerance.py`, `facets.py` | every facet declares a tolerance; a grader never calls `GoldenCase.record` (ADR 0046) |
| `FixtureGenerator`, `Scenario`, `Draw`, `GenerationContext`, `ScenarioStore`, `Provenance` | `model/scenario.py` | a protocol: a `name`, `may_be_empty`, and `scenarios(context)`; stable ids, JSON-able params, `expect` outside the id (ADR 0074) |
| `Table`, `Generated`, `Promoted`, `Adversarial`, `TextMutator`, `from_dir` | `model/generators.py` | the shipped generators and mutators (ADR 0074) |
| `@analyzer`, `AnalyzerSpec`, `Change`, `Comparison`, `Finding` | `model/findings.py` | an `analyze_*(analysis) -> None` function in an `eval_*.py`, failing by raising `AssertionError` (ADR 0075) |
| `Analysis`, `Samples`, `run`, `run_one` | `analyze/` (`questions.py`, `sampleset.py`) | the statistics API an analyzer reads stored records with |
| `Harness`, `register`, `get` | `harness/base.py` | one adapter class per CLI, reached by name (ADR 0034) |
| `EvalFile`, `EvalItem`, `PROPERTY`, `RECORD_KEY`, `RESULTS_KEY` | `plugin/` | the compatibility names a `conftest.py` may reach for (ADR 0041) |
| `python -m pytest_xharness_eval.replay <cache>` | `replay.py` | rebuild results, history and the report, free |
| `python -m pytest_xharness_eval.promote <source> <suite dir> [--name]` | `promote.py` | freeze a scenario into `evals/<skill>/fixtures/` with provenance |
| `python -m pytest_xharness_eval.analysis <cache> [--suite] [--seed]` | `analysis.py` | re-run every suite's analyzers over the cache, free; writes `report/analysis.json`, exits 1 on a failed finding and 2 when there was nothing to analyze |
| Options (`--xharness-repeat`, `--dry-run`, narrowing) and `xharness_*` ini keys | `plugin/options.py` | the option tables in [README.md](README.md) |
| The emitted documents | `emit/` | one type per format, each with `to_dict`, and `write` when it is a whole file; `report-ui/src/lib/types.ts` mirrors them |

## Paths come from the rootdir, not from the package

The plugin is installed, so nothing about the consuming repository can be derived from `__file__`.
The bundled price records and model catalogue are the one exception (ADR 0059).
Locations are ini keys resolved against pytest's `rootpath` (ADR 0014):

- **The skills root:** `xharness_skills_dir`, default `skills`.
- **The evals root:** `xharness_evals_dir`, default `evals`, never inside the skills root (ADR 0083).
- **The cache root:** `xharness_cache_dir`, default `.xharness_eval_cache`.

Prices are `xharness_prices` lines, not a file.
A suite is named everywhere (records, scenario stores, findings) by its path relative to the root, through `Settings.suite_ref`.
The matrix follows the same shape: a project sets `xharness_matrix` once, and a case may override it with `models=`.
The plugin's bundled default is the floor (ADR 0015).

The consequence worth knowing: pytest picks the rootdir from the first config file it finds walking up from the arguments.
With no pytest configuration it falls back to the nearest `pyproject.toml` or `setup.py` above them.
Failing that, it uses the common ancestor of the arguments and the directory it was invoked from.
Running from inside `evals/x/` in a repository with none of these makes `evals/x/` itself the rootdir, and no cell is collected.

Pin the rootdir with a `[tool.pytest.ini_options]` table at the repository root.
The report header names both resolved roots and marks a missing evals root so this is visible on the first line of output.

## Known limits

- No `runresult.schema.json` is shipped: ADR 0003, which described one, is superseded by ADR 0079.
  Parity between the three dialects is enforced by all of them producing the same dataclass.
  The grading primitives ADR 0012 left pending did ship, as `verify/` (ADR 0045) and the golden comparison (ADR 0046).
- Nothing throttles providers under `pytest-xdist`.
  Per-cell records travel on `TestReport.user_properties`.
  So verbose status words, `report.json` and the analyzer run are complete under `-n` (ADR 0016).
  `--dist loadgroup` is the lever if a provider rate-limits a sweep.
- Workspaces have no git context (ADR 0004).

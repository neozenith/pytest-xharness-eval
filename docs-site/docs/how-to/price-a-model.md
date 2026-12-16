# Price a model

The plugin prices every run from dated records, at the rates in effect on the run's day.
It never prices an unknown model as zero.

```mermaid
flowchart TD
    E["matrix entry"] --> R{"a row for today?<br/>xharness_prices, bundled<br/>or cache record"}
    R -->|no| F{"LiteLLM feed has<br/>its exact id?"}
    F -->|yes| W["write a dated record<br/>under the cache's pricing/"]
    R -->|yes| K{"catalogued?"}
    W --> K
    K -->|yes| OK["cell collected"]
    F -->|no| S["sweep stops at collection,<br/>nothing spent"]
    K -->|no| S
    classDef ask fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef act fill:#9bbeff29,stroke:#9bbeff,stroke-width:2px
    classDef pass fill:#adca7b29,stroke:#adca7b,stroke-width:2px
    classDef stop fill:#fba58729,stroke:#fba587,stroke-width:2px
    class E,R,F,K ask
    class W act
    class OK pass
    class S stop
```

## Use a catalogued model

Most models need nothing from you.
A catalogued model with no bundled row is **priced live** at collection ([ADR 0060](../../../docs/adrs/0060-an-unpriced-model-is-priced-live-into-the-cache.md)):

- **Its rates come from LiteLLM's feed,** looked up by exact first-party id.
  `xharness_price_feed` points at another URL or a local path.
- **They are saved as a dated record** under `.xharness_eval_cache/pricing/`, so the sweep and every later replay price it identically.
- **A model the feed does not price still stops collection,** and nothing is guessed.
- **With every model priced, nothing is fetched.**

## Add a model the catalogue does not list yet

Catalogue it with one ini line until a plugin release does:

```toml
[tool.pytest.ini_options]
xharness_models = [
    "codex/<new-model>: line=sol tier=3 released=YYYY-MM-DD",
]
```

The [model catalogue](../reference/model-catalogue.md#facts-each-model-carries) says what each field means.

## Override a price

Add a row in USD per million tokens, naming the harness that runs the model ([ADR 0030](../../../docs/adrs/0030-price-rows-live-in-the-pytest-config.md)).
A credit-metered harness (`kiro`) takes `credit=`, in USD per credit, instead:

```toml
[tool.pytest.ini_options]
xharness_prices = [
    "codex/<new-model>: input=1.25 output=10 cache_read=0.125",
]
```

A line with no `from=` applies to every date, so a replay re-prices every past run at it.
Bound it when the price can change: `from=` is inclusive and `to=` is exclusive.
To change a price, close the old line and open a new one on the same date:

```toml
[tool.pytest.ini_options]
xharness_prices = [
    "codex/<new-model>: input=1.25 output=10 to=2027-03-01",
    "codex/<new-model>: input=1.00 output=8 from=2027-03-01",
]
```

Two lines whose dates overlap stop the sweep.

## Price a long-context tier

Some providers bill a long prompt at higher rates.
OpenAI prices a call whose prompt exceeds 272K tokens, cached input included, at the long-context rates for the whole call.
State that tier with `long_context_above` and the `long_*` keys:

```toml
[tool.pytest.ini_options]
xharness_prices = [
    "codex/gpt-5.6-luna: input=0.20 output=1.20 cache_read=0.02 long_context_above=272000 long_input=0.40 long_output=1.80",
]
```

Every call is priced on its own prompt, from the per-call ledger, so one long call is billed correctly beside many short ones ([ADR 0051](../../../docs/adrs/0051-long-context-is-a-tier-priced-per-call-and-records-are-curated.md)).

## How a run is priced on its day

The bundled rates are dated records, one `prices-YYYYMMDD.toml` per interval, curated from LiteLLM's feed ([ADR 0050](../../../docs/adrs/0050-prices-are-dated-records-in-usd-per-mtok-grouped-by-harness.md)).
Every run is priced from the record in effect on the day it ran, so a replay reproduces the bill it had then.

- **`rates_applied` names the record,** its interval and any long-context tier, on each estimate.
- **`long_context_calls` counts the calls** billed at that tier.

In this repository, `make prices` curates a new record, and `make test` runs it first whenever `models.toml` lists a model no record prices.

## Check every cell is priced

```sh
uv run pytest evals --dry-run
```

Output (abridged, from the [tutorial](../tutorial/index.md) project):

```text
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[claude/claude-haiku-5-5]
  dry-run          -  evals/release-notes/eval_notes.py::eval_every_change_is_noted[codex/gpt-6-luna]
  total estimated spend: $0.0000 across 2 cell(s)
```

A dry run checks every cell has a rate, without running any.
It estimates nothing, so the total reads `$0.0000`.
The [options page](../reference/options.md) lists every key of a price row.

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
A catalogued model with no bundled row is **priced live** into `.xharness_eval_cache/pricing/`, and every later replay reads that same record.

## Add a model the catalogue does not list yet

Catalogue it with one ini line until a plugin release does:

```toml
[tool.pytest.ini_options]
xharness_models = [
    "codex/<new-model>: line=sol tier=3 released=YYYY-MM-DD",
]
```

| Field | Means |
| --- | --- |
| `line` | The provider's product line, such as `sol` or `opus` |
| `tier` | Its role in the lineup, 1 the smallest. A role, never a price |
| `released` | Its release date |

## Override a price

Add a row in USD per million tokens.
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

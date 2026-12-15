# Price a model

The plugin prices every run itself, from dated records, at the rates in effect on the day the run happened.
It never prices an unknown model as zero.
A model neither the records nor the feed can price stops the sweep at collection, before anything is spent.

## Use a catalogued model

Most models need nothing from you.
A catalogued model with no bundled price row is **priced live** at collection.
The plugin looks up its exact first-party id in LiteLLM's price feed, and saves a dated record under `.xharness_eval_cache/pricing/`.
Every later replay reads that same record.

## Add a model the catalogue does not list yet

A matrix entry naming an uncatalogued model stops collection.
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

Add your own row in USD per million tokens.
A credit-metered harness (`kiro`) takes `credit=`, in USD per credit, instead:

```toml
[tool.pytest.ini_options]
xharness_prices = [
    "codex/<new-model>: input=1.25 output=10 cache_read=0.125",
]
```

A line with no `from=` applies to every date, so a replay re-prices every past run at it.
Bound it when the price can change.
`from=` is inclusive and `to=` is exclusive.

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

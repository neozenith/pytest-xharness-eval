# Model catalogue

Every supported model is listed in one config file, [`models.toml`](../../../packages/xharness-analysis/src/xharness_analysis/derive/prices/models.toml), beside the dated price records ([ADR 0057](../../../docs/adrs/0057-each-harness-declares-a-model-catalogue.md), [ADR 0059](../../../docs/adrs/0059-the-model-catalogue-is-one-config-file-beside-the-prices.md)).
A matrix entry naming a model the catalogue does not list stops collection, before anything is spent.

## Facts each model carries

Every record a run writes stores the first three:

| Fact | Example (`codex/gpt-6.1-terra`) | Meaning |
| --- | --- | --- |
| `line` | `terra` | The provider's own product line |
| `tier` | `2` | The model's role in its lineup, 1 the smallest, curated by hand. A number rather than a name, so it survives a lineup change, and frozen at release, so history stays comparable |
| `released` | `2026-10-26` | The release date |
| `effort` | `true` | Optional, default `true`. `false` marks a model whose CLI accepts a reasoning rung and silently ignores it, so a matrix entry naming one is refused ([ADR 0063](../../../docs/adrs/0063-a-run-that-never-reached-the-model-is-an-error.md)) |

## Family tiers

| Tier | `claude` line | `codex` line |
| --- | --- | --- |
| 4 | Fable | Astra |
| 3 | Opus | Sol |
| 2 | Sonnet | Terra |
| 1 | Haiku | Luna |

A tier is a role, never a price.
That is what lets a report compare every tier 3 model across providers.

## Which models the plugin default sweeps

The plugin default is the matrix's lowest scope, used when neither a case's `models=` nor `xharness_matrix` is set ([Narrow the matrix](../how-to/narrow-the-matrix.md#set-the-projects-matrix)).
It is every catalogued model whose output rate is below `xharness_output_rate_limit`, 40 USD per million tokens unless you set it ([ADR 0058](../../../docs/adrs/0058-the-default-matrix-is-the-catalogue-under-a-cost-limit.md), [ADR 0081](../../../docs/adrs/0081-the-default-output-rate-limit-is-40.md)).

- **Today that keeps every `claude` and `codex` model except the apex ones,** Fable and Astra.
- **To opt in to their cost,** raise the limit, or name them in `xharness_matrix` or a case's `models=`, which the limit never filters.
- **`kiro` models never enter the default:** they are metered in credits and state no output rate, so they run only when named ([ADR 0078](../../../docs/adrs/0078-a-credit-metered-harness-is-priced-from-its-metered-credits.md)).

Preview the default with `--dry-run` before a first paid run.

## Add a model before a plugin release

One `xharness_models` line catalogues it:

```toml
[tool.pytest.ini_options]
xharness_models = [
    "codex/gpt-6.3-sol: line=sol tier=3 released=2027-01-20",
]
```

The line is `<harness>/<model>: line=<line> tier=<n> released=YYYY-MM-DD [effort=false]`.
A catalogued model with no price row is priced live; see [Price a model](../how-to/price-a-model.md).

## Models left out on purpose

The `claude` and `codex` tables each have an `excluded` table.
It names the priced models the catalogue leaves out, each with a reason:

- gated
- a previous generation
- a specialty configuration
- another spelling of a catalogued id

In this repository, `make prices-check` reports whether a pricing PR is needed, without writing records.
A first-party release that is neither catalogued nor excluded stops the check and asks for a catalogue decision ([ADR 0067](../../../docs/adrs/0067-a-priced-release-is-catalogued-or-excluded-before-it-is-curated.md), [ADR 0070](../../../docs/adrs/0070-pricing-updates-start-with-a-manual-check.md)).

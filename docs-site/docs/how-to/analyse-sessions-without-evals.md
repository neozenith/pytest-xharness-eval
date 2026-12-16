# Analyse sessions without running evals

Folding, pricing and analysing a session log never needs pytest.
That code is its own package, [`xharness-analysis`](../../../packages/xharness-analysis/README.md).
It ships inside this plugin's wheel and is not published separately ([ADR 0087](../../../docs/adrs/0087-one-distribution-carries-the-plugin-and-its-analysis-module.md)).

## Analyse the sessions on this machine

The `xharness-analysis` command reads captured sessions, and the sessions every harness's CLI leaves on any machine:

```sh
uvx --from pytest-xharness-eval xharness-analysis analyse --latest 1 --pretty
```

| Subcommand | Does |
| --- | --- |
| `find` | Lists sessions |
| `analyse` | Folds sessions and runs the detectors, printing JSON |
| `detectors` | Lists the registered detectors |

`find` and `analyse` take paths (a captured session, a cache root, a native log or a CLI home), `--harness` and `--latest N`.
With no path they read this machine.

## Upgrade from a release before the split

Nothing on disk changes:

- **`result.json`, `history.json` and the report keep their shape.**
- **A cache built before the split replays unchanged.**
- **The plugin's top-level exports still resolve.**

Those exports include:

- `RunResult`
- `Usage`
- `pricing`
- `skillcov`
- `normalise`
- `records`

Only an import of a moved module by its old path changes:

| Before | After |
| --- | --- |
| `pytest_xharness_eval.model.runresult`, `.model.clock`, `.model.catalogue` | `xharness_analysis.runresult`, `.clock`, `.catalogue` |
| `pytest_xharness_eval.derive.*` | `xharness_analysis.derive.*` |
| `pytest_xharness_eval.harness.normalise`, `.threads`, `.records` | `xharness_analysis.dialect.normalise`, `.threads`, `.records` |
| a harness's `session_from_capture`, `classify`, `census`, `shell_tools` | the same on `harness.get(name).dialect` |
| `CaseRef.of(case, ...)` | `case.ref(...)` |

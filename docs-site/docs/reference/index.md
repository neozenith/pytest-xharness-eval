# Reference

These pages describe; they do not teach.
Two are generated from the code on every build.
The grader surface is the repository's grader document, published as is, and the model catalogue is written by hand.

| Page | What it lists | Kept true by |
| --- | --- | --- |
| [Options and ini keys](options.md) | Each flag and ini key a sweep uses | Generated from the plugin's `pytest_addoption` |
| [Verifiers](verifiers.md) | Every shared `check_*` function, with its signature | Generated from `pytest_xharness_eval.verify` |
| [Model catalogue](model-catalogue.md) | Each catalogued model's facts, the family tiers, and which models the default sweeps | Written by hand from `models.toml`, the one source |
| [Grader surface](grader-surface.md) | `@evalcase`, `CaseOutput`, every `RunResult` field, tolerances, goldens and analyzers | The build fails when it stops naming a verifier, tolerance, `CaseOutput` member, `@evalcase` argument or `RunResult` field |

The [glossary](../../../GLOSSARY.md) defines the canonical words this site uses, such as *cell* and *rung*.

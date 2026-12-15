# Reference

These pages describe; they do not teach.
Two are generated from the code on every build, and one is the repository's own grader document, published as it is.

| Page | What it lists | Kept true by |
| --- | --- | --- |
| [Options and ini keys](options.md) | Each flag and ini key a sweep uses | Generated from the plugin's `pytest_addoption` |
| [Verifiers](verifiers.md) | Every shared `check_*` function, with its signature | Generated from `pytest_xharness_eval.verify` |
| [Grader surface](grader-surface.md) | `@evalcase`, `CaseOutput`, every `RunResult` field, tolerances, goldens and analyzers | The build fails when it stops naming a verifier, tolerance, `CaseOutput` member, `@evalcase` argument or `RunResult` field |

The canonical words (*case*, *cell*, *harness*, *rung*, *treatment*, *control*) are defined in the [glossary](../../../GLOSSARY.md).

# Documentation Conventions

How this repository organises its documentation.
Agents and humans: consult this before creating, moving, or renaming any doc.

Written from the repository's observed practice, not imposed on it. Every line below
describes what the tree already did, except where marked *(baseline)*.

## Dialect

- **Flavour:** standard.
- **Docs taxonomy:** flat `docs/`, no Diátaxis folders. The tree is three living
  documents plus the ADR bundle; four near-empty buckets would be premature.
- **Documentation site:** `docs-site/`, MkDocs Material, organised by Diátaxis (tutorial,
  how-to, reference, explanation). It publishes and generates from the documents above rather
  than copying them: `README.md` is its home page. It is published to <https://joshpeak.net/pytest-xharness-eval/>
  from `main` (ADR 0091). Build it locally with `make site`, or serve it with `make site-serve`.
- **Glossary:** `GLOSSARY.md` at root, one canonical term per concept. Agents add new
  domain terms in the same change that introduces them. *(baseline; extracted from
  `ARCHITECTURE.md#vocabulary`, 2026-08-31.)*
- **ADR layout:** `files`. One hand-authored `docs/adrs/NNNN-slug.md` per decision, with a
  hand-maintained `README.md` (ADR 0088).
- **Superseded records:** `docs/adrs/superseded/`, keeping their file name and id. Supersession
  is whole, never in part: a successor restates what survives.
- **Record domains:** a record's `tags` list one or two domains, primary first. The eleven
  domains are `accounting`, `architecture`, `collection`, `docs`, `evidence`, `grading`,
  `harness`, `packaging`, `pricing`, `report` and `storage`. Records up to 0087 also carry a
  `group`, the domain they sat under on the retired relation graph.
- **ADR format:** every record follows `docs/adrs/TEMPLATE.md`: Given, We prefer, Because and
  Unless, then Pros and Cons. An empty list says "None recorded." rather than inventing one.
- **ADR acceptance:** a new record is `proposed`. Only the maintainer sets `accepted`, after
  reading it, and only then is the record it supersedes marked and moved.
- **ADR gates:** `make adrs-check` (structure) and `make adrs-prose` (prose), both in CI.
- **Agent files:** `AGENTS.md` is canonical; `CLAUDE.md` is a symlink to it.
- **Changelog:** not used. Releases are GitHub Releases tagged `vX.Y.Z` (ADR 0017).
- **Proposals/RFCs:** not used. A decision is recorded once it is made, never before.

## Layout map

Path → what belongs there → who reads it → when it changes.
This table is the misplacement oracle: content that does not match its row's charter is
misfiled.

| Path | Charter (what belongs here) | Audience | Changes when |
|------|-----------------------------|----------|--------------|
| `README.md` | The home page, on GitHub and on the site (ADR 0091): what the plugin is, the quick start, where to go next. The option tables are generated on the site, never copied here | Consumers | Purpose or entry points change |
| `CONTRIBUTING.md` | Setup, the `make` commands, the pull request size limits, the release procedure | Contributors | The dev workflow changes |
| `TICKETING.md` | GitHub identity, issue categories, phases, deduplication, dependencies, where work happens, WIP naming and completion rules | Contributors and agents | The ticketing workflow changes |
| `AGENTS.md` (`CLAUDE.md`) | Agent invariants and pointers: commands, layout by purpose, hard boundaries, the change map. No restated conventions another doc owns | Agents | Commands, layout or a hard boundary changes |
| `ARCHITECTURE.md` | How the system is put together and why, each section led by a dual-density mermaid pair: the pipeline, the layer stack, the hook event model, the capture contracts, the data models (ER), the state machines, and a pointer table of the public interfaces (whose contracts `docs/rollout.md` and `README.md` own) | Both | The structure changes |
| `GLOSSARY.md` | Ubiquitous language: one canonical term per concept | Both | A domain term enters the code or conversation |
| `docs/adrs/NNNN-slug.md` | Current decisions, one per file; an accepted argument is immutable | Both | A binding decision is made |
| `docs/adrs/README.md` | One row per record: title, domain, status | Both | A record is added, accepted or superseded |
| `docs/adrs/TEMPLATE.md` | The shape a new record copies | Both | The `adr` skill's record schema changes |
| `docs/adrs/superseded/` | Wholly superseded records, kept so citations resolve; never read as current | Both | The maintainer accepts a successor |
| `docs/rollout.md` | The grader surface: what a `CaseOutput` offers, the bundled verifiers, the goldens convention | Eval authors | A `RunResult` field, a verifier or a tolerance changes |
| `docs/token-accounting.md` | How the token and cost figures are derived, with provider sources | Both | A provider's reporting or the derivation changes |
| `docs-site/docs/` | The site's hand-written pages: the tutorial, the how-to guides, the reference and explanation indexes. No page restates a document it can publish or link | Consumers | A task, an option or the design changes |
| `docs-site/tutorial/` | The tutorial's project, as real files. `tests/test_docs_tutorial.py` collects it with the plugin | Consumers | The collection rule or the tutorial changes |
| `docs-site/hooks.py` | What the site publishes from the repository, and the reference pages it generates from the code | Contributors | A published document or a generated page changes |
| `docs-site/art/` | `logo.py` draws the logo and wordmarks, `architecture.py` the animated architecture diagram, each light and dark, from the colours in `palette.py` | Contributors | The art changes |
| `report-ui/README.md` | The report SPA's own build, test and component conventions | Contributors to the page | The page's toolchain changes |

## Naming

- Root meta-files: UPPERCASE (`README.md`, `CONTRIBUTING.md`, `GLOSSARY.md`, …).
- Inside `docs/`: lowercase kebab-case.
- ADR records: `NNNN-slug`, four digits zero-padded, so lexical sort is chronological.
  Ids and slugs are **immutable**: every citation in the code and in prose resolves
  through them, so renumbering is forbidden.
- Point-in-time documents (findings, campaign logs, session notes) carry an ISO date in
  the filename; living documents never do.

## Pointers

- ADR directory: `docs/adrs/`
- ADR index: `docs/adrs/README.md`
- ADR template: `docs/adrs/TEMPLATE.md`
- ADR validator: pinned as `ADR_VALIDATE` in the `Makefile`, run by `make adrs-check`
- Docs site source: none
- Design tokens: `src/pytest_xharness_eval/assets/report.tokens.json`

## Required cross-links

- `AGENTS.md` → this file, and → `docs/adrs/README.md` with "check existing decisions
  before raising an open question".
- `AGENTS.md` → `GLOSSARY.md` with both standing instructions: use the canonical terms
  for all naming; add a new domain term in the same change that introduces it.
- `README.md` → `CONTRIBUTING.md`.
- `TICKETING.md` → `CONTRIBUTING.md`, for the pull request size limits.
- An ADR that supersedes or refines another names it in its `Relates to` section.

## Split/merge triggers

- `docs/` adopts Diátaxis folders when the flat tree passes ~10 topic documents.
- A scoped `AGENTS.md` appears beside any subtree with rules that bind only it
  (`report-ui/` is the candidate if its conventions outgrow the root file's pointer).

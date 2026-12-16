---
type: Architecture Decision
schemaVersion: 2
title: The documentation site is MkDocs Material, built strictly and published to GitHub Pages
description: A dev-only docs group builds docs-site/ from the repository's own documents, and main publishes it
tags: [docs, packaging]
status: proposed
accepted_on:
enforced_in:
  - docs-site/mkdocs.yml
  - docs-site/hooks.py
  - .github/workflows/docs.yml
  - tests/test_docs_tutorial.py
---

# ADR-0091: The documentation site is MkDocs Material, built strictly and published to GitHub Pages

## Relates to

- Keeps [0079](0079-log-analysis-and-costing-is-a-lockstep-workspace-package.md) and [0087](0087-one-distribution-carries-the-plugin-and-its-analysis-module.md): the plugin's runtime stays pytest alone

## Decision

### The lens

#### Given

- The plugin's documentation is spread across three places:
  - `README.md`
  - `ARCHITECTURE.md`
  - `docs/`, with over 80 decision records in `docs/adrs/`
- A new user has no single place that shows how to write and run a first eval.
- The plugin may add no runtime dependency.
- The project is Python, and its maintainers already run `uv` and `make`.

#### We prefer

MkDocs with the Material theme, in a dev-only `docs` dependency group, published to GitHub Pages from `main`.
We prefer it over Sphinx, and over a JavaScript site generator.

- The site lives in `docs-site/`: its config, its hand-written pages and `hooks.py`.
- `hooks.py` publishes repository documents rather than copying them.
  It generates the options and verifiers pages from the code.
- `README.md` is the home page, published as `index.md`, so the home page has one source.
  It names the art by its repository path in a colour-scheme `<picture>`, which GitHub shows.
  `hooks.py` swaps each one for Material's light and dark images.
- `docs-site/art/logo.py` writes the logo and wordmarks, and `docs-site/art/architecture.py` the architecture diagram, to `docs-site/docs/assets/`.
  The art is committed, because GitHub shows it in `README.md`.
  CI fails when it differs from what those scripts write.
- The build is `mkdocs build --strict`.
  A broken link, a missing snippet, or a grader surface that stopped naming a public symbol fails it.
- The tutorial project is real files in `docs-site/tutorial/`, collected by the plugin in `tests/test_docs_tutorial.py`.
- `.github/workflows/docs.yml` builds on every pull request and publishes on a push to `main`.
- The report page's options stay off the site until the report is documented.
  The filter lives in `hooks.py` only, and other text is quoted as the repository has it.
- The decision records stay in the repository, where each is maintained; the site links to them.
- `docs-site/package.json` pins Mermaid 12.4 and `remark-lint-slopstopper`.
  The site renders its diagrams with the Mermaid the linter models.
  `docs-site/slopstopper.config.mjs` gives the linter the site's measured Material colours, so contrast is checked as readers see it.

#### Because

Material writes Markdown, which is what every other document here already is.
MkDocs hooks are plain Python that can import the plugin, so a reference page can be generated from the code it describes.
A sister project already runs the same shape, so its patterns transfer as they are.

Sphinx is the strongest alternative.
Its autodoc would generate more of the reference from docstrings.
We set it aside because its pages are reStructuredText or MyST, a second dialect beside every other Markdown file here.

A JavaScript generator, such as Docusaurus or Astro Starlight, draws a richer site.
We set it aside because it would make a JavaScript runtime part of the build, not only of the prose lint.
It also cannot import the plugin, so its reference pages could not be generated from the code.

#### Unless

Material's maintainers have announced that MkDocs 2.0 breaks plugins and themes.
When that lands, or when the `mkdocs==1.6.1` pin stops installing, a successor ADR picks the replacement.
Zensical, from the Material team, is the first candidate to evaluate.

## Consequences

### Pros

- The plugin's runtime is unchanged: `mkdocs` and `mkdocs-material` are in the `docs` group only.
- The options and verifiers pages are regenerated from the code on every build.
- The tutorial cannot drift from what the plugin collects without failing CI.
- One `make site` builds locally exactly what CI builds.

### Cons

- The art and the hooks are code to maintain.
- MkDocs 1.6 is pinned against an announced breaking 2.0.
- Hand-written pages, such as the how-to guides and the explanations, can still drift.
  They need the same review as any other document.

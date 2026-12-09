######################################################################
# SETUP
######################################################################
.venv: pyproject.toml
	uv sync --all-groups

.venv/deps: .venv pyproject.toml
	uv sync --all-groups
	touch $@

agent-skills-update:
	apm update

######################################################################
# QUALITY ASSURANCE
######################################################################

format: .venv/deps
	uv run ruff format src/ tests/ packages/ --respect-gitignore --line-length 120
	uvx isort src/ tests/ packages/ --profile 'black'

check: .venv/deps
	uv run ruff check .
	uvx isort src/ tests/ packages/ --check-only
	uv run mypy src/ packages/xharness-analysis/src/

# A model added to derive/prices/models.toml with no bundled price is curated into a new
# snapshot before the suite runs; with none missing this exits at once, offline (ADR 0060).
prices-sync: .venv/deps
	uv run .github/scripts/curate_prices.py --when-catalogue-unpriced

test: check .venv/deps prices-sync
	uv run pytest
	uv run --directory packages/xharness-analysis pytest
	uv run .github/scripts/update_coverage.py

show_coverage: test
	uv run -m http.server --directory htmlcov/

######################################################################
# DOCUMENTATION
######################################################################

docs:
	uvx --from md-toc md_toc --in-place github --header-levels 2 README.md
	uvx rumdl check . --fix --respect-gitignore -d MD013,MD033

######################################################################
# REPORT UI (report-ui/: the captured/report.html SPA, ADR 0028)
# bun is a build-time tool only; the built page is a committed asset and the
# Python package keeps its zero runtime dependencies.
######################################################################

# Serve the SPA with hot reload against a real cache root (ADR 0032).
#   make ui-dev CAPTURED=../agentic-dotfiles/.xharness_eval_cache
CAPTURED ?=

report-ui/node_modules: report-ui/package.json report-ui/bun.lock
	cd report-ui && bun install --frozen-lockfile
	touch $@

ui-install: report-ui/node_modules

ui-dev: report-ui/node_modules
	@test -n "$(CAPTURED)" || { echo "usage: make ui-dev CAPTURED=<project>/.xharness_eval_cache"; exit 1; }
	cd report-ui && XH_CAPTURED=$(abspath $(CAPTURED)) bun run dev

ui-format: report-ui/node_modules
	cd report-ui && bun run format

ui-check: report-ui/node_modules
	cd report-ui && bun run check

ui-test: report-ui/node_modules
	cd report-ui && bun run test

# One self-contained HTML file at report-ui/dist/index.html.
ui-build: report-ui/node_modules
	cd report-ui && bun run build

# Build, inject a captured directory the way `report.py --inline` does, and open the result
# over file:// in a real headless browser: proves the bundle boots with zero network, the
# data binds, and every glossary element id is present (e2e/inline.spec.ts).
ui-smoke: ui-build
	@test -n "$(CAPTURED)" || { echo "usage: make ui-smoke CAPTURED=<project>/.xharness_eval_cache"; exit 1; }
	uv run report-ui/scripts/inline.py $(abspath $(CAPTURED)) report-ui/dist/index.html report-ui/dist/inline.html
	cd report-ui && XH_INLINE_HTML=dist/inline.html bunx playwright test e2e/inline.spec.ts

# Playwright Component Testing (playwright-ct.config.ts): every component mounted alone in a
# real Chromium with the page stylesheet, Tamagui provider and design tokens around it, fed by
# ct/fixtures.ts. Needs no captured directory. UPDATE=1 rewrites the screenshot baselines.
ui-ct: report-ui/node_modules
	cd report-ui && bun run ct $(if $(UPDATE),--update-snapshots,)

# Playwright matrix sweep of the built page against a captured directory: one full page
# load, screenshot, console assertion and network timing per deeplink permutation, saved
# under tmp/e2e/<test>/<slug>/. TIER=small|medium|large (default large) constrains each
# matrix dimension for faster inner loops; SAMPLE=<n> downsamples further;
# E2E_TARGET=dev runs against the hot-reloading dev server.
ui-e2e: ui-build
	@test -n "$(CAPTURED)" || { echo "usage: make ui-e2e CAPTURED=<project>/.xharness_eval_cache [TIER=small|medium|large] [SAMPLE=<n>] [E2E_TARGET=dev]"; exit 1; }
	cd report-ui && XH_CAPTURED=$(abspath $(CAPTURED)) XH_E2E_TIER=$(TIER) XH_E2E_SAMPLE=$(SAMPLE) XH_E2E_TARGET=$(E2E_TARGET) bun run e2e

# Make the built SPA the page report.py ships; the Python tests then gate it, and CI fails
# when the committed asset is not the current build.
ui-promote: ui-check ui-test ui-ct ui-build
	cp report-ui/dist/index.html src/pytest_xharness_eval/assets/report.html
	$(MAKE) test

######################################################################
# PRICE RECORDS (ADR 0006, ADR 0050)
# Curate a new dated record from LiteLLM's feed; writes only on a change (ADR 0051, ADR 0052).
# Pass flags through ARGS, e.g. make prices ARGS="--dry-run" or ARGS="--date 2026-10-01".
######################################################################
prices: .venv/deps
	uv run .github/scripts/curate_prices.py $(ARGS)

prices-check: .venv/deps
	uv run .github/scripts/curate_prices.py --check $(ARGS)

######################################################################
# DECISION RECORDS (ADR 0047)
# Records are authored as docs/adrs/NNNN-slug.yml; every .md, index.md,
# graph.md and graph.json beside them is generated. Edit the YAML.
######################################################################
adrs:
	uv run --no-project --with PyYAML --with Jinja2 --with jsonschema \
		docs/adrs/okf_render.py docs/adrs --author "human:neozenith"

# CI gate: a hand-edited generated file, or a record that was changed without a
# rebuild, shows up as a dirty tree here rather than as drift nobody noticed.
adrs-check: adrs
	@git diff --quiet -- docs/adrs || { \
		echo "docs/adrs is stale or hand-edited; run 'make adrs' and commit the result"; \
		git --no-pager diff --stat -- docs/adrs; exit 1; }
	@echo "docs/adrs: generated files match their records"

# CI gate (ADR 0054): every generated record passes the prose gates. The tool is pinned to
# an exact version, and the markdown is regenerated first, so the check always reads what
# the .yml records produce: a finding is fixed in the record's .yml, never in the .md.
PROSE_GATES := @jpeakai/prose-gates@0.1.1
adrs-prose: adrs
	bunx $(PROSE_GATES) docs/adrs/*.md

######################################################################
# BUILD AND PUBLISHING
# https://docs.astral.sh/uv/guides/package/
######################################################################

build: .venv/deps test check
	rm -rf dist
	uv build --wheel --all-packages

publish-test: build
	# export UV_PUBLISH_TOKEN=YOUR_TEST_PYPI_API_TOKEN_HERE
	uv publish --repository testpypi

publish: build
	uv publish

clean:
	rm -rf dist
	rm -rf .venv
	rm -rf htmlcov/
	rm -rf coverage.json
	rm -rf .*_cache
	rm -rf .coverage
	rm -rf tmp/
	rm -rf .mmdc_cache/
	rm -rf node_modules/
	rm -rf apm_modules/ .apm-local/
	rm -rf .agents/skills/ .claude/skills/

.PHONY: format check prices-sync test show_coverage docs build publish publish-test clean agent-skills-update ui-install ui-dev ui-format ui-check ui-test ui-build ui-smoke ui-ct ui-e2e ui-promote prices prices-check adrs adrs-check adrs-prose

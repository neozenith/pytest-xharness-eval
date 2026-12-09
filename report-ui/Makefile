######################################################################
# REPORT UI (the report.html SPA, ADR 0028)
# Run from the repository root as `make -C report-ui <target>`; the root Makefile's
# ui-* targets delegate here. bun is a build-time tool only; the built page is a
# committed asset and the Python package keeps its zero runtime dependencies.
######################################################################

# A cache root to develop or sweep against (ADR 0032). Pass it absolute, or relative to
# this directory; the root Makefile's ui-* targets absolutise it for you.
CAPTURED ?=

node_modules: package.json bun.lock
	bun install --frozen-lockfile
	touch $@

install: node_modules

# Serve the SPA with hot reload against a real cache root.
#   make -C report-ui dev CAPTURED=/abs/path/to/.xharness_eval_cache
dev: node_modules
	@test -n "$(CAPTURED)" || { echo "usage: make -C report-ui dev CAPTURED=<project>/.xharness_eval_cache"; exit 1; }
	XH_CAPTURED=$(abspath $(CAPTURED)) bun run dev

fix: node_modules
	bun run format

check: node_modules
	bun run check

test: node_modules
	bun run test

# Playwright Component Testing (playwright-ct.config.ts): every component mounted alone in a
# real Chromium with the page stylesheet, Tamagui provider and design tokens around it, fed by
# ct/fixtures.ts. Needs no captured directory. UPDATE=1 rewrites the screenshot baselines.
ct: node_modules
	bun run ct $(if $(UPDATE),--update-snapshots,)

# One self-contained HTML file at dist/index.html.
build: node_modules
	bun run build

# Build, inject a captured directory the way `report.py --inline` does, and open the result
# over file:// in a real headless browser: proves the bundle boots with zero network, the
# data binds, and every glossary element id is present (e2e/inline.spec.ts).
smoke: build
	@test -n "$(CAPTURED)" || { echo "usage: make -C report-ui smoke CAPTURED=<project>/.xharness_eval_cache"; exit 1; }
	uv run scripts/inline.py $(abspath $(CAPTURED)) dist/index.html dist/inline.html
	XH_INLINE_HTML=dist/inline.html bunx playwright test e2e/inline.spec.ts

# Playwright matrix sweep of the built page against a captured directory: one full page
# load, screenshot, console assertion and network timing per deeplink permutation, saved
# under tmp/e2e/<test>/<slug>/. TIER=small|medium|large (default large) constrains each
# matrix dimension for faster inner loops; SAMPLE=<n> downsamples further;
# E2E_TARGET=dev runs against the hot-reloading dev server.
e2e: build
	@test -n "$(CAPTURED)" || { echo "usage: make -C report-ui e2e CAPTURED=<project>/.xharness_eval_cache [TIER=small|medium|large] [SAMPLE=<n>] [E2E_TARGET=dev]"; exit 1; }
	XH_CAPTURED=$(abspath $(CAPTURED)) XH_E2E_TIER=$(TIER) XH_E2E_SAMPLE=$(SAMPLE) XH_E2E_TARGET=$(E2E_TARGET) bun run e2e

# What the report-ui CI job gates, short of the promoted-asset comparison.
ci: check test ct build

clean:
	rm -rf dist/
	rm -rf node_modules/
	rm -rf test-results/
	rm -rf playwright-report/
	rm -rf playwright/.cache*/

.PHONY: install dev fix check test ct build smoke e2e ci clean

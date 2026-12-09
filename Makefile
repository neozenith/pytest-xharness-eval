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
	$(MAKE) -C packages/xharness-analysis test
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
# The recipes live in report-ui/Makefile (`make -C report-ui <target>`); these ui-*
# targets delegate to it, absolutising CAPTURED against the repository root.
######################################################################

#   make ui-dev CAPTURED=../agentic-dotfiles/.xharness_eval_cache
CAPTURED ?=
UI = $(MAKE) -C report-ui $(if $(CAPTURED),CAPTURED=$(abspath $(CAPTURED)),)

ui-install:
	$(UI) install
ui-dev:
	$(UI) dev
ui-format:
	$(UI) fix
ui-check:
	$(UI) check
ui-test:
	$(UI) test
ui-build:
	$(UI) build
ui-smoke:
	$(UI) smoke
ui-ct:
	$(UI) ct $(if $(UPDATE),UPDATE=1,)
ui-e2e:
	$(UI) e2e TIER=$(TIER) SAMPLE=$(SAMPLE) E2E_TARGET=$(E2E_TARGET)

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

# CI gate (ADR 0085): every generated record passes remark-lint-slopstopper. The tool is
# pinned to an exact version, and the markdown is regenerated first, so the check always
# reads what the .yml records produce: a finding is fixed in the record's .yml, never in
# the .md. The four disabled rules failed on adoption; issue #33 fixes them and drops the flags.
SLOPSTOPPER := @jpeakai/remark-lint-slopstopper@0.4.0
ADRS_DEFERRED_RULES := sentence-one-per-line paragraph-sentence-budget-exceeded list-comma-code-run list-comma-plain-run
adrs-prose: adrs
	bunx $(SLOPSTOPPER) $(foreach r,$(ADRS_DEFERRED_RULES),--disable-rule $(r)) docs/adrs/*.md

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
	find . -type d -name __pycache__ -not -path './.venv/*' -not -path '*/node_modules/*' -prune -exec rm -rf {} +
	$(MAKE) -C packages/xharness-analysis clean
	$(MAKE) -C report-ui clean

.PHONY: format check prices-sync test show_coverage docs build publish publish-test clean agent-skills-update ui-install ui-dev ui-format ui-check ui-test ui-build ui-smoke ui-ct ui-e2e ui-promote prices prices-check adrs adrs-check adrs-prose

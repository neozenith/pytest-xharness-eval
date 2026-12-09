######################################################################
# XHARNESS-ANALYSIS (the standard-library analysis package, ADR 0079)
# Run from the repository root as `make -C packages/xharness-analysis <target>`.
# It is a uv workspace member: `uv` resolves the workspace venv at the root.
######################################################################

dev:
	uv sync --all-groups

fix:
	uv run ruff format . --line-length 120
	uv run ruff check . --fix
	uvx isort src/ tests/ --settings-path ../../pyproject.toml

check:
	uv run ruff check .
	uvx isort src/ tests/ --settings-path ../../pyproject.toml --check-only
	uv run mypy --config-file ../../pyproject.toml src/

# Its own coverage gate lives in this package's pyproject.toml.
test:
	uv run pytest

ci: check test

clean:
	rm -rf .pytest_cache/ .ruff_cache/ .mypy_cache/
	rm -rf .coverage htmlcov/
	find . -type d -name __pycache__ -prune -exec rm -rf {} +

.PHONY: dev fix check test ci clean

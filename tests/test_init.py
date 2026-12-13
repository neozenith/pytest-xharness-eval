"""The package root: its version and its public names."""

# Standard Library
import tomllib

# Third Party
import pytest

# Our Libraries
from pytest_xharness_eval import (
    __version__,
)
from xharness_analysis import __version__ as analysis_version


def test_version_matches_pyproject(pytestconfig: pytest.Config) -> None:
    """`version` in pyproject.toml and `__version__` are declared twice; a release bumps both (ADR 0017)."""
    pyproject = tomllib.loads((pytestconfig.rootpath / "pyproject.toml").read_text(encoding="utf-8"))
    assert __version__ == pyproject["project"]["version"]


def test_the_analysis_package_shares_the_plugins_version(pytestconfig: pytest.Config) -> None:
    """A release bumps four declarations, each package's ``version`` and ``__version__`` (ADR 0079)."""
    root = pytestconfig.rootpath
    analysis = tomllib.loads((root / "packages/xharness-analysis/pyproject.toml").read_text(encoding="utf-8"))
    assert analysis["project"]["version"] == __version__
    assert analysis_version == __version__


def test_the_plugin_bundles_the_analysis_module_and_never_requires_it(pytestconfig: pytest.Config) -> None:
    """``xharness-analysis`` is not on PyPI, so a wheel that required it could not be installed (ADR 0087)."""
    root = pytestconfig.rootpath
    plugin = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    assert [d for d in plugin["project"]["dependencies"] if d.startswith("xharness-analysis")] == []
    bundled = plugin["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    assert [(root / p / "__init__.py").is_file() for p in bundled] == [True, True]
    assert {p.rsplit("/", 1)[-1] for p in bundled} == {"pytest_xharness_eval", "xharness_analysis"}
    analysis = tomllib.loads((root / "packages/xharness-analysis/pyproject.toml").read_text(encoding="utf-8"))
    assert "Private :: Do Not Upload" in analysis["project"]["classifiers"]

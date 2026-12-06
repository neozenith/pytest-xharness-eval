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


def test_the_analysis_package_is_pinned_at_the_plugins_own_version(pytestconfig: pytest.Config) -> None:
    """Both packages release in lockstep, and the plugin pins its sibling exactly (ADR 0079).

    A release bumps four declarations: each package's ``version`` and ``__version__``. This
    fails on the one a bump forgot, rather than publishing a plugin that pins a sibling
    version nobody uploaded.
    """
    root = pytestconfig.rootpath
    plugin = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    analysis = tomllib.loads((root / "packages/xharness-analysis/pyproject.toml").read_text(encoding="utf-8"))
    version = plugin["version"]
    assert analysis["project"]["version"] == version
    assert analysis_version == version
    assert f"xharness-analysis=={version}" in plugin["dependencies"]

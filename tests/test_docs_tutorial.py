"""The documentation site's tutorial shows every file it builds, and the dry run it collects (ADR 0091).

The tutorial project under ``docs-site/tutorial/`` is the one the page shows: its layout,
its files and its dry-run output. This suite copies that project into a pytester sandbox and
runs the installed plugin over it, so a change to the collection rule, the layout or the
output fails here rather than in a reader's first ten minutes.
"""

from __future__ import annotations

# Standard Library
import re
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Third Party
    import pytest

ROOT = Path(__file__).resolve().parent.parent
TUTORIAL = ROOT / "docs-site" / "tutorial"
PAGE = ROOT / "docs-site" / "docs" / "tutorial" / "index.md"


def _documented_output() -> list[str]:
    """The lines of the page's dry-run output block, whitespace collapsed."""
    block = re.search(
        r"uv run pytest evals --dry-run\n```\n\nOutput \(abridged\):\n\n```text\n(.*?)```", PAGE.read_text(), re.S
    )
    assert block, "the tutorial page no longer shows its dry-run output under 'Output (abridged):'"
    return [" ".join(line.split()) for line in block.group(1).splitlines() if line.strip()]


def test_the_tutorial_project_collects_its_two_cells_and_prints_what_the_page_shows(pytester: pytest.Pytester) -> None:
    shutil.copytree(TUTORIAL, pytester.path, dirs_exist_ok=True)
    result = pytester.runpytest("evals", "--dry-run")
    result.assert_outcomes(skipped=2)
    printed = {" ".join(line.split()) for line in result.outlines}
    missing = [line for line in _documented_output() if line not in printed]
    assert not missing, f"the tutorial page shows output the plugin no longer prints: {missing}"


def test_the_tutorial_page_includes_every_file_of_its_project() -> None:
    page = PAGE.read_text(encoding="utf-8")
    files = sorted(
        p.relative_to(TUTORIAL).as_posix()
        for p in TUTORIAL.rglob("*")
        if p.is_file() and not any(part.endswith("_cache") or part == "__pycache__" for part in p.parts)
    )
    missing = [f for f in files if f'--8<-- "{f}"' not in page.splitlines()]
    assert not missing, f"the tutorial page does not include these project files as snippets: {missing}"

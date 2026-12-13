"""The two permission ini keys, read into one :class:`Permissions` per harness (ADR 0086).

Each is a list of ``<harness>: <value>`` lines:

* ``xharness_approval`` names how the harness answers its own approval requests;
* ``xharness_rules`` names a permission rules file to load, relative to the project root.

What a harness takes is its own to declare (``Harness.approvals``, ``Harness.rules_suffix``), so
a value it does not take is refused before anything is collected, never dropped.
"""

from __future__ import annotations

# Standard Library
from typing import TYPE_CHECKING

# Our Libraries
from pytest_xharness_eval import harness
from pytest_xharness_eval.model.permissions import Permissions, RulesFile

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable, Iterator
    from pathlib import Path

APPROVAL_KEY = "xharness_approval"
RULES_KEY = "xharness_rules"


def _pairs(key: str, lines: Iterable[str]) -> Iterator[tuple[str, str]]:
    """Each line's harness and value; a malformed line or an unknown harness is a ``ValueError``."""
    for line in lines:
        name, colon, value = (part.strip() for part in line.partition(":"))
        if not colon or not name or not value:
            raise ValueError(f"{key}: expected '<harness>: <value>', got {line!r}")
        if name not in harness.names():
            raise ValueError(f"{key}: unknown harness {name!r} in {line!r}; registered: {', '.join(harness.names())}")
        yield name, value


def parse(approval_lines: Iterable[str], rules_lines: Iterable[str], root: Path) -> dict[str, Permissions]:
    """Both keys' lines to one :class:`Permissions` per harness they name.

    Raises:
        ValueError: for a malformed line, a harness that does not take the value, two approval
            modes for one harness, or a rules file that is missing, misnamed, or shares its name
            with another (they are loaded from one directory).
    """
    approvals: dict[str, str] = {}
    for name, mode in _pairs(APPROVAL_KEY, approval_lines):
        known = harness.get(name).approvals
        if mode not in known:
            raise ValueError(f"{APPROVAL_KEY}: {name} takes {', '.join(known) or 'no approval mode'}, got {mode!r}")
        if name in approvals:
            raise ValueError(f"{APPROVAL_KEY}: {name} is given two approval modes")
        approvals[name] = mode

    rules: dict[str, list[RulesFile]] = {}
    for name, value in _pairs(RULES_KEY, rules_lines):
        suffix, path = harness.get(name).rules_suffix, root / value
        if suffix is None:
            raise ValueError(f"{RULES_KEY}: {name} takes no rules files, got {value!r}")
        if path.suffix != suffix:
            raise ValueError(f"{RULES_KEY}: {name} loads only *{suffix} files, got {value!r}")
        if not path.is_file():
            raise ValueError(f"{RULES_KEY}: no rules file at {path}")
        files = rules.setdefault(name, [])
        if path.name in {r.path.name for r in files}:
            raise ValueError(f"{RULES_KEY}: {name} is given two files named {path.name}")
        files.append(RulesFile.of(path))

    return {
        name: Permissions(approval=approvals.get(name), rules=tuple(rules.get(name, ())))
        for name in sorted({*approvals, *rules})
    }

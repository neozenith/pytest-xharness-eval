"""What a project lets one harness's cells do beyond its sandbox (ADR 0086).

The nouns alone: the ini lines that state them, and the check that a harness takes what it is
given, are :mod:`~pytest_xharness_eval.runtime.permissions`.
"""

from __future__ import annotations

# Standard Library
import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

if TYPE_CHECKING:
    # Standard Library
    from pathlib import Path


@dataclass(frozen=True, slots=True)
class RulesFile:
    """One rules file, and the digest of the bytes it held when it was read."""

    path: Path
    digest: str

    @classmethod
    def of(cls, path: Path) -> Self:
        return cls(path=path, digest=hashlib.sha256(path.read_bytes()).hexdigest()[:12])

    @property
    def id(self) -> str:
        """``<name>@<digest>``: how a record names it, so an edited file is told from the one before."""
        return f"{self.path.name}@{self.digest}"


@dataclass(frozen=True, slots=True)
class Permissions:
    """What one harness's cells run under: how approvals are answered, and the rules files loaded."""

    approval: str | None = None
    rules: tuple[RulesFile, ...] = ()

    @property
    def rule_ids(self) -> list[str]:
        return [r.id for r in self.rules]


#: What a harness the project says nothing about runs under: its own default.
NO_PERMISSIONS = Permissions()

"""Where the plugin's configuration comes from -- for both of the paths that need it.

A sweep reads its settings from the live :class:`pytest.Config`. A replay runs outside
any pytest session and has to resolve the same keys from disk, the way pytest finds its
rootdir. Those were two implementations of one idea, and they drifted independently:
the ini key names, their defaults and the paths they resolve to are declared once here,
and both entry points build the same :class:`Settings` (ADR 0014, ADR 0026, ADR 0030).

Every location is an ini key resolved against the project root; nothing is derived from
``__file__`` except the bundled price table (ADR 0014).
"""

from __future__ import annotations

# Standard Library
import configparser
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

# Our Libraries
from pytest_xharness_eval.harness.base import DEFAULT_TIMEOUT_S
from pytest_xharness_eval.model import matrix as mx
from pytest_xharness_eval.model.layout import CacheLayout
from pytest_xharness_eval.runtime import permissions
from xharness_analysis.derive import catalogue, feed, pricing
from xharness_analysis.derive.catalogue import load_catalogue

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Iterable, Iterator
    from datetime import date
    from pathlib import Path

    # Third Party
    import pytest

    # Our Libraries
    from pytest_xharness_eval.model.case import EvalCase
    from pytest_xharness_eval.model.permissions import Permissions
    from xharness_analysis.catalogue import Catalogue

INI_SKILLS_DIR = "xharness_skills_dir"
INI_EVALS_DIR = "xharness_evals_dir"
INI_CACHE_DIR = "xharness_cache_dir"
INI_PRICES = "xharness_prices"
INI_MATRIX = "xharness_matrix"
INI_TREATMENTS = "xharness_treatments"
INI_MODELS = "xharness_models"
INI_OUTPUT_RATE_LIMIT = "xharness_output_rate_limit"
INI_PRICE_FEED = "xharness_price_feed"
INI_SKILL_IGNORE = "xharness_skill_ignore"
INI_REPORT_TOKENS = "xharness_report_design_tokens"
INI_REPORT_INLINE = "xharness_report_inline"
INI_TIMEOUT = "xharness_timeout_s"
INI_KEEP_WORKSPACES = "xharness_keep_workspaces"
INI_APPROVAL = permissions.APPROVAL_KEY
INI_RULES = permissions.RULES_KEY

DEFAULT_SKILLS_DIR = "skills"
DEFAULT_EVALS_DIR = "evals"
DEFAULT_CACHE_DIR = ".xharness_eval_cache"

#: The plugin default matrix sweeps only models whose output rate is below this, in USD per
#: million tokens (ADR 0058). At 50 it leaves out today's apex models (Fable, Astra) and
#: keeps every other catalogued one; a project raises it to opt in to the cost.
DEFAULT_OUTPUT_RATE_LIMIT = 40.0

# pytest's own config files, in the order it consults them (rootdir discovery).
_CONFIG_FILES = ("pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")


def _ini_options(path: Path) -> dict[str, Any] | None:
    """The pytest ini table in one config file, or ``None`` when the file is not pytest's.

    A ``pyproject.toml`` without ``[tool.pytest.ini_options]`` is not pytest's config
    file, so it does not stop the search -- which is how pytest itself decides.
    """
    if path.name == "pyproject.toml":
        section = tomllib.loads(path.read_text(encoding="utf-8")).get("tool", {}).get("pytest", {})
        options = section.get("ini_options")
        return dict(options) if isinstance(options, dict) else None
    parser = configparser.ConfigParser(interpolation=None)
    parser.read(path, encoding="utf-8")
    name = "tool:pytest" if path.name == "setup.cfg" else "pytest"
    return dict(parser[name]) if parser.has_section(name) else None


def _discover(start: Path) -> Iterator[tuple[Path, dict[str, Any]]]:
    """Yield the one (directory, ini table) that governs ``start``, the way pytest finds it."""
    for directory in (start.resolve(), *start.resolve().parents):
        for name in _CONFIG_FILES:
            path = directory / name
            if not path.is_file():
                continue
            options = _ini_options(path)
            if options is not None:
                yield directory, options
                return


def find_rootpath(start: Path) -> Path:
    """The directory whose pytest config governs ``start``; ``start`` itself when none is found."""
    for directory, _options in _discover(start):
        return directory
    return start.resolve()


def ini_value(start: Path, key: str) -> Any:
    """The raw pytest ini value for ``key`` as read from disk; ``None`` when unset."""
    for _directory, options in _discover(start):
        return options.get(key)
    return None


def ini_lines(start: Path, key: str) -> list[str]:
    """A linelist ini key's lines, read from disk; a missing file or key is no lines."""
    value = ini_value(start, key)
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value]
    return [line.strip() for line in str(value).splitlines() if line.strip()]


@dataclass(frozen=True)
class Settings:
    """One resolved view of a project's configuration, however it was read."""

    rootpath: Path
    # Where each skill under test is installed from: ``<skills root>/<skill>/``, shipped whole.
    skills_root: Path
    # Where each skill's suites live: ``<evals root>/<skill>/eval_*.py``, with its fixtures,
    # goldens and treatments beside them. A key of its own, so either root can move without
    # the other (ADR 0083).
    evals_root: Path
    # The cache tree, not the bare path to it: every location under it has one owner
    # (ADR 0037), so no caller reassembles ``<cache>/results`` or ``<cache>/build``.
    cache: CacheLayout
    price_lines: list[str] = field(default_factory=list)
    matrix_lines: list[str] = field(default_factory=list)
    treatment_lines: list[str] = field(default_factory=list)
    model_lines: list[str] = field(default_factory=list)
    output_rate_limit: float = DEFAULT_OUTPUT_RATE_LIMIT
    # Where live pricing reads LiteLLM's feed when a model has no price row (ADR 0060): a URL
    # or a local path, so a project behind a proxy, or a test, can point it elsewhere.
    price_feed: str = feed.FEED_URL
    skill_ignore: list[str] = field(default_factory=list)
    report_tokens: Path | None = None
    report_inline: bool = False
    # How long one cell's CLI may run before the spawn is killed. A sweep across the effort
    # axis needs this to be a knob: the top rungs of a ladder think for longer by design, and
    # a timeout raises RunError, so the default cutting them off would read on the report as
    # the skill failing rather than the budget being too small (ADR 0049).
    timeout_s: int = DEFAULT_TIMEOUT_S
    # Leave each finished cell's build workspace in place for inspection, rather than removing
    # it once its evidence is captured and graded (ADR 0062). Off by default: a sweep's
    # workspaces otherwise grow without bound.
    keep_workspaces: bool = False
    # What each harness's cells may do beyond its sandbox (ADR 0086). Read only for a live
    # sweep: a replay carries forward what the run had, whatever the project says now.
    approval_lines: list[str] = field(default_factory=list)
    rules_lines: list[str] = field(default_factory=list)

    # -- constructors ------------------------------------------------------------------

    @classmethod
    def from_config(cls, config: pytest.Config) -> Settings:
        """The live-sweep view: every key read off the pytest session that is running."""
        tokens = config.getoption("xharness_report_design_tokens", None) or str(config.getini(INI_REPORT_TOKENS))
        return cls(
            rootpath=config.rootpath,
            skills_root=(config.rootpath / str(config.getini(INI_SKILLS_DIR))).resolve(),
            evals_root=(config.rootpath / str(config.getini(INI_EVALS_DIR))).resolve(),
            cache=CacheLayout(config.rootpath / str(config.getini(INI_CACHE_DIR))),
            price_lines=[str(line) for line in config.getini(INI_PRICES)],
            matrix_lines=[str(e).strip() for e in config.getini(INI_MATRIX) if str(e).strip()],
            treatment_lines=[str(t).strip() for t in config.getini(INI_TREATMENTS) if str(t).strip()],
            model_lines=[str(m).strip() for m in config.getini(INI_MODELS) if str(m).strip()],
            output_rate_limit=float(config.getini(INI_OUTPUT_RATE_LIMIT) or DEFAULT_OUTPUT_RATE_LIMIT),
            price_feed=feed.located(str(config.getini(INI_PRICE_FEED) or feed.FEED_URL), config.rootpath),
            skill_ignore=[str(p) for p in config.getini(INI_SKILL_IGNORE)],
            report_tokens=(config.rootpath / tokens) if tokens else None,
            report_inline=bool(config.getoption("xharness_report_inline", False) or config.getini(INI_REPORT_INLINE)),
            timeout_s=int(
                config.getoption("xharness_timeout", None) or config.getini(INI_TIMEOUT) or DEFAULT_TIMEOUT_S
            ),
            keep_workspaces=bool(
                config.getoption("xharness_keep_workspaces", False) or config.getini(INI_KEEP_WORKSPACES)
            ),
            approval_lines=[str(a).strip() for a in config.getini(INI_APPROVAL) if str(a).strip()],
            rules_lines=[str(r).strip() for r in config.getini(INI_RULES) if str(r).strip()],
        )

    @classmethod
    def from_cache(
        cls,
        cache: Path,
        *,
        prices: list[str] | None = None,
        ignore: list[str] | None = None,
        report_tokens: Path | None = None,
        report_inline: bool = False,
    ) -> Settings:
        """The replay view: the same keys resolved from the project owning ``cache``.

        ``cache`` is where the caller pointed the rebuild, so it is taken as given rather
        than re-read; ``prices`` and ``ignore`` add to the project's own lines, in the
        same ini-line forms, so a replay can try a rate or an exclusion without editing
        the project's config.
        """
        rootpath = find_rootpath(cache)
        return cls(
            rootpath=rootpath,
            skills_root=rootpath / str(ini_value(cache, INI_SKILLS_DIR) or DEFAULT_SKILLS_DIR),
            evals_root=rootpath / str(ini_value(cache, INI_EVALS_DIR) or DEFAULT_EVALS_DIR),
            cache=CacheLayout(cache),
            price_lines=ini_lines(cache, INI_PRICES) + list(prices or []),
            matrix_lines=ini_lines(cache, INI_MATRIX),
            treatment_lines=ini_lines(cache, INI_TREATMENTS),
            model_lines=ini_lines(cache, INI_MODELS),
            output_rate_limit=float(ini_value(cache, INI_OUTPUT_RATE_LIMIT) or DEFAULT_OUTPUT_RATE_LIMIT),
            price_feed=str(ini_value(cache, INI_PRICE_FEED) or feed.FEED_URL),
            skill_ignore=ini_lines(cache, INI_SKILL_IGNORE) + list(ignore or []),
            report_tokens=report_tokens,
            report_inline=report_inline,
        )

    # -- derived views -----------------------------------------------------------------

    def price_table(self) -> pricing.PriceTable:
        """The bundled records, this project's rows on top, and its live-priced records beneath (ADR 0030, ADR 0060)."""
        return pricing.load_table(rows=self.price_lines, cached=self.cache.pricing)

    def ensure_priced(self, entries: Iterable[str], day: date | None) -> pricing.PriceTable:
        """The price table, after pricing live any entry it cannot price on ``day`` (ADR 0060).

        A gap is looked up in LiteLLM's feed by exact first-party id, and what is found is
        written as a dated record under ``<cache>/pricing/``, which the sweep and every later
        replay read back. Nothing is guessed: an entry the feed does not price either is left
        for the caller's price check to refuse by name (ADR 0007). With no gap, nothing is
        fetched, so a sweep of priced models never touches the network.
        """
        table = self.price_table()
        missing = table.unpriced(entries, day)
        if not missing:
            return table
        rows = feed.live_rows(missing, feed.load_feed(self.price_feed), catalogue.feeds())
        if rows:
            on = day or datetime.now(UTC).date()
            feed.write_live_record(self.cache.pricing, rows, on, self.price_feed, mx.known_harnesses())
        return self.price_table()

    def catalogue(self) -> Catalogue:
        """Every registered harness's models, patched by this project's ``xharness_models`` lines (ADR 0057)."""
        return load_catalogue(self.model_lines)

    def default_matrix(self, day: date | None) -> list[str]:
        """Every catalogued model whose output rate on ``day`` is below the project's limit (ADR 0058).

        A catalogued model with no price row for ``day`` is kept rather than dropped, so the
        price check that follows refuses it by name (ADR 0007): leaving it out here would
        quietly shrink the sweep instead of saying why.

        A row that prices only credits states no output rate for the limit to judge, so a
        credit-metered model runs only when a case or the project names it (ADR 0078).
        """
        table = self.price_table()
        out = []
        for entry in mx.catalogued(self.catalogue()):
            harness_name, _, model = entry.partition("/")
            rates = table.get(harness_name, model, day)
            if rates is not None and not rates.prices_tokens:
                continue
            if rates is None or rates.output < self.output_rate_limit:
                out.append(entry)
        return out

    def matrix_for(self, case: EvalCase, day: date | None) -> list[str]:
        """Case > project ini > plugin default (ADR 0015, ADR 0058).

        The output-rate limit shapes only the plugin default. A case's ``models=`` or a
        project's ``xharness_matrix`` that names an apex model has opted in to its cost.
        """
        return case.models or self.matrix_lines or self.default_matrix(day)

    def treatments_for(self, case: EvalCase) -> list[str]:
        """Case > project ini > none (ADR 0055).

        The plugin default is the empty list, unlike the matrix's: a treatment is a
        directory a project writes, so there is nothing the plugin could sweep by default.
        """
        return case.treatments or self.treatment_lines

    def permissions(self) -> dict[str, Permissions]:
        """What the project permits each harness it names; one it does not name is absent (ADR 0086)."""
        return permissions.parse(self.approval_lines, self.rules_lines, self.rootpath)

    def skill_dir(self, skill: str) -> Path:
        """Where the skill under test lives."""
        return self.skills_root / skill

    def evals_dir(self, skill: str) -> Path:
        """Where a skill's suites live, with its ``fixtures/``, ``goldens/`` and ``treatments/``."""
        return self.evals_root / skill

    def suites(self) -> list[Path]:
        """Every suite in the project, in path order: ``<evals root>/<skill>/eval_*.py``."""
        return sorted(self.evals_root.glob("*/eval_*.py"))

    def evals_inside_skills(self) -> bool:
        """Whether the evals root is the skills root or sits under it.

        Suites there would sit inside a skill folder, which ships whole, so the configuration
        is refused at configure time (ADR 0083).
        """
        return self.evals_root.resolve().is_relative_to(self.skills_root.resolve())

    def suite_ref(self, path: Path) -> str:
        """A suite file as every record, scenario store and analysis names it (ADR 0025, ADR 0074).

        Relative to the project root when the file is under it, its absolute path otherwise;
        both sides resolved, so a replay or an analysis run from another directory keys a
        suite exactly as the sweep that recorded it did. The one owner of the spelling.
        """
        resolved = path.resolve()
        try:
            return str(resolved.relative_to(self.rootpath.resolve()))
        except ValueError:
            return str(resolved)

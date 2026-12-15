"""MkDocs hooks: publish the repository's own documents and generate the reference pages.

The site copies nothing by hand (ADR 0091). Three kinds of page come from the repository:

* **Published documents.** ``docs/rollout.md`` is the grader surface, published as it is.
  Its relative links resolve to a site page when one exists, and to GitHub otherwise.
* **Generated pages.** The options and verifiers pages are read from the plugin's own code,
  and the decision index from ``docs/adrs/README.md``, so none can drift from its source.
* **Checked pages.** The build fails when the published grader surface stops naming a public
  verifier, tolerance, ``CaseOutput`` member, ``@evalcase`` argument or ``RunResult`` field.

Options whose name contains ``report``, and decision records in the ``report`` domain, are left
off the site until the report page is documented (ADR 0091). This module is the one filter.
"""

from __future__ import annotations

# Standard Library
import dataclasses
import inspect
import posixpath
import re
from enum import Enum
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

# Third Party
from mkdocs.structure.files import File, Files

# Our Libraries
from pytest_xharness_eval import verify
from pytest_xharness_eval.model.case import evalcase
from pytest_xharness_eval.model.output import CaseOutput
from pytest_xharness_eval.plugin import options
from pytest_xharness_eval.verify import tolerance
from xharness_analysis.runresult import RunResult

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "https://github.com/neozenith/pytest-xharness-eval"
ASSETS = ROOT / "tmp" / "site-assets"
TUTORIAL = ROOT / "docs-site" / "tutorial"

# Each repository document and the site page it is published as.
PUBLISHED = {"docs/rollout.md": "reference/grader-surface.md"}
SOURCE_OF = {page: source for source, page in PUBLISHED.items()}

# What belongs to the report page (ADR 0091).
REPORT_DOMAIN = "report"
REPORT_OPTION = re.compile(r"report")
# A report-domain record kept anyway: how a cell is judged, not how the page draws it.
KEPT_REPORT_RECORDS = {"0071"}
# A default an ini key states in its help, because it is applied where the key is read.
STATED_DEFAULT = re.compile(r"\(default (\d[\d.]*)\)")


def page_for(relative: str) -> str | None:
    """The site page a repository path is published as, if any."""
    if relative in PUBLISHED:
        return PUBLISHED[relative]
    if relative.startswith("docs-site/docs/"):
        return relative.removeprefix("docs-site/docs/")
    return None


def route_links(markdown: str, page_uri: str, published: set[str]) -> str:
    """Point a link at its site page when there is one, and at GitHub when there is not."""
    source = SOURCE_OF.get(page_uri, f"docs-site/docs/{page_uri}")

    def replace(match: re.Match[str]) -> str:
        target = match.group(1)
        parsed = urlsplit(target)
        if parsed.scheme or parsed.netloc or not parsed.path or parsed.path.startswith("/"):
            return match.group(0)
        absolute = ((ROOT / source).parent / parsed.path).resolve()
        relative = absolute.relative_to(ROOT).as_posix()
        suffix = f"#{parsed.fragment}" if parsed.fragment else ""
        page = page_for(relative) or relative
        if page in published:
            return f"]({posixpath.relpath(page, posixpath.dirname(page_uri) or '.')}{suffix})"
        if not absolute.exists():
            raise ValueError(f"{source} links to {target}, which does not exist")
        kind = "tree" if absolute.is_dir() else "blob"
        return f"]({REPOSITORY}/{kind}/main/{relative}{suffix})"

    return re.sub(r"\]\(([^\s)]+)\)", replace, markdown)


class Recorder:
    """Stands in for pytest's parser and keeps what ``pytest_addoption`` registers, in order."""

    def __init__(self) -> None:
        self.flags: list[dict[str, Any]] = []
        self.keys: list[dict[str, Any]] = []

    def getgroup(self, *_: Any, **_kwargs: Any) -> Recorder:
        return self

    def addoption(self, *names: str, **kwargs: Any) -> None:
        self.flags.append({"names": names, **kwargs})

    def addini(self, name: str, help: str, **kwargs: Any) -> None:  # noqa: A002 (pytest's own keyword)
        self.keys.append({"name": name, "help": help, **kwargs})


def cell(text: object) -> str:
    """Text made safe for one Markdown table cell, where ``<harness>`` would otherwise parse as a tag."""
    return (
        str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "\\|").replace("\n", " ")
    )


def options_page() -> str:
    """Every option and ini key the plugin registers, read from its own ``pytest_addoption``."""
    recorder = Recorder()
    options.pytest_addoption(recorder)  # type: ignore[arg-type]
    flags = [f for f in recorder.flags if not REPORT_OPTION.search(f["names"][0])]
    keys = [k for k in recorder.keys if not REPORT_OPTION.search(k["name"])]
    lines = [
        "# Options and ini keys",
        "",
        "This page is generated from the plugin's own `pytest_addoption`, so it lists the same options",
        "`pytest --help` lists, minus the report page's, in the order they are registered.",
        "Every directory key is relative to pytest's rootdir.",
        "`xharness_price_feed` takes a URL or an absolute path.",
        "",
        "## Command-line options",
        "",
        "| Option | Takes | What it does |",
        "| --- | --- | --- |",
    ]
    for flag in flags:
        takes = flag.get("metavar") or (
            "one of " + ", ".join(f"`{c}`" for c in flag["choices"]) if flag.get("choices") else ""
        )
        if flag.get("action") == "store_true":
            takes = "nothing (a switch)"
        lines.append(f"| `{flag['names'][0]}` | {cell(takes)} | {cell(flag['help'])} |")
    lines += [
        "",
        "## Ini keys",
        "",
        "Set these under `[tool.pytest.ini_options]` in `pyproject.toml`, or in `pytest.ini`.",
        "A `linelist` key takes one entry per line, or a TOML list.",
        "",
        "| Key | Kind | Default | What it does |",
        "| --- | --- | --- | --- |",
    ]
    for key in keys:
        default = key.get("default")
        kind = key.get("type") or ("bool" if isinstance(default, bool) else "string")
        stated = STATED_DEFAULT.search(key["help"])
        if default in ("", [], None) and stated:
            default = stated.group(1)
        if isinstance(default, bool):
            default = str(default).lower()  # as TOML spells it
        shown = f"`{default}`" if default not in ("", [], None) else "(none)"
        lines.append(f"| `{key['name']}` | {kind} | {cell(shown)} | {cell(key['help'])} |")
    return "\n".join(lines) + "\n"


def render_signature(function: Any) -> str:
    """A signature as a grader writes the call: bare annotations, and each default as its source spells it."""
    parts = []
    for param in inspect.signature(function).parameters.values():
        text = param.name if param.kind is not param.VAR_POSITIONAL else f"*{param.name}"
        if param.kind is param.VAR_KEYWORD:
            text = f"**{param.name}"
        if param.annotation is not param.empty:
            annotation = (
                param.annotation if isinstance(param.annotation, str) else inspect.formatannotation(param.annotation)
            )
            text += f": {annotation}"
        if param.default is not param.empty:
            default = param.default
            shown = f"{type(default).__name__}.{default.name}" if isinstance(default, Enum) else repr(default)
            text += f" = {shown}"
        parts.append(text)
    keyword_only = [p.kind is p.KEYWORD_ONLY for p in inspect.signature(function).parameters.values()]
    if True in keyword_only and not any(p.startswith("*") for p in parts):
        parts.insert(keyword_only.index(True), "*")
    returns = inspect.signature(function).return_annotation
    tail = (
        ""
        if returns is inspect.Signature.empty
        else f" -> {returns if isinstance(returns, str) else inspect.formatannotation(returns)}"
    )
    return f"({', '.join(parts)}){tail}"


def verifiers_page() -> str:
    """Every public ``check_*`` verifier, grouped by the module that defines it, with its signature."""
    groups: dict[str, list[str]] = {}
    for name in sorted(n for n in verify.__all__ if n.startswith("check_")):
        function = getattr(verify, name)
        module = function.__module__.rsplit(".", 1)[-1]
        summary = (inspect.getdoc(function) or "").split("\n\n")[0].replace("\n", " ")
        signature = render_signature(function)
        groups.setdefault(module, []).append(f"### `{name}`\n\n```python\n{name}{signature}\n```\n\n{summary}\n")
    lines = [
        "# Verifiers",
        "",
        "This page is generated from `pytest_xharness_eval.verify` on every build.",
        "Import every name from there: `from pytest_xharness_eval.verify import check_rollout`.",
        "Each one returns when its claim holds, and raises `AssertionError` naming what went wrong when it does not.",
        "A verifier that cannot measure its claim raises `Unmeasurable`, which grades `error`.",
        "An argument typed with an enum, such as `Threads` or `CostKind`, also takes the enum's string value:",
        '`threads="primary"` is the same as `threads=Threads.PRIMARY`.',
        "",
    ]
    for module in sorted(groups):
        lines += [f"## `verify.{module}`", "", *groups[module]]
    return "\n".join(lines)


def decisions_page() -> str:
    """The live decision index, minus the report page's records but 0071, each row linking to its record on GitHub."""
    index = (ROOT / "docs" / "adrs" / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| \[(\d{4})\]\(([^)]+)\) \| (.+?) \| (\w[\w ]*) \| (\w+) \|$", index, re.MULTILINE)
    if not rows:
        raise ValueError("docs/adrs/README.md has no decision rows this hook can read")
    kept = [row for row in rows if row[3] != REPORT_DOMAIN or row[0] in KEPT_REPORT_RECORDS]
    lines = [
        "# Decision records",
        "",
        "Every binding decision in this project is an architecture decision record (ADR).",
        "This index leaves out superseded records and the report page's own; the repository lists every one.",
        "This index is generated from [the repository's own](../../docs/adrs/README.md) on every build.",
        "Each link opens the record on GitHub, where it is maintained.",
        "",
        "| ADR | Decision | Domain | Status |",
        "| --- | --- | --- | --- |",
    ]
    for number, target, title, domain, status in kept:
        lines.append(f"| [{number}](../../docs/adrs/{target}) | {title} | {domain} | {status} |")
    return "\n".join(lines) + "\n"


def tutorial_tree() -> str:
    """The tutorial project's layout, read from the files the test suite collects."""
    files = sorted(
        p.relative_to(TUTORIAL).as_posix()
        for p in TUTORIAL.rglob("*")
        if p.is_file() and not any(part.endswith("_cache") or part == "__pycache__" for part in p.parts)
    )
    return "```text\nmy-skills/\n" + "".join(f"  {f}\n" for f in files) + "```"


def public_names() -> dict[str, list[str]]:
    """The names a grader may use, read from the code, which the grader surface must mention."""
    return {
        "verifier": sorted(n for n in verify.__all__ if n.startswith("check_")),
        "tolerance": sorted(
            name
            for name, obj in vars(tolerance).items()
            if inspect.isclass(obj) and issubclass(obj, tolerance.Tolerance) and obj is not tolerance.Tolerance
        ),
        "CaseOutput member": sorted(n for n in dir(CaseOutput) if not n.startswith("_") and n != "run")
        + ["run", "workspace"],
        "@evalcase argument": [n for n in inspect.signature(evalcase).parameters if n != "removed"],
        "RunResult field": sorted(f.name for f in dataclasses.fields(RunResult)),
    }


def check_grader_surface(text: str) -> None:
    """Fail the build when the published grader surface no longer names something public in code."""
    spans = re.findall(r"`([^`\n]+)`", re.sub(r"```.*?```", "", text, flags=re.DOTALL)) + re.findall(
        r"```.*?```", text, flags=re.DOTALL
    )
    missing = [
        f"{kind} `{name}`"
        for kind, names in public_names().items()
        for name in names
        if not any(re.search(rf"\b{re.escape(name)}\b", span) for span in spans)
    ]
    if missing:
        raise ValueError("docs/rollout.md does not mention: " + ", ".join(missing))


def on_files(files: Files, config: Any) -> Files:
    for source, page in PUBLISHED.items():
        text = (ROOT / source).read_text(encoding="utf-8")
        if source == "docs/rollout.md":
            check_grader_surface(text)
        files.append(File.generated(config, page, content=text))
    files.append(File.generated(config, "reference/options.md", content=options_page()))
    files.append(File.generated(config, "explanation/decisions.md", content=decisions_page()))
    files.append(File.generated(config, "reference/verifiers.md", content=verifiers_page()))
    for asset in sorted(ASSETS.iterdir()):
        files.append(File.generated(config, f"assets/{asset.name}", content=asset.read_bytes()))
    return files


def on_page_markdown(markdown: str, page: Any, files: Files, **_: Any) -> str:
    markdown = markdown.replace("<!-- tutorial-tree -->", tutorial_tree())
    if page.file.src_uri == "explanation/decisions.md":
        # Its links name records relative to docs/adrs/README.md, so they resolve from there.
        return re.sub(r"\]\(\.\./\.\./docs/adrs/", f"]({REPOSITORY}/blob/main/docs/adrs/", markdown)
    return route_links(markdown, page.file.src_uri, {file.src_uri for file in files})

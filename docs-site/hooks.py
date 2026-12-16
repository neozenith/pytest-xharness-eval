"""MkDocs hooks: publish the repository's own documents and generate the reference pages.

The site copies nothing by hand (ADR 0091). Three kinds of page come from the repository:

* **Published documents.** ``README.md`` is the home page and ``docs/rollout.md`` the grader
  surface, each published as it is, so neither is written twice. Their relative links resolve
  to a site page when one exists, and to GitHub otherwise.
* **Generated pages.** The options and verifiers pages are read from the plugin's own code,
  so neither can drift from it.
* **Checked pages.** The build fails when the published grader surface stops naming a public
  verifier, tolerance, ``CaseOutput`` member, ``@evalcase`` argument or ``RunResult`` field.

Options whose name contains ``report`` are left off the site until the report page is
documented (ADR 0091). This module is the one filter.
"""

from __future__ import annotations

# Standard Library
import dataclasses
import inspect
import posixpath
import re
import sys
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
from xharness_analysis.derive import feed
from xharness_analysis.runresult import RunResult

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "https://github.com/neozenith/pytest-xharness-eval"
# Built assets that are not committed: the pinned Mermaid (docs-site/package.json).
ASSETS = ROOT / "tmp" / "site-assets"
TUTORIAL = ROOT / "docs-site" / "tutorial"

# Each repository document and the site page it is published as.
PUBLISHED = {"README.md": "index.md", "docs/rollout.md": "reference/grader-surface.md"}
SOURCE_OF = {page: source for source, page in PUBLISHED.items()}

# What belongs to the report page (ADR 0091).
REPORT_OPTION = re.compile(r"report")
# A default an ini key states in its help, because it is applied where the key is read.
# The page moves it to the Default column, so a row never says it twice.
STATED_DEFAULT = re.compile(r"\(default (\d[\d.]*)\)")
# A default applied where the key is read, which neither its registration nor its help spells.
READ_DEFAULTS = {"xharness_price_feed": feed.FEED_URL}
# A colour-scheme <picture>, as README.md writes it so GitHub shows the art for the reader's scheme.
PICTURE = re.compile(
    r'<picture>\s*<source media="\(prefers-color-scheme: dark\)" srcset="(?P<dark>[^"]+)">\s*'
    r'<img (?P<before>[^>]*?)src="(?P<light>[^"]+)"(?P<after>[^>]*)>\s*</picture>'
)


def page_for(relative: str) -> str | None:
    """The site page a repository path is published as, if any."""
    if relative in PUBLISHED:
        return PUBLISHED[relative]
    if relative.startswith("docs-site/docs/"):
        return relative.removeprefix("docs-site/docs/")
    return None


def theme_pictures(markdown: str, page_uri: str) -> str:
    """Swap each colour-scheme ``<picture>`` for Material's ``#only-light`` and ``#only-dark`` images.

    A ``<picture>`` follows the operating system's scheme, as GitHub does; the site's palette
    toggle sets its own, which only Material's image fragments track. A repository document
    names the art by its repository path, so the path is made relative to the page.
    """
    up = "../" * page_uri.count("/")

    def image(match: re.Match[str]) -> str:
        light, dark = (match[k].replace("docs-site/docs/", up, 1) for k in ("light", "dark"))
        before, after = match["before"], match["after"]
        return f'<img {before}src="{light}#only-light"{after}>\n<img {before}src="{dark}#only-dark"{after}>'

    themed = PICTURE.sub(image, markdown)
    if "<picture" in themed:
        raise ValueError(f"{page_uri} has a <picture> that is not a light image with one dark source")
    return themed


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
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("|", "\\|")
        .replace("[", "\\[")
        .replace("]", "\\]")
        .replace("\n", " ")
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
        "This page is generated from the plugin's own `pytest_addoption`.",
        "It lists the options `pytest --help` lists, in the order they are registered.",
        "The report page's options are left out.",
        "Every path is relative to pytest's rootdir.",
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
        "Kind is the type pytest registers the key with; a `string` key whose default is a number is read as one.",
        "",
        "| Key | Kind | Default | What it does |",
        "| --- | --- | --- | --- |",
    ]
    for key in keys:
        default = key.get("default")
        kind = key.get("type") or ("bool" if isinstance(default, bool) else "string")
        help_text = key["help"]
        stated = STATED_DEFAULT.search(help_text)
        if default in ("", [], None) and stated:
            default = stated.group(1)
            help_text = STATED_DEFAULT.sub("", help_text).replace(" ;", ";").strip()
        default = READ_DEFAULTS.get(key["name"], default)
        if isinstance(default, bool):
            default = str(default).lower()  # as TOML spells it
        shown = f"`{default}`" if default not in ("", [], None) else "(none)"
        lines.append(f"| `{key['name']}` | {kind} | {cell(shown)} | {cell(help_text)} |")
    return "\n".join(lines) + "\n"


class Spelled(str):
    """Text that ``inspect`` prints as it is, rather than quoted."""

    def __repr__(self) -> str:
        return str(self)


def render_signature(function: Any) -> str:
    """A signature as a grader writes the call: bare annotations, and an enum default by its member name."""
    signature = inspect.signature(function)

    def shown(value: Any) -> Any:
        if isinstance(value, Enum):
            return Spelled(f"{type(value).__name__}.{value.name}")
        return value

    def bare(annotation: Any) -> Any:
        return Spelled(annotation) if isinstance(annotation, str) else annotation

    parameters = [
        param.replace(annotation=bare(param.annotation), default=shown(param.default))
        for param in signature.parameters.values()
    ]
    return str(signature.replace(parameters=parameters, return_annotation=bare(signature.return_annotation)))


def verifiers_page() -> str:
    """Every public ``check_*`` verifier, grouped by the module that defines it, with its signature."""
    groups: dict[str, list[str]] = {}
    for name in sorted(n for n in verify.__all__ if n.startswith("check_")):
        function = getattr(verify, name)
        module = function.__module__.rsplit(".", 1)[-1]
        summary = (inspect.getdoc(function) or "").split("\n\n")[0].replace("\n", " ")
        summary = re.sub(r"(?<=[.!?]) (?=[A-Z`*])", "\n", summary)  # one sentence per line
        signature = render_signature(function)
        groups.setdefault(module, []).append(f"### `{name}`\n\n```python\n{name}{signature}\n```\n\n{summary}\n")
    lines = [
        "# Verifiers",
        "",
        "This page is generated from `pytest_xharness_eval.verify` on every build.",
        "Import every verifier from there: `from pytest_xharness_eval.verify import check_rollout`.",
        "Each one returns when its claim holds, and raises `AssertionError` naming what went wrong when it does not.",
        "A verifier that cannot measure its claim raises `Unmeasurable`, which grades `error`.",
        "The goldens, tolerances and tool helpers in `verify` are on the [grader surface](grader-surface.md).",
        "",
        "Some signatures name a type `verify` does not export:",
        "",
        "| Name | Import it from | What it is |",
        "| --- | --- | --- |",
        "| `Threads`, `CostKind` | `pytest_xharness_eval.verify.conduct` "
        '| Enums. An argument also takes the string value: `threads="primary"` is `Threads.PRIMARY` |',
        "| `Unmeasurable` | `pytest_xharness_eval.model.verdict` "
        "| The exception a check raises when it cannot measure |",
        "| `Labelled` | none, an alias | A checker, or a `(label, checker)` pair |",
        "| `Arg` | none, an alias | `str` or `Path` |",
        "",
    ]
    for module in sorted(groups):
        lines += [f"## `verify.{module}`", "", *groups[module]]
    return "\n".join(lines)


def tutorial_tree() -> str:
    """The tutorial project's layout, read from the files the test suite collects."""
    files = sorted(
        p.relative_to(TUTORIAL).as_posix()
        for p in TUTORIAL.rglob("*")
        if p.is_file() and not any(part.endswith("_cache") or part == "__pycache__" for part in p.parts)
    )
    return "```text\nmy-skills/\n" + "".join(f"  {f}\n" for f in files) + "```"


def public_names() -> dict[str, tuple[list[str], str]]:
    """The names a grader may use, read from the code, each with the spelling the surface must use.

    A bare word would pass on any prose or code that happens to contain it, so each kind is
    matched only where the surface documents it: a call, an ``output.`` or ``run.`` member, a
    keyword in the ``@evalcase`` signature, or a code span or table row that is the name alone.
    """
    return {
        "verifier": (sorted(n for n in verify.__all__ if n.startswith("check_")), r"`{}\("),
        "tolerance": (
            sorted(
                name
                for name, obj in vars(tolerance).items()
                if inspect.isclass(obj) and issubclass(obj, tolerance.Tolerance) and obj is not tolerance.Tolerance
            ),
            r"`{}\b",
        ),
        "CaseOutput member": (sorted(n for n in dir(CaseOutput) if not n.startswith("_")), r"`output\.{}\b"),
        "@evalcase argument": (
            [n for n in inspect.signature(evalcase).parameters if n != "removed"],
            r"^\| `{0}`|\b{0}=",
        ),
        "RunResult field": (
            sorted(f.name for f in dataclasses.fields(RunResult)),
            r"^\| `{0}`|`(?:output\.)?run\.{0}\b|`{0}`",
        ),
    }


def check_grader_surface(text: str) -> None:
    """Fail the build when the published grader surface no longer documents something public."""
    missing = [
        f"{kind} `{name}`"
        for kind, (names, spelling) in public_names().items()
        for name in names
        if not re.search(spelling.format(re.escape(name)), text, re.MULTILINE)
    ]
    if missing:
        raise ValueError("docs/rollout.md does not document: " + ", ".join(missing))


def on_files(files: Files, config: Any) -> Files:
    for source, page in PUBLISHED.items():
        text = (ROOT / source).read_text(encoding="utf-8")
        if source == "docs/rollout.md":
            check_grader_surface(text)
        files.append(File.generated(config, page, content=text))
    files.append(File.generated(config, "reference/options.md", content=options_page()))
    files.append(File.generated(config, "reference/verifiers.md", content=verifiers_page()))
    for asset in sorted(ASSETS.iterdir()):
        files.append(File.generated(config, f"assets/{asset.name}", content=asset.read_bytes()))
    return files


def on_page_markdown(markdown: str, page: Any, files: Files, **_: Any) -> str:
    markdown = markdown.replace("<!-- tutorial-tree -->", tutorial_tree())
    markdown = theme_pictures(markdown, page.file.src_uri)
    if page.file.src_uri == "index.md":
        # README.md shows the wordmark as its title. GitHub would show a Markdown h1 too, so the
        # site adds one for screen readers and search, hidden, in place of Material's "Home".
        markdown = "# XHarnessEval { .visually-hidden }\n\n" + markdown
    return route_links(markdown, page.file.src_uri, {file.src_uri for file in files})


def write_generated(directory: Path) -> None:
    """Write each generated page as Markdown, so ``make site-prose`` lints what the site shows."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "options.md").write_text(options_page(), encoding="utf-8")
    (directory / "verifiers.md").write_text(verifiers_page(), encoding="utf-8")


if __name__ == "__main__":
    write_generated(Path(sys.argv[1]))

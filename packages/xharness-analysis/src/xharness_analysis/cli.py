"""``xharness-analysis``: find and analyse Claude Code, Codex and Kiro sessions from the command line.

Three subcommands, none of which spawns a CLI or spends anything:

* ``find [PATH ...]`` -- list the sessions a path holds, or every session on this machine.
* ``analyse [PATH ...]`` -- fold each session and run the detectors over it; one JSON
  document on stdout, one entry per session.
* ``detectors`` -- list the registered detectors.

A PATH may be a captured session, a cache root, a native log or a CLI home directory
(``~/.claude``, ``~/.codex``, ``~/.kiro``, or a copy of one from another computer). With no
PATH, each CLI's own home on this machine is searched (ADR 0079).
"""

from __future__ import annotations

# Standard Library
import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

# Our Libraries
from xharness_analysis import __version__, detect, sources
from xharness_analysis.dialect.base import RunError
from xharness_analysis.dialect.normalise import read_jsonl_numbered

if TYPE_CHECKING:
    # Standard Library
    from collections.abc import Sequence


def fold(source: sources.Source) -> detect.Session:
    """Fold one source into the session every detector reads."""
    log, unavailable = source.session_log()
    workspace, files = source.workspace_and_files()
    result = log.to_result(workspace, files)
    return detect.Session(result, source.dialect, read_jsonl_numbered(source.log), unavailable)


def analyse(source: sources.Source, only: Sequence[str] = ()) -> dict[str, Any]:
    """One session's analysis document: where it came from, what it could not state, and its facts."""
    session = fold(source)
    return {
        "source": source.to_dict(),
        "unavailable": sorted(session.unavailable),
        "facts": [f.to_dict() for f in detect.run(session, only)],
    }


def _sources(args: argparse.Namespace) -> list[sources.Source]:
    found = (
        [s for p in args.paths for s in sources.resolve(Path(p).expanduser(), args.harness)]
        if args.paths
        else sources.local_homes(dict(os.environ), args.harness)
    )
    return sources.latest(found, args.latest)


def _find(args: argparse.Namespace) -> int:
    for source in _sources(args):
        written = datetime.fromtimestamp(source.log.stat().st_mtime, UTC).replace(microsecond=0).isoformat()
        print(f"{source.dialect.name}\t{source.origin.value}\t{written}\t{source.log}")
    return 0


def _analyse(args: argparse.Namespace) -> int:
    """One document for every session; a session whose log will not fold is reported, and the exit is 1."""
    only = tuple(args.detector or ())
    detect.plan(only)  # refuse an unknown detector before folding anything
    entries: list[dict[str, Any]] = []
    for source in _sources(args):
        try:
            entries.append(analyse(source, only))
        except RunError as exc:
            entries.append({"source": source.to_dict(), "error": f"{type(exc).__name__}: {exc}"})
    json.dump({"version": __version__, "sessions": entries}, sys.stdout, indent=2 if args.pretty else None)
    sys.stdout.write("\n")
    return 1 if any("error" in e for e in entries) else 0


def _detectors(args: argparse.Namespace) -> int:
    for d in detect.registered():
        needs = f" (needs {', '.join(d.needs)})" if d.needs else ""
        print(f"{d.name}\tv{d.version}\t{d.doc.splitlines()[0] if d.doc else ''}{needs}")
    return 0


def parser() -> argparse.ArgumentParser:
    """The command line: ``find``, ``analyse`` and ``detectors``."""
    root = argparse.ArgumentParser(prog="xharness-analysis", description=__doc__.splitlines()[0] if __doc__ else "")
    root.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = root.add_subparsers(dest="command", required=True)

    def with_paths(sub: argparse.ArgumentParser) -> argparse.ArgumentParser:
        sub.add_argument(
            "paths", nargs="*", help="captured session, cache root, native log or CLI home; default: this machine"
        )
        sub.add_argument("--harness", help="only this CLI's sessions (claude, codex, kiro)")
        sub.add_argument("--latest", type=int, metavar="N", help="only the N most recently written sessions")
        return sub

    with_paths(commands.add_parser("find", help="list sessions")).set_defaults(run=_find)
    analyse_cmd = with_paths(commands.add_parser("analyse", help="fold sessions and run the detectors"))
    analyse_cmd.add_argument("--detector", action="append", metavar="NAME", help="run only this detector (repeatable)")
    analyse_cmd.add_argument("--pretty", action="store_true", help="indent the JSON document")
    analyse_cmd.set_defaults(run=_analyse)
    commands.add_parser("detectors", help="list the registered detectors").set_defaults(run=_detectors)
    return root


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line; a path that holds no session, or an unknown detector, exits 2."""
    args = parser().parse_args(argv)
    try:
        return int(args.run(args))
    except (sources.SourceError, detect.DetectorError) as exc:
        print(f"xharness-analysis: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover - the console script calls main()
    raise SystemExit(main())

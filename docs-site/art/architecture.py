"""Draw the home page's animated architecture diagram, in a light and a dark variant.

Run as ``uv run --no-project docs-site/art/architecture.py <out dir>``; ``make site-architecture``
writes ``architecture-{light,dark}.svg`` to ``docs-site/docs/assets/``, where they are committed,
because ``README.md`` shows them on GitHub. Its moving tokens hide under
``prefers-reduced-motion``.
"""

from __future__ import annotations

# Standard Library
import sys
from pathlib import Path

# Our Libraries
from palette import FONT, MONO, PALETTES


# Each node's glyph, drawn on a 24-unit grid as stroked paths. Generic marks, never a vendor's logo.
ICONS = {
    # a source file holding code
    "suite": "M6 3h8l4 4v14H6z M14 3v4h4 M10.5 11.5 8.5 13.5l2 2 M13.5 11.5l2 2-2 2",
    # a grid of cells
    "matrix": "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
    # a burst
    "claude": "M12 3v18 M3 12h18 M5.6 5.6l12.8 12.8 M18.4 5.6 5.6 18.4",
    # a terminal prompt
    "codex": "M3 5h18v14H3z M7 10l3 2-3 2 M12 15h5",
    # a ghost
    "kiro": "M6 20V11a6 6 0 0 1 12 0v9l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z M10 10.5v1.5 M14 10.5v1.5",
    # a coin
    "price": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M15 9.3c-.5-.9-1.6-1.4-3-1.4-1.7 0-3 .8-3 2 0 2.8 6 1.4 6 4.2 "
    "0 1.2-1.3 2-3 2-1.4 0-2.6-.5-3-1.5 M12 6v1.9 M12 16.1V18",
    # a check in a circle
    "grade": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M8 12.5l2.7 2.7L16.2 9.6",
    # a bar chart
    "analyse": "M4 20h16 M7 20v-6 M12 20V8 M17 20V4",
}


def icon(x: float, y: float, name: str, colour: str, size: float = 26) -> str:
    """A node's glyph, its top-left corner at (x, y)."""
    return (
        f'<g transform="translate({x} {y}) scale({size / 24:g})" fill="none" stroke="{colour}" stroke-width="1.9"'
        f' stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></g>'
    )


def card(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: list[str],
    p: dict[str, str],
    accent: str | None = None,
    glyph: str | None = None,
) -> str:
    """A rounded card: its glyph and a bold title, then muted monospace lines."""
    stripe = accent or p["edge"]
    mark = icon(x + 16, y + 13, glyph, stripe) if glyph else ""
    left = x + 50 if glyph else x + 16
    body = "".join(
        f'<text x="{x + 16}" y="{y + 58 + 21 * i}" font-family="{MONO}" font-size="13" fill="{p["muted"]}">'
        f"{line}</text>"
        for i, line in enumerate(lines)
    )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{p["card"]}" stroke="{p["edge"]}"'
        ' stroke-width="1.5"/>'
        f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{stripe}"/>'
        f'{mark}<text x="{left}" y="{y + 33}" font-family="{FONT}" font-size="19" font-weight="700"'
        f' fill="{p["text"]}">{title}</text>{body}'
    )


def compound(x: float, y: float, w: float, h: float, title: str, p: dict[str, str]) -> str:
    """A group drawn behind its member cards: a dashed outline and its own title."""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{p["edge"]}" fill-opacity="0.18"'
        f' stroke="{p["muted"]}" stroke-width="1.5" stroke-dasharray="5 5"/>'
        f'<text x="{x + 16}" y="{y + 27}" font-family="{FONT}" font-size="15" font-weight="700"'
        f' fill="{p["muted"]}">{title}</text>'
    )


def flow(path_id: str, colour: str, begin: float, dur: float = 3.2) -> str:
    """One token travelling a wire, hidden for a reader who asked for less motion.

    A negative begin starts each token mid-flight, so none waits at the origin before it moves.
    """
    return (
        f'<circle class="flow" r="5.5" fill="{colour}">'
        f'<animateMotion dur="{dur}s" begin="-{dur - begin % dur:g}s" repeatCount="indefinite" keyPoints="0;1"'
        f' keyTimes="0;1" calcMode="spline" keySplines="0.4 0 0.2 1"><mpath href="#{path_id}"/>'
        "</animateMotion></circle>"
    )


def architecture(scheme: str) -> str:
    """One eval, crossed with every harness: suite, matrix, three CLIs, fold and price, grade, analyse."""
    p = PALETTES[scheme]
    lanes = [("claude", "claude", 64), ("codex", "codex", 214), ("kiro", "kiro", 360)]
    wires = {
        "w-suite": "M218 260 H262",
        "w-grade": "M958 225 C982 225 978 150 1002 150",
        "w-store": "M958 300 C982 300 978 372 1002 372",
    }
    for _name, key, top in lanes:
        mid = top + 56
        wires[f"w-in-{key}"] = f"M448 260 C486 260 476 {mid} 514 {mid}"
        wires[f"w-out-{key}"] = f"M716 {mid} C752 {mid} 738 262 772 262"
    paths = "".join(
        f'<path id="{pid}" d="{d}" fill="none" stroke="{p["wire"]}" stroke-width="2" stroke-dasharray="6 6"'
        ' class="wire"/>'
        for pid, d in wires.items()
    )
    harnesses = "".join(
        card(514, top, 202, 112, name, ["fresh workspace", "its own session log"], p, p[key], key)
        for name, key, top in lanes
    )
    cells = []
    for row in range(3):
        for col in range(4):
            colour = p[lanes[row][1]]
            delay = (row * 4 + col) * 0.18
            cells.append(
                f'<rect class="cell" style="animation-delay:{delay:.2f}s" x="{284 + col * 38}" y="{226 + row * 34}"'
                f' width="28" height="24" rx="6" fill="{colour}"/>'
            )
    chips = "".join(
        f'<g class="chip" style="animation-delay:{i * 0.9:.1f}s"><rect x="{1018 + i * 54}" y="{170}" width="48"'
        f' height="24" rx="12" fill="none" stroke="{p[v]}" stroke-width="2"/><text x="{1042 + i * 54}" y="187"'
        f' text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="{p[v]}">{v}</text></g>'
        for i, v in enumerate(("pass", "fail", "error"))
    )
    tokens = [flow("w-suite", p["eval"], 0, 1.6)]
    for i, (_name, key, _top) in enumerate(lanes):
        tokens.append(flow(f"w-in-{key}", p[key], 0.4 + i * 0.5))
        tokens.append(flow(f"w-out-{key}", p[key], 1.9 + i * 0.5))
    tokens += [flow("w-grade", p["pass"], 2.6, 2.4), flow("w-store", p["eval"], 3.0, 2.4)]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 516" role="img">
<title>How XHarnessEval runs one eval across every harness</title>
<desc>An eval suite expands into a matrix of cells: every harness, model, effort and treatment.
Each cell runs one harness, a real agent CLI (claude, codex or kiro-cli), in a fresh workspace, and the CLI's
own session log is folded into a RunResult and priced at the rates of the day it ran. The
grader marks each cell pass, fail or error, every run is kept as evidence in the cache, and
analyzers then ask questions across all the samples.</desc>
<style>
  .cell {{ animation: blink 2.2s ease-in-out infinite; }}
  .chip {{ animation: pop 2.7s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
  .wire {{ animation: march 1.2s linear infinite; }}
  @keyframes blink {{ 0%, 100% {{ opacity: 0.35; }} 40% {{ opacity: 1; }} }}
  @keyframes pop {{ 0%, 100% {{ opacity: 0.4; }} 30%, 60% {{ opacity: 1; }} }}
  @keyframes march {{ to {{ stroke-dashoffset: -12; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .flow {{ display: none; }}
    .cell, .chip, .wire {{ animation: none; opacity: 1; }}
  }}
</style>
{paths}
{card(24, 200, 194, 120, "Suite", ["eval_*.py", "@evalcase(task, ...)"], p, p["eval"], "suite")}
{card(262, 152, 186, 216, "Matrix", [], p, p["kiro"], "matrix")}
<text x="278" y="208" font-family="{MONO}" font-size="12" fill="{p["muted"]}">harness x model</text>
{"".join(cells)}
<text x="278" y="352" font-family="{MONO}" font-size="12" fill="{p["muted"]}">x effort x treatment</text>
{compound(498, 18, 234, 466, "harness", p)}
{harnesses}
{card(772, 172, 186, 180, "Fold + price", ["session log", "-> RunResult", "dated price row"], p, p["codex"], "price")}
{card(1002, 96, 176, 120, "Grade", [], p, p["pass"], "grade")}
{chips}
{card(1002, 316, 176, 112, "Analyse", ["every sample", "regressions"], p, p["kiro"], "analyse")}
<text x="1178" y="502" text-anchor="end" font-family="{MONO}" font-size="13" fill="{p["muted"]}">{EVIDENCE}</text>
{"".join(tokens)}
</svg>
"""


EVIDENCE = (
    "evidence kept in .xharness_eval_cache/results/{skill}/{harness}/{model}[--{effort}][+{treatment}]/{run}/{session}/"
)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for scheme in PALETTES:
        (out / f"architecture-{scheme}.svg").write_text(architecture(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

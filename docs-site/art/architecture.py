"""Draw the home page's animated architecture diagram, in a light and a dark variant.

Run as ``uv run --no-project docs-site/art/architecture.py <out dir>``; ``make site-architecture``
writes ``architecture-{light,dark}.svg`` to ``docs-site/docs/assets/``, where they are committed,
because ``README.md`` shows them on GitHub. Its moving tokens hide under
``prefers-reduced-motion``.
"""

from __future__ import annotations

# Standard Library
import re
import sys
from pathlib import Path

# Our Libraries
from palette import FONT, MONO, PALETTES


ART = Path(__file__).resolve().parent
# A harness's own mark, used as its publisher ships it: Claude's spark is the press kit's SVG, verbatim,
# in its own colour (Anthropic's press kit, https://www.anthropic.com/press-kit).
SPARK = (ART / "claude-spark.svg").read_text(encoding="utf-8")
OFFICIAL = {
    "claude": (
        re.search(r' d="([^"]+)"', SPARK).group(1),  # type: ignore[union-attr]
        float(re.search(r'viewBox="0 0 ([\d.]+)', SPARK).group(1)),  # type: ignore[union-attr]
        re.search(r'fill="(#[0-9A-Fa-f]{6})"', SPARK).group(1),  # type: ignore[union-attr]
    ),
}

# Every other node's glyph, drawn on a 24-unit grid as a 3-pixel line.
ICONS = {
    # an agent: a head with an antenna
    "agent": "M5 9h14v11H5z M12 5v4 M10.5 4h3 M9.5 13.5v1.5 M14.5 13.5v1.5 M10 17.5h4 M2.5 13v4 M21.5 13v4",
    # a source file holding code
    "suite": "M6 3h8l4 4v14H6z M14 3v4h4 M10.5 11.5 8.5 13.5l2 2 M13.5 11.5l2 2-2 2",
    # a grid of cells
    "matrix": "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z",
    # a prompt inside a cloud
    "codex": "M6.3 20.5a4.8 4.8 0 0 1-1.4-9.4A7.3 7.3 0 0 1 19 9a5.8 5.8 0 0 1-1.2 11.5z "
    "M8.3 12.9l2.7 2.1-2.7 2.1 M13.1 17.4h4",
    # a ghost
    "kiro": "M6 20V11a6 6 0 0 1 12 0v9l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z M10 10.5v1.5 M14 10.5v1.5",
    # a record: rows inside braces
    "record": "M8 4C6 4 5.5 5 5.5 6.5v3c0 1.2-.7 2-2 2.5 1.3.5 2 1.3 2 2.5v3C5.5 19 6 20 8 20 "
    "M16 4c2 0 2.5 1 2.5 2.5v3c0 1.2.7 2 2 2.5-1.3.5-2 1.3-2 2.5v3c0 1.5-.5 2.5-2.5 2.5 M10 9h4 M10 12h4 M10 15h3",
    # a percentage
    "rate": "M18.5 5.5l-13 13 M7.5 5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z "
    "M16.5 14a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z",
    # stacked tokens
    "tokens": "M12 3l9 4.5-9 4.5-9-4.5z M3 12l9 4.5 9-4.5 M3 16.5 12 21l9-4.5",
    # a clock
    "clock": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M12 7.5V12l3.2 2",
    # a coin
    "price": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M15 9.3c-.5-.9-1.6-1.4-3-1.4-1.7 0-3 .8-3 2 0 2.8 6 1.4 6 4.2 "
    "0 1.2-1.3 2-3 2-1.4 0-2.6-.5-3-1.5 M12 6v1.9 M12 16.1V18",
    # a check in a circle
    "grade": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z M8 12.5l2.7 2.7L16.2 9.6",
}


def icon(x: float, y: float, name: str, colour: str, size: float = 26) -> str:
    """A node's glyph, its top-left corner at (x, y): an official mark as shipped, else a 3-pixel line."""
    if name in OFFICIAL:
        path, extent, fill = OFFICIAL[name]
        return (
            f'<g transform="translate({x:g} {y:g}) scale({size / extent:g})" fill="{fill}">'
            f'<path d="{path}"/></g>'
        )
    fill, weight = "none", 3
    return (
        f'<g transform="translate({x:g} {y:g}) scale({size / 24:g})" fill="{fill}" stroke="{colour}"'
        f' stroke-width="{weight * 24 / size:.2f}"'
        f' stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></g>'
    )


def tile(
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    lines: list[str],
    p: dict[str, str],
    accent: str,
    glyph: str | None = None,
    title_size: float = 18,
) -> str:
    """A node as an app tile: its glyph fills the top two thirds, its title and lines the bottom third.

    A tile with no glyph leaves the top two thirds for art drawn over it, such as the matrix's cells.
    """
    zone = h * 2 / 3
    size = zone - 24
    mark = icon(x + (w - size) / 2 + 3, y + 16, glyph, accent, size) if glyph else ""
    centre = x + w / 2 + 3
    body = "".join(
        f'<text x="{centre}" y="{y + zone + 38 + 17 * i:g}" text-anchor="middle" font-family="{MONO}"'
        f' font-size="12" fill="{p["muted"]}">{line}</text>'
        for i, line in enumerate(lines)
    )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{p["card"]}" stroke="{p["edge"]}"'
        ' stroke-width="1.5"/>'
        f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{accent}"/>'
        f'{mark}<text x="{centre}" y="{y + zone + title_size:g}" text-anchor="middle" font-family="{FONT}"'
        f' font-size="{title_size:g}"'
        f' font-weight="700" fill="{p["text"]}">{title}</text>{body}'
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


# How far below the outer agent the pipeline is drawn.
LOOP_DROP = 170


def architecture(scheme: str) -> str:
    """One eval, crossed with every harness, inside an outer agent's hill-climbing loop."""
    p = PALETTES[scheme]
    lanes = [("claude", "claude", 48), ("codex", "codex", 194), ("kiro", "kiro", 340)]
    wires = {
        "w-suite": "M190 250 H230",
        "w-grade": "M942 215 C962 215 964 138 988 138",
        "w-store": "M942 285 C960 285 962 360 972 360",
    }
    for _name, key, top in lanes:
        mid = top + 66
        wires[f"w-in-{key}"] = f"M460 250 C490 250 486 {mid} 516 {mid}"
        wires[f"w-out-{key}"] = f"M696 {mid} C726 {mid} 722 250 752 250"
    paths = "".join(
        f'<path id="{pid}" d="{d}" fill="none" stroke="{p["wire"]}" stroke-width="2" stroke-dasharray="6 6"'
        ' class="wire"/>'
        for pid, d in wires.items()
    )
    harnesses = "".join(
        tile(516, top, 180, 132, name, ["its own session log"], p, p[key], key) for name, key, top in lanes
    )
    # The matrix's glyph is its own cells, blinking: three harness rows of four cells each.
    cells = []
    for row in range(3):
        for col in range(4):
            colour = p[lanes[row][1]]
            delay = (row * 4 + col) * 0.18
            cells.append(
                f'<rect class="cell" style="animation-delay:{delay:.2f}s" x="{263 + col * 44}" y="{160 + row * 36}"'
                f' width="34" height="26" rx="6" fill="{colour}"/>'
            )
    chips = "".join(
        f'<g class="chip" style="animation-delay:{i * 0.9:.1f}s"><rect x="{1003 + i * 56}" y="198" width="50"'
        f' height="24" rx="12" fill="none" stroke="{p[v]}" stroke-width="2"/><text x="{1028 + i * 56}" y="215"'
        f' text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="{p[v]}">{v}</text></g>'
        for i, v in enumerate(("pass", "fail", "error"))
    )
    # Four of the Important Metrics every sample is reduced to (model/metrics.py), two by two.
    metrics = "".join(
        tile(988 + 97 * (i % 2), 240 + 124 * (i // 2), 89, 116, label, [], p, p[key], glyph, title_size=13)
        for i, (label, key, glyph) in enumerate(
            (("pass rate", "pass", "rate"), ("cost", "codex", "price"), ("tokens", "kiro", "tokens"),
             ("wall clock", "claude", "clock"))
        )
    )
    tokens = [flow("w-suite", p["eval"], 0, 1.6)]
    for i, (_name, key, _top) in enumerate(lanes):
        tokens.append(flow(f"w-in-{key}", p[key], 0.4 + i * 0.5))
        tokens.append(flow(f"w-out-{key}", p[key], 1.9 + i * 0.5))
    tokens += [flow("w-grade", p["pass"], 2.6, 2.4), flow("w-store", p["eval"], 3.0, 2.4)]
    # The outer loop sits above the pipeline, which is drawn LOOP_DROP lower.
    loop = {
        "w-sweep": f"M490 82 H125 C112 82 105 89 105 102 V{160 + LOOP_DROP}",
        "w-findings": f"M1081 {14 + LOOP_DROP} V100 C1081 88 1073 82 1061 82 H720",
    }
    loop_paths = "".join(
        f'<path id="{pid}" d="{d}" fill="none" stroke="{p["wire"]}" stroke-width="2" stroke-dasharray="6 6"'
        ' class="wire"/>'
        for pid, d in loop.items()
    )
    labels = "".join(
        f'<text x="{x}" y="74" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{p["muted"]}">'
        f"{text}</text>"
        for x, text in ((300, "edit the skill, sweep again"), (900, "findings across every sample"))
    )
    loop_tokens = flow("w-findings", p["kiro"], 0.8, 4.4) + flow("w-sweep", p["kiro"], 2.6, 3.6)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {500 + LOOP_DROP}" role="img">
<title>How XHarnessEval runs one eval across every harness</title>
<desc>An eval suite expands into a matrix of cells: every harness, model, effort and treatment.
Each cell runs one harness, a real agent CLI (claude, codex or kiro-cli), in a fresh workspace, and the CLI's
own session log is folded into a RunResult and priced at the rates of the day it ran. The
grader marks each cell pass, fail or error, and every sample is reduced to metrics such as
pass rate, cost, tokens and wall clock. An outer agent reads those findings,
edits the skill and sweeps again: the hill-climbing loop.</desc>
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
{loop_paths}
{tile(490, 12, 230, 140, "Agent", ["hill-climbs the skill"], p, p["kiro"], "agent")}
{labels}
{loop_tokens}
<g transform="translate(0 {LOOP_DROP})">
{paths}
{tile(20, 160, 170, 180, "Suite", ["eval_*.py"], p, p["eval"], "suite")}
{tile(230, 130, 230, 240, "Matrix", ["harness x model", "x effort x treatment"], p, p["kiro"])}
{"".join(cells)}
{compound(500, 4, 212, 484, "harness", p)}
{harnesses}
{tile(752, 150, 190, 200, "RunResult", ["log folded and priced"], p, p["codex"], "record")}
{compound(972, 14, 218, 472, "findings", p)}
{tile(988, 48, 186, 180, "Grade", [], p, p["pass"], "grade")}
{chips}
{metrics}
{"".join(tokens)}
</g>
</svg>
"""


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for scheme in PALETTES:
        (out / f"architecture-{scheme}.svg").write_text(architecture(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

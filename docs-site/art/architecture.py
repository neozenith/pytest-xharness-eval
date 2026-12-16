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
    # a harness: a terminal running an agent CLI
    "harness": "M3 5h18v14H3z M7 10l3 2-3 2 M12 15h5",
    # metrics: a bar chart
    "metrics": "M4 20h16 M7 20v-6 M12 20V8 M17 20V4",
    # a model: a chip
    "model": "M7 7h10v10H7z M10 10h4v4h-4z M9.5 3v4 M14.5 3v4 M9.5 17v4 M14.5 17v4 M3 9.5h4 M3 14.5h4 "
    "M17 9.5h4 M17 14.5h4",
    # effort: a gauge
    "effort": "M3.5 18a8.5 8.5 0 0 1 17 0 M12 18l4.5-5.5 M6.5 18h1 M16.5 18h1 M12 9.5v1",
    # a treatment: a flask
    "treatment": "M9 3h6 M10 3v6l-5 9a2 2 0 0 0 1.8 3h10.4a2 2 0 0 0 1.8-3l-5-9V3 M7.5 15h9",
    # a turn: an arrow coming round
    "turns": "M20 12a8 8 0 1 1-2.4-5.7 M20 3.5v5h-5",
    # a wrench
    "tools": "M14.5 3.6a5 5 0 0 0-1.3 5.1L4 17.9a2.1 2.1 0 0 0 3 3l9.2-9.2a5 5 0 0 0 5.1-1.3 5 5 0 0 0 1.2-5"
    "l-3 3-2.8-.6-.6-2.8 3-3a5 5 0 0 0-4.6 1.6z",
    # a parent with two children
    "subagents": "M12 3.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z M6 15.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z "
    "M18 15.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z M12 8.5v3.5 M6 15.5V12h12v3.5",
    # a Markdown file, checked off as loaded
    "coverage": "M6 3h8l4 4v14H6z M14 3v4h4 M9 14l2 2 4-4",
    # a log: lines on a page
    "logs": "M5 3.5h14v17H5z M8.5 8h7 M8.5 12h7 M8.5 16h4",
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


# Each line glyph's body, filled with a soft tint of its colour beneath the line, so it reads two-tone.
TINTS = {
    "agent": "M5 9h14v11H5z",
    "suite": "M6 3h8l4 4v14H6z",
    "matrix": "M4 4h6v6H4z M14 14h6v6h-6z",
    "codex": "M6.3 20.5a4.8 4.8 0 0 1-1.4-9.4A7.3 7.3 0 0 1 19 9a5.8 5.8 0 0 1-1.2 11.5z",
    "kiro": "M6 20V11a6 6 0 0 1 12 0v9l-2-1.5-2 1.5-2-1.5-2 1.5-2-1.5z",
    "record": "M9 7.5h6v9H9z",
    "harness": "M3 5h18v14H3z",
    "metrics": "M5.5 20v-6h3v6z M10.5 20V8h3v12z M15.5 20V4h3v16z",
    "model": "M7 7h10v10H7z",
    "effort": "M3.5 18a8.5 8.5 0 0 1 17 0z",
    "treatment": "M7.5 15h9l2.7 4.8a1 1 0 0 1-.9 1.2H5.7a1 1 0 0 1-.9-1.2z",
    "turns": "M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16z",
    "tools": "M14.5 3.6a5 5 0 0 0-1.3 5.1L4 17.9a2.1 2.1 0 0 0 3 3l9.2-9.2a5 5 0 0 0 5.1-1.3 5 5 0 0 0 1.2-5"
    "l-3 3-2.8-.6-.6-2.8 3-3a5 5 0 0 0-4.6 1.6z",
    "subagents": "M12 3.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z M6 15.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z "
    "M18 15.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5z",
    "coverage": "M6 3h8l4 4v14H6z",
    "logs": "M5 3.5h14v17H5z",
    "tokens": "M12 3l9 4.5-9 4.5-9-4.5z",
    "clock": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z",
    "price": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z",
    "grade": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z",
}
TINT = 0.22  # the tint's opacity


def icon(x: float, y: float, name: str, colour: str, size: float = 26) -> str:
    """A node's glyph, its top-left corner at (x, y): an official mark as shipped, else a 3-pixel line."""
    if name in OFFICIAL:
        path, extent, fill = OFFICIAL[name]
        return (
            f'<g transform="translate({x:g} {y:g}) scale({size / extent:g})" fill="{fill}">'
            f'<path d="{path}"/></g>'
        )
    tint = f'<path d="{TINTS[name]}" fill="{colour}" fill-opacity="{TINT}" stroke="none"/>' if name in TINTS else ""
    return (
        f'<g transform="translate({x:g} {y:g}) scale({size / 24:g})" fill="none" stroke="{colour}"'
        f' stroke-width="{3 * 24 / size:.2f}" stroke-linecap="round" stroke-linejoin="round">'
        f'{tint}<path d="{ICONS[name]}"/></g>'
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


def compound(
    x: float, y: float, w: float, h: float, title: str, glyph: str, accent: str, p: dict[str, str]
) -> str:
    """A group drawn behind its member cards: a dashed outline, and its glyph and title as RunResult has."""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="16" fill="{p["edge"]}" fill-opacity="0.18"'
        f' stroke="{p["muted"]}" stroke-width="1.5" stroke-dasharray="5 5"/>'
        f'{icon(x + 16, y + 8, glyph, accent, 22)}'
        f'<text x="{x + 46}" y="{y + 26}" font-family="{FONT}" font-size="18" font-weight="700"'
        f' fill="{p["text"]}">{title}</text>'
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


# The pivot: harness rows, matrix columns, and a RunResult cell where each pair meets.
# Every gap a wire crosses is GAP wide, so its moving token is seen between the nodes.
GAP = 72
LEFT, MIDDLE, RIGHT = 20, 292, 764  # the x of each column: suite and harness, matrix and RunResult, findings
TOP, PIVOT = 210, 482  # the y of each row: suite and matrix, then harness, RunResult and findings
# The matrix's axes, each a column whose centre the RunResult cells beneath it share.
AXES = (("Model", "eval", "model"), ("Effort", "fail", "effort"), ("Treatment", "treatment", "treatment"))
COLUMNS = (MIDDLE + 74, MIDDLE + 200, MIDDLE + 326)
ROWS = (PIVOT + 100, PIVOT + 230, PIVOT + 360)  # the centre of each harness row, shared by the row tile and the cells
# The findings each sample is graded and measured by, three by three (model/metrics.py).
FINDINGS = (
    ("Grade", "pass", "grade"),
    ("Turns", "kiro", "turns"),
    ("Cost", "codex", "price"),
    ("Tokens", "kiro", "tokens"),
    ("Wall clock", "claude", "clock"),
    ("Tool calls", "eval", "tools"),
    ("Subagents", "claude", "subagents"),
    ("Skill coverage", "pass", "coverage"),
    ("Session logs", "codex", "logs"),
)


# One cycle of the subdivision, in seconds: each axis's token lands in turn and splits every cell finer.
CYCLE = 8.0
LANDINGS = (1.2, 2.7, 4.2)  # when the model, effort and treatment tokens land, in seconds into the cycle
TRAVEL = 0.8  # how long each of those tokens takes to cross its gap
SPLITS = (2, 4, 16)  # the sub-cells after each landing: halves, quarters, sixteenths
ROW_LAG = 0.12  # each harness row splits this much after the one above, so the split ripples down
HOLD_UNTIL, RESET_AT = 0.9, 0.95  # the share of the cycle the finest split holds until, then fades by
CELL, SEAM = 96, 3  # a RunResult cell's side, and the gap between its sub-cells


def landing(path_id: str, colour: str, lands: float) -> str:
    """An axis's token: it waits, crosses its gap once per cycle, lands at ``lands`` and vanishes."""
    start, end = (lands - TRAVEL) / CYCLE, lands / CYCLE
    return (
        f'<circle class="flow" r="5.5" fill="{colour}" opacity="0">'
        f'<animateMotion dur="{CYCLE:g}s" repeatCount="indefinite" keyPoints="0;0;1;1"'
        f' keyTimes="0;{start:.4f};{end:.4f};1" calcMode="linear"><mpath href="#{path_id}"/></animateMotion>'
        f'<animate attributeName="opacity" dur="{CYCLE:g}s" repeatCount="indefinite" values="0;0;1;1;0;0"'
        f' keyTimes="0;{start:.4f};{start + 0.005:.4f};{end:.4f};{end + 0.005:.4f};1"/></circle>'
    )


def shade(row: int, col: int, level: int, index: int) -> float:
    """A sub-cell's opacity, fixed but uneven, so neighbouring sub-cells read as different shades."""
    return 0.4 + 0.6 * (((index * 37 + col * 11 + row * 7 + level * 5) % 10) / 9)


def subdivided(x: float, y: float, colour: str, card: str, row: int, col: int) -> str:
    """One RunResult cell: whole at first, then split finer at each axis's landing, rippling down the rows."""
    layers = [f'<rect x="{x:g}" y="{y:g}" width="{CELL}" height="{CELL}" rx="10" fill="{colour}"/>']
    for level, parts in enumerate(SPLITS):
        across = 2 if parts == 2 else int(parts**0.5)
        down = parts // across
        width, height = (CELL - (across - 1) * SEAM) / across, (CELL - (down - 1) * SEAM) / down
        rects = "".join(
            f'<rect x="{x + (i % across) * (width + SEAM):.1f}" y="{y + (i // across) * (height + SEAM):.1f}"'
            f' width="{width:.1f}" height="{height:.1f}" rx="{max(2, 8 - 2 * level)}" fill="{colour}"'
            f' fill-opacity="{shade(row, col, level, i):.2f}"/>'
            for i in range(parts)
        )
        layers.append(
            f'<g class="split split-{level}" style="animation-delay:{row * ROW_LAG:.2f}s">'
            f'<rect x="{x:g}" y="{y:g}" width="{CELL}" height="{CELL}" rx="10" fill="{card}"/>{rects}</g>'
        )
    return "".join(layers)


def split_keyframes() -> str:
    """Each split level appears at its axis's landing, holds, then fades so the cycle can begin again."""
    frames = []
    for level, lands in enumerate(LANDINGS):
        at = 100 * lands / CYCLE
        frames.append(
            f"@keyframes split-{level} {{ 0%, {at:.1f}% {{ opacity: 0; }} {at + 1.5:.1f}%, {100 * HOLD_UNTIL:g}%"
            f" {{ opacity: 1; }} {100 * RESET_AT:g}%, 100% {{ opacity: 0; }} }}\n"
            f"  .split-{level} {{ opacity: 0; animation: split-{level} {CYCLE:g}s linear infinite both; }}"
        )
    return "\n  ".join(frames)


def wire(pid: str, d: str, p: dict[str, str]) -> str:
    return (
        f'<path id="{pid}" d="{d}" fill="none" stroke="{p["wire"]}" stroke-width="2" stroke-dasharray="6 6"'
        ' class="wire"/>'
    )


def architecture(scheme: str) -> str:
    """One eval as a pivot of harness rows and matrix columns, inside an outer agent's hill-climbing loop."""
    p = PALETTES[scheme]
    lanes = (("claude", "claude"), ("codex", "codex"), ("kiro", "kiro"))
    agent_x = RIGHT + 210 - 116  # the agent sits over the findings, so the loop rises straight up
    wires = {
        "w-sweep": f"M{agent_x} 90 H{LEFT + 114} C{LEFT + 106} 90 {LEFT + 100} 96 {LEFT + 100} 104 V{TOP}",
        "w-findings": f"M{RIGHT + 210} {PIVOT} V160",
        "w-columns": f"M{LEFT + 200} {TOP + 100} H{MIDDLE}",
        "w-rows": f"M{LEFT + 100} {TOP + 200} V{PIVOT}",
        "w-results": f"M{MIDDLE + 400} {ROWS[1]} H{RIGHT}",
    }
    for col, x in enumerate(COLUMNS):
        wires[f"w-col-{col}"] = f"M{x} {TOP + 190} V{PIVOT}"
    for (_name, key), y in zip(lanes, ROWS, strict=True):
        wires[f"w-row-{key}"] = f"M{LEFT + 184} {y} H{MIDDLE}"
    paths = "".join(wire(pid, d, p) for pid, d in wires.items())

    harnesses = "".join(
        tile(LEFT + 16, y - 58, 168, 116, name, [], p, p[key], key)
        for (name, key), y in zip(lanes, ROWS, strict=True)
    )
    axes = "".join(
        tile(x - 58, TOP + 40, 116, 150, label, [], p, p[key], glyph, title_size=16)
        for (label, key, glyph), x in zip(AXES, COLUMNS, strict=True)
    )
    # A RunResult cell where every harness row meets every matrix column, split finer by each axis in turn.
    cells = "".join(
        subdivided(x - CELL / 2, y - CELL / 2, p[key], p["card"], row, col)
        for row, ((_name, key), y) in enumerate(zip(lanes, ROWS, strict=True))
        for col, x in enumerate(COLUMNS)
    )
    run_result = (
        f'<rect x="{MIDDLE}" y="{PIVOT}" width="400" height="430" rx="12" fill="{p["card"]}" stroke="{p["edge"]}"'
        ' stroke-width="1.5"/>'
        f'<rect x="{MIDDLE}" y="{PIVOT}" width="6" height="430" rx="3" fill="{p["codex"]}"/>'
        f'{icon(MIDDLE + 18, PIVOT + 8, "record", p["codex"], 22)}'
        f'<text x="{MIDDLE + 48}" y="{PIVOT + 26}" font-family="{FONT}" font-size="18" font-weight="700"'
        f' fill="{p["text"]}">RunResult</text>'
    )
    findings = "".join(
        tile(RIGHT + 16 + 132 * (i % 3), PIVOT + 42 + 126 * (i // 3), 124, 118, label, [], p, p[key], glyph,
             title_size=14)
        for i, (label, key, glyph) in enumerate(FINDINGS)
    )
    labels = (
        f'<text x="480" y="82" text-anchor="middle" font-family="{MONO}" font-size="12" fill="{p["muted"]}">'
        "edit the skill, sweep again</text>"
        f'<text x="{RIGHT + 198}" y="330" text-anchor="end" font-family="{MONO}" font-size="12" fill="{p["muted"]}">'
        "metrics across every sample</text>"
    )
    tokens = [
        flow("w-sweep", p["kiro"], 2.6, 3.6),
        flow("w-findings", p["kiro"], 0.8, 2.4),
        flow("w-columns", p["eval"], 0, 1.4),
        flow("w-rows", p["eval"], 0.7, 1.4),
        flow("w-results", p["codex"], 1.2, 1.6),
    ]
    tokens += [
        landing(f"w-col-{col}", p[key], lands)
        for col, ((_label, key, _glyph), lands) in enumerate(zip(AXES, LANDINGS, strict=True))
    ]
    tokens += [flow(f"w-row-{key}", p[key], 0.4 + i * 0.5, 1.5) for i, (_name, key) in enumerate(lanes)]
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 {PIVOT + 450}" role="img">
<title>How XHarnessEval runs one eval across every harness</title>
<desc>An eval suite is pivoted into a table: harness rows (claude, codex and kiro-cli) against matrix
columns (every model, effort and treatment); each axis that lands splits every cell finer, so the
sweep's cells multiply. Each cell where a row meets a column runs that real
agent CLI in a fresh workspace, and its own session log is folded into a RunResult priced at the
rates of the day it ran. Every sample is graded pass, fail or error and measured by turns, cost,
tokens, wall clock, tool calls, subagents, skill coverage and its session log. An outer agent
reads those findings, edits the skill and sweeps again: the hill-climbing loop.</desc>
<style>
  .wire {{ animation: march 1.2s linear infinite; }}
  @keyframes march {{ to {{ stroke-dashoffset: -12; }} }}
  {split_keyframes()}
  @media (prefers-reduced-motion: reduce) {{
    .flow {{ display: none; }}
    .wire, .split {{ animation: none; }}
    .split-{len(SPLITS) - 1} {{ opacity: 1; }}
  }}
</style>
{paths}
{labels}
{tile(agent_x, 20, 232, 140, "Agent", ["hill-climbs the skill"], p, p["kiro"], "agent")}
{tile(LEFT, TOP, 200, 200, "Suite", ["eval_*.py"], p, p["eval"], "suite")}
{compound(MIDDLE, TOP, 400, 200, "Matrix", "matrix", p["fail"], p)}
{axes}
{compound(LEFT, PIVOT, 200, 430, "Harness", "harness", p["kiro"], p)}
{harnesses}
{run_result}
{cells}
{compound(RIGHT, PIVOT, 420, 430, "Session Metrics", "metrics", p["pass"], p)}
{findings}
{"".join(tokens)}
</svg>
"""


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for scheme in PALETTES:
        (out / f"architecture-{scheme}.svg").write_text(architecture(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

"""Draw the documentation site's logo, wordmarks and animated architecture diagram.

Run as ``uv run --no-project docs-site/art.py <out dir>``; ``make site-assets`` writes them to
``docs-site/docs/assets/``, where they are committed, because ``README.md`` shows them on GitHub.
Every colour that differs between the light and dark scheme lives in ``PALETTES`` below, so the
variants cannot drift apart.
The mark's own colours are fixed, because it sits on its own ink tile in both schemes.

The mark is the name: an **X** made of two harness lanes that cross, with a check at the
crossing. XHarness is short for *cross harness*: one eval, crossed with every harness.
"""

from __future__ import annotations

# Standard Library
import sys
from pathlib import Path

FONT = "'Avenir Next', 'Segoe UI', system-ui, -apple-system, sans-serif"
MONO = "'SFMono-Regular', Menlo, Consolas, monospace"

# Each scheme's text and accents clear WCAG AA (4.5:1) on its own card fill.
PALETTES = {
    "light": {
        "card": "#ffffff",
        "edge": "#d8d0e6",
        "text": "#1f1a2b",
        "muted": "#5b5470",
        "claude": "#b5400b",
        "codex": "#0b6b62",
        "kiro": "#6a2fd6",
        "pass": "#15803d",
        "fail": "#a16207",
        "error": "#b91c1c",
        "eval": "#0b6b62",
        "wire": "#9d94b3",
    },
    "dark": {
        "card": "#1a1724",
        "edge": "#3b3452",
        "text": "#ece8f4",
        "muted": "#b0a9c2",
        "claude": "#fb923c",
        "codex": "#2dd4bf",
        "kiro": "#b49afc",
        "pass": "#4ade80",
        "fail": "#fbbf24",
        "error": "#f87171",
        "eval": "#2dd4bf",
        "wire": "#5c5475",
    },
}


def mark(x: float = 0, y: float = 0, size: float = 48, uid: str = "m") -> str:
    """The icon: two lanes crossing as an X on an ink tile, with a check where they meet."""
    s = size / 48
    return f"""<g transform="translate({x} {y}) scale({s:g})">
  <defs>
    <linearGradient id="{uid}-a" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#a78bfa"/><stop offset="1" stop-color="#2dd4bf"/>
    </linearGradient>
    <linearGradient id="{uid}-b" x1="1" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fb923c"/><stop offset="1" stop-color="#f472b6"/>
    </linearGradient>
  </defs>
  <rect x="1" y="1" width="46" height="46" rx="11" fill="#15121f" stroke="#4a4166" stroke-width="1.2"/>
  <path d="M12 12 36 36" stroke="url(#{uid}-a)" stroke-width="7" stroke-linecap="round"/>
  <path d="M36 12 12 36" stroke="#15121f" stroke-width="12" stroke-linecap="round"/>
  <path d="M36 12 12 36" stroke="url(#{uid}-b)" stroke-width="7" stroke-linecap="round"/>
  <circle cx="24" cy="24" r="7.2" fill="#15121f"/>
  <circle cx="24" cy="24" r="5.6" fill="#2dd4bf"/>
  <path d="M21.3 24.2 23.2 26.1 26.9 22.2" fill="none" stroke="#15121f" stroke-width="1.9"
        stroke-linecap="round" stroke-linejoin="round"/>
</g>"""


def logo() -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
<title>XHarnessEval</title>
{mark()}
</svg>
"""


def wordmark(scheme: str) -> str:
    """The icon beside "XHarnessEval": the X carries the mark's colours, Eval the check's."""
    p = PALETTES[scheme]
    x = "#7c3aed" if scheme == "light" else "#b49afc"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 264 48">
<title>XHarnessEval</title>
{mark(uid=f"w{scheme}")}
<text x="58" y="33" font-family="{FONT}" font-size="26" font-weight="700" letter-spacing="-0.4"
      textLength="200" lengthAdjust="spacingAndGlyphs"><tspan fill="{x}">X</tspan><tspan
      fill="{p["text"]}">Harness</tspan><tspan fill="{p["eval"]}">Eval</tspan></text>
</svg>
"""


def card(
    x: float, y: float, w: float, h: float, title: str, lines: list[str], p: dict[str, str], accent: str | None = None
) -> str:
    """A rounded card: a bold title, then muted monospace lines."""
    stripe = accent or p["edge"]
    body = "".join(
        f'<text x="{x + 16}" y="{y + 58 + 21 * i}" font-family="{MONO}" font-size="13" fill="{p["muted"]}">'
        f"{line}</text>"
        for i, line in enumerate(lines)
    )
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{p["card"]}" stroke="{p["edge"]}"'
        ' stroke-width="1.5"/>'
        f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{stripe}"/>'
        f'<text x="{x + 16}" y="{y + 32}" font-family="{FONT}" font-size="19" font-weight="700"'
        f' fill="{p["text"]}">{title}</text>{body}'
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
        card(514, top, 202, 112, name, ["fresh workspace", "its own session log"], p, p[key])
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
Each cell runs a real agent CLI (claude, codex or kiro-cli) in a fresh workspace, and the CLI's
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
{card(24, 200, 194, 120, "Suite", ["eval_*.py", "@evalcase(task, ...)"], p, p["eval"])}
{card(262, 152, 186, 216, "Matrix", [], p, p["kiro"])}
<text x="278" y="208" font-family="{MONO}" font-size="12" fill="{p["muted"]}">harness x model</text>
{"".join(cells)}
<text x="278" y="352" font-family="{MONO}" font-size="12" fill="{p["muted"]}">x effort x treatment</text>
{harnesses}
{card(772, 172, 186, 180, "Fold + price", ["session log", "-> RunResult", "dated price row"], p, p["codex"])}
{card(1002, 96, 176, 120, "Grade", [], p, p["pass"])}
{chips}
{card(1002, 316, 176, 112, "Analyse", ["every sample", "regressions"], p, p["kiro"])}
<text x="1178" y="502" text-anchor="end" font-family="{MONO}" font-size="13" fill="{p["muted"]}">{EVIDENCE}</text>
{"".join(tokens)}
</svg>
"""


EVIDENCE = (
    "evidence kept in .xharness_eval_cache/results/{skill}/{harness}/{model}[--{effort}][+{treatment}]/{run}/{session}/"
)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "logo.svg").write_text(logo(), encoding="utf-8")
    for scheme in PALETTES:
        (out / f"logo-wordmark-{scheme}.svg").write_text(wordmark(scheme), encoding="utf-8")
        (out / f"architecture-{scheme}.svg").write_text(architecture(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

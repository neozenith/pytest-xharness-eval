"""Draw the documentation site's logo and its light and dark wordmarks.

Run as ``uv run --no-project docs-site/art/logo.py <out dir>``; ``make site-logo`` writes
``logo.svg`` and ``logo-wordmark-{light,dark}.svg`` to ``docs-site/docs/assets/``, where they are
committed, because ``README.md`` shows them on GitHub.

The mark is the name: an **X** of two test tubes crossed at right angles, with a check where
they meet. XHarness is short for *cross harness*: one eval, crossed with every harness, as an
experiment is. The mark's own colours are fixed, because it sits on its own ink tile in both
schemes.
"""

from __future__ import annotations

# Standard Library
import sys
from pathlib import Path

# Our Libraries
from palette import FONT, PALETTES


GLASS = "M20 8h8v28a4 4 0 0 1-8 0z"


def tube(angle: int, liquid: str) -> str:
    """One test tube, its midpoint on the tile centre, rotated, its lower half full of liquid.

    An ink outline under the glass parts it from the tube it crosses.
    """
    return f"""<g transform="rotate({angle} 24 24)">
    <path d="{GLASS}" fill="#15121f" stroke="#15121f" stroke-width="5" stroke-linejoin="round"/>
    <path d="M20 23h8v13a4 4 0 0 1-8 0z" fill="{liquid}"/>
    <path d="{GLASS}" fill="none" stroke="#ece8f4" stroke-opacity="0.85" stroke-width="2.2"
          stroke-linejoin="round"/>
    <path d="M18.6 8h10.8" stroke="#ece8f4" stroke-opacity="0.85" stroke-width="2.2"
          stroke-linecap="round"/>
  </g>"""


def mark(x: float = 0, y: float = 0, size: float = 48) -> str:
    """The icon: two test tubes crossed at right angles on an ink tile, a check where they meet."""
    s = size / 48
    return f"""<g transform="translate({x} {y}) scale({s:g})">
  <rect x="1" y="1" width="46" height="46" rx="11" fill="#15121f" stroke="#4a4166" stroke-width="1.2"/>
  {tube(-45, "#f472b6")}
  {tube(45, "#a78bfa")}
  <circle cx="24" cy="24" r="8.2" fill="#15121f"/>
  <circle cx="24" cy="24" r="6.4" fill="#2dd4bf"/>
  <path d="M20.91 24.23 23.09 26.4 27.31 21.94" fill="none" stroke="#15121f" stroke-width="2.17"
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
{mark()}
<text x="58" y="33" font-family="{FONT}" font-size="26" font-weight="700" letter-spacing="-0.4"
      textLength="200" lengthAdjust="spacingAndGlyphs"><tspan fill="{x}">X</tspan><tspan
      fill="{p["text"]}">Harness</tspan><tspan fill="{p["eval"]}">Eval</tspan></text>
</svg>
"""


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "logo.svg").write_text(logo(), encoding="utf-8")
    for scheme in PALETTES:
        (out / f"logo-wordmark-{scheme}.svg").write_text(wordmark(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

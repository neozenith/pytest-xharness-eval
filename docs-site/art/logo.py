"""Draw the documentation site's logo and its light and dark wordmarks.

Run as ``uv run --no-project docs-site/art/logo.py <out dir>``; ``make site-logo`` writes
``logo.svg`` and ``logo-wordmark-{light,dark}.svg`` to ``docs-site/docs/assets/``, where they are
committed, because ``README.md`` shows them on GitHub.

The mark is the name: an **X** made of two harness lanes that cross, with a check at the
crossing. XHarness is short for *cross harness*: one eval, crossed with every harness.
The mark's own colours are fixed, because it sits on its own ink tile in both schemes.
"""

from __future__ import annotations

# Standard Library
import sys
from pathlib import Path

# Our Libraries
from palette import FONT, PALETTES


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


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "logo.svg").write_text(logo(), encoding="utf-8")
    for scheme in PALETTES:
        (out / f"logo-wordmark-{scheme}.svg").write_text(wordmark(scheme), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

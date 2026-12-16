"""The colours and fonts the logo and the architecture diagram share, so the two cannot drift apart.

Every colour that differs between the light and dark scheme lives in ``PALETTES``; the site's
own theme (``docs-site/docs/assets/site.css``) uses the same values.
"""

from __future__ import annotations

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
        "treatment": "#be185d",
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
        "treatment": "#f472b6",
        "eval": "#2dd4bf",
        "wire": "#5c5475",
    },
}

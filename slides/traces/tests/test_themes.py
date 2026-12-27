"""Colour themes (deck/css/theme.css, deck/js/theme.js): every theme is complete and its text is readable."""
import re
from pathlib import Path

import pytest

DECK = Path(__file__).resolve().parents[2] / "deck"
CSS = re.sub(r"/\*.*?\*/", "", (DECK / "css" / "theme.css").read_text(), flags=re.S)
JS = (DECK / "js" / "theme.js").read_text()


def palettes():
    out = {}
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", CSS):
        colours = dict(re.findall(r"--([\w-]+):\s*(#[0-9a-f]{6})", body))
        for sel in (s.strip() for s in selectors.split(",")):
            m = re.fullmatch(r':root|\[data-theme="(\w+)"\]', sel)
            if m:
                out.setdefault(m.group(1) or "light", {}).update(colours)
    out = {k: ({"on-color": out["light"]["on-color"]} | v) for k, v in out.items()}
    return out


P = palettes()


def contrast(a, b):                             # WCAG 2 contrast ratio
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_css_and_js_have_the_same_themes():
    light, dark = (re.findall(r'"(\w+)"', re.search(rf"{k} = \[(.*?)\]", JS).group(1)) for k in ("LIGHT", "DARK"))
    assert set(light + dark) == set(P) and light[0] == "light"
    bg = lambda t: contrast(P[t]["bg"], "#000000")
    assert all(bg(t) > 10 for t in light) and all(bg(t) < 2 for t in dark)


@pytest.mark.parametrize("theme", P)
def test_theme_is_complete_and_readable(theme):
    p = P[theme]
    assert {k for k in P["light"] if k not in ("on-color",)} <= set(p)
    for text in ("ink", "ink-2", "accent-ink", "derived-ink", "side-b-ink"):
        assert contrast(p[text], p["bg"]) >= 4.5 and contrast(p[text], p["surface"]) >= 4.5, text
    for hue in ("accent", "derived", "side-b"):
        assert contrast(p["ink"], p[f"{hue}-soft"]) >= 7 and contrast(p[f"{hue}-ink"], p[f"{hue}-soft"]) >= 4.5, hue
        assert contrast(p[hue], p["bg"]) >= 3 and contrast(p["on-color"], p[hue]) >= 3, hue      # shapes, and large text on them

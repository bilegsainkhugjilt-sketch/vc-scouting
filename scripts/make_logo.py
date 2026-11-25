"""Build every logo file from the Geist font (D39). Run after changing colours or spacing:

    .venv\\Scripts\\python.exe scripts\\make_logo.py

Two logos, one source:
  - the wordmark "scoured." (the full stop in blue): headers, CV, slides
  - the "s." mark (white s, blue square full stop, on a black rounded tile): browser tabs, avatars,
    and the clickable logo in the app's top bar

The letter shapes are read from the font file itself (Geist, SIL Open Font License, which allows
logos), at weight 500 like the site, and written as vector paths. So the files look identical on
every computer, with or without the font installed. Needs fonttools + brotli (dev only).
"""
from pathlib import Path
import shutil
import tempfile

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "app" / "static" / "fonts" / "Geist-Variable.woff2"
OUT = ROOT / "brand"
INK, PAPER, BLUE = "#0E0E0E", "#FFFFFF", "#2E6BFF"
WEIGHT = 500
TRACKING = -0.04          # letter spacing, in em (the site uses -0.03 to -0.075)
TILE, RADIUS = 1000, 220  # the s-mark tile, in its own units
INK_HEIGHT = 0.50         # the "s." ink fills about half the tile's height


def load_font() -> TTFont:
    font = TTFont(FONT)
    return instantiateVariableFont(font, {"wght": WEIGHT})


def glyph(font: TTFont, char: str) -> tuple[str, tuple, int]:
    """(SVG path in font units, y pointing up), ink bounds, advance width."""
    gs = font.getGlyphSet()
    name = font.getBestCmap()[ord(char)]
    pen, bounds = SVGPathPen(gs), BoundsPen(gs)
    gs[name].draw(pen)
    gs[name].draw(bounds)
    return pen.getCommands(), bounds.bounds, font["hmtx"][name][0]


def set_text(font: TTFont, text: str) -> list[dict]:
    """Lay out characters left to right on the baseline (pen positions in font units)."""
    em = font["head"].unitsPerEm
    x, out = 0.0, []
    for ch in text:
        d, b, adv = glyph(font, ch)
        out.append(dict(ch=ch, d=d, b=b, x=x))
        x += adv + TRACKING * em
    return out


def ink_box(chars: list[dict]) -> tuple[float, float, float, float]:
    xs = [c["x"] + c["b"][0] for c in chars] + [c["x"] + c["b"][2] for c in chars]
    ys = [c["b"][1] for c in chars] + [c["b"][3] for c in chars]
    return min(xs), min(ys), max(xs), max(ys)


def mark_layout(font: TTFont) -> tuple[list[dict], float, float, float]:
    """'s.' centred in the tile: returns the characters, scale, and the origin (tile units)."""
    chars = set_text(font, "s.")
    x0, y0, x1, y1 = ink_box(chars)
    scale = TILE * INK_HEIGHT / (y1 - y0)
    ox = (TILE - (x1 - x0) * scale) / 2 - x0 * scale
    baseline = (TILE + (y1 - y0) * scale) / 2 + y0 * scale  # y of the baseline, y pointing down
    return chars, scale, ox, baseline


def svg_paths(chars: list[dict], scale: float, ox: float, baseline: float, fills: dict) -> str:
    return "".join(
        f'<path d="{c["d"]}" transform="translate({ox + c["x"] * scale:.2f} {baseline:.2f}) '
        f'scale({scale:.5f} {-scale:.5f})" {fills["dot" if c["ch"] == "." else "ink"]}/>'
        for c in chars)


def s_mark_svg(font: TTFont, tile: str, ink: str, themed: bool = False) -> str:
    """themed=True: colours come from CSS variables, so the app can flip them for dark mode."""
    chars, scale, ox, baseline = mark_layout(font)
    if themed:
        fills = {"tile": 'style="fill:var(--mark-tile)"', "ink": 'style="fill:var(--mark-ink)"',
                 "dot": f'fill="{BLUE}"'}
    else:
        fills = {"tile": f'fill="{tile}"', "ink": f'fill="{ink}"', "dot": f'fill="{BLUE}"'}
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {TILE} {TILE}" role="img" aria-label="scoured.">'
            f'<rect width="{TILE}" height="{TILE}" rx="{RADIUS}" {fills["tile"]}/>'
            f'{svg_paths(chars, scale, ox, baseline, fills)}</svg>')


def wordmark_svg(font: TTFont, ink: str) -> str:
    chars = set_text(font, "scoured.")
    x0, y0, x1, y1 = ink_box(chars)
    pad = 40
    w, h = x1 - x0 + 2 * pad, y1 - y0 + 2 * pad
    fills = {"ink": f'fill="{ink}"', "dot": f'fill="{BLUE}"'}
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" role="img" aria-label="scoured.">'
            f'{svg_paths(chars, 1.0, pad - x0, pad + y1, fills)}</svg>')


def s_mark_png(font: TTFont, size: int, tile: str = INK, ink: str = PAPER) -> Image.Image:
    """Raster version for favicons and avatars: drawn 4x larger, then scaled down for smooth edges."""
    big = size * 4
    p = big / TILE
    chars, scale, ox, baseline = mark_layout(font)
    with tempfile.TemporaryDirectory() as tmp:
        ttf = Path(tmp) / "geist-500.ttf"
        font.flavor = None
        font.save(ttf)
        face = ImageFont.truetype(str(ttf), round(font["head"].unitsPerEm * scale * p))
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([0, 0, big - 1, big - 1], radius=RADIUS * p, fill=tile)
        for c in chars:
            draw.text(((ox + c["x"] * scale) * p, baseline * p), c["ch"], font=face, anchor="ls",
                      fill=BLUE if c["ch"] == "." else ink)
    return img.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    font = load_font()
    files = {
        "s-mark.svg": s_mark_svg(font, INK, PAPER),             # black tile: the default icon
        "s-mark-light.svg": s_mark_svg(font, PAPER, INK),       # white tile, for dark backgrounds
        "s-mark-themed.svg": s_mark_svg(font, "", "", themed=True),  # the app's top bar
        "wordmark-black.svg": wordmark_svg(font, INK),          # on light backgrounds
        "wordmark-white.svg": wordmark_svg(font, PAPER),        # on dark backgrounds
    }
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
    s_mark_png(font, 512).save(OUT / "s-mark-512.png")          # LinkedIn / GitHub avatar
    s_mark_png(font, 180).save(OUT / "apple-touch-icon.png")    # phone home screen
    s_mark_png(font, 64).save(OUT / "favicon-64.png")           # the app's browser tab
    s_mark_png(font, 256).save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])

    # the app serves its copies from app/static/brand/; the landing page copies its own when it is built
    static = ROOT / "app" / "static" / "brand"
    static.mkdir(parents=True, exist_ok=True)
    for name in ("favicon-64.png", "s-mark-themed.svg"):
        shutil.copy2(OUT / name, static / name)
    print(f"Wrote {len(files) + 4} logo files to {OUT}; copies in app/static/brand/. "
          f"Rebuild the landing page to update its icons.")


if __name__ == "__main__":
    main()

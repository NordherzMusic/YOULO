"""Erzeugt die YOULO-Icons und das Logo-PNG aus dem Marken-Emblem (PIL).

Die SVGs unter static/assets und static/icons bleiben die scharfe Quelle.
Aufruf: python scripts/make_logo_assets.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
ICONS = STATIC / "icons"
ASSETS = STATIC / "assets"

FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_CLAIM = r"C:\Windows\Fonts\seguisb.ttf"

BG_TOP = (29, 18, 56)      # #1D1238
BG_BOTTOM = (14, 8, 28)    # #0E081C
VIOLET = (166, 91, 255)    # #A65BFF
MINT = (29, 233, 182)      # #1DE9B6
DARK = (21, 13, 41)        # #150D29
SPARK = (214, 255, 244)
WORD = (246, 240, 255)


def _round_line(draw: ImageDraw.ImageDraw, points: list[tuple[float, float]], width: int, fill) -> None:
    r = width / 2
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        draw.line([(x1, y1), (x2, y2)], fill=fill, width=width)
    for x, y in points:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _star(cx: float, cy: float, outer: float, inner: float) -> list[tuple[float, float]]:
    pts = []
    for i in range(8):
        angle = -math.pi / 2 + i * math.pi / 4
        radius = outer if i % 2 == 0 else inner
        pts.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius))
    return pts


def draw_mark(size: int, rounded: bool = True) -> Image.Image:
    """Zeichnet das Y-O-Emblem mit Stern-Funken als RGBA-Bild."""
    work = max(size * 4, 512)
    k = work / 128.0

    # Hintergrund als weicher Violett-Dunkel-Verlauf
    bg = Image.new("RGBA", (work, work), (0, 0, 0, 0))
    px = bg.load()
    for y in range(work):
        t = y / max(work - 1, 1)
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3)) + (255,)
        for x in range(work):
            px[x, y] = color

    mask = Image.new("L", (work, work), 0)
    md = ImageDraw.Draw(mask)
    if rounded:
        md.rounded_rectangle([0, 0, work - 1, work - 1], radius=int(30 * k), fill=255)
    else:
        md.rectangle([0, 0, work - 1, work - 1], fill=255)
    canvas = Image.new("RGBA", (work, work), (0, 0, 0, 0))
    canvas.paste(bg, (0, 0), mask)

    d = ImageDraw.Draw(canvas)
    # O: violetter Ring
    cx, cy, radius, stroke = 62 * k, 72 * k, 33 * k, 12 * k
    d.ellipse([cx - radius - stroke / 2, cy - radius - stroke / 2,
               cx + radius + stroke / 2, cy + radius + stroke / 2],
              outline=VIOLET, width=int(round(stroke)))
    # Y: MINT ueber dem Ring, mit dunkler Trennlinie fuer den verschlungenen Look
    arms = [(32 * k, 36 * k), (62 * k, 69 * k), (92 * k, 36 * k)]
    stem = [(62 * k, 69 * k), (62 * k, 103 * k)]
    for width, color in ((22 * k, DARK), (12 * k, MINT)):
        _round_line(d, arms, int(round(width)), color)
        _round_line(d, stem, int(round(width)), color)
    # Stern-Funken oben rechts
    d.polygon(_star(101 * k, 25 * k, 13 * k, 3.4 * k), fill=SPARK)
    dot = 2.6 * k
    d.ellipse([112 * k - dot, 38 * k - dot, 112 * k + dot, 38 * k + dot], fill=MINT)

    return canvas.resize((size, size), Image.LANCZOS)


def draw_logo(width: int = 1320, height: int = 280) -> Image.Image:
    """Erstellt das horizontale Logo: Emblem + YOULO + Claim."""
    work_h = height * 2
    work_w = width * 2
    scale = work_h / 140.0  # Komposition ist auf 140 Hoehe ausgelegt

    canvas = Image.new("RGBA", (work_w, work_h), (0, 0, 0, 0))
    mark_size = int(132 * scale)
    mark = draw_mark(mark_size, rounded=True)
    canvas.alpha_composite(mark, (int(2 * scale), int(4 * scale)))

    d = ImageDraw.Draw(canvas)
    font_word = ImageFont.truetype(FONT_BOLD, int(64 * scale))
    font_claim = ImageFont.truetype(FONT_CLAIM, int(17 * scale))

    x = int(152 * scale)
    baseline = int(76 * scale)
    letter_gap = int(9 * scale)
    for ch in "YOULO":
        d.text((x, baseline), ch, font=font_word, fill=WORD, anchor="ls")
        x += d.textlength(ch, font=font_word) + letter_gap

    x = int(155 * scale)
    y_claim = int(114 * scale)
    claim = "Deine Bühne. Deine Welt. Sei du selbst."
    spacing = 0.8 * scale
    for ch in claim:
        d.text((x, y_claim), ch, font=font_claim, fill=MINT, anchor="ls")
        x += d.textlength(ch, font=font_claim) + spacing

    return canvas.resize((width, height), Image.LANCZOS)


def main() -> None:
    ICONS.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(parents=True, exist_ok=True)

    icon_512 = draw_mark(512, rounded=False)
    icon_512.save(ICONS / "icon-512.png")
    icon_512.resize((192, 192), Image.LANCZOS).save(ICONS / "icon-192.png")
    icon_512.resize((180, 180), Image.LANCZOS).save(ICONS / "apple-touch-icon.png")
    fav = icon_512.resize((64, 64), Image.LANCZOS)
    fav.save(ICONS / "favicon-64.png")
    fav.save(ICONS / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64)])

    logo = draw_logo(1320, 280)
    logo.save(ASSETS / "youlo-logo.png")

    for name in ("icon-192.png", "icon-512.png", "apple-touch-icon.png", "favicon.ico", "favicon-64.png"):
        print("OK", ICONS / name, (ICONS / name).stat().st_size, "Bytes")
    print("OK", ASSETS / "youlo-logo.png", (ASSETS / "youlo-logo.png").stat().st_size, "Bytes")


if __name__ == "__main__":
    sys.exit(main())

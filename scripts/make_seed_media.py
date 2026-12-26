"""Erzeugt Seed-Medien fuer YOULO: Avatare, PWA-Icons und drei 9:16-Beispielvideos.

Braucht: Pillow und imageio-ffmpeg (siehe requirements-dev.txt).
Aufruf: python scripts/make_seed_media.py
Die fertigen Dateien liegen in seed_assets/ (Videos, Avatare) und static/icons/.
"""
from __future__ import annotations

import math
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import imageio_ffmpeg  # noqa: E402

ASSETS = ROOT / "seed_assets"
AVATARS = ASSETS / "avatars"
VIDEOS = ASSETS / "videos"
ICONS = ROOT / "static" / "icons"

W, H = 540, 960
FPS = 24
SECONDS = 3.5
NIGHT = (15, 35, 48)
EMERALD = (27, 127, 110)
WHITE = (255, 255, 255)


def ensure_dirs() -> None:
    for folder in (AVATARS, VIDEOS, ICONS):
        folder.mkdir(parents=True, exist_ok=True)


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\bahnschrift.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def lerp(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))  # type: ignore[return-value]


def gradient(size: tuple[int, int], top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    w, h = size
    img = Image.new("RGB", size)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        draw.line([(0, y), (w, y)], fill=lerp(top, bottom, y / max(1, h - 1)))
    return img


def make_icon(size: int) -> None:
    scale = 4
    s = size * scale
    img = gradient((s, s), NIGHT, (10, 60, 68))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.23), fill=255)
    img.putalpha(mask)
    draw = ImageDraw.Draw(img)
    # grosser smaragdgruener Ring
    r = int(s * 0.33)
    cx, cy = s // 2, s // 2
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=EMERALD, width=int(s * 0.055))
    # weisses Y
    f = font(int(s * 0.42))
    draw.text((cx, cy - int(s * 0.01)), "Y", font=f, fill=WHITE, anchor="mm")
    # kleiner Punkt
    dot = int(s * 0.045)
    draw.ellipse([cx + int(s * 0.27) - dot, cy + int(s * 0.27) - dot, cx + int(s * 0.27) + dot, cy + int(s * 0.27) + dot], fill=EMERALD)
    img = img.resize((size, size), Image.LANCZOS)
    img.save(ICONS / f"icon-{size}.png")

    # Apple Touch Icon (ohne Transparenz, gleiches Motiv)
    if size == 512:
        bg = Image.new("RGB", (size, size), NIGHT)
        bg.paste(img, (0, 0), img)
        bg.save(ICONS / "apple-touch-icon.png")


def make_avatar(name: str, initials: str, c1: tuple[int, int, int], c2: tuple[int, int, int]) -> None:
    size = 512
    img = gradient((size, size), c1, c2)
    draw = ImageDraw.Draw(img)
    # weiche Kreise
    overlay = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.ellipse([-120, -80, 240, 280], fill=(255, 255, 255, 28))
    od.ellipse([260, 300, 680, 720], fill=(255, 255, 255, 22))
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(img)
    draw.text((size // 2, size // 2), initials, font=font(190), fill=WHITE, anchor="mm")
    img.save(AVATARS / f"{name}.png")


def render_video(filename: str, theme: tuple[tuple[int, int, int], tuple[int, int, int]], kicker: str, title: str, subtitle: str, author: str) -> None:
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    out = VIDEOS / filename
    cmd = [
        ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(out),
    ]
    top, bottom = theme
    base = gradient((W, H), top, bottom).convert("RGBA")
    f_kicker = font(24)
    f_title = font(58)
    f_sub = font(26, bold=False)
    f_author = font(26)
    f_small = font(20, bold=False)
    frames = int(FPS * SECONDS)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for i in range(frames):
        t = i / max(1, frames - 1)
        frame = base.copy()
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        # wandernde, weiche Farbkreise
        for k, (cx0, cy0, rad, col, amp) in enumerate(
            (
                (110, 180, 210, (255, 255, 255, 26), 40),
                (450, 620, 260, (255, 255, 255, 20), 55),
                (140, 820, 170, (255, 255, 255, 16), 30),
            )
        ):
            cx = cx0 + math.sin((t + k * 0.25) * math.pi * 2) * amp
            cy = cy0 + math.cos((t + k * 0.15) * math.pi * 2) * amp * 0.6
            od.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=col)
        # grosser Ring als Markenzeichen
        ring_r = int(150 + 16 * math.sin(t * math.pi * 2))
        od.ellipse([W // 2 - ring_r, 160 - ring_r, W // 2 + ring_r, 160 + ring_r], outline=(255, 255, 255, 70), width=3)
        frame = Image.alpha_composite(frame, overlay).convert("RGB")
        draw = ImageDraw.Draw(frame)
        # Kicker
        draw.text((W // 2, 292), kicker.upper(), font=f_kicker, fill=(255, 255, 255), anchor="mm")
        draw.line([(W // 2 - 36, 320), (W // 2 + 36, 320)], fill=EMERALD, width=4)
        # Titel (mehrzeilig, falls noetig)
        words = title.split()
        lines: list[str] = []
        current = ""
        for word in words:
            test = (current + " " + word).strip()
            if draw.textlength(test, font=f_title) <= W - 90:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        y = 400
        for line in lines[:3]:
            draw.text((W // 2, y), line, font=f_title, fill=WHITE, anchor="mm")
            y += 68
        # Untertitel
        sub_y = max(y + 26, 560)
        sub_words = subtitle.split()
        sub_lines: list[str] = []
        current = ""
        for word in sub_words:
            test = (current + " " + word).strip()
            if draw.textlength(test, font=f_sub) <= W - 100:
                current = test
            else:
                if current:
                    sub_lines.append(current)
                current = word
        if current:
            sub_lines.append(current)
        for line in sub_lines[:3]:
            draw.text((W // 2, sub_y), line, font=f_sub, fill=(238, 246, 248), anchor="mm")
            sub_y += 36
        # Autor + Beta-Hinweis
        draw.rounded_rectangle([40, H - 132, 400, H - 80], radius=26, fill=(255, 255, 255))
        draw.text((64, H - 106), f"@{author}", font=f_author, fill=NIGHT, anchor="lm")
        draw.text((W // 2, H - 44), "YOULO · Geschlossene Beta · Beispielvideo", font=f_small, fill=(240, 248, 250), anchor="mm")
        # Fortschrittslinie
        draw.rectangle([0, H - 6, int(W * t), H], fill=(255, 255, 255))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg fehlgeschlagen fuer {filename} (Exit {rc})")
    print(f"Video erzeugt: {out.name} ({out.stat().st_size // 1024} KB)")


def main() -> None:
    ensure_dirs()
    make_icon(192)
    make_icon(512)
    make_avatar("admin", "YA", NIGHT, (22, 78, 96))
    make_avatar("mara", "MK", (94, 54, 156), (214, 92, 160))
    make_avatar("jonas", "JT", (18, 104, 132), (29, 150, 142))
    make_avatar("lina", "LL", (224, 105, 58), (238, 166, 72))
    render_video(
        "mara-1.mp4", ((92, 52, 150), (208, 84, 152)),
        "Akustik-Session", "Hallo YOULO!", "Nach drei Jahren Stille endlich wieder Musik. Wie fuehlt sich eure Stimme heute an?",
        "MaraKlang",
    )
    render_video(
        "jonas-1.mp4", ((14, 74, 104), (24, 132, 122)),
        "Studio-Tagebuch", "Riff in 60 Sekunden", "Hinter den Kulissen: So entsteht ein Gitarren-Riff. Fragt mich alles!",
        "JonasTon",
    )
    render_video(
        "lina-1.mp4", ((186, 76, 46), (234, 152, 70)),
        "Erster Songtext", "Roh & ungeschliffen", "Mein erster Songtext. Seid ehrlich, aber freundlich.",
        "LinaLicht",
    )
    print("Seed-Medien fertig.")


if __name__ == "__main__":
    main()

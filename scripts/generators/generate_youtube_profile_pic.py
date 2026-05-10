#!/usr/bin/env python3
"""Generate the YouTube profile picture — solid colour circle + channel name.

Pattern observed on SimpleMindMap and KnowSense reference channels: PP is
just the channel name written in the same font as the banner, on a solid
brand-colour circle. No icon. Two lines so the layout stays balanced inside
the circular crop (YouTube renders 800x800 → ~98 px round in the channel
header, so legibility matters).

Usage::

    python scripts/generators/generate_youtube_profile_pic.py \\
        --variant v1_doodle_minimal --bg "#FF6A00" --fg "#FFFFFF" \\
        --text "Petit malin"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = "microlearning_youtube"
PREVIEW = ROOT / "projects" / PROJECT / "youtube_preview"
FONTS_DIR = PREVIEW / "_shared" / "fonts"

SIZE = 800


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _fit_two_lines(draw: ImageDraw.ImageDraw, lines: list[str], font_path: Path,
                   max_w: int, max_h: int) -> tuple[ImageFont.FreeTypeFont, int]:
    """Pick the largest font size where both lines fit in (max_w, max_h)."""
    lo, hi = 30, 400
    best_size = lo
    best_font = ImageFont.truetype(str(font_path), lo)
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        widths = [f.getbbox(line)[2] - f.getbbox(line)[0] for line in lines]
        line_h = max(f.getbbox(line)[3] - f.getbbox(line)[1] for line in lines)
        total_h = line_h * len(lines) + int(line_h * 0.15) * (len(lines) - 1)
        if max(widths) <= max_w and total_h <= max_h:
            best_size, best_font = mid, f
            lo = mid + 1
        else:
            hi = mid - 1
    return best_font, best_size


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--variant", default="v1_doodle_minimal")
    p.add_argument("--bg", default="#FF6A00")
    p.add_argument("--fg", default="#FFFFFF")
    p.add_argument("--text", default="Petit malin")
    p.add_argument("--font", default="Poppins-Bold.ttf",
                   help="Font filename under youtube_preview/_shared/fonts/")
    args = p.parse_args()

    bg, fg = _hex(args.bg), _hex(args.fg)
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Solid colour circle filling the whole image
    draw.ellipse((0, 0, SIZE - 1, SIZE - 1), fill=bg + (255,))

    font_path = FONTS_DIR / args.font
    if not font_path.exists():
        sys.exit(f"Font not found: {font_path}")

    # Split text on space → 2 lines (e.g. "Petit malin" → ["Petit", "malin"])
    parts = args.text.split(" ", 1)
    if len(parts) == 1:
        lines = parts
    else:
        lines = parts

    # The visible text area inside the circle (account for padding)
    # Inscribed square of a circle has side = diameter / √2 ≈ 0.707 * diameter
    inscribed = int(SIZE / 1.414)
    pad = int(SIZE * 0.05)
    max_w = inscribed - 2 * pad
    max_h = inscribed - 2 * pad

    font, size = _fit_two_lines(draw, lines, font_path, max_w, max_h)
    line_h = max(font.getbbox(line)[3] - font.getbbox(line)[1] for line in lines)
    line_gap = int(line_h * 0.15)
    total_h = line_h * len(lines) + line_gap * (len(lines) - 1)

    y = (SIZE - total_h) // 2 - font.getbbox(lines[0])[1]
    for line in lines:
        bbox = font.getbbox(line)
        w = bbox[2] - bbox[0]
        x = (SIZE - w) // 2 - bbox[0]
        draw.text((x, y), line, font=font, fill=fg + (255,))
        y += line_h + line_gap

    # Flatten to RGB on the bg colour outside the circle (alpha → opaque)
    out = Image.new("RGB", (SIZE, SIZE), bg)
    out.paste(img, (0, 0), img)

    out_path = PREVIEW / "variants" / args.variant / "assets" / "profile_pic.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_path, "PNG", optimize=True)
    print(f"Wrote {out_path} ({out_path.stat().st_size // 1024} KB, {SIZE}x{SIZE}, "
          f"font size={size}px)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

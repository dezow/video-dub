#!/usr/bin/env python3
"""Banner generator v2 — orange + WHITE text + Lucide brain BETWEEN words.

Pixel-perfect ratios measured from SimpleMindMap reference (2026-05-10):
- brain_visible_height ≈ 95% of font cap-height (brain reads at letter scale)
- brain placed BETWEEN two words ("Petit" + brain + "malin")
- white text on saturated background (mirrors SMM yellow+white convention,
  applied to our orange — same low-luminance-contrast / high-chroma effect)

Usage::

    python scripts/generators/generate_youtube_banner_v2.py --font fredoka
    python scripts/generators/generate_youtube_banner_v2.py --all-fonts   # 5 banners
"""
from __future__ import annotations

import argparse
import io
import sys
from pathlib import Path

import cairosvg
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = "microlearning_youtube"
PREVIEW = ROOT / "projects" / PROJECT / "youtube_preview"
FONTS_DIR = PREVIEW / "_shared" / "fonts"
ICONS_DIR = PREVIEW / "_shared" / "icons"

# YouTube banner spec
W, H = 2560, 1440
SAFE_W, SAFE_H = 1546, 423
SAFE_X = (W - SAFE_W) // 2
SAFE_Y = (H - SAFE_H) // 2

# Available font candidates (variable fonts at weight 700+)
FONTS = {
    "poppins":   (FONTS_DIR / "Poppins-Bold.ttf",       700),  # static bold (validated DA)
    "fredoka":   (FONTS_DIR / "Fredoka-Variable.ttf",   700),  # rounded geometric
    "sora":      (FONTS_DIR / "Sora-Variable.ttf",      800),  # geometric, sharper
    "quicksand": (FONTS_DIR / "Quicksand-Variable.ttf", 700),  # rounded humanist
    "mulish":    (FONTS_DIR / "Mulish-Variable.ttf",    900),  # neutral geometric
    "nunito":    (FONTS_DIR / "Nunito-Variable.ttf",    900),  # rounded humanist
}

WORD1, WORD2 = "Petit", "malin"


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _load_font(font_path: Path, size: int, weight: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(font_path), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def _measure_cap_height(font: ImageFont.FreeTypeFont) -> int:
    """Measure cap-height (height of a capital letter) for the loaded font."""
    bbox = font.getbbox("X")
    return bbox[3] - bbox[1]


def _rasterize_svg(svg_path: Path, target_h: int, color: str = "#000000") -> Image.Image:
    """Render SVG → PNG of given height, recoloured monochrome."""
    svg_text = svg_path.read_text()
    svg_text = svg_text.replace("currentColor", color)
    svg_text = svg_text.replace('stroke-width="2"', 'stroke-width="2.4"')
    png_bytes = cairosvg.svg2png(
        bytestring=svg_text.encode("utf-8"),
        output_height=target_h,
        background_color="rgba(0,0,0,0)",
    )
    return Image.open(io.BytesIO(png_bytes)).convert("RGBA")


def _load_icon(icon_path: Path, target_h: int) -> Image.Image:
    """Load an RGBA PNG icon and resize to target_h preserving aspect ratio."""
    icon = Image.open(icon_path).convert("RGBA")
    w, h = icon.size
    new_w = int(w * target_h / h)
    return icon.resize((new_w, target_h), Image.LANCZOS)


def _recolor_alpha_to_color(icon: Image.Image, color_hex: str) -> Image.Image:
    """Replace black RGB pixels with the given color, preserving alpha."""
    import numpy as np
    r, g, b = _hex(color_hex)
    arr = np.array(icon)
    arr[..., 0] = r
    arr[..., 1] = g
    arr[..., 2] = b
    return Image.fromarray(arr, "RGBA")


def render(font_key: str, *, bg_hex: str = "#FF6A00", fg_hex: str = "#FFFFFF",
           brain_color: str = "#000000",
           icon_name: str = "brain_head_petitmalin.png",
           variant: str = "v1_doodle_minimal",
           filename: str | None = None) -> Path:
    if font_key not in FONTS:
        raise ValueError(f"Unknown font: {font_key}. Choices: {list(FONTS)}")
    font_path, weight = FONTS[font_key]
    bg = _hex(bg_hex)
    fg = _hex(fg_hex)

    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # Pick the largest font size where the full logo fits the safe area horizontally.
    # Logo width = w(WORD1) + GAP + brain_w + GAP + w(WORD2)
    # Brain is ~95% of cap-height; brain is square.
    # Target the safe area minus 8% horizontal padding.
    target_w = int(SAFE_W * 0.92)
    target_h = int(SAFE_H * 0.65)        # text + brain together fit in 65% of safe area height

    # Icon-to-cap ratio: the icon is a CIRCLE that contains a head silhouette.
    # The visible head inside is ~60% of the circle diameter. To make the head
    # read at cap-height, the circle itself must be ~1.5x cap-height.
    ICON_CIRCLE_TO_CAP = 1.55

    lo, hi = 50, 900
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        f = _load_font(font_path, mid, weight)
        cap = _measure_cap_height(f)
        gap = int(cap * 0.30)
        brain_h = int(cap * ICON_CIRCLE_TO_CAP)
        w1 = f.getbbox(WORD1)[2] - f.getbbox(WORD1)[0]
        w2 = f.getbbox(WORD2)[2] - f.getbbox(WORD2)[0]
        full_h = max(f.getbbox(WORD1 + WORD2)[3] - f.getbbox(WORD1 + WORD2)[1], brain_h)
        full_w = w1 + gap + brain_h + gap + w2
        if full_w <= target_w and full_h <= target_h:
            best = (mid, f, cap, gap, brain_h, w1, w2)
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:
        raise RuntimeError("Could not fit the logo")
    size, f, cap, gap, brain_h, w1, w2 = best

    # Icon: extracted PNG (preferred) → fallback to Lucide SVG
    icon_path = ICONS_DIR / icon_name
    if icon_path.exists() and icon_path.suffix.lower() == ".png":
        # Brain icon is a circular icon; brain_h is the visual size we want
        brain_img = _load_icon(icon_path, brain_h)
        if brain_color != "#000000":
            brain_img = _recolor_alpha_to_color(brain_img, brain_color)
        # Adjust brain_h to actual icon width for layout (since circle → wider too)
        brain_h = brain_img.size[0]  # use width as the effective slot width
    else:
        brain_img = _rasterize_svg(ICONS_DIR / "brain_lucide.svg", brain_h, color=brain_color)

    # Layout horizontally centered in safe area
    full_w = w1 + gap + brain_h + gap + w2
    cx0 = SAFE_X + (SAFE_W - full_w) // 2

    # Vertical: align text baseline. Use the font's ascent as the cap top.
    bbox1 = f.getbbox(WORD1)
    text_h = bbox1[3] - bbox1[1]
    text_top_y = SAFE_Y + (SAFE_H - text_h) // 2 - bbox1[1]
    brain_top_y = SAFE_Y + (SAFE_H - brain_h) // 2

    # Word 1
    draw.text((cx0 - bbox1[0], text_top_y), WORD1, font=f, fill=fg)
    # Brain
    img.paste(brain_img, (cx0 + w1 + gap, brain_top_y), brain_img)
    # Word 2
    bbox2 = f.getbbox(WORD2)
    draw.text((cx0 + w1 + gap + brain_h + gap - bbox2[0], text_top_y),
              WORD2, font=f, fill=fg)

    output_path = PREVIEW / "variants" / variant / "assets" / (
        filename or f"banner_{font_key}.png"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG", optimize=True)
    print(f"  → {output_path.relative_to(PREVIEW)}  size={size}px  cap={cap}px  "
          f"brain={brain_h}px  ({output_path.stat().st_size // 1024} KB)")
    return output_path


def render_compare(variant: str = "v1_doodle_minimal") -> Path:
    """Render all 5 fonts stacked into a single PNG for side-by-side review."""
    paths = []
    for fk in FONTS:
        paths.append(render(fk, variant=variant, filename=f"_compare_{fk}.png"))
    # Stack vertically with labels
    rendered = [Image.open(p) for p in paths]
    label_h = 80
    label_font = _load_font(FONTS_DIR / "Mulish-Variable.ttf", 56, 700)
    out = Image.new("RGB", (W, (H + label_h) * len(paths)), (255, 255, 255))
    draw = ImageDraw.Draw(out)
    for i, (fk, im) in enumerate(zip(FONTS, rendered)):
        y = i * (H + label_h)
        draw.text((40, y + 10), f"#{i+1} — {fk.upper()}", font=label_font, fill=(0, 0, 0))
        out.paste(im, (0, y + label_h))
    compare_path = PREVIEW / "variants" / variant / "assets" / "_compare_banners.png"
    # Resize down for previewability (full size = ~13MB)
    out.thumbnail((1280, 9999))
    out.save(compare_path, "PNG", optimize=True)
    print(f"\nCompare image: {compare_path.relative_to(PREVIEW)} "
          f"({compare_path.stat().st_size // 1024} KB)")
    return compare_path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--font", choices=list(FONTS), help="Single font to render")
    p.add_argument("--all-fonts", action="store_true",
                   help="Render all 5 candidates + compare image")
    p.add_argument("--bg", default="#FF6A00")
    p.add_argument("--fg", default="#FFFFFF")
    p.add_argument("--brain", default="#000000")
    p.add_argument("--variant", default="v1_doodle_minimal")
    args = p.parse_args()

    if args.all_fonts:
        for fk in FONTS:
            render(fk, bg_hex=args.bg, fg_hex=args.fg, brain_color=args.brain,
                   variant=args.variant)
        render_compare(args.variant)
    elif args.font:
        render(args.font, bg_hex=args.bg, fg_hex=args.fg, brain_color=args.brain,
               variant=args.variant, filename="banner.png")
    else:
        p.error("Specify --font NAME or --all-fonts")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Generate the YouTube channel banner — solid background + text + brain icon.

Pure PIL, no GenAI. The banner is 2560×1440 (YouTube spec) with a centred
1546×423 safe area visible on all devices. We render the channel name in
Quicksand Bold (matching the SimpleMindMap reference logo) and a black
brain icon to its left or right.

Usage::

    python scripts/generators/generate_youtube_banner.py \\
        --variant v1_doodle_minimal \\
        --bg "#FF6A00" --fg "#000000" \\
        --text "Petit malin" \\
        --brain-side right
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = "microlearning_youtube"
PREVIEW = ROOT / "projects" / PROJECT / "youtube_preview"
FONT_PATH = PREVIEW / "_shared" / "fonts" / "Quicksand-Variable.ttf"

# YouTube banner spec
W, H = 2560, 1440
SAFE_W, SAFE_H = 1546, 423
SAFE_X = (W - SAFE_W) // 2
SAFE_Y = (H - SAFE_H) // 2


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _draw_brain(draw: ImageDraw.ImageDraw, cx: int, cy: int, size: int,
                color: tuple[int, int, int],
                bg_color: tuple[int, int, int] = (255, 255, 255)) -> None:
    """Stylized brain glyph — cauliflower-like silhouette with gyri folds.

    The construction:
      1. A core ellipse for each hemisphere (slightly wider than tall).
      2. A cloud of small "bump" circles along the outer perimeter to give
         the recognizable lobed silhouette.
      3. A wavy vertical seam through the middle (drawn in the banner BG
         color so it cuts visually into the brain).
      4. Internal gyri lines as subtle background-coloured strokes on each
         hemisphere.

    Output : a black brain that reads as a brain at thumbnail size.
    """
    import math
    r = size // 2
    # Hemispheres (oval, slightly wider than tall)
    hemi_w = int(r * 0.95)
    hemi_h = int(r * 1.0)
    # Left hemisphere
    draw.ellipse((cx - hemi_w, cy - hemi_h, cx + hemi_w // 6, cy + hemi_h), fill=color)
    # Right hemisphere
    draw.ellipse((cx - hemi_w // 6, cy - hemi_h, cx + hemi_w, cy + hemi_h), fill=color)

    # Outer "gyri" bumps — circles around the perimeter
    bump_r = int(r * 0.18)
    n_bumps = 11
    for i in range(n_bumps):
        # Spread bumps over ~310° (skip bottom 50° where brainstem would sit)
        theta = math.radians(-90 + (310 * i / (n_bumps - 1)) - 25)
        # Move outward from center along the ellipse perimeter
        ex = cx + int(math.cos(theta) * (hemi_w + bump_r * 0.1))
        ey = cy + int(math.sin(theta) * (hemi_h * 0.95 + bump_r * 0.1))
        # Vary bump radius slightly
        br = int(bump_r * (0.85 + 0.35 * (((i * 7) % 5) / 4)))
        draw.ellipse((ex - br, ey - br, ex + br, ey + br), fill=color)

    # Wavy central seam — drawn in BG color so it carves the brain
    seam_w = max(3, size // 22)
    seam_amp = int(r * 0.04)
    seam_steps = 60
    seam_points = []
    for i in range(seam_steps + 1):
        t = i / seam_steps
        y = cy - int(r * 0.92) + int(t * r * 1.84)
        x = cx + int(math.sin(t * math.pi * 2.5) * seam_amp)
        seam_points.append((x, y))
    draw.line(seam_points, fill=bg_color, width=seam_w, joint="curve")

    # Internal gyri lines (subtle folds) on each hemisphere
    fold_w = max(2, size // 45)
    for dx_sign in (-1, 1):
        for k_idx, k in enumerate((-0.45, -0.15, 0.18, 0.48)):
            base_y = cy + int(k * r)
            pts = []
            for j in range(20):
                t = j / 19
                x = cx + int(dx_sign * (r * 0.18 + t * r * 0.55))
                wobble = math.sin(t * math.pi * 1.6 + k_idx) * (r * 0.04)
                y = base_y + int(wobble)
                pts.append((x, y))
            draw.line(pts, fill=bg_color, width=fold_w, joint="curve")

    # Brainstem stub at bottom centre — small downward rectangle
    stem_w = int(r * 0.18)
    stem_h = int(r * 0.18)
    draw.rectangle(
        (cx - stem_w // 2, cy + hemi_h - stem_h // 2,
         cx + stem_w // 2, cy + hemi_h + stem_h),
        fill=color,
    )


def _load_font(font_path: Path, size: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    """Load Quicksand-Variable at a specific weight (300..700)."""
    f = ImageFont.truetype(str(font_path), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font_path: Path,
              max_w: int, max_h: int, weight: int = 700) -> ImageFont.FreeTypeFont:
    """Pick the largest font size that fits the text in (max_w, max_h)."""
    lo, hi = 40, 600
    best = lo
    while lo <= hi:
        mid = (lo + hi) // 2
        f = _load_font(font_path, mid, weight)
        bbox = draw.textbbox((0, 0), text, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        if tw <= max_w and th <= max_h:
            best = mid
            lo = mid + 1
        else:
            hi = mid - 1
    return _load_font(font_path, best, weight)


def render_banner(
    bg_hex: str,
    fg_hex: str,
    text: str,
    brain_side: str = "right",   # 'right' or 'left'
    output_path: Path | None = None,
    show_safe_area: bool = False,
) -> Path:
    if not FONT_PATH.exists():
        raise FileNotFoundError(
            f"Font not found: {FONT_PATH}. Download Quicksand into "
            "youtube_preview/_shared/fonts/ first."
        )
    bg, fg = _hex(bg_hex), _hex(fg_hex)
    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # Layout inside the safe area: brain (~ 360 px) + 60 px gap + text
    brain_size = 360
    gap = 60
    text_max_w = SAFE_W - brain_size - gap
    text_max_h = int(SAFE_H * 0.85)
    font = _fit_text(draw, text, FONT_PATH, text_max_w, text_max_h)
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    # Vertical centering relies on the font's baseline → use bbox top-left
    text_y = SAFE_Y + (SAFE_H - th) // 2 - bbox[1]
    brain_y = SAFE_Y + SAFE_H // 2

    if brain_side == "right":
        text_x = SAFE_X + (SAFE_W - tw - gap - brain_size) // 2 - bbox[0]
        brain_cx = text_x + tw + gap + brain_size // 2 + bbox[0]
    else:  # left
        brain_cx = SAFE_X + brain_size // 2 + (SAFE_W - tw - gap - brain_size) // 2
        text_x = brain_cx + brain_size // 2 + gap - bbox[0]

    # Draw text
    draw.text((text_x, text_y), text, font=font, fill=fg)
    # Draw brain (background color used to carve the seam + gyri)
    _draw_brain(draw, brain_cx, brain_y, brain_size, fg, bg_color=bg)

    # Optional debug overlay
    if show_safe_area:
        draw.rectangle(
            (SAFE_X, SAFE_Y, SAFE_X + SAFE_W, SAFE_Y + SAFE_H),
            outline=(255, 255, 255), width=4,
        )

    output_path = output_path or PREVIEW / "variants" / "v1_doodle_minimal" / "assets" / "banner.png"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG", optimize=True)
    return output_path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--variant", default="v1_doodle_minimal")
    p.add_argument("--bg", default="#FF6A00", help="Background hex color")
    p.add_argument("--fg", default="#000000", help="Foreground (text + brain) hex")
    p.add_argument("--text", default="Petit malin")
    p.add_argument("--brain-side", choices=["right", "left", "none"], default="right")
    p.add_argument("--show-safe-area", action="store_true")
    p.add_argument("--suffix", default="",
                   help="Append to filename (e.g. _left to compare): banner{suffix}.png")
    args = p.parse_args()

    output_path = (
        PREVIEW / "variants" / args.variant / "assets" / f"banner{args.suffix}.png"
    )
    out = render_banner(
        bg_hex=args.bg, fg_hex=args.fg, text=args.text,
        brain_side=args.brain_side if args.brain_side != "none" else "right",
        output_path=output_path,
        show_safe_area=args.show_safe_area,
    )
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB, {W}x{H})")

    # Also update channel.json branding if first run
    channel_path = PREVIEW / "variants" / args.variant / "channel.json"
    if channel_path.exists():
        try:
            ch = json.loads(channel_path.read_text())
            ch.setdefault("branding", {})["accent_color"] = args.bg
            ch["branding"]["primary_color"] = args.fg
            channel_path.write_text(json.dumps(ch, indent=2, ensure_ascii=False))
        except Exception:
            pass

    return 0


if __name__ == "__main__":
    sys.exit(main())

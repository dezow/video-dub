#!/usr/bin/env python3
"""Compose 6 YouTube thumbnails for Petit Malin episodes — SMM pattern.

Layout (mirrors SimpleMindMap thumbnails) :
- 1280×720 (YouTube spec)
- White background
- Left half : 3-line title in Poppins Bold, middle line highlighted with
  a solid orange rectangle behind it (the equivalent of SMM's yellow block)
- Right half : a scene image extracted from the episode's existing shots,
  cropped to fit and positioned to read at thumbnail scale

Usage::

    python scripts/generators/generate_youtube_thumbnails.py            # all
    python scripts/generators/generate_youtube_thumbnails.py --ep v02_dopamine
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = "microlearning_youtube"
PROJECT_DIR = ROOT / "projects" / PROJECT
PREVIEW = PROJECT_DIR / "youtube_preview"
SEGMENTS = PROJECT_DIR / "segments"
FONTS_DIR = PREVIEW / "_shared" / "fonts"

W, H = 1280, 720

# Per-episode brief : per-variant (scene_shot, [line1, LINE2_HIGHLIGHT, line3])
#
# v1_doodle_minimal : option positive (loss-aversion + counter-intuitive +
# identity flattery) — orange `#FF6A00`, ton mesuré, brand canon Petit Malin.
#
# v3_alert         : option "alarmant léger" — negative-identity listicle +
# brutal-honesty signal calibré modéré (pas Dr Berg). Couleur orange-rouge
# `#FF3B00` pour signaler l'alerte sans casser le brand. Inspiré des top
# performers SMM (468k+ vues) : "Habits That Are Signs Of Low Intelligence",
# "5 Brutal Signs That Make You Look Stupid".
EPISODES_V1 = {
    "v02_dopamine":         ("shot_101_flux_F.png", ["Plus envie ?",       "DOPAMINE EN PANNE",   "c'est pas toi"]),
    "v03_anxiete":          ("shot_105_flux_F.png", ["Tu penses trop",     "C'EST PAS TOI",       "ton cerveau te piège"]),
    "v04_confiance":        ("shot_09_flux_F.png",  ["T'es pas nul",       "TU ES PLUS MALIN",    "que tu crois"]),
    "v05_procrastination":  ("shot_101_flux_F.png", ["99% procrastinent",  "PAS POUR LA FLEMME",  "la vraie raison"]),
    "v06_sommeil":          ("shot_05_flux_F.png",  ["Tu dors 8h",         "TOUJOURS NAZE ?",     "c'est pas la durée"]),
    "v07_memoire":          ("shot_104_flux_F.png", ["Retiens",            "N'IMPORTE QUOI",      "en 4 minutes"]),
}
EPISODES_V3 = {
    "v02_dopamine":         ("shot_101_flux_F.png", ["5 habitudes",        "QUI TE BRISENT",      "sans le savoir"]),
    "v03_anxiete":          ("shot_105_flux_F.png", ["5 signes brutaux",   "QUE TU PANIQUES",     "(et tu l'ignores)"]),
    "v04_confiance":        ("shot_09_flux_F.png",  ["Si tu fais ça",      "TU TE SABOTES",       "(brutal mais vrai)"]),
    "v05_procrastination":  ("shot_101_flux_F.png", ["5 signes que",       "TU RATES TA VIE",     "(tu le sens venir)"]),
    "v06_sommeil":          ("shot_05_flux_F.png",  ["Mauvais sommeil",    "CERVEAU DÉTRUIT",     "5 signes cachés"]),
    "v07_memoire":          ("shot_104_flux_F.png", ["Tu oublies tout ?",  "TON CERVEAU LÂCHE",   "(avant 40 ans)"]),
}
EPISODES = EPISODES_V1
VARIANT_DEFAULTS = {
    "v1_doodle_minimal": {"episodes": EPISODES_V1, "accent": "#FF6A00"},
    "v3_alert":          {"episodes": EPISODES_V3, "accent": "#FF6A00"},  # canon DA
}

ORANGE = (255, 106, 0)
BLACK = (15, 15, 15)
WHITE = (255, 255, 255)


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _fit_line(line: str, font_path: Path, max_w: int, max_h: int,
              start_size: int = 90) -> ImageFont.FreeTypeFont:
    """Pick the largest size where `line` fits in (max_w, max_h)."""
    lo, hi = 24, start_size
    best = ImageFont.truetype(str(font_path), lo)
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        bbox = f.getbbox(line)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        if w <= max_w and h <= max_h:
            best = f
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def render(ep: str, scene_shot: str, lines: list[str],
           font_path: Path, *, accent_hex: str = "#FF6A00",
           variant: str = "v1_doodle_minimal") -> Path:
    """Compose thumbnail for one episode."""
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    accent = _hex(accent_hex)

    # ── Right half : scene image ─────────────────────────────────────────
    scene_path = SEGMENTS / ep / scene_shot
    if scene_path.exists():
        scene = Image.open(scene_path).convert("RGB")
        # Right half occupies 48% width, full height. Cover crop.
        right_w = int(W * 0.48)
        right_h = H
        sw, sh = scene.size
        scale = max(right_w / sw, right_h / sh)
        new_size = (int(sw * scale), int(sh * scale))
        scene = scene.resize(new_size, Image.LANCZOS)
        crop_x = (scene.size[0] - right_w) // 2
        crop_y = (scene.size[1] - right_h) // 2
        scene = scene.crop((crop_x, crop_y, crop_x + right_w, crop_y + right_h))
        img.paste(scene, (W - right_w, 0))
    else:
        # Placeholder
        draw.rectangle((W - int(W * 0.48), 0, W, H), fill=(245, 245, 245))

    # ── Left half : 3 lines of bold text, middle line highlighted ────────
    left_w = int(W * 0.52)
    left_pad = 36
    inner_w = left_w - 2 * left_pad
    line_max_h = int(H * 0.22)         # each line max 22% of height
    line_gap = 16

    # Fit each line independently to the inner width, capped by line_max_h
    fonts = []
    sizes = []
    for line in lines:
        f = _fit_line(line, font_path, inner_w, line_max_h, start_size=140)
        fonts.append(f)
        bbox = f.getbbox(line)
        sizes.append((bbox[2] - bbox[0], bbox[3] - bbox[1], bbox))

    # Vertical layout — stack 3 lines centered vertically
    total_h = sum(s[1] for s in sizes) + line_gap * (len(lines) - 1)
    y = (H - total_h) // 2

    for i, (line, font, (lw, lh, bbox)) in enumerate(zip(lines, fonts, sizes)):
        is_highlight = (i == 1)   # middle line gets the orange rectangle
        x = left_pad
        if is_highlight:
            # Solid orange rectangle behind the line, with internal padding
            pad_x, pad_y = 18, 8
            rect = (
                x - pad_x // 2,
                y - pad_y,
                x + lw + pad_x // 2,
                y + lh + pad_y,
            )
            # Slightly rounded rectangle for softness
            radius = 8
            draw.rounded_rectangle(rect, radius=radius, fill=accent)
            text_color = WHITE
        else:
            text_color = BLACK
        # Draw text — getbbox returns offset, so subtract bbox[0]/bbox[1] to align
        draw.text((x - bbox[0], y - bbox[1]), line, font=font, fill=text_color)
        y += lh + line_gap

    out_dir = PREVIEW / "variants" / variant / "assets" / "thumbnails"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{ep}.png"
    img.save(out_path, "PNG", optimize=True)
    print(f"  → {out_path.relative_to(PREVIEW)}  ({out_path.stat().st_size // 1024} KB, "
          f"scene={scene_shot})")
    return out_path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--ep", help="Restrict to one episode (e.g. v02_dopamine)")
    p.add_argument("--font", default="Poppins-Bold.ttf")
    p.add_argument("--accent", default=None,
                   help="Override accent hex. Default = variant default.")
    p.add_argument("--variant", default="v1_doodle_minimal",
                   choices=list(VARIANT_DEFAULTS.keys()),
                   help="Variant style : v1_doodle_minimal (positive, canon) "
                        "or v3_alert (negative-id, alarmant léger).")
    args = p.parse_args()

    font_path = FONTS_DIR / args.font
    if not font_path.exists():
        sys.exit(f"Font not found: {font_path}")

    spec = VARIANT_DEFAULTS[args.variant]
    accent = args.accent or spec["accent"]
    episodes = spec["episodes"]
    eps = {args.ep: episodes[args.ep]} if args.ep else episodes
    print(f"[thumbs] variant={args.variant}  accent={accent}  episodes={len(eps)}")
    for ep, (scene, lines) in eps.items():
        render(ep, scene, lines, font_path, accent_hex=accent, variant=args.variant)
    return 0


if __name__ == "__main__":
    sys.exit(main())

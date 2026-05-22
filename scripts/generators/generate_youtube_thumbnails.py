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
# brutal-honesty signal calibré modéré (pas Dr Berg). NOTE 2026-05-22 : la
# couleur reste #FF6A00 canon DA (PLAYBOOK §DA forbids #FF3B00). Le ton
# négatif est porté par le texte, pas par la couleur. Inspiré des top
# performers SMM (468k+ vues) : "Habits That Are Signs Of Low Intelligence",
# "5 Brutal Signs That Make You Look Stupid".
EPISODES_V1 = {
    "v02_dopamine":         ("shot_101_flux_F.png", ["Plus envie ?",       "DOPAMINE EN PANNE",   "c'est pas toi"]),
    "v03_anxiete":          ("shot_105_flux_F.png", ["Tu penses trop",     "C'EST PAS TOI",       "ton cerveau te piège"]),
    "v04_confiance":        ("shot_09_flux_F.png",  ["T'es pas nul",       "TU ES PLUS MALIN",    "que tu crois"]),
    "v05_procrastination":  ("shot_101_flux_F.png", ["99% procrastinent",  "PAS POUR LA FLEMME",  "la vraie raison"]),
    "v06_sommeil":          ("shot_05_flux_F.png",  ["Tu dors 8h",         "TOUJOURS NAZE ?",     "c'est pas la durée"]),
    "v07_memoire":          ("shot_104_flux_F.png", ["Retiens",            "N'IMPORTE QUOI",      "en 4 minutes"]),
    "v08_charisme":         ("shot_08_flux_F.png",  ["3 secondes",         "TON CHARISME JUGÉ",   "5 fix neuro"]),
}
EPISODES_V3 = {
    "v02_dopamine":         ("shot_101_flux_F.png", ["5 habitudes",        "QUI TE BRISENT",      "sans le savoir"]),
    "v03_anxiete":          ("shot_105_flux_F.png", ["5 signes brutaux",   "QUE TU PANIQUES",     "(et tu l'ignores)"]),
    "v04_confiance":        ("shot_09_flux_F.png",  ["Si tu fais ça",      "TU TE SABOTES",       "(brutal mais vrai)"]),
    "v05_procrastination":  ("shot_101_flux_F.png", ["5 signes que",       "TU RATES TA VIE",     "(tu le sens venir)"]),
    "v06_sommeil":          ("shot_05_flux_F.png",  ["Mauvais sommeil",    "CERVEAU DÉTRUIT",     "5 signes cachés"]),
    "v07_memoire":          ("shot_104_flux_F.png", ["Tu oublies tout ?",  "TON CERVEAU LÂCHE",   "(avant 40 ans)"]),
    "v08_charisme":         ("shot_94_flux_F.png",  ["4 erreurs invisibles","EN 3 SECONDES",      "(95% les font)"]),
}
EPISODES = EPISODES_V1
# DA color = canon (shared.da_canon) — NEVER hardcode #FF6A00 (CLAUDE.md §DA COLOR CANON)
from shared.da_canon import da_accent_hex as _da_hex, da_accent_rgb as _da_rgb
_ACCENT_HEX = _da_hex()
VARIANT_DEFAULTS = {
    "v1_doodle_minimal": {"episodes": EPISODES_V1, "accent": _ACCENT_HEX},
    "v3_alert":          {"episodes": EPISODES_V3, "accent": _ACCENT_HEX},
}

ORANGE = _da_rgb()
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
           variant: str = "v1_doodle_minimal",
           out_name: str | None = None) -> Path:
    """Compose thumbnail for one episode."""
    img = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(img)
    accent = _hex(accent_hex)

    # ── Right half : scene image ─────────────────────────────────────────
    scene_path = SEGMENTS / ep / scene_shot
    if scene_path.exists():
        # MANDATORY (CLAUDE.md §IMAGE BG NORMALIZE) : push near-white BG to
        # pure 255,255,255 so the seam with the left white panel is invisible.
        from shared.image_bg_normalize import normalize_image
        scene = normalize_image(Image.open(scene_path), threshold=235)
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
    # When the same episode produces multiple candidates (--use-candidates),
    # the caller passes `out_name` to disambiguate. Default keeps the
    # legacy single-thumbnail-per-episode naming for backward compat.
    out_name = (out_name or ep) + ".png"
    out_path = out_dir / out_name
    img.save(out_path, "PNG", optimize=True)
    print(f"  → {out_path.relative_to(PREVIEW)}  ({out_path.stat().st_size // 1024} KB, "
          f"scene={scene_shot})")
    return out_path


def _read_thumbnail_candidates(project: str, episode: str) -> list[int]:
    """Return shot_ids selected as thumbnail candidates from output_manifest."""
    import json
    p = (ROOT / "projects" / project / "output" / "output_manifest.json")
    if not p.exists():
        return []
    try:
        d = json.loads(p.read_text())
    except Exception:
        return []
    return list(d.get("episodes", {}).get(episode, {}).get(
        "thumbnail_candidates", []))


def _shot_image_path(episode: str, shot_id: int) -> str | None:
    """Resolve a shot_NN_flux_*.png for the given shot, F → E → D → A → B → C."""
    seg = SEGMENTS / episode
    for ch in ("F", "E", "D", "A", "B", "C"):
        for cand in seg.glob(f"shot_{shot_id:02d}_flux_{ch}*.png"):
            if "_archive" in str(cand) or "_v2" in cand.stem:
                continue
            return cand.name
    return None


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
    p.add_argument("--use-candidates", action="store_true",
                   help="Use shots flagged in output_manifest as thumbnail "
                        "candidates (set via /storyboard checkbox). "
                        "Produces 1 thumbnail per (candidate × variant).")
    args = p.parse_args()

    font_path = FONTS_DIR / args.font
    if not font_path.exists():
        sys.exit(f"Font not found: {font_path}")

    spec = VARIANT_DEFAULTS[args.variant]
    accent = args.accent or spec["accent"]
    episodes = spec["episodes"]
    eps = {args.ep: episodes[args.ep]} if args.ep else episodes
    print(f"[thumbs] variant={args.variant}  accent={accent}  episodes={len(eps)}")

    n_total = 0
    for ep, (default_scene, lines) in eps.items():
        if args.use_candidates:
            cands = _read_thumbnail_candidates(PROJECT, ep)
            if not cands:
                print(f"  ⚠ {ep}: no thumbnail_candidates in output_manifest, "
                      f"skipping (use the storyboard checkbox to mark shots)")
                continue
            print(f"  {ep}: {len(cands)} candidate shots → {cands}")
            for shot_id in cands:
                shot_img = _shot_image_path(ep, shot_id)
                if not shot_img:
                    print(f"     ⚠ shot {shot_id}: no image found, skip")
                    continue
                # name = "<ep>_shot<NN>" so multiple candidates coexist
                out_name = f"{ep}_shot{shot_id:02d}"
                render(ep, shot_img, lines, font_path,
                       accent_hex=accent, variant=args.variant,
                       out_name=out_name)
                n_total += 1
        else:
            render(ep, default_scene, lines, font_path,
                   accent_hex=accent, variant=args.variant)
            n_total += 1
    print(f"[thumbs] {n_total} thumbnails generated")
    return 0


if __name__ == "__main__":
    sys.exit(main())

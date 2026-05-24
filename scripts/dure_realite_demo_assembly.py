"""Produce 4 demo shorts for Dure Réalité A/B test.

Approach A: composite text on image FIRST, then film effect on top
  → grain applies to text too = more authentic vintage look
Approach B: film effect on raw image FIRST, then composite text on top
  → clean text over grainy background = more legible

2 images × 2 approaches = 4 MP4 outputs.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.composite_card_renderer import render_composite  # noqa: E402
from shared.shorts.film_effects import apply_film_effect  # noqa: E402

PROJECT = ROOT / "projects/dure_realite"
STRAT = PROJECT / "_strategies/B_flux2"
OUT = PROJECT / "demos"
OUT.mkdir(exist_ok=True)

MUSIC = PROJECT / "music_library/chopin_nocturne_op9_no2_frank_levy.mp3"
CONFIG = json.loads((PROJECT / "config.json").read_text())
DA = CONFIG["da"]

DEMOS = [
    {
        "name": "de_gaulle",
        "bg": STRAT / "bg_v52_de_gaulle_v2.png",
        "script": PROJECT / "scripts/demo_de_gaulle.json",
    },
    {
        "name": "platon",
        "bg": STRAT / "bg_v13_platon.png",
        "script": PROJECT / "scripts/demo_platon.json",
    },
]

DURATION = 8
FILM_PRESET = "light"


def _image_to_mp4(img_path: Path, out_mp4: Path, duration: int, music: Path):
    """Static image → MP4 with music."""
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-i", str(img_path),
        "-i", str(music),
        "-t", str(duration),
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)


def main():
    for demo in DEMOS:
        name = demo["name"]
        bg_path = demo["bg"]
        script = json.loads(demo["script"].read_text())

        print(f"\n=== {name} ===")

        # --- Approach A: composite THEN film ---
        print(f"  [A] composite → film effect")
        composite_a = OUT / f"{name}_composite_A.png"
        render_composite(bg_path, script, DA, composite_a, PROJECT)
        print(f"      ✓ composite: {composite_a}")

        base_a = OUT / f"{name}_base_A.mp4"
        _image_to_mp4(composite_a, base_a, DURATION, MUSIC)
        print(f"      ✓ base mp4: {base_a}")

        final_a = OUT / f"{name}_A_film_over_text.mp4"
        apply_film_effect(base_a, final_a, intensity=FILM_PRESET, seed=42)
        print(f"      ✓ final A: {final_a}")

        # --- Approach B: film THEN composite ---
        print(f"  [B] film effect → composite")
        raw_mp4 = OUT / f"{name}_raw.mp4"
        _image_to_mp4(bg_path, raw_mp4, DURATION, MUSIC)

        filmed_mp4 = OUT / f"{name}_filmed.mp4"
        apply_film_effect(raw_mp4, filmed_mp4, intensity=FILM_PRESET, seed=42)

        # Extract a frame from the filmed video to use as composite bg
        filmed_frame = OUT / f"{name}_filmed_frame.png"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(filmed_mp4),
            "-vf", "select=eq(n\\,30)", "-frames:v", "1",
            str(filmed_frame),
        ], check=True)

        composite_b = OUT / f"{name}_composite_B.png"
        render_composite(filmed_frame, script, DA, composite_b, PROJECT)
        print(f"      ✓ composite: {composite_b}")

        final_b = OUT / f"{name}_B_text_over_film.mp4"
        _image_to_mp4(composite_b, final_b, DURATION, MUSIC)
        print(f"      ✓ final B: {final_b}")

        # Size report
        for f in [final_a, final_b]:
            sz = f.stat().st_size / 1024 / 1024
            print(f"      {f.name}: {sz:.1f} MB")

    print(f"\n=== All demos in {OUT} ===")
    for f in sorted(OUT.glob("*_A_*.mp4")) + sorted(OUT.glob("*_B_*.mp4")):
        print(f"  {f.name}")


if __name__ == "__main__":
    main()

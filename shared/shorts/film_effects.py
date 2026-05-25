"""Effet "vieux film" — 100% FFmpeg natif (zéro dépendance externe).

Combine plusieurs filtres FFmpeg natifs pour reproduire l'esthétique
pellicule vintage 8mm/16mm observée sur les chaînes concurrentes :
- Grain temporel (noise filter)
- Teinte sépia (curves=vintage preset built-in)
- Flicker luminance (geq sinusoidal var + gblur)
- Vignette (built-in)
- Rayures verticales blanches occasionnelles (drawbox aléatoires)
- Dégradation légère résolution (gblur)

3 intensities : `light`, `medium`, `heavy`.

Public API :
    apply_film_effect(input_mp4, output_mp4, intensity='medium', seed=42)

Référence : https://ottverse.com/create-vintage-videos-using-ffmpeg/
Aucun fichier overlay externe requis (pas de license issue).
"""
from __future__ import annotations

import random
import subprocess
from pathlib import Path

# Preset intensities. Each preset is a dict of filter params.
PRESETS = {
    "light": {
        "noise_strength": 8,       # subtle TV snow
        "vignette_angle": "PI/5",
        "blur_sigma": 0.0,
        "scratch_count": 3,
        "scratch_duration_s": 0.08,
        "use_vintage_curves": False,  # NO color alteration
        "snow_strength": 15,       # white pixel snow overlay
        "fps_target": 0,
    },
    "medium": {
        "noise_strength": 14,
        "vignette_angle": "PI/4.5",
        "blur_sigma": 0.0,
        "scratch_count": 5,
        "scratch_duration_s": 0.1,
        "use_vintage_curves": False,
        "snow_strength": 25,
        "fps_target": 0,
    },
    "heavy": {
        "noise_strength": 22,
        "vignette_angle": "PI/4",
        "blur_sigma": 0.3,
        "scratch_count": 8,
        "scratch_duration_s": 0.12,
        "use_vintage_curves": False,
        "snow_strength": 40,
        "fps_target": 18,
    },
}


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ]).decode().strip()
    return float(out)


def _build_filter(duration_s: float, preset: dict, seed: int = 42, width: int = 1080, height: int = 1920) -> str:
    """Build the FFmpeg -vf filter string for the given preset."""
    rng = random.Random(seed)
    parts: list[str] = []

    # 1. FPS reduction (optional, for stutter)
    if preset.get("fps_target", 0):
        parts.append(f"fps={preset['fps_target']}")

    # 2. Vintage sepia curves preset
    if preset.get("use_vintage_curves"):
        parts.append("curves=vintage")

    # 3. Optional slight gaussian blur (degraded resolution feel)
    if preset["blur_sigma"] > 0:
        parts.append(f"gblur=sigma={preset['blur_sigma']}")

    # 4. Vignette (organic darken edges)
    parts.append(f"vignette=angle={preset['vignette_angle']}")

    # 5. Noise — temporal grain (subtle background texture)
    if preset["noise_strength"] > 0:
        s = preset["noise_strength"]
        parts.append(f"noise=alls={s}:allf=t+u")

    # 6. TV snow is handled via filter_complex (not simple -vf), see below

    # 7. Vertical white scratches — drawbox at random t/x with short enable window
    # We pre-generate the scratch events with the seeded RNG so they're
    # deterministic per (seed, duration).
    if preset["scratch_count"] > 0 and duration_s > 0:
        dur = preset["scratch_duration_s"]
        for _ in range(preset["scratch_count"]):
            t0 = rng.uniform(0.4, max(0.5, duration_s - dur - 0.4))
            # X position : avoid extreme edges (vignette area)
            x_frac = rng.uniform(0.15, 0.85)
            # Width 1-3 px (scratch is thin)
            w = rng.randint(1, 3)
            # Color : white with slight opacity variation
            alpha = rng.randint(160, 230)  # 0xA0-0xE6
            parts.append(
                f"drawbox=x=iw*{x_frac:.3f}:y=0:w={w}:h=ih:"
                f"color=white@{alpha/255:.2f}:t=fill:"
                f"enable='between(t,{t0:.3f},{t0+dur:.3f})'"
            )

    return ",".join(parts)


def apply_film_effect(
    input_mp4: Path,
    output_mp4: Path,
    intensity: str = "medium",
    seed: int = 42,
) -> Path:
    """Apply the old-film effect to a video.

    Args:
        input_mp4 : source video path
        output_mp4 : output path (will be overwritten)
        intensity : "light" / "medium" / "heavy"
        seed : RNG seed for scratch placement (reproducible)

    Returns:
        Path to the output file.
    """
    input_mp4 = Path(input_mp4)
    output_mp4 = Path(output_mp4)
    if intensity not in PRESETS:
        raise ValueError(f"intensity must be one of {list(PRESETS)}")
    preset = PRESETS[intensity]
    duration = _ffprobe_duration(input_mp4)
    vf = _build_filter(duration, preset, seed)
    snow = preset.get("snow_strength", 0)
    print(f"[film_effect] {intensity} (vf={len(vf)} chars, snow={snow})")
    output_mp4.parent.mkdir(parents=True, exist_ok=True)

    if snow > 0:
        opacity = snow / 255.0
        fc = (
            f"[0:v]{vf}[main];"
            f"nullsrc=s=1080x1920:d={duration}:r=30,"
            f"geq=lum='random(1)*255':cb=128:cr=128,"
            f"format=gray[snow];"
            f"[main][snow]blend=all_mode=screen:all_opacity={opacity:.3f}[out]"
        )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(input_mp4),
            "-filter_complex", fc,
            "-map", "[out]", "-map", "0:a?",
            "-c:v", "libx264", "-crf", "22", "-preset", "medium",
            "-pix_fmt", "yuv420p",
            "-maxrate", "6M", "-bufsize", "3M",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(output_mp4),
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(input_mp4),
            "-vf", vf,
            "-c:v", "libx264", "-crf", "22", "-preset", "medium",
            "-pix_fmt", "yuv420p",
            "-maxrate", "6M", "-bufsize", "3M",
            "-c:a", "copy",
            "-movflags", "+faststart",
            str(output_mp4),
        ]
    subprocess.run(cmd, check=True)
    return output_mp4


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Apply vintage old-film effect to an MP4")
    ap.add_argument("--in", dest="input_mp4", required=True)
    ap.add_argument("--out", dest="output_mp4", required=True)
    ap.add_argument("--intensity", choices=list(PRESETS), default="medium")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    apply_film_effect(Path(args.input_mp4), Path(args.output_mp4),
                      intensity=args.intensity, seed=args.seed)
    print(f"✓ {args.output_mp4}")


if __name__ == "__main__":
    main()

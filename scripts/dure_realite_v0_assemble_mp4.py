"""Assemble Dure Réalité v0 MP4 finals.

Pour chaque méthode (A/B/C/D), prend la 1ère image approved du manifest et
produit 1 MP4 8s 1080×1920 avec Chopin music.

User feedback ensuite : pick winner par méthode → réassemble final lot.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts._image_manifest import list_approved, list_all  # noqa: E402

PROJECT_DIR = ROOT / "projects/dure_realite"
STRAT_DIR = PROJECT_DIR / "_strategies/B_flux2"
MUSIC = (PROJECT_DIR / "music_library/chopin_nocturne_op9_no2_frank_levy.mp3")
DURATION = 8.0


def assemble_one(composite_path: Path, out: Path, music: Path = MUSIC,
                 duration: float = DURATION, music_offset: float = 57.5) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.check_call([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-loop", "1", "-framerate", "30", "-t", f"{duration:.2f}",
        "-i", str(composite_path),
        "-ss", f"{music_offset:.2f}", "-t", f"{duration:.2f}",
        "-i", str(music),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=decrease,"
        "pad=1080:1920:-1:-1:color=0x000000,setsar=1,format=yuv420p",
        "-af",
        f"afade=in:st=0:d=0.4,afade=out:st={duration-0.8:.2f}:d=0.8,"
        "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-shortest", "-movflags", "+faststart",
        str(out),
    ])
    return out


def main():
    # 1 winner per method — pick first approved, else first pending
    all_entries = list_all(STRAT_DIR)
    by_method: dict[str, list[dict]] = {}
    for e in all_entries:
        m = e.get("method", "?")
        by_method.setdefault(m, []).append(e)

    out_dir = PROJECT_DIR / "output/v0_demos"
    out_dir.mkdir(parents=True, exist_ok=True)
    assembled = []
    for method, entries in by_method.items():
        # Prefer approved, else pending, else any
        winner = next((e for e in entries if e.get("verdict") == "approved"), None)
        if winner is None:
            winner = next((e for e in entries if e.get("verdict") == "pending"), None)
        if winner is None:
            winner = entries[0]
        composite = STRAT_DIR / f"composite_{winner['id']}.png"
        if not composite.exists():
            print(f"  ⚠ {method} winner={winner['id']} but no composite at {composite}")
            continue
        out = out_dir / f"dr_{method}_{winner['id']}.mp4"
        try:
            assemble_one(composite, out)
            sz = out.stat().st_size // 1024
            print(f"  ✓ {method:<22} {winner['id']:<28} → {out.name} ({sz} KB)")
            assembled.append(out)
        except Exception as e:
            print(f"  ✗ {method} {winner['id']}: {e}")
    print(f"\n=== Done — {len(assembled)} MP4s in {out_dir} ===")


if __name__ == "__main__":
    main()

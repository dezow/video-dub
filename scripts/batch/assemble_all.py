#!/usr/bin/env python3
"""
assemble_all.py — Assemble all microlearning videos for all voices/episodes.

Calls assemble_microlearning.py for each episode/voice combination where
voice_timings exist but output video doesn't.

Usage:
  python scripts/batch/assemble_all.py --dry-run
  python scripts/batch/assemble_all.py
  python scripts/batch/assemble_all.py --episode v03_anxiete
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent

PROJECTS = ROOT / "projects" / "microlearning_youtube"
OUTPUT_DIR = PROJECTS / "output"
ASSEMBLE_SCRIPT = ROOT / "scripts" / "generators" / "assemble_microlearning.py"

# T-13 audit 2026-05-19 : auto-discover (était hardcoded + manquait v08+v09).
from shared.microlearning_episodes import episode_list
EPISODES = episode_list()
VOICES = ["deep600", "deep800", "youtube500"]


def main():
    parser = argparse.ArgumentParser(description="Assemble all microlearning videos")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--episode", help="Single episode")
    parser.add_argument("--force", action="store_true", help="Reassemble even if output exists")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    episodes = [args.episode] if args.episode else EPISODES

    work = []
    for ep in episodes:
        seg_dir = PROJECTS / "segments" / ep
        for voice in VOICES:
            timings = seg_dir / f"voice_timings_{voice}.json"
            output = OUTPUT_DIR / f"{ep}_{voice}.mp4"

            if not timings.exists():
                print(f"  SKIP {ep}/{voice}: no timings")
                continue
            if output.exists() and not args.force:
                print(f"  SKIP {ep}/{voice}: output exists ({output.stat().st_size // 1024}K)")
                continue

            work.append((ep, voice, output))

    if not work:
        print("\nNothing to assemble — all videos up to date.")
        return

    print(f"\n{'=' * 60}")
    print(f"  Video Assembly: {len(work)} videos")
    print(f"{'=' * 60}")
    for ep, voice, out in work:
        print(f"  {ep} / {voice} → {out.name}")

    if args.dry_run:
        print("\n[DRY RUN] No videos assembled.")
        return

    ok, fail = 0, 0
    for i, (ep, voice, output) in enumerate(work):
        print(f"\n[{i + 1}/{len(work)}] {ep} / {voice}")
        cmd = [
            sys.executable,
            str(ASSEMBLE_SCRIPT),
            "--project",
            "microlearning_youtube",
            "--episode",
            ep,
            "--voice",
            voice,
            "--output",
            str(output),
        ]
        result = subprocess.run(cmd, cwd=str(ROOT))
        if result.returncode != 0:
            print("  ERROR: assembly failed")
            fail += 1
        else:
            size_mb = output.stat().st_size / 1e6 if output.exists() else 0
            print(f"  → {output.name} ({size_mb:.1f} MB)")
            ok += 1

    print(f"\n{'=' * 60}")
    print(f"  DONE: {ok} assembled, {fail} failed")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
generate_timings_all.py — Generate voice_timings for all voices/episodes.

Uses segment_narration_chunked() from shared/audio_segmenter.py.
Requires GPU (Whisper large-v3, ~10GB VRAM). Kill ComfyUI first if VRAM tight.

Usage:
  python scripts/batch/generate_timings_all.py
  python scripts/batch/generate_timings_all.py --episode v03_anxiete --voice deep800
  python scripts/batch/generate_timings_all.py --dry-run
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.audio_segmenter import segment_narration_chunked

PROJECTS = ROOT / "projects" / "microlearning_youtube"

EPISODES = {
    "v02_dopamine": PROJECTS / "scripts" / "script_v02_dopamine.json",
    "v03_anxiete": PROJECTS / "scripts" / "script_v03_anxiete.json",
    "v04_confiance": PROJECTS / "scripts" / "script_v04_confiance.json",
    "v05_procrastination": PROJECTS / "scripts" / "script_v05_procrastination.json",
    "v06_sommeil": PROJECTS / "scripts" / "script_v06_sommeil.json",
    "v07_memoire": PROJECTS / "scripts" / "script_v07_memoire.json",
    "v08_charisme": PROJECTS / "scripts" / "script_v08_charisme.json",
    "v09_intelligence": PROJECTS / "scripts" / "script_v09_intelligence.json",
}

VOICES = ["deep600", "deep800", "youtube500"]


def main():
    parser = argparse.ArgumentParser(description="Generate voice timings for all voices/episodes")
    parser.add_argument("--episode", help="Single episode (e.g. v03_anxiete)")
    parser.add_argument("--voice", help="Single voice (e.g. deep800)")
    parser.add_argument("--dry-run", action="store_true", help="Show plan without generating")
    parser.add_argument("--force", action="store_true", help="Regenerate even if timings exist")
    parser.add_argument(
        "--trim-method", choices=["blind", "adaptive"], default="adaptive",
        help="Trim method to apply per chunk before Whisper. Must match how "
             "full_voice_<voice>.wav was concatenated. Default: adaptive "
             "(matches clone_icl_all.py since 2026-05-09).",
    )
    args = parser.parse_args()

    episodes = {args.episode: EPISODES[args.episode]} if args.episode else EPISODES
    voices = [args.voice] if args.voice else VOICES

    # Build work list
    work = []
    for ep_name, script_path in episodes.items():
        seg_dir = PROJECTS / "segments" / ep_name
        for voice in voices:
            timings_path = seg_dir / f"voice_timings_{voice}.json"
            if timings_path.exists() and not args.force:
                print(f"  SKIP {ep_name}/{voice}: timings exist")
                continue
            # Check chunks exist
            chunks = list(seg_dir.glob(f"_chunk_{voice}_*.wav"))
            chunks = [c for c in chunks if not c.stem.endswith("_best")]
            if not chunks:
                print(f"  SKIP {ep_name}/{voice}: no chunk files")
                continue
            work.append((ep_name, script_path, seg_dir, voice, len(chunks)))

    if not work:
        print("\nNothing to do — all timings up to date.")
        return

    print(f"\n{'=' * 60}")
    print(f"  Voice Timings Generation: {len(work)} jobs")
    print(f"{'=' * 60}")
    for ep, _, _, voice, n_chunks in work:
        print(f"  {ep} / {voice} ({n_chunks} chunks)")

    if args.dry_run:
        print("\n[DRY RUN] No timings generated.")
        return

    for i, (ep_name, script_path, seg_dir, voice, n_chunks) in enumerate(work):
        print(f"\n{'─' * 60}")
        print(f"  [{i + 1}/{len(work)}] {ep_name} / {voice}")
        print(f"{'─' * 60}")

        script = json.loads(script_path.read_text(encoding="utf-8"))
        shots = [
            {"id": s.get("id", j + 1), "text": s.get("text", "")}
            for j, s in enumerate(script.get("shots", []))
        ]

        segment_narration_chunked(
            chunk_dir=str(seg_dir),
            voice_name=voice,
            shots=shots,
            trim_s=0.4,                  # only used if trim_method="blind"
            language="fr",
            trim_method=args.trim_method,
        )

    print(f"\n{'=' * 60}")
    print(f"  ALL DONE: {len(work)} timings generated")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()

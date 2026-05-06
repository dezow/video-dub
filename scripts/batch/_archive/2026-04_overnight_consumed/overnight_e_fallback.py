#!/usr/bin/env python3
"""
overnight_e_fallback.py — Generate E fallback images for all F-rejected shots.

Reads tracking.json to find shots with rejected F verdicts, checks if E image
already exists, and generates missing E images via generate_images_fe.py.

Run overnight — Flux Dev at ~80s/image, 68 shots = ~90 minutes.

Usage:
  python scripts/batch/overnight_e_fallback.py --dry-run     # preview only
  python scripts/batch/overnight_e_fallback.py               # full generation
  python scripts/batch/overnight_e_fallback.py --episode v06_sommeil  # single ep
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

PROJECTS = ROOT / "projects" / "microlearning_youtube"

EPISODES = [
    "v02_dopamine", "v03_anxiete", "v04_confiance",
    "v05_procrastination", "v06_sommeil", "v07_memoire",
]


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def find_rejected_without_e(tracking, episode):
    """Find shots with rejected F verdict but no E image on disk."""
    ep_data = tracking.get("episodes", {}).get(episode, {})
    lines = ep_data.get("lines", {})
    seg_dir = PROJECTS / "segments" / episode

    rejected_no_e = []
    for line_key, line_data in lines.items():
        shot_id = int(line_key)

        # Check if F is rejected
        f_verdict = line_data.get("verdict_F_image")
        if f_verdict != "rejected":
            continue

        # Check if E image already exists on disk
        e_exists = any(seg_dir.glob(f"shot_{shot_id:02d}_flux_E*.png"))
        if e_exists:
            continue

        rejected_no_e.append(shot_id)

    return sorted(rejected_no_e)


def main():
    parser = argparse.ArgumentParser(description="Overnight E fallback generation")
    parser.add_argument("--dry-run", action="store_true", help="Preview without generating")
    parser.add_argument("--episode", help="Single episode (e.g. v06_sommeil)")
    args = parser.parse_args()

    tracking_path = PROJECTS / "tracking.json"
    if not tracking_path.exists():
        log("ERROR: tracking.json not found")
        sys.exit(1)

    tracking = json.loads(tracking_path.read_text(encoding="utf-8"))

    episodes = [args.episode] if args.episode else EPISODES
    all_work = {}
    total = 0

    for ep in episodes:
        shots = find_rejected_without_e(tracking, ep)
        if shots:
            all_work[ep] = shots
            total += len(shots)

    log(f"\n{'='*60}")
    log(f"  Overnight E Fallback Generation")
    log(f"  {total} shots across {len(all_work)} episodes")
    log(f"  Estimated time: ~{total * 80 // 60} minutes ({total} x ~80s)")
    log(f"{'='*60}")

    for ep, shots in all_work.items():
        log(f"  {ep}: {len(shots)} shots → {shots}")

    if not all_work:
        log("\nNothing to do — all rejected F shots have E fallbacks.")
        return

    if args.dry_run:
        log("\n[DRY RUN] No images generated.")
        return

    for ep, shots in all_work.items():
        shots_str = ",".join(str(s) for s in shots)
        log(f"\n{'─'*60}")
        log(f"  Generating E for {ep}: {len(shots)} shots")
        log(f"{'─'*60}")

        cmd = [
            sys.executable,
            str(ROOT / "scripts" / "batch" / "generate_images_fe.py"),
            "--episode", ep,
            "--channel", "E",
            "--shots", shots_str,
        ]

        result = subprocess.run(cmd, cwd=str(ROOT))
        if result.returncode != 0:
            log(f"  ERROR: generate_images_fe.py failed for {ep}")
        else:
            log(f"  Done: {ep}")

    log(f"\n{'='*60}")
    log(f"  OVERNIGHT E FALLBACK COMPLETE")
    log(f"{'='*60}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Overnight batch: generate missing Flux A/B/C/D images for V03 + V04.

Skips shots with already approved images (tracking.json verdict=approved).
Generates variants that don't exist yet on disk.

Usage:
  python scripts/batch/generate_v03_v04_images.py
  python scripts/batch/generate_v03_v04_images.py --episode v03_anxiete
  python scripts/batch/generate_v03_v04_images.py --variant D  # only D variant
  python scripts/batch/generate_v03_v04_images.py --dry-run    # preview only

Requires: ComfyUI running on port 8188, .venv_comfyui/
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROJECTS = ROOT / "projects/microlearning_youtube"
SEEDS = {"A": 42, "B": 500, "C": 700, "D": 900}

EPISODES = {
    "v03_anxiete": PROJECTS / "scripts/script_v03_anxiete.json",
    "v04_confiance": PROJECTS / "scripts/script_v04_confiance.json",
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def load_tracking():
    tp = PROJECTS / "tracking.json"
    if tp.exists():
        return json.loads(tp.read_text())
    return {}


def is_approved(tracking, episode, shot_idx, variant):
    """Check if a shot variant has an approved verdict."""
    eps = tracking.get("episodes", {}).get(episode, {})
    shots = eps.get("shots", {})
    line_data = shots.get(str(shot_idx), {})
    verdict = line_data.get(f"verdict_{variant}_image")
    return verdict == "approved"


def image_exists(seg_dir, shot_id, variant):
    """Check if an image for this shot+variant exists on disk."""
    # Check flux_{variant} pattern (B, C, D)
    for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_{variant}*.png"):
        return True
    # For A: also check shot_NN_flux_A.png
    if variant == "A":
        for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_A*.png"):
            return True
        # Old format: shot_NN_flux_s{seed}.png
        for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_s*.png"):
            return True
    return False


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", help="Single episode (e.g. v03_anxiete)")
    parser.add_argument("--variant", help="Single variant (A/B/C/D)")
    parser.add_argument("--dry-run", action="store_true", help="Preview only")
    args = parser.parse_args()

    variants = list(args.variant) if args.variant else ["A", "B", "C", "D"]
    episodes = {args.episode: EPISODES[args.episode]} if args.episode else EPISODES

    tracking = load_tracking()
    client = ComfyUIClient()

    # Ensure ComfyUI is running
    if not args.dry_run:
        if not client.is_running():
            log("ERROR: ComfyUI not running. Start with: bash launch_comfyui.sh")
            sys.exit(1)

    total_gen = 0
    total_skip = 0

    for ep_name, script_path in episodes.items():
        script = json.loads(script_path.read_text())
        shots = script["shots"]
        seg_dir = PROJECTS / "segments" / ep_name
        seg_dir.mkdir(parents=True, exist_ok=True)

        log(f"\n{'#' * 60}")
        log(f"# {ep_name}: {len(shots)} shots, variants {variants}")
        log(f"{'#' * 60}")

        for shot in shots:
            sid = shot["id"]
            line_idx = sid - 1

            for variant in variants:
                prompt_key = f"flux_prompt_{variant}" if variant != "A" else "flux_prompt"
                prompt = shot.get(prompt_key, "")

                if not prompt:
                    continue

                # Skip if approved
                if is_approved(tracking, ep_name, line_idx, variant):
                    total_skip += 1
                    continue

                # Skip if image exists
                if image_exists(seg_dir, sid, variant):
                    total_skip += 1
                    continue

                seed = SEEDS[variant]
                out_name = f"shot_{sid:02d}_flux_{variant}"
                out_path = seg_dir / f"{out_name}.png"

                if args.dry_run:
                    log(f"  [DRY] Shot {sid:02d} {variant} ({len(prompt)} chars)")
                    total_gen += 1
                    continue

                log(f"  Shot {sid:02d} {variant} (seed={seed})...")
                t0 = time.time()

                try:
                    wf = Flux2PromptBuilder.image(
                        text=prompt,
                        width=1024, height=576,
                        seed=seed,
                        filename_prefix=out_name,
                    )
                    result = client.queue(wf)
                    client.extract_image(result, "8", out_path)
                    elapsed = time.time() - t0
                    log(f"    -> {out_path.name} ({out_path.stat().st_size // 1024}K, {elapsed:.0f}s)")
                    total_gen += 1
                except Exception as e:
                    log(f"    ERROR: {e}")
                    time.sleep(5)

        log(f"\n  {ep_name}: generated={total_gen}, skipped={total_skip}")

    log(f"\n=== BATCH DONE: {total_gen} generated, {total_skip} skipped ===")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Batch: generate Flux A/B/C/D images for V05, V06, V07.

D (page blanche) is generated FIRST as priority channel.

Usage:
  python scripts/batch/generate_v05_v07_images.py
  python scripts/batch/generate_v05_v07_images.py --episode v05_procrastination
  python scripts/batch/generate_v05_v07_images.py --variant D
  python scripts/batch/generate_v05_v07_images.py --dry-run

Requires: ComfyUI running on port 8188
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
# D first — priority channel
VARIANT_ORDER = ["D", "A", "B", "C"]

EPISODES = {
    "v05_procrastination": PROJECTS / "scripts/script_v05_procrastination.json",
    "v06_sommeil": PROJECTS / "scripts/script_v06_sommeil.json",
    "v07_memoire": PROJECTS / "scripts/script_v07_memoire.json",
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def image_exists(seg_dir, shot_id, variant):
    for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_{variant}*.png"):
        return True
    if variant == "A":
        for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_A*.png"):
            return True
        for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_s*.png"):
            return True
    return False


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", help="Single episode")
    parser.add_argument("--variant", help="Single variant (A/B/C/D)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    variants = [args.variant] if args.variant else VARIANT_ORDER
    episodes = {args.episode: EPISODES[args.episode]} if args.episode else EPISODES

    client = ComfyUIClient()
    if not args.dry_run and not client.is_running():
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

        for variant in variants:
            for shot in shots:
                sid = shot["id"]
                prompt_key = f"flux_prompt_{variant}" if variant != "A" else "flux_prompt"
                prompt = shot.get(prompt_key, "")
                if not prompt:
                    continue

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
                        text=prompt, width=1024, height=576,
                        seed=seed, filename_prefix=out_name,
                    )
                    result = client.queue(wf)
                    client.extract_image(result, "8", out_path)
                    log(f"    -> {out_path.name} ({out_path.stat().st_size // 1024}K, {time.time() - t0:.0f}s)")
                    total_gen += 1
                except Exception as e:
                    log(f"    ERROR: {e}")
                    time.sleep(5)

    log(f"\n=== BATCH DONE: {total_gen} generated, {total_skip} skipped ===")


if __name__ == "__main__":
    main()

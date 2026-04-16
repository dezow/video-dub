#!/usr/bin/env python3
"""
Batch image generation for Zizi Fruits Mega Fruits — Version C.
Generates 3 seed variants (A/B/C) per shot across all 8 episodes.

Usage:
    python scripts/batch/generate_zizifruits_images.py [--episode 01] [--resume]

Seeds: A=42, B=500, C=700 (added to scene image_seed)
Output: projects/fraise_vs_avocat/segments/s01eXX_C/line_NNN_speaker_A.png
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROJECT_DIR = ROOT / "projects" / "fraise_vs_avocat"
SEED_OFFSETS = {"A": 42, "B": 500, "C": 700}


def generate_episode(client: ComfyUIClient, ep: str, resume: bool = True):
    """Generate all images for one episode."""
    script_path = PROJECT_DIR / f"script_s01e{ep}_C.json"
    if not script_path.exists():
        print(f"  SKIP EP{ep}: script not found")
        return 0, 0

    with open(script_path) as f:
        script = json.load(f)

    seg_dir = PROJECT_DIR / "segments" / f"s01e{ep}_C"
    seg_dir.mkdir(parents=True, exist_ok=True)

    scenes = script["scenes"]
    generated = 0
    skipped = 0
    failed = 0

    for i, scene in enumerate(scenes):
        scene_id = scene["scene_id"]
        speaker = scene["lines"][0]["speaker"] if scene.get("lines") else "unknown"
        prompt_text = scene.get("image_prompt", "")

        if not prompt_text:
            print(f"    Scene {scene_id}: NO IMAGE PROMPT — skipping")
            skipped += 1
            continue

        for variant, seed_offset in SEED_OFFSETS.items():
            seed = scene.get("image_seed", 1000) + seed_offset
            filename = f"line_{i+1:03d}_{speaker}_{variant}"
            output_path = seg_dir / f"{filename}.png"

            if resume and output_path.exists():
                skipped += 1
                continue

            try:
                flux_prompt = Flux2PromptBuilder.image(
                    text=prompt_text,
                    width=720,
                    height=1280,
                    seed=seed,
                    steps=20,
                    cfg=3.5,
                    filename_prefix=filename,
                )
                result = client.queue(flux_prompt, timeout=600)
                client.extract_image(result, "8", output_path)
                generated += 1
                print(f"    [{i+1}/{len(scenes)}] {filename} ✓ (seed={seed})")

            except TimeoutError:
                failed += 1
                print(f"    [{i+1}/{len(scenes)}] {filename} ✗ TIMEOUT")
            except Exception as e:
                failed += 1
                err = str(e)[:100]
                print(f"    [{i+1}/{len(scenes)}] {filename} ✗ {err}")
                # If ComfyUI crashed, wait and retry once
                if "Connection" in err or "refused" in err:
                    print("    → ComfyUI may have crashed. Waiting 30s...")
                    time.sleep(30)
                    try:
                        client.is_running()
                    except Exception:
                        print("    → ComfyUI is down. Exiting episode.")
                        return generated, skipped

    return generated, skipped


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", type=str, default=None,
                        help="Generate only this episode (e.g. '01')")
    parser.add_argument("--no-resume", action="store_true",
                        help="Regenerate ALL images (don't skip existing)")
    args = parser.parse_args()

    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI not running!")
        sys.exit(1)

    episodes = [args.episode] if args.episode else \
        ["01", "02", "03", "04", "05", "06", "07", "08"]
    resume = not args.no_resume

    print(f"=== Zizi Fruits Mega Fruits — Image Batch Generation ===")
    print(f"Episodes: {', '.join(episodes)}")
    print(f"Resume mode: {resume}")
    print(f"Seeds: A={SEED_OFFSETS['A']}, B={SEED_OFFSETS['B']}, C={SEED_OFFSETS['C']}")
    print()

    total_gen = 0
    total_skip = 0
    start_time = time.time()

    for ep in episodes:
        print(f"--- EP{ep} ---")
        gen, skip = generate_episode(client, ep, resume=resume)
        total_gen += gen
        total_skip += skip
        elapsed = time.time() - start_time
        rate = total_gen / (elapsed / 60) if total_gen > 0 else 0
        print(f"  EP{ep} done: {gen} generated, {skip} skipped")
        print(f"  Total so far: {total_gen} generated, {total_skip} skipped")
        if rate > 0:
            remaining = (750 - total_gen - total_skip) / rate
            print(f"  Rate: {rate:.1f} img/min, est remaining: {remaining:.0f} min")
        print()

    elapsed = time.time() - start_time
    print(f"=== BATCH COMPLETE ===")
    print(f"Total: {total_gen} generated, {total_skip} skipped")
    print(f"Time: {elapsed/3600:.1f}h")


if __name__ == "__main__":
    main()

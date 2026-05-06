#!/usr/bin/env python3
"""
generate_fruits_images.py — Generate triple-proposal images for Les Fruits de l'Amour.

For each scene in each episode, generates 3 image variants (seeds A/B/C)
using Flux 2 Dev via ComfyUI API.

Usage:
  python scripts/batch/generate_fruits_images.py --dry-run
  python scripts/batch/generate_fruits_images.py
  python scripts/batch/generate_fruits_images.py --episode s01e01
  python scripts/batch/generate_fruits_images.py --episode s01e02 --seeds 1  # only seed A
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient, ensure_comfyui
from shared.workflow_builder import Flux2PromptBuilder

PROJECTS_DIR = ROOT / "projects" / "fraise_vs_avocat"

EPISODES = [f"s01e{i:02d}" for i in range(1, 9)]

# Seed offsets for triple proposal
SEED_OFFSETS = {"A": 0, "B": 100, "C": 200}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Generate triple-proposal images for Fruits")
    parser.add_argument("--episode", help="Single episode (e.g. s01e01)")
    parser.add_argument(
        "--seeds",
        type=int,
        default=3,
        choices=[1, 2, 3],
        help="Number of seed variants (1=A only, 3=A+B+C)",
    )
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true", help="Regenerate even if image exists")
    parser.add_argument(
        "--version", default="A", help="Version prefix for output dirs (A=default, B=version B)"
    )
    args = parser.parse_args()

    episodes = [args.episode] if args.episode else EPISODES
    seed_keys = list(SEED_OFFSETS.keys())[: args.seeds]

    # Build work list
    work = []
    for ep in episodes:
        script_path = PROJECTS_DIR / f"script_{ep}.json"
        if not script_path.exists():
            log(f"SKIP {ep}: no script")
            continue

        script = json.loads(script_path.read_text(encoding="utf-8"))
        config = json.loads((PROJECTS_DIR / "config.json").read_text(encoding="utf-8"))
        speakers = config.get("speakers", {})
        seg_dir = (
            PROJECTS_DIR / "segments" / (ep if args.version == "A" else f"{ep}_v{args.version}")
        )
        seg_dir.mkdir(parents=True, exist_ok=True)

        # Build scene lookup for décor context
        scene_lookup = {sc["scene_id"]: sc for sc in script.get("scenes", [])}

        # Normalize script to get per-line shots with correct speakers
        from shared.script_schema import normalize_script

        shots = normalize_script(script)

        for i, shot in enumerate(shots):
            speaker = shot.speaker
            sp_config = speakers.get(speaker, {})

            # Build prompt: speaker's character image_prompt + scene décor hints
            base_prompt = sp_config.get("image_prompt", "")
            if not base_prompt:
                log(f"SKIP {ep} line {i} [{speaker}]: no image_prompt in config")
                continue

            # Get scene context (lighting, décor, emotion) from scene image_prompt
            scene = scene_lookup.get(shot.scene_id, {})
            scene_prompt = scene.get("image_prompt", "")
            # Extract décor/lighting from scene prompt (last sentence usually has the energy/lighting)
            scene_context = ""
            if scene_prompt:
                # Take décor hints: everything after the character description
                parts = scene_prompt.split(". ")
                context_parts = [
                    p
                    for p in parts
                    if any(
                        w in p.lower()
                        for w in [
                            "lighting",
                            "energy",
                            "confessional",
                            "salon",
                            "terrace",
                            "pool",
                            "kitchen",
                            "corridor",
                            "villa",
                            "neon",
                            "spotlight",
                            "candlelight",
                        ]
                    )
                ]
                if context_parts:
                    scene_context = ". ".join(context_parts[-2:])

            # Combine: character card + scene context
            prompt = base_prompt
            if scene_context:
                # Replace the default background with scene-specific context
                prompt = prompt.rsplit("Background:", 1)[0] + scene_context

            base_seed = sp_config.get("image_seed", 900)

            for key in seed_keys:
                seed = base_seed + SEED_OFFSETS[key]
                out_path = seg_dir / f"line_{i:03d}_{speaker}_{key}.png"

                if out_path.exists() and not args.force:
                    continue

                work.append(
                    {
                        "episode": ep,
                        "line_idx": i,
                        "speaker": speaker,
                        "seed_key": key,
                        "seed": seed,
                        "prompt": prompt,
                        "output": out_path,
                        "seg_dir": seg_dir,
                    }
                )

    if not work:
        log("Nothing to generate — all images exist.")
        return

    log(f"\n{'=' * 60}")
    log(f"  Fruits Image Generation: {len(work)} images")
    log(f"  Episodes: {episodes}")
    log(f"  Seeds: {seed_keys}")
    log("  Resolution: 720x1280 (9:16)")
    log(f"{'=' * 60}")

    if args.dry_run:
        for w in work:
            log(
                f"  [DRY] {w['episode']} line {w['line_idx']} [{w['speaker']}] seed {w['seed_key']} ({w['seed']})"
            )
        log(f"\n[DRY RUN] {len(work)} images would be generated.")
        return

    # Ensure ComfyUI is running
    ensure_comfyui()
    client = ComfyUIClient()

    total_gen = 0
    total_err = 0
    t_start = time.time()

    for i, w in enumerate(work):
        log(
            f"\n[{i + 1}/{len(work)}] {w['episode']} line {w['line_idx']} [{w['speaker']}] seed {w['seed_key']} ({w['seed']})"
        )

        try:
            t0 = time.time()
            wf = Flux2PromptBuilder.image(
                text=w["prompt"],
                width=720,
                height=1280,
                seed=w["seed"],
                steps=20,
                cfg=3.5,
                filename_prefix=f"fruits_{w['episode']}_l{w['line_idx']:03d}_{w['speaker']}_{w['seed_key']}",
            )
            result = client.queue(wf, timeout=600)
            client.extract_image(result, "8", w["output"])

            elapsed = time.time() - t0
            size_kb = w["output"].stat().st_size // 1024
            log(f"  -> {w['output'].name} ({size_kb}K, {elapsed:.1f}s)")
            total_gen += 1

        except Exception as e:
            log(f"  ERROR: {e}")
            total_err += 1
            time.sleep(3)

        # Save manifest after each episode completes
        if i + 1 < len(work) and work[i + 1]["episode"] != w["episode"] or i + 1 == len(work):
            _save_manifest(w["seg_dir"], w["episode"], seed_keys, total_gen)

    elapsed_total = time.time() - t_start
    log(f"\n{'=' * 60}")
    log(f"  DONE: {total_gen} generated, {total_err} errors ({elapsed_total / 60:.1f} min)")
    log(f"{'=' * 60}")


def _save_manifest(seg_dir, episode, seed_keys, count):
    """Save image generation manifest."""
    actual_count = len(list(seg_dir.glob("scene_*_*.png")))
    manifest = {
        "project": "fraise_vs_avocat",
        "episode": episode,
        "model": "flux2_dev_fp8mixed.safetensors",
        "text_encoder": "mistral_3_small_flux2_fp8.safetensors",
        "vae": "flux2-vae.safetensors",
        "steps": 20,
        "cfg": 3.5,
        "resolution": "720x1280",
        "seed_variants": seed_keys,
        "n_images": actual_count,
        "generated_at": datetime.now().isoformat(),
    }
    path = seg_dir / "_image_manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    log(f"  Manifest: {path.name} ({actual_count} images)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Batch: generate Klein F and/or Flux E images for microlearning episodes.

Unified image generation via ComfyUI API.
  - Channel F (Klein 4B): klein_prompt, seed=900, 4 steps, CFG 1.0, ~6s/img
  - Channel E (Flux Dev): flux_prompt_E, seed=900, 10 steps, CFG 3.5, ~80s/img

Usage:
  python scripts/batch/generate_images_fe.py --episode v02_dopamine --channel F
  python scripts/batch/generate_images_fe.py --episode v04_confiance --channel E --shots 20,25,28
  python scripts/batch/generate_images_fe.py --channel F  # all episodes
  python scripts/batch/generate_images_fe.py --dry-run --channel F

Requires: ComfyUI running on port 8188
"""
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Klein4BPromptBuilder, Flux2PromptBuilder

PROJECTS = ROOT / "projects/microlearning_youtube"

EPISODES = {
    "v02_dopamine": PROJECTS / "scripts/script_v02_dopamine.json",
    "v03_anxiete": PROJECTS / "scripts/script_v03_anxiete.json",
    "v04_confiance": PROJECTS / "scripts/script_v04_confiance.json",
    "v05_procrastination": PROJECTS / "scripts/script_v05_procrastination.json",
    "v06_sommeil": PROJECTS / "scripts/script_v06_sommeil.json",
    "v07_memoire": PROJECTS / "scripts/script_v07_memoire.json",
}

CHANNEL_CONFIG = {
    "F": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt",
        "seed": 900,
        "steps": 4,
        "cfg": 1.0,
        "width": 1024,
        "height": 576,
    },
    "E": {
        "builder": Flux2PromptBuilder,
        "prompt_field": "flux_prompt_E",
        "seed": 900,
        "steps": 10,
        "cfg": 3.5,
        "width": 1024,
        "height": 576,
    },
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def image_exists(seg_dir, shot_id, channel):
    """Check if a channel image already exists for this shot."""
    for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_{channel}*.png"):
        return True
    return False


def save_manifest(seg_dir, episode, channel, n_shots, conf):
    """Save channel manifest with generation metadata."""
    manifest = {
        "channel": channel,
        "model": conf["builder"]._UNET,
        "text_encoder": conf["builder"]._CLIP,
        "vae": conf["builder"]._VAE,
        "steps": conf["steps"],
        "cfg": conf["cfg"],
        "sampler": "euler",
        "scheduler": "simple",
        "seed": conf["seed"],
        "resolution": f"{conf['width']}x{conf['height']}",
        "prompt_field": conf["prompt_field"],
        "episode": episode,
        "n_shots": n_shots,
        "generated_at": datetime.now().isoformat(),
    }
    path = seg_dir / f"_channel_{channel}_manifest.json"
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    log(f"  Manifest saved: {path.name}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Generate F/E images via ComfyUI")
    parser.add_argument("--episode", help="Single episode (e.g. v02_dopamine)")
    parser.add_argument("--channel", required=True, choices=["F", "E"],
                        help="Channel to generate")
    parser.add_argument("--shots", help="Comma-separated shot IDs (e.g. 20,25,28)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true",
                        help="Regenerate even if image exists")
    args = parser.parse_args()

    conf = CHANNEL_CONFIG[args.channel]
    shot_filter = set(int(x) for x in args.shots.split(",")) if args.shots else None

    episodes = {args.episode: EPISODES[args.episode]} if args.episode else EPISODES

    client = ComfyUIClient()
    if not args.dry_run and not client.is_running():
        log("ERROR: ComfyUI not running. Start with: bash launch_comfyui.sh")
        sys.exit(1)

    # Free VRAM from any previously loaded model before switching
    if not args.dry_run:
        client.free_memory()
        log("VRAM freed — loading fresh model")

    # Validate models
    if not args.dry_run:
        missing = conf["builder"].validate_models()
        if missing:
            log(f"ERROR: Missing models: {', '.join(missing)}")
            sys.exit(1)

    total_gen = 0
    total_skip = 0
    total_err = 0

    for ep_name, script_path in episodes.items():
        script = json.loads(script_path.read_text())
        shots = script["shots"]
        seg_dir = PROJECTS / "segments" / ep_name
        seg_dir.mkdir(parents=True, exist_ok=True)

        log(f"\n{'='*60}")
        log(f"  {ep_name}: {len(shots)} shots, channel {args.channel}")
        log(f"{'='*60}")

        ep_gen = 0
        for shot in shots:
            sid = shot["id"]

            if shot_filter and sid not in shot_filter:
                continue

            prompt = shot.get(conf["prompt_field"], "")
            if not prompt:
                log(f"  Shot {sid:03d}: SKIP (no {conf['prompt_field']})")
                total_skip += 1
                continue

            if not args.force and image_exists(seg_dir, sid, args.channel):
                total_skip += 1
                continue

            out_name = f"shot_{sid:02d}_flux_{args.channel}"

            if args.dry_run:
                log(f"  Shot {sid:03d}: [DRY] {args.channel} ({len(prompt)} chars)")
                total_gen += 1
                ep_gen += 1
                continue

            log(f"  Shot {sid:03d}: generating {args.channel}...")
            t0 = time.time()
            try:
                wf = conf["builder"].image(
                    text=prompt,
                    width=conf["width"],
                    height=conf["height"],
                    seed=conf["seed"],
                    steps=conf["steps"],
                    cfg=conf["cfg"],
                    filename_prefix=out_name,
                )
                result = client.queue(wf)
                out_path = seg_dir / f"{out_name}.png"
                client.extract_image(result, "8", out_path)
                elapsed = time.time() - t0
                size_kb = out_path.stat().st_size // 1024
                log(f"         -> {out_path.name} ({size_kb}K, {elapsed:.1f}s)")
                total_gen += 1
                ep_gen += 1
            except Exception as e:
                log(f"         ERROR: {e}")
                total_err += 1
                time.sleep(3)

        if ep_gen > 0 and not args.dry_run:
            # Count ALL channel images on disk, not just this batch
            actual_count = len(list(seg_dir.glob(f"shot_*_flux_{args.channel}*.png")))
            save_manifest(seg_dir, ep_name, args.channel, actual_count, conf)

    log(f"\n{'='*60}")
    log(f"  DONE: {total_gen} generated, {total_skip} skipped, {total_err} errors")
    log(f"{'='*60}")


if __name__ == "__main__":
    main()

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
  python scripts/batch/generate_images_fe.py --channel F --workers 1  # force sequential

Requires: ComfyUI running on 8188 (single-GPU) or 8188+8189 (dual-GPU dispatch).
With 2+ GPUs detected, the script auto-discovers both instances and dispatches
shots round-robin across them (~2× throughput on long batches).
"""

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_pool import ComfyUIPool, default_urls
from shared.workflow_builder import Flux2PromptBuilder, Klein4BPromptBuilder

PROJECTS = ROOT / "projects/microlearning_youtube"

# T-13 audit 2026-05-19 : EPISODES auto-discovered (shared/microlearning_episodes.py).
# Plus de hardcoded dict éparpillé sur 4 batch scripts — adding v10 = poser le
# script_v10_*.json, no code edit.
from shared.microlearning_episodes import episodes_dict
EPISODES = episodes_dict()

CHANNEL_CONFIG = {
    # Channel Z (added 2026-05-29) is the canonical "perfect recipe"
    # output produced by `shared.klein_prompt_recipe` (3 modes + orange
    # always-present + anti-patterns) + `scripts.apply_klein_recipe`.
    # Same model + params as F (Klein 4B FP8) for production speed.
    # Reads from the `klein_prompt` field after `apply_klein_recipe`
    # rewrites it via the recipe builder. The DA name for this channel
    # is "DA Z" (or "Recipe Z") — the ultimate Petit Malin doodle style.
    "Z": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt",
        "seed": 900,
        "steps": 4,
        "cfg": 1.0,
        "width": 1024,
        "height": 576,
    },
    "F": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt",
        "seed": 900,
        "steps": 4,
        "cfg": 1.0,
        "width": 1024,
        "height": 576,
    },
    # ZA / ZB / ZC (2026-05-30) — per-mode variants for 3-mode authoring.
    # Same model / seed / params as Z ; differs only by prompt source field
    # (klein_prompt_modeA / _modeB / _modeC) and output filename suffix.
    # Used by v08+ episodes that author 3 modes per shot for user picking.
    "ZA": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt_modeA",
        "seed": 900,
        "steps": 4,
        "cfg": 1.0,
        "width": 1024,
        "height": 576,
    },
    "ZB": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt_modeB",
        "seed": 900,
        "steps": 4,
        "cfg": 1.0,
        "width": 1024,
        "height": 576,
    },
    "ZC": {
        "builder": Klein4BPromptBuilder,
        "prompt_field": "klein_prompt_modeC",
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
    """Check if a channel image already exists for this shot.

    Drift #8 fix (2026-05-18) : accept BOTH legacy 2-digit (`shot_NN_...`,
    used in v02-v09 production) AND new 3-digit (`shot_NNN_...`, canonical
    going forward). Glob `shot_*_flux_X*.png` then filter on the numeric
    prefix matching the requested shot_id."""
    pat_legacy = f"shot_{shot_id:02d}_flux_{channel}*.png"
    pat_new = f"shot_{shot_id:03d}_flux_{channel}*.png"
    return any(seg_dir.glob(pat_legacy)) or any(seg_dir.glob(pat_new))


def next_version_name(seg_dir, shot_id, channel):
    """T-V safety fix (2026-05-19) : compute the next available basename
    `shot_NN_flux_X[_vN]` for this shot+channel WITHOUT overwriting any
    existing version. Returns the canonical base if no PNG exists, else
    appends `_v2`, `_v3`, ... per AssetDiscovery's `_v(\\d+)$` regex.

    Why: previous code wrote `shot_NN_flux_X.png` direct → silent overwrite
    of the previous Klein generation. The 2026-05-19 incident destroyed
    637 originals of v04-v08 (recovered from _archive but viewer didn't
    surface archive). Auto-versioning makes overwrite impossible by default.
    """
    import re
    canonical_base = f"shot_{shot_id:02d}_flux_{channel}"
    canonical_path = seg_dir / f"{canonical_base}.png"
    if not canonical_path.exists():
        # No file yet → write canonical
        return canonical_base
    # Find highest existing _v<N>, return _v<N+1>
    max_v = 1  # canonical without suffix counts as v1
    for f in seg_dir.glob(f"{canonical_base}_v*.png"):
        m = re.search(r"_v(\d+)\.png$", f.name)
        if m:
            max_v = max(max_v, int(m.group(1)))
    return f"{canonical_base}_v{max_v + 1}"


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


def _generate_one(pool, conf, seg_dir, sid, prompt, out_name):
    """Build workflow, queue on pool, extract resulting PNG. Returns (sid, out_path, elapsed_s)."""
    t0 = time.time()
    wf = conf["builder"].image(
        text=prompt,
        width=conf["width"],
        height=conf["height"],
        seed=conf["seed"],
        steps=conf["steps"],
        cfg=conf["cfg"],
        filename_prefix=out_name,
    )
    result = pool.queue(wf)
    out_path = seg_dir / f"{out_name}.png"
    # extract_image only reads the result dict + ROOT/comfyui/output, so any
    # client instance works — pick the first.
    pool._clients[0].extract_image(result, "8", out_path)
    # CLAUDE.md § IMAGE BG NORMALIZE point 5 : ComfyUI Klein/Flux outputs
    # are noisy (RGB ~254 instead of 255). Normalize white-ish corners to
    # pure 255 so downstream composites (scene_renderer, thumbnails) don't
    # show a seam against pure-white panels. Threshold 235 is the doc canon.
    from shared.image_bg_normalize import normalize_to_pure_white
    normalize_to_pure_white(out_path, threshold=235)
    return sid, out_path, time.time() - t0


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Generate F/E images via ComfyUI")
    parser.add_argument("--episode", help="Single episode (e.g. v02_dopamine)")
    parser.add_argument("--channel", required=True,
                        choices=["F", "E", "Z", "ZA", "ZB", "ZC"],
                        help="Channel to generate. Z = canonical recipe-driven. "
                             "ZA/ZB/ZC = per-mode variants for 3-mode authoring (v08+).")
    parser.add_argument("--shots", help="Comma-separated shot IDs (e.g. 20,25,28)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite canonical `shot_NN_flux_X.png` even if it exists. "
                             "RISKY — destroys previous gen. Default = auto-suffix _v2/v3/...")
    parser.add_argument("--skip-existing", action="store_true",
                        help="Skip shot if any version (canonical or _vN) already exists. "
                             "Default = generate a new _vN alongside.")
    parser.add_argument(
        "--workers", type=int, default=0,
        help="Concurrent workers (0 = match pool size = number of GPUs). "
             "Use --workers 1 for sequential debug.",
    )
    args = parser.parse_args()

    conf = CHANNEL_CONFIG[args.channel]
    shot_filter = set(int(x) for x in args.shots.split(",")) if args.shots else None

    episodes = {args.episode: EPISODES[args.episode]} if args.episode else EPISODES

    pool = ComfyUIPool(default_urls())
    n_workers = args.workers if args.workers > 0 else pool.size
    n_workers = min(n_workers, pool.size)

    if not args.dry_run:
        running = pool.running_urls()
        if len(running) < pool.size:
            log(f"ERROR: ComfyUI not running on all instances. "
                f"Expected {pool.size}, found {len(running)}: {running}")
            log("       Start with: bash launch_comfyui_dual.sh (dual) "
                "or bash launch_comfyui.sh (single)")
            sys.exit(1)

        # Free VRAM on every instance before switching models
        pool.free_memory()
        log(f"VRAM freed on {pool.size} instance(s) — loading fresh model")

        missing = conf["builder"].validate_models()
        if missing:
            log(f"ERROR: Missing models: {', '.join(missing)}")
            sys.exit(1)

        log(f"Pool: {pool.size} instance(s) {pool.urls}, workers={n_workers}")

    # Counters are mutated only in the main thread (during `as_completed`
    # iteration), so no lock is needed.
    total_gen = 0
    total_skip = 0
    total_err = 0

    for ep_name, script_path in episodes.items():
        script = json.loads(script_path.read_text())
        shots = script["shots"]
        seg_dir = PROJECTS / "segments" / ep_name
        seg_dir.mkdir(parents=True, exist_ok=True)

        log(f"\n{'=' * 60}")
        log(f"  {ep_name}: {len(shots)} shots, channel {args.channel}")
        log(f"{'=' * 60}")

        ep_gen = 0
        # First pass: filter shots and decide what to generate
        jobs = []
        for shot in shots:
            sid = shot["id"]
            if shot_filter and sid not in shot_filter:
                continue
            prompt = shot.get(conf["prompt_field"], "")
            if not prompt:
                log(f"  Shot {sid:03d}: SKIP (no {conf['prompt_field']})")
                total_skip += 1
                continue
            # T-V safety (2026-05-19) : 3 modes opérateur stricts.
            #   default                  → si canonical existe, AUTO-SUFFIXE en _v2/v3/...
            #                              (jamais d'overwrite par accident).
            #   --skip-existing          → si canonical existe, SKIP (legacy "image_exists" guard).
            #   --force                  → écrit canonical, OVERWRITE.
            #                              Réservé aux regens explicites OK pour écraser.
            if args.skip_existing and image_exists(seg_dir, sid, args.channel):
                total_skip += 1
                continue
            if args.force:
                out_name = f"shot_{sid:02d}_flux_{args.channel}"
            else:
                # Default: never overwrite — auto-version. Preserves previous gen
                # as canonical and writes the new one as _vN. Operator can then
                # promote (cp) the chosen version to canonical from the viewer.
                out_name = next_version_name(seg_dir, sid, args.channel)
            if args.dry_run:
                log(f"  Shot {sid:03d}: [DRY] {args.channel} ({len(prompt)} chars)")
                total_gen += 1
                ep_gen += 1
                continue
            jobs.append((sid, prompt, out_name))

        # Second pass: dispatch jobs concurrently across the pool
        if jobs and not args.dry_run:
            with ThreadPoolExecutor(
                max_workers=n_workers, thread_name_prefix="cfui"
            ) as ex:
                futures = {
                    ex.submit(_generate_one, pool, conf, seg_dir, sid, prompt, out_name):
                    sid for sid, prompt, out_name in jobs
                }
                for sid, _, _ in jobs:
                    log(f"  Shot {sid:03d}: queued {args.channel}")
                for fut in as_completed(futures):
                    sid = futures[fut]
                    try:
                        sid_done, out_path, elapsed = fut.result()
                        size_kb = out_path.stat().st_size // 1024
                        log(f"  Shot {sid_done:03d}: -> {out_path.name} "
                            f"({size_kb}K, {elapsed:.1f}s)")
                        total_gen += 1
                        ep_gen += 1
                    except Exception as e:
                        log(f"  Shot {sid:03d}: ERROR: {e}")
                        total_err += 1

        if ep_gen > 0 and not args.dry_run:
            # Count ALL channel images on disk, not just this batch
            actual_count = len(list(seg_dir.glob(f"shot_*_flux_{args.channel}*.png")))
            save_manifest(seg_dir, ep_name, args.channel, actual_count, conf)

    log(f"\n{'=' * 60}")
    log(f"  DONE: {total_gen} generated, {total_skip} skipped, {total_err} errors")
    log(f"{'=' * 60}")


if __name__ == "__main__":
    main()

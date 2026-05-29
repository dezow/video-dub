"""Generate "simple + orange" Petit Malin doodle images via Flux 2 + ComfyUI.

Uses the canonical recipe extracted from v04 thumb_right_proposals (the
8 user-validated images). See `shared/petitmalin_doodle_prompt.py` for
the recipe + locked params.

USAGE — quick demo (8 archetypes from the canon menu) ::

    bash launch_comfyui_dual.sh  # need ComfyUI on :8188 (and :8189 if dual)
    python scripts/generate_petitmalin_doodles.py --demo \\
        --out-dir projects/microlearning_youtube/output/_doodle_demo

USAGE — batch from a JSON of concepts ::

    cat > /tmp/my_concepts.json << 'EOF'
    [
      {
        "slug": "01_focus_arrow",
        "subject": "A focused person",
        "action": "aiming an arrow at a target",
        "orange_element": "arrow trail and target bullseye"
      },
      {
        "slug": "02_brain_lightbulb",
        "subject": "A person",
        "action": "with a glowing lightbulb above their head",
        "orange_element": "lightbulb filament and rays"
      }
    ]
    EOF
    python scripts/generate_petitmalin_doodles.py --concepts /tmp/my_concepts.json \\
        --out-dir projects/microlearning_youtube/output/_doodle_test

Each generation writes :
  - <out_dir>/<slug>.png                 ← image (1024×1024 by default)
  - <out_dir>/_lineage_manifest.json     ← all prompts + params + timestamps
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_pool import ComfyUIPool, default_urls  # noqa: E402
from shared.petitmalin_doodle_prompt import (  # noqa: E402
    MODEL_PARAMS,
    CANONICAL_ARCHETYPES,
    build_prompt,
)
from shared.workflow_builder import Flux2PromptBuilder  # noqa: E402


def gen_one(pool: ComfyUIPool, slug: str, prompt: str,
            out_dir: Path, width: int, height: int) -> tuple[str, Path, float]:
    t0 = time.time()
    wf = Flux2PromptBuilder.image(
        text=prompt,
        width=width,
        height=height,
        seed=MODEL_PARAMS["seed"],
        steps=MODEL_PARAMS["steps"],
        cfg=MODEL_PARAMS["cfg"],
        filename_prefix=f"petitmalin_doodle_{slug}",
    )
    result = pool.queue(wf)
    out_path = out_dir / f"{slug}.png"
    pool._clients[0].extract_image(result, "8", out_path)
    return slug, out_path, time.time() - t0


def write_manifest(out_dir: Path, entries: list[dict]) -> Path:
    manifest = {
        "generator": "scripts/generate_petitmalin_doodles.py",
        "recipe_source": "shared/petitmalin_doodle_prompt.py",
        "generated_at": datetime.now().isoformat(),
        "model_params": MODEL_PARAMS,
        "n_images": len(entries),
        "entries": entries,
    }
    path = out_dir / "_lineage_manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    return path


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--demo", action="store_true",
                     help="Regen the 8 canonical archetypes")
    src.add_argument("--concepts", type=Path,
                     help="JSON file : list of {slug, subject, action?, "
                          "emotion?, orange_element, extra?}")
    p.add_argument("--out-dir", type=Path, required=True,
                   help="Output dir (will be created)")
    p.add_argument("--width", type=int, default=MODEL_PARAMS["width"])
    p.add_argument("--height", type=int, default=MODEL_PARAMS["height"])
    args = p.parse_args()

    if args.demo:
        concepts = CANONICAL_ARCHETYPES
    else:
        concepts = json.loads(args.concepts.read_text(encoding="utf-8"))
        if not isinstance(concepts, list):
            sys.exit("--concepts JSON must be a list of objects")

    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    pool = ComfyUIPool(default_urls())
    if not pool.running_urls():
        sys.exit("ComfyUI not running. Start with: "
                 "bash launch_comfyui_dual.sh")
    pool.free_memory()

    print(f"Pool: {pool.size} instance(s) {pool.urls}")
    print(f"Generating {len(concepts)} images → {out_dir}")
    print(f"Params : {MODEL_PARAMS}")
    print()

    # Pre-compute prompts so we can write them to the manifest even if
    # a job fails mid-batch.
    jobs = []
    for c in concepts:
        prompt = build_prompt(
            subject=c["subject"],
            action=c.get("action"),
            emotion=c.get("emotion"),
            orange_element=c["orange_element"],
            extra=c.get("extra"),
        )
        jobs.append((c["slug"], prompt, c))

    manifest_entries = []
    with ThreadPoolExecutor(max_workers=pool.size,
                            thread_name_prefix="doodle") as ex:
        futures = {
            ex.submit(gen_one, pool, slug, prompt,
                      out_dir, args.width, args.height): (slug, prompt, c)
            for slug, prompt, c in jobs
        }
        for fut in as_completed(futures):
            slug, prompt, c = futures[fut]
            try:
                slug_done, out_path, dt = fut.result()
                size_kb = out_path.stat().st_size // 1024
                print(f"  ✓ {slug_done:<24}  {dt:>5.1f}s  {size_kb:>4} KB")
                manifest_entries.append({
                    "slug": slug_done,
                    "file": out_path.name,
                    "prompt": prompt,
                    "concept_inputs": c,
                    "elapsed_s": round(dt, 2),
                    "size_bytes": out_path.stat().st_size,
                })
            except Exception as e:
                print(f"  ✗ {slug}  FAILED: {e}")
                manifest_entries.append({
                    "slug": slug,
                    "prompt": prompt,
                    "concept_inputs": c,
                    "error": str(e),
                })

    # Always write the manifest, even on partial failure (lineage).
    manifest_path = write_manifest(out_dir, manifest_entries)
    print(f"\n→ Manifest written: {manifest_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

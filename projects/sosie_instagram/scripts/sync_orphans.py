#!/usr/bin/env python3
"""Sync orphan ComfyUI outputs into segments/{personality}/.

When the Python wrapper times out (PuLID gens can run 5-9 min when ComfyUI
has to reload models after /free), the PNG is saved to comfyui/output/ but
never copied into segments/. This script reconciles them.

Mapping rule:
  comfyui/output/sosie_{personality}_{post_id}_{tag}_NNNNN_.png
  → segments/{personality}/{post_id}_{slug}_{tag}_F.png

  comfyui/output/sosie_{personality}_{post_id}_NNNNN_.png  (no tag)
  → segments/{personality}/{post_id}_{slug}_F.png

The slug is looked up from personalities/{personality}.json.

Usage:
    python projects/sosie_instagram/scripts/sync_orphans.py --personality brigitte_macron
    python projects/sosie_instagram/scripts/sync_orphans.py --personality brigitte_macron --dry-run
"""
import argparse
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
COMFY_OUT = ROOT / "comfyui/output"
SOSIE_PROJECT = ROOT / "projects/sosie_instagram"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--personality", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force", action="store_true",
                   help="overwrite even if target exists")
    args = p.parse_args()

    pers_path = SOSIE_PROJECT / "personalities" / f"{args.personality}.json"
    pers = json.loads(pers_path.read_text(encoding="utf-8"))
    seg_dir = SOSIE_PROJECT / "segments" / args.personality
    seg_dir.mkdir(parents=True, exist_ok=True)

    # post_id → slug
    slug_by_id = {p["post_id"]: p["situation_slug"] for p in pers.get("posts", [])}

    # Match: sosie_{personality}_post_NN_(tag_)?NNNNN_.png
    # Use NON-greedy to keep "post_NN" as prefix and "NNNNN" as numeric suffix.
    pattern = re.compile(
        rf"^sosie_{re.escape(args.personality)}_(post_\d+)(?:_(.+?))?_(\d{{5}})_\.png$"
    )

    copied = 0
    skipped_existing = 0
    skipped_unknown_post = 0
    for src in sorted(COMFY_OUT.glob(f"sosie_{args.personality}_*.png")):
        m = pattern.match(src.name)
        if not m:
            continue
        post_id, tag, num = m.group(1), m.group(2), m.group(3)
        slug = slug_by_id.get(post_id)
        if not slug:
            print(f"  ⚠ unknown post_id {post_id} in {src.name} — skipping")
            skipped_unknown_post += 1
            continue
        # Build target filename
        tag_part = f"_{tag}" if tag else ""
        target_stem = f"{post_id}_{slug}{tag_part}"
        # Convention: keep 00001 as default name (no suffix), 00002+ → _v2, _v3...
        suffix = "" if num == "00001" else f"_v{int(num)}"
        target = seg_dir / f"{target_stem}{suffix}_F.png"

        if target.exists() and not args.force:
            skipped_existing += 1
            continue

        action = "DRY-RUN  " if args.dry_run else "copying  "
        print(f"  {action} {src.name}")
        print(f"           → {target.relative_to(SOSIE_PROJECT)}")
        if not args.dry_run:
            shutil.copy2(src, target)
        copied += 1

    print()
    print(f"Total copied: {copied}")
    print(f"Skipped (target exists): {skipped_existing}")
    if skipped_unknown_post:
        print(f"Skipped (unknown post_id): {skipped_unknown_post}")


if __name__ == "__main__":
    main()

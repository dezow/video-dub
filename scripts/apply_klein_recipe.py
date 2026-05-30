"""Apply the Klein prompt recipe to specific shots, write klein_prompt_v3,
optionally regen images.

This is the reproducible end-to-end : given a JSON file of per-shot kwargs
(produced by Claude / me as the LLM), assemble validated klein_prompts via
the canonical builders and write them into the script JSON. The kwargs are
the only Claude-authored content ; everything downstream (scaffold +
validation + naming + image gen) is deterministic.

USAGE — apply kwargs from a JSON file to v09 ::

    cat > /tmp/v09_recipe.json << 'EOF'
    {
      "1": {
        "mode": "C",
        "kwargs": {
          "metaphor_scene": "A person staring at a simple paper sheet with a pencil",
          "narrative_hint": "(simple task feels impossible)",
          "orange_accent": "glowing question mark above their head"
        },
        "rationale": "Hook : viewer self-question. Mode C metaphor of simple task → stuck."
      },
      "34": {
        "mode": "B",
        "kwargs": {
          "noun_phrase": "Deep ocean iceberg below surface",
          "orange_accent": null
        },
        "rationale": "Icon already validated 2026-05-28."
      }
    }
    EOF

    python scripts/apply_klein_recipe.py \\
        --episode v09_intelligence --concepts /tmp/v09_recipe.json

This writes :
  - klein_prompt_v2_template_only ← backup of current klein_prompt
  - klein_prompt                  ← new prompt via builder
  - klein_prompt_version          ← recipe_v1_2026-05-29
  - klein_prompt_kwargs           ← the input JSON (for repeatability)

Then regen images with --gen (calls generate_images_fe).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.klein_prompt_recipe import (  # noqa: E402
    Mode,
    build_from_concept,
    assert_valid,
    validate,
)

RECIPE_VERSION = "recipe_v1_2026-05-29"


def apply_concepts(
    *,
    episode: str,
    concepts: dict,
    project: str = "microlearning_youtube",
    dry_run: bool = False,
    channel: str = "Z",
) -> tuple[int, list[str]]:
    """Write klein_prompt + lineage for each shot in concepts.

    For Z / F / E (canonical channels) writes to `klein_prompt` field.
    For ZA / ZB / ZC (per-mode variants, 2026-05-30) writes to
    `klein_prompt_modeA` / `klein_prompt_modeB` / `klein_prompt_modeC`
    so the 3 modes coexist in script.json without overwriting.
    """
    script_path = (ROOT / f"projects/{project}/scripts"
                   / f"script_{episode}.json")
    if not script_path.exists():
        sys.exit(f"Script not found : {script_path}")
    script = json.loads(script_path.read_text(encoding="utf-8"))

    # Channel → script.json field mapping
    if channel in ("ZA", "ZB", "ZC"):
        mode_letter = channel[1]
        prompt_field = f"klein_prompt_mode{mode_letter}"
        kwargs_field = f"klein_kwargs_mode{mode_letter}"
        meta_field   = f"klein_meta_mode{mode_letter}"
    else:
        prompt_field = "klein_prompt"
        kwargs_field = "klein_prompt_kwargs"
        meta_field   = "klein_prompt_applied_at"

    n_done = 0
    errors = []
    by_id = {s["id"]: s for s in script["shots"]}

    for sid_str, entry in concepts.items():
        sid = int(sid_str)
        if sid not in by_id:
            errors.append(f"shot {sid} not in script")
            continue
        shot = by_id[sid]
        try:
            mode = Mode(entry["mode"])
            kwargs = entry["kwargs"]
            prompt = build_from_concept(mode, **kwargs)
            assert_valid(prompt)
        except Exception as e:
            errors.append(f"shot {sid} : {e}")
            continue

        if not dry_run:
            # Lineage : preserve any prior canonical prompt under a versioned
            # key (only when writing to klein_prompt direct, not per-mode).
            if channel not in ("ZA", "ZB", "ZC"):
                if "klein_prompt" in shot and "klein_prompt_v2_template_only" not in shot:
                    shot["klein_prompt_v2_template_only"] = shot["klein_prompt"]
            shot[prompt_field] = prompt
            shot["klein_prompt_version"] = RECIPE_VERSION
            shot[kwargs_field] = entry
            shot[meta_field] = datetime.now().isoformat()
        n_done += 1
        print(f"  shot {sid:>3}  mode={entry['mode']}  → {prompt}")

    if not dry_run:
        script_path.write_text(
            json.dumps(script, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"\nWrote {n_done} prompts to {script_path}")

    return n_done, errors


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--project", default="microlearning_youtube")
    ap.add_argument("--concepts", type=Path, required=True,
                    help="JSON file : {shot_id: {mode, kwargs, rationale?}}")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--gen", action="store_true",
                    help="After writing prompts, call generate_images_fe "
                         "on the target shots (default channel Z).")
    ap.add_argument("--channel", default="Z",
                    choices=["Z", "ZA", "ZB", "ZC", "F", "E"],
                    help="Channel to write into. Z = canonical recipe-driven "
                         "(2026-05-29). ZA/ZB/ZC = per-mode variants (3-mode "
                         "authoring v08+, 2026-05-30) — same model + seed but "
                         "filename suffix differentiates the mode picked by "
                         "the author for that shot.")
    args = ap.parse_args()

    concepts = json.loads(args.concepts.read_text(encoding="utf-8"))
    if not isinstance(concepts, dict):
        sys.exit("--concepts must be a dict {shot_id: {...}}")

    n, errors = apply_concepts(
        episode=args.episode,
        project=args.project,
        concepts=concepts,
        dry_run=args.dry_run,
        channel=args.channel,
    )

    if errors:
        print("\nERRORS :")
        for e in errors:
            print(f"  ✗ {e}")

    if args.gen and not args.dry_run:
        shot_ids = ",".join(sorted(concepts.keys(), key=int))
        # Channel Z is the canonical "perfect recipe" output channel
        # (added 2026-05-29). Same model as F (Klein 4B) but tagged
        # separately so the legacy F output stays untouched.
        print(f"\n[gen] generate_images_fe --channel Z --shots {shot_ids}")
        subprocess.run([
            ".venv/bin/python", "scripts/batch/generate_images_fe.py",
            "--episode", args.episode,
            "--channel", args.channel,
            "--shots", shot_ids,
        ], cwd=ROOT, check=False)

    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())

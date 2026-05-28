"""Convert v09 Klein prompts from verbose v02 wrapper to simple v04 thumb_right wrapper.

Strategy : keep the existing per-shot concept (1 simple concept per image —
already good), but swap the wrapper from the bloated v02 template to the
much simpler v04 thumb_right template that visually produced excellent
Klein/Flux2 outputs.

v02 wrapper (replaced) — 280+ chars of constraints :
    cute pictogram doodle illustration, thick black ink outlines on PURE WHITE
    background, minimalist hand-drawn flat style, isolated subject centered,
    plenty of white space, stick figure character with round head + two small
    black dot eyes + subtle smile, <CONCEPT>, no text, no labels, no clock,
    clean pure white background, no shading, no gradient, bold outline only

v04 wrapper (new) — 120 chars only :
    Simple flat illustration, white background. <CONCEPT>. Minimalist clean
    doodle style, thick outlines, no text.

Effect on the model attention budget : the v04 wrapper leaves much more
room for the concept itself to be rendered. Hypothesis from v04 thumb_right
results : Klein 4B / Flux 2 actually render simpler, less constrained
prompts more faithfully, especially for one-concept-per-image illustrations.

Lineage : original klein_prompt is preserved in `klein_prompt_v1_verbose`
per shot before overwrite. Script backups the JSON before edit.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "projects/microlearning_youtube/scripts/script_v09_intelligence.json"

OLD_PREFIX = (
    "cute pictogram doodle illustration, thick black ink outlines on PURE WHITE "
    "background, minimalist hand-drawn flat style, isolated subject centered, "
    "plenty of white space, stick figure character with round head + two small "
    "black dot eyes + subtle smile, "
)
OLD_SUFFIX = (
    ", no text, no labels, no clock, clean pure white background, "
    "no shading, no gradient, bold outline only"
)


def to_v04_style(variation: str) -> str:
    v = variation.strip().rstrip(".")
    # Ensure first letter is capitalized (Klein/Flux are case-insensitive but
    # the v04 reference prompts all begin with "A …" / "An …" / "The …").
    if v:
        v = v[0].upper() + v[1:]
    return (
        f"Simple flat illustration, white background. {v}. "
        f"Minimalist clean doodle style, thick outlines, no text."
    )


def main() -> int:
    data = json.loads(SCRIPT.read_text(encoding="utf-8"))
    shots = data["shots"]

    # Backup JSON
    backup = SCRIPT.with_name(
        SCRIPT.stem + ".bak_pre_v04_style.json"
    )
    if not backup.exists():
        shutil.copy2(SCRIPT, backup)
        print(f"  ✓ Backup: {backup.name}")

    transformed = 0
    skipped = 0
    for sh in shots:
        kp = sh.get("klein_prompt", "")
        if not (kp.startswith(OLD_PREFIX) and kp.endswith(OLD_SUFFIX)):
            skipped += 1
            continue
        variation = kp[len(OLD_PREFIX):-len(OLD_SUFFIX)]
        # Store old verbose version (idempotent backup)
        sh.setdefault("klein_prompt_v1_verbose", kp)
        sh["klein_prompt"] = to_v04_style(variation)
        sh["klein_prompt_version"] = "v04_simple_2026-05-28"
        transformed += 1

    SCRIPT.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"  ✓ Transformed: {transformed} / {len(shots)} shots")
    if skipped:
        print(f"  ⚠ Skipped (non-canonical): {skipped}")

    # Show 5 samples for visual confirmation
    print("\nSample new prompts :")
    for sh in shots[:5]:
        print(f"  s{sh['id']:>3}  : {sh['klein_prompt']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

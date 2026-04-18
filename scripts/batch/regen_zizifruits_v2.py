#!/usr/bin/env python3
"""
Targeted v2 regen for Zizi Fruits shots flagged in _audit_ep04_08.md.

For each (ep, shot_idx, speaker) flagged as HIGH risk in audit:
  - Read image_prompt from script
  - Prepend v5 smoothing layer (explicit face features + PLAIN skin + no patterns)
  - Generate ONE variant (A) with seed offset +42, write to line_NNN_speaker_A_v2.png
  - Keep v1 in place (viewer auto-detects both via _v2 suffix pattern)

Usage:
    python scripts/batch/regen_zizifruits_v2.py [--dry-run] [--only EP:SHOT]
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

V5_PREFIX = (
    "Pixar-style humanoid fruit creature with CLEAR HUMAN FACIAL FEATURES "
    "(large expressive eyes, visible pupils, eyebrows, human mouth with lips). "
    "Body skin is PLAIN matte solid color, perfectly smooth, "
    "NO dimples NO seeds NO cross-hatch NO pattern NO texture NO scales NO bumps. "
    "Fruit-shape ONLY on the head. "
)

# (ep, shot_num_1indexed, speaker) — from _audit_ep04_08.md
FLAGGED_SHOTS = [
    # EP04 (11)
    ("04", 2, "mangue"),
    ("04", 3, "ananas"),
    ("04", 4, "banane"),
    ("04", 5, "ananas"),
    ("04", 6, "mangue"),
    ("04", 7, "fraise"),
    ("04", 8, "mangue"),
    ("04", 9, "fraise"),
    ("04", 13, "banane"),
    ("04", 19, "ananas"),
    ("04", 21, "banane"),
    # EP05 (9)
    ("05", 3, "fraise"),
    ("05", 5, "fraise"),
    ("05", 6, "fraise"),
    ("05", 7, "fraise"),
    ("05", 15, "fraise"),
    ("05", 17, "ananas"),
    ("05", 18, "ananas"),
    ("05", 25, "fraise"),
    ("05", 27, "ananas"),
    # EP06 (10)
    ("06", 3, "fraise"),
    ("06", 4, "fraise"),
    ("06", 6, "mangue"),
    ("06", 7, "ananas"),
    ("06", 8, "ananas"),
    ("06", 16, "citron"),
    ("06", 18, "grenadine"),
    ("06", 21, "ananas"),
    ("06", 25, "fraise"),
    ("06", 29, "grenadine"),
]

SEED_OFFSET = 42  # channel A


def build_v5_prompt(original: str) -> str:
    """Compose v5 prompt: reinforcement layer + original."""
    return V5_PREFIX + original


def regen_shot(client: ComfyUIClient, ep: str, shot_num: int, speaker: str,
               dry_run: bool = False) -> tuple[bool, str]:
    """Regen one shot as v2. Returns (success, msg)."""
    script_path = PROJECT_DIR / f"script_s01e{ep}_C.json"
    if not script_path.exists():
        return False, f"script EP{ep} missing"

    with open(script_path) as f:
        script = json.load(f)

    scene_idx = shot_num - 1  # shot_num is 1-indexed, scenes list is 0-indexed
    if scene_idx >= len(script["scenes"]):
        return False, f"shot {shot_num} out of range ({len(script['scenes'])} scenes)"

    scene = script["scenes"][scene_idx]
    scene_speaker = scene["lines"][0]["speaker"] if scene.get("lines") else "?"
    if scene_speaker != speaker:
        return False, f"speaker mismatch: expected {speaker}, scene has {scene_speaker}"

    prompt_text = scene.get("image_prompt", "")
    if not prompt_text:
        return False, "no image_prompt"

    v5_prompt = build_v5_prompt(prompt_text)
    seed = scene.get("image_seed", 1000) + SEED_OFFSET

    seg_dir = PROJECT_DIR / "segments" / f"s01e{ep}_C"
    filename = f"line_{shot_num:03d}_{speaker}_A_v2"
    output_path = seg_dir / f"{filename}.png"

    if output_path.exists():
        return True, f"v2 already exists: {output_path.name}"

    if dry_run:
        return True, f"DRY {filename} (prompt {len(v5_prompt)} chars, seed={seed})"

    try:
        flux_prompt = Flux2PromptBuilder.image(
            text=v5_prompt,
            width=720,
            height=1280,
            seed=seed,
            steps=20,
            cfg=3.5,
            filename_prefix=filename,
        )
        result = client.queue(flux_prompt, timeout=600)
        client.extract_image(result, "8", output_path)
        return True, f"{filename} ✓"
    except Exception as e:
        return False, f"{filename} FAIL: {str(e)[:100]}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only", type=str, default=None,
                        help="Regen only one shot: EP:NUM e.g. '04:2'")
    parser.add_argument("--skip-ep", type=str, default=None,
                        help="Skip a specific episode (e.g. '07')")
    args = parser.parse_args()

    if args.only:
        ep, num = args.only.split(":")
        num = int(num)
        shots = [(e, s, sp) for (e, s, sp) in FLAGGED_SHOTS if e == ep and s == num]
    else:
        shots = FLAGGED_SHOTS
        if args.skip_ep:
            shots = [x for x in shots if x[0] != args.skip_ep]

    print(f"=== Zizi Fruits v2 Regen — HIGH risk flagged shots ===")
    print(f"Target: {len(shots)} shots")
    print(f"Dry run: {args.dry_run}")
    print()

    client = None
    if not args.dry_run:
        client = ComfyUIClient()
        if not client.is_running():
            print("ERROR: ComfyUI not running!")
            sys.exit(1)

    ok = 0
    fail = 0
    start = time.time()
    for (ep, shot_num, speaker) in shots:
        success, msg = regen_shot(client, ep, shot_num, speaker, dry_run=args.dry_run)
        print(f"EP{ep} s{shot_num:02d} {speaker}: {msg}")
        if success:
            ok += 1
        else:
            fail += 1

    elapsed = time.time() - start
    print()
    print(f"=== v2 Regen Complete ===")
    print(f"OK: {ok} / FAIL: {fail}")
    print(f"Time: {elapsed/60:.1f} min")


if __name__ == "__main__":
    main()

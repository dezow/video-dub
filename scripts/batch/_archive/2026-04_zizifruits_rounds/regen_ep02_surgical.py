#!/usr/bin/env python3
"""
Surgical v2 regen for EP02 rejected shots #14 banane + #15 ananas.

Custom prompt rewrite per shot:
- #14 banane: head was round/human — rewrite to force elongated-banana-shape head
- #15 ananas: mouth was creepy/gold-grill — rewrite to remove grill, soften expression

Outputs A/B/C v2 variants (3 seeds each, offset +42/+500/+700).

Usage:
    python scripts/batch/regen_ep02_surgical.py [--dry-run]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROJECT_DIR = ROOT / "projects" / "fraise_vs_avocat"
SEG_DIR = PROJECT_DIR / "segments" / "s01e02_C"
SEED_OFFSETS = {"A": 42, "B": 500, "C": 700}

# Shot-specific surgical prompts
# Key = (line_num_1indexed, speaker)
CUSTOM_PROMPTS = {
    (14, "banane"): {
        "base_seed": 1113,
        "prompt": (
            "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, "
            "subsurface scattering on fruit flesh. Medium shot. Luxury villa bathroom: "
            "blurred gilded mirror in background, marble counter, warm sconce lighting. "
            "An anthropomorphic banana character. "
            # KEY FIX: unambiguous banana-shape head
            "HEAD SHAPE: the head is an ACTUAL YELLOW BANANA FRUIT — elongated vertical "
            "tapered shape, gently curved like a real banana, NOT a round human head. "
            "The banana peel at the top is partially peeled back to reveal a creamy white "
            "quiff tuft emerging from the opened fruit. Bright yellow smooth banana skin "
            "covers the head. The head silhouette is clearly a banana, not humanoid. "
            "Eyes and mouth are rendered ON the banana fruit: heavy-lidded bedroom eyes, "
            "suggestive half-smile, small nose. "
            # Body
            "Lean fruit-sculpted build: shirtless, bare banana-yellow smooth chest, "
            "banana-yellow abs, banana-yellow shoulders, banana-yellow arms. "
            "Tight white swim trunks on his banana-yellow hips — fabric clearly visible. "
            "One bright yellow banana hand runs through his creamy white quiff. "
            "He leans against the marble counter with a suggestive half-smile. "
            "Warm amber sconce light, golden glow. Vain fuckboy energy."
        ),
    },
    (15, "ananas"): {
        "base_seed": 1114,
        "prompt": (
            "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, "
            "subsurface scattering on fruit flesh. Medium close-up. "
            "The confessional booth: warm gold-amber neon. "
            "An anthropomorphic pineapple character. "
            # Head
            "HEAD SHAPE: golden-brown pineapple-shaped head with diamond cross-hatch "
            "texture, natural spiky green leaf crown on top like a mohawk bristling. "
            # KEY FIX: soften face expression, remove creepy grill
            "FACE: large friendly dark brown eyes with clear pupils and irises "
            "(NOT black rectangular eyes, NOT blacked-out eyes), strong confident jaw, "
            "mouth slightly parted in a subtle annoyed sneer (NOT showing fangs, "
            "NOT a gold grill, NOT sharp teeth — normal white teeth barely visible, "
            "natural human-style expression, approachable despite annoyance). "
            # Body
            "Tall muscular fruit-sculpted build: broad golden-brown pineapple shoulders, "
            "chest visible through open black silk shirt shows golden-brown pineapple "
            "cross-hatch skin, forearms golden-brown with diamond pattern. "
            "Thick gold Cuban link chain over his golden-brown pineapple neck. "
            "Right hand clenched in a soft fist on the armrest, left hand dismissively "
            "waving away. Territorial frustration energy but character stays charismatic "
            "and handsome, NOT monstrous. Warm gold-amber neon, cinematic lighting."
        ),
    },
}


def regen(client, line_num, speaker, variant, base_seed, prompt, dry_run=False):
    seed = base_seed + SEED_OFFSETS[variant]
    filename = f"line_{line_num:03d}_{speaker}_{variant}_v2"
    output_path = SEG_DIR / f"{filename}.png"

    if output_path.exists():
        return True, f"exists {output_path.name}"

    if dry_run:
        return True, f"DRY {filename} (seed={seed}, {len(prompt)} chars)"

    try:
        fw = Flux2PromptBuilder.image(
            text=prompt, width=720, height=1280, seed=seed,
            steps=20, cfg=3.5, filename_prefix=filename,
        )
        result = client.queue(fw, timeout=600)
        client.extract_image(result, "8", output_path)
        return True, f"{filename} ✓ (seed={seed})"
    except Exception as e:
        return False, f"{filename} FAIL: {str(e)[:100]}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    client = None if args.dry_run else ComfyUIClient()
    if client and not client.is_running():
        print("ERROR: ComfyUI not running!")
        sys.exit(1)

    print(f"=== EP02 surgical v2 regen ===")
    print(f"Shots: {list(CUSTOM_PROMPTS.keys())}")
    print(f"Variants per shot: A/B/C (offsets {SEED_OFFSETS})")
    print(f"Total: {len(CUSTOM_PROMPTS) * 3} images")
    print()

    ok = fail = 0
    for (line_num, speaker), data in CUSTOM_PROMPTS.items():
        for variant in "ABC":
            success, msg = regen(
                client, line_num, speaker, variant,
                data["base_seed"], data["prompt"], dry_run=args.dry_run
            )
            print(f"  {msg}")
            if success:
                ok += 1
            else:
                fail += 1

    print(f"\n=== Done: {ok} OK, {fail} FAIL ===")


if __name__ == "__main__":
    main()

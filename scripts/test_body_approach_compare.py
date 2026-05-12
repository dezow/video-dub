#!/usr/bin/env python3
"""A/B test: negative wording vs positive-only wording for fruit body fix.
Same prompt, same seed. Only the body clause differs."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

OUTPUT_DIR = ROOT / "projects" / "fraise_vs_avocat" / "segments" / "body_ab_test"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Base prompt WITHOUT body clause (Ananas poolside — the hardest case)
BASE = "Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, turquoise pool lighting. An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, a natural spiky green leaf crown on top like a mohawk. Large confident dark brown eyes, strong jaw, charming asymmetric smirk with a gold grill on lower teeth. {BODY_CLAUSE} Tall and muscular, broad shoulders, bare muscular chest and abs fully visible, no shirt. Thick gold Cuban link chain on bare chest, Versace-style gold sunglasses pushed up into the leaf crown, black swim trunks, gold high-top sneakers. He stands at the pool edge, arms crossed, looking down at camera. Turquoise pool reflections. Alpha poolside energy."

# Approach A: Negative wording (current fix)
NEGATIVE_CLAUSE = "Humanoid male body made entirely of smooth golden-brown pineapple-colored skin matching his fruit head, with the same diamond cross-hatch texture visible on his entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere."

# Approach B: Positive-only wording (optimized)
POSITIVE_CLAUSE = "Humanoid male body — his entire body from face to fingers to toes is uniformly smooth golden-brown pineapple material with diamond cross-hatch pattern on all visible skin, identical color and texture as his pineapple head."

# Approach C: Even stronger positive + material emphasis
STRONG_POSITIVE_CLAUSE = "Humanoid male body sculpted entirely from golden-brown pineapple fruit material. Every inch of his skin — chest, arms, hands, legs, feet — is the same golden-brown pineapple color with diamond cross-hatch texture as his head. He is a pineapple creature, not a human wearing a pineapple mask."

TESTS = [
    {"name": "A_negative_ananas_pool", "seed": 4001, "clause": NEGATIVE_CLAUSE},
    {"name": "B_positive_ananas_pool", "seed": 4001, "clause": POSITIVE_CLAUSE},
    {"name": "C_strong_positive_ananas_pool", "seed": 4001, "clause": STRONG_POSITIVE_CLAUSE},
    # Same test with Banane (second hardest case)
    {
        "name": "A_negative_banane_conf",
        "seed": 4002,
        "clause": "Humanoid male body made entirely of smooth bright yellow banana-colored skin matching his fruit head, same smooth banana texture on entire body from neck to toes. The fruit color and texture covers the ENTIRE body uniformly — there is NO normal human skin visible anywhere.",
        "base": "Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate pink neon lighting. The confessional booth with black velvet curtains and pink neon sign. An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, slightly peeled at the top revealing creamy white inner skin like a styled quiff hairstyle. Heavy-lidded bedroom eyes with thick dark lashes, permanent suggestive half-smile, one dimple. {BODY_CLAUSE} Lean but defined muscles, visible abs, narrow waist. Shirtless with only an open white linen shirt hanging off his shoulders, tight white swim trunks, gold anklet, single gold hoop earring. He sits with both hands behind his head. Intimate fuckboy confession energy.",
    },
    {
        "name": "B_positive_banane_conf",
        "seed": 4002,
        "clause": "Humanoid male body — his entire body from face to fingers to toes is uniformly smooth bright yellow banana material on all visible skin, identical color and texture as his banana head.",
        "base": "Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate pink neon lighting. The confessional booth with black velvet curtains and pink neon sign. An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, slightly peeled at the top revealing creamy white inner skin like a styled quiff hairstyle. Heavy-lidded bedroom eyes with thick dark lashes, permanent suggestive half-smile, one dimple. {BODY_CLAUSE} Lean but defined muscles, visible abs, narrow waist. Shirtless with only an open white linen shirt hanging off his shoulders, tight white swim trunks, gold anklet, single gold hoop earring. He sits with both hands behind his head. Intimate fuckboy confession energy.",
    },
    {
        "name": "C_strong_positive_banane_conf",
        "seed": 4002,
        "clause": "Humanoid male body sculpted entirely from bright yellow banana fruit material. Every inch of his skin — chest, arms, hands, legs — is the same bright yellow banana color and smooth texture as his head. He is a banana creature, not a human wearing a banana mask.",
        "base": "Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate pink neon lighting. The confessional booth with black velvet curtains and pink neon sign. An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, slightly peeled at the top revealing creamy white inner skin like a styled quiff hairstyle. Heavy-lidded bedroom eyes with thick dark lashes, permanent suggestive half-smile, one dimple. {BODY_CLAUSE} Lean but defined muscles, visible abs, narrow waist. Shirtless with only an open white linen shirt hanging off his shoulders, tight white swim trunks, gold anklet, single gold hoop earring. He sits with both hands behind his head. Intimate fuckboy confession energy.",
    },
]


def main():
    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI not running!")
        return
    print(f"Generating {len(TESTS)} A/B/C body approach tests...")
    for i, test in enumerate(TESTS):
        name = test["name"]
        output_path = OUTPUT_DIR / f"{name}.png"
        if output_path.exists():
            print(f"  [{i + 1}/{len(TESTS)}] SKIP {name}")
            continue
        base = test.get("base", BASE)
        full_prompt = base.replace("{BODY_CLAUSE}", test["clause"])
        print(f"  [{i + 1}/{len(TESTS)}] {name}...")
        prompt = Flux2PromptBuilder.image(
            text=full_prompt,
            width=720,
            height=1280,
            seed=test["seed"],
            steps=20,
            cfg=3.5,
            filename_prefix=name,
        )
        try:
            result = client.queue(prompt, timeout=600)
            client.extract_image(result, "8", output_path)
            print("    -> OK")
        except Exception as e:
            print(f"    -> FAILED: {e}")
    print(f"\nDone! Compare A vs B vs C in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

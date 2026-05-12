#!/usr/bin/env python3
"""Generate test images for the 3 new characters: Ananas, Banane, Melon.
2 variants each = 6 images total."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

OUTPUT_DIR = ROOT / "projects" / "fraise_vs_avocat" / "segments" / "character_tests"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load character cards from config_C.json
with open(ROOT / "projects" / "fraise_vs_avocat" / "config_C.json") as f:
    config = json.load(f)

ANANAS_CARD = config["speakers"]["ananas"]["character_card"]
BANANE_CARD = config["speakers"]["banane"]["character_card"]
MELON_CARD = config["speakers"]["melon"]["character_card"]

TESTS = [
    # ANANAS — confessionnal swagger
    {
        "name": "ananas_confessionnal",
        "seed": 2001,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm gold and purple confessional lighting. The confessional booth with black velvet curtains and pink neon sign. {ANANAS_CARD} He sits in the pink velvet armchair leaning back with legs spread confidently, one arm draped over the armrest, chin raised, gold grill catching the light, charming asymmetric smirk. His open black silk shirt reveals his muscular chest. Gold Cuban link chain gleams. Versace sunglasses pushed into his leaf crown mohawk. Warm amber and gold neon lighting. Rapper swagger confessional energy.",
    },
    # ANANAS — poolside shirtless
    {
        "name": "ananas_poolside",
        "seed": 2002,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm golden pool lighting. {ANANAS_CARD.replace('an open black silk shirt', 'no shirt, bare muscular chest and defined abs visible').replace('black designer joggers', 'black swim trunks')} He stands at the edge of a turquoise luxury pool at golden hour, one foot on the pool edge, arms crossed showing his muscular build, gold Cuban link chain on bare chest, gold grill smirk, looking down at camera with confident swagger. Turquoise pool reflections on his golden-brown skin. Water droplets glistening. Alpha poolside energy.",
    },
    # BANANE — fuckboy lounging
    {
        "name": "banane_lounging",
        "seed": 2003,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm seductive golden hour lighting. {BANANE_CARD} He lies on a pink velvet daybed by the pool, one arm behind his head, the other hand resting on his visible abs, open white linen shirt sliding off one shoulder. His curved banana head with the peeled quiff catches the golden light. Heavy-lidded bedroom eyes looking directly at camera with his suggestive half-smile and one dimple. Turquoise pool in the background. Pure fuckboy poolside energy.",
    },
    # BANANE — confessionnal shirtless
    {
        "name": "banane_confessionnal",
        "seed": 2004,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate warm pink confessional lighting. The confessional booth with black velvet curtains and pink neon sign. {BANANE_CARD} He sits in the pink velvet armchair, shirt completely off draped behind him, lean muscular torso fully visible, one leg crossed over the other, gold anklet visible, leaning forward toward camera with his permanent suggestive half-smile, heavy-lidded bedroom eyes. His curved banana head with creamy quiff glows in the pink neon. Single gold hoop earring catches the light. Intimate fuckboy confession energy.",
    },
    # MELON — intello awkward
    {
        "name": "melon_confessionnal",
        "seed": 2005,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, clinical blue-white lighting mixed with pink neon. The confessional booth with black velvet curtains and pink neon sign. {MELON_CARD} He sits in the pink velvet armchair with perfect rigid posture, adjusting his small round glasses with one hand, the other hand holding a notebook, thin pursed lips in a perpetual 'actually...' expression, intense focused dark eyes analyzing the camera. His oversized vintage brown cardigan buttoned up wrong. Mechanical pencil behind one ear. He looks completely out of place in the glamorous confessional. Fish-out-of-water nerdy intellectual energy.",
    },
    # MELON — poolside refusing to undress
    {
        "name": "melon_poolside_cardigan",
        "seed": 2006,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, bright pool party lighting. A luxury villa pool party at golden hour with turquoise water, tiki torches, neon lights. {MELON_CARD} He stands awkwardly at the pool edge, FULLY CLOTHED in his oversized vintage brown cardigan, white t-shirt, khaki chinos and brown leather shoes while everyone else would be in swimwear. Arms crossed defensively, clutching his notebook to his chest, small round glasses slightly fogged from the pool steam, thin pursed lips in disapproval. He looks deeply uncomfortable. Awkward overdressed nerd at pool party energy.",
    },
]


def main():
    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI not running!")
        return

    print(f"Generating {len(TESTS)} character test images...")
    for i, test in enumerate(TESTS):
        name = test["name"]
        output_path = OUTPUT_DIR / f"{name}.png"
        if output_path.exists():
            print(f"  [{i + 1}/{len(TESTS)}] SKIP {name} (exists)")
            continue
        print(f"  [{i + 1}/{len(TESTS)}] Generating {name}...")
        prompt = Flux2PromptBuilder.image(
            text=test["prompt"],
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
            print(f"    -> OK: {output_path}")
        except Exception as e:
            print(f"    -> FAILED: {e}")
    print(f"\nDone! Check: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

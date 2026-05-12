#!/usr/bin/env python3
"""Test 10 images with corrected character cards — fruit-colored bodies.
Focus on problematic characters: Ananas, Banane, Fraise, Melon, Mangue."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

OUTPUT_DIR = ROOT / "projects" / "fraise_vs_avocat" / "segments" / "body_fix_tests"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load CORRECTED character cards
with open(ROOT / "projects" / "fraise_vs_avocat" / "config_C.json") as f:
    config = json.load(f)


def card(name):
    return config["speakers"][name]["character_card"]


TESTS = [
    # 3x ANANAS (most affected)
    {
        "name": "fix_ananas_conf",
        "seed": 3001,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm gold confessional lighting. The confessional booth with black velvet curtains and pink neon sign. {card('ananas')} He sits leaning back confidently, one arm over the armrest, gold grill catching the light. Warm amber and gold neon lighting. Rapper swagger energy.",
    },
    {
        "name": "fix_ananas_pool",
        "seed": 3002,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, turquoise pool lighting. {card('ananas').replace('defined chest visible through an open black silk shirt', 'bare muscular chest and abs fully visible, no shirt').replace('black designer joggers', 'black swim trunks')} He stands at the pool edge, arms crossed, looking down at camera. Turquoise pool reflections on his golden-brown pineapple skin. Alpha poolside energy.",
    },
    {
        "name": "fix_ananas_duo",
        "seed": 3003,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm party lighting. On the left in the foreground, {card('ananas')} He faces camera, mouth open expressively, smirking. On the right at the same scale, {card('mangue')} She is seen from three-quarter back view, turned away from camera, no mouth visible. Warm golden party lighting. Flirtatious tension energy.",
    },
    # 3x BANANE
    {
        "name": "fix_banane_conf",
        "seed": 3004,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate pink neon lighting. The confessional booth with black velvet curtains and pink neon sign. {card('banane')} He sits with both hands behind his head, open shirt sliding off showing his entirely yellow banana-colored torso and abs. Heavy-lidded bedroom eyes. Intimate fuckboy confession energy.",
    },
    {
        "name": "fix_banane_pool",
        "seed": 3005,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, golden hour pool lighting. {card('banane')} He lounges on a pink daybed by a turquoise pool, one hand behind his head, his entirely yellow banana-colored body fully on display with abs and defined muscles. Golden hour backlighting. Suggestive fuckboy lounging energy.",
    },
    {
        "name": "fix_banane_standing",
        "seed": 3006,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm villa interior lighting. {card('banane')} He leans against a doorframe, shirt completely open, his entirely bright yellow banana-colored chest and abs on full display. One hand in his swim trunks pocket. Heavy-lidded suggestive half-smile. Doorway fuckboy energy.",
    },
    # 2x FRAISE
    {
        "name": "fix_fraise_conf",
        "seed": 3007,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm pink confessional lighting. The confessional booth with pink neon sign. {card('fraise')} She sits leaning forward earnestly, one hand on her chest, her entirely red strawberry-colored arms and shoulders visible, with seed texture on her skin. Large green eyes wide and expressive. Warm pink spotlight. Drama queen confessional energy.",
    },
    {
        "name": "fix_fraise_reaction",
        "seed": 3008,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, cool blue pool lighting at night. {card('fraise').replace('Sparkly pink mini dress', 'Red string bikini top and matching bikini bottom')} She stands with arms crossed, jaw clenched, her entirely red strawberry-colored body visible in the blue pool light, seed texture on her red fruit skin. Cool blue jealous rage energy.",
    },
    # 1x MELON
    {
        "name": "fix_melon_conf",
        "seed": 3009,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, clinical blue-white lighting. The confessional booth with pink neon sign. {card('melon')} He sits with rigid posture adjusting his glasses, his entirely pale green-beige cantaloupe-colored hands visible holding a notebook. Net-pattern texture on his green-beige fruit skin. Fish-out-of-water intellectual energy.",
    },
    # 1x MANGUE
    {
        "name": "fix_mangue_sexy",
        "seed": 3010,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm golden seductive lighting. {card('mangue').replace('Tight gold lamé bodycon dress that barely reaches mid-thigh', 'Tiny gold metallic string bikini top barely containing her curves, matching gold thong bikini bottom')} She stands at a pool edge, one hand on her hip, her entirely golden-orange mango-colored body on full display with golden highlights. Sensual poolside goddess energy.",
    },
]


def main():
    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI not running!")
        return
    print(f"Generating {len(TESTS)} fruit body fix tests...")
    for i, test in enumerate(TESTS):
        name = test["name"]
        output_path = OUTPUT_DIR / f"{name}.png"
        if output_path.exists():
            print(f"  [{i + 1}/{len(TESTS)}] SKIP {name}")
            continue
        print(f"  [{i + 1}/{len(TESTS)}] {name}...")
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
            print("    -> OK")
        except Exception as e:
            print(f"    -> FAILED: {e}")
    print(f"\nDone! Check: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

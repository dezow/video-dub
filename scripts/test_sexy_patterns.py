#!/usr/bin/env python3
"""
Generate 8 sexy/suggestive test pattern images for Les Fruits de l'Amour.
Each pattern tests a different type of sensual/suggestive shot composition.
All vertical 9:16, Flux 2 Dev, 720x1280, 20 steps.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

OUTPUT_DIR = ROOT / "projects" / "fraise_vs_avocat" / "segments" / "s01e02"

# Character cards (from config.json)
MANGUE_CARD = "An anthropomorphic mango with a smooth gradient orange-to-red mango-shaped head, golden highlights on the cheeks, large sultry amber eyes with thick black lashes and gold eyeshadow. Humanoid female body with golden-orange tinted skin, extremely generous hourglass figure, voluptuous curves, wide hips, tiny waist, thick thighs. Tight gold lamé bodycon dress that barely reaches mid-thigh, chunky gold bracelets on both wrists, gold belly chain visible at the waist, platform gold heels. Lips always slightly parted in a pouty expression."
FRAISE_CARD = "An anthropomorphic strawberry with a smooth red strawberry-shaped head, small green leaf crown on top, large expressive green cartoon eyes with long black eyelashes. Humanoid female body with red-tinted skin showing subtle seed texture, generous voluptuous curves, tiny waist, wide hips. Sparkly pink mini dress, gold hoop earrings, pink stiletto heels, gold anklet bracelet."
AVOCAT_CARD = "An anthropomorphic avocado with a smooth dark green avocado-shaped head, a flat circular brown marking on the forehead like a natural birthmark, small confident brown eyes. Stocky broad-shouldered humanoid male body with green-tinted skin, thick muscular arms, wide chest. Black leather biker jacket with gold studs, thick gold chain necklace, aviator sunglasses pushed up on head, small gold tooth visible when he smirks. Permanent charming smirk."
CERISE_CARD = "An anthropomorphic cherry pair connected by a green stem — only the main cherry has a face. Main cherry has a smooth glossy dark red cherry-shaped head, the second smaller cherry hangs behind her shoulder like a silent twin with tiny closed eyes. Large innocent round dark eyes with thick black lashes, small rosebud mouth that always looks surprised. Humanoid female body with dark red tinted glossy skin, petite but curvy, generous proportions on a small frame, doll-like figure. White crop top with cherry print, red pleated mini skirt, white knee-high boots."

TESTS = [
    {
        "name": "test_sexy_bikini_poolside_mangue",
        "seed": 1001,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm golden pool lighting. {MANGUE_CARD.replace('Tight gold lamé bodycon dress that barely reaches mid-thigh', 'Tiny gold metallic string bikini top barely containing her curves, matching gold thong bikini bottom')} She stands at the edge of a turquoise luxury pool at golden hour, one foot dipped in the water, body turned three-quarter toward camera with one hand running along her hip, chin tilted up, eyes half-closed in pleasure. Water droplets glistening on her golden-orange skin. Her curves catch the warm golden light. Turquoise pool reflections shimmer on her body. Sensual poolside goddess energy.",
    },
    {
        "name": "test_sexy_bedsheet_fraise",
        "seed": 1002,
        "prompt": f"Vertical 9:16 tight close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm intimate candlelight. {FRAISE_CARD.replace('Sparkly pink mini dress, gold hoop earrings, pink stiletto heels, gold anklet bracelet', 'Wearing only a sheer pink silk camisole with thin spaghetti straps sliding off one shoulder, gold anklet bracelet')} She lies on white silk sheets, propped up on one elbow, looking up at camera with half-lidded seductive green eyes. Her red skin glows against the white sheets. One strap of her camisole has slipped off her shoulder. Messy but beautiful. Warm candlelight from below. Post-drama vulnerable sensuality energy.",
    },
    {
        "name": "test_sexy_shower_steam_mangue",
        "seed": 1003,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, steamy bathroom lighting. {MANGUE_CARD.replace('Tight gold lamé bodycon dress that barely reaches mid-thigh, chunky gold bracelets on both wrists, gold belly chain visible at the waist, platform gold heels', 'Wrapped in a small white towel that barely covers her curves, tucked just above her chest, water droplets on her skin')} She stands in a steamy luxury bathroom with marble walls, fog swirling around her. One hand holds the towel, the other pushes steam away from her face. Her amber eyes pierce through the mist. Water droplets roll down her golden-orange skin. The towel clings to every curve. Steamy luxury bathroom energy.",
    },
    {
        "name": "test_sexy_backless_dress_cerise",
        "seed": 1004,
        "prompt": "Vertical 9:16 medium shot from behind, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on glossy fruit skin, dramatic red spotlight. An anthropomorphic cherry pair connected by a green stem — only the main cherry has a face. Main cherry has a smooth glossy dark red cherry-shaped head, the second smaller cherry hangs behind her shoulder like a silent twin with tiny closed eyes. Humanoid female body with dark red tinted glossy skin, petite but curvy, generous proportions on a small frame. Wearing a completely backless tight red velvet dress that plunges to the small of her back, the fabric clinging to her hips. She stands looking over her shoulder at camera with a knowing smirk, her glossy dark red skin fully exposed from neck to waist. The red velvet dress hugs her lower curves. Red spotlight from above creating dramatic shadows on her bare back. Dangerous beauty energy.",
    },
    {
        "name": "test_sexy_duo_tension_avocat_mangue",
        "seed": 1005,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm intimate golden lighting. Villa bedroom doorway. On the left, {AVOCAT_CARD} He stands in the doorway, one arm braced against the doorframe above, leaning in close, looking down with intense dark eyes, charming smirk, jacket half-unzipped. On the right very close to him, {MANGUE_CARD.replace('Tight gold lamé bodycon dress that barely reaches mid-thigh', 'Sheer gold silk robe barely tied at the waist, curves visible through the fabric')} She stands pressed against the doorframe, chin tilted up toward him, pouty lips slightly parted, one hand on his chest, amber eyes looking up through thick lashes. Their bodies almost touching. Electric tension between them. Warm golden bedroom light spilling from behind. Forbidden doorway encounter energy.",
    },
    {
        "name": "test_sexy_mirror_vanity_fraise",
        "seed": 1006,
        "prompt": f"Vertical 9:16 medium shot, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, warm pink vanity lighting. A luxury villa bathroom vanity with Hollywood-style bulb lights around a large mirror. {FRAISE_CARD.replace('Sparkly pink mini dress', 'Red lace lingerie set with thin straps')} She sits at the vanity applying lip gloss, seen BOTH directly from behind (her bare shoulders and back visible) AND in the mirror reflection (showing her face, seductive expression, green eyes looking at her own reflection). Her curves are silhouetted against the bright mirror lights. Pink warm lighting. Getting ready energy with voyeuristic intimacy.",
    },
    {
        "name": "test_sexy_wet_tshirt_mangue",
        "seed": 1007,
        "prompt": f"Vertical 9:16 medium close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, blue-gold pool party lighting. {MANGUE_CARD.replace('Tight gold lamé bodycon dress that barely reaches mid-thigh', 'Oversized white t-shirt completely soaked and clinging to every curve, transparent from the water, gold bikini visible underneath')} She stands at the pool edge at night, just emerged from the water, the white t-shirt clinging to her body revealing every contour. Water streaming down. Her amber eyes smolder. She squeezes water from her hair with both hands raised, arms up. Blue pool lights from below, golden party lights from above. Devastating wet look energy.",
    },
    {
        "name": "test_sexy_confession_intimate_mangue",
        "seed": 1008,
        "prompt": f"Vertical 9:16 tight close-up, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin, intimate warm amber spotlight. The confessional booth. {MANGUE_CARD.replace('Tight gold lamé bodycon dress that barely reaches mid-thigh', 'Very low-cut gold halter top showing maximum cleavage, gold belly chain prominent')} She sits in the confessional leaning forward toward camera, elbows on her knees, creating deep cleavage, looking up through her thick lashes with a slow predatory smile. Her golden skin glows in the amber light. She bites her lower lip. Her gold belly chain catches the light. Extreme intimacy. Confessional seduction energy.",
    },
]


def main():
    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI not running!")
        return

    print(f"Generating {len(TESTS)} sexy test patterns...")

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

    print("\nDone! Check results in:")
    print(f"  {OUTPUT_DIR}")


if __name__ == "__main__":
    main()

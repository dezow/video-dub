#!/usr/bin/env python3
"""
generate_flux2_tests.py — Generate test images with Flux 2 Dev via ComfyUI API.

Usage:
  source .venv_comfyui/bin/activate
  python generate_flux2_tests.py
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROMPTS = [
    {
        "id": "hist_01_moon_landing",
        "prompt": "Ultra-realistic photograph of the Apollo 11 moon landing, July 20 1969. Astronaut stepping onto lunar surface, boot print in grey regolith. Lunar Module Eagle in background with golden foil. Earth visible as blue marble. Hasselblad camera quality, film grain, dramatic side lighting.",
    },
    {
        "id": "hist_02_fall_of_berlin_wall",
        "prompt": "Photojournalistic photograph of the fall of the Berlin Wall, November 9 1989. Crowd celebrating on top of the concrete wall near Brandenburg Gate at night. People hugging, waving flags, spraying champagne. Graffiti-covered wall. TV floodlights. Kodak Tri-X 400 film grain.",
    },
    {
        "id": "hist_03_renaissance_workshop",
        "prompt": "Hyper-realistic reconstruction of Leonardo da Vinci's workshop in Florence, circa 1490. Bearded man in rose tunic hunched over drafting table covered in anatomical sketches. Golden light through arched window. Tools, quills, ink pots, human skull. Flying machine prototype on ceiling. Chiaroscuro lighting.",
    },
    {
        "id": "cartoon_01_fruit_drama",
        "prompt": "Adorable 3D rendered scene of anthropomorphic fruits having a dramatic reality TV argument. Furious strawberry with designer sunglasses pointing at smug avocado in leather jacket. Shocked banana dropping coffee. Pineapple judge with gavel. Pastel pink studio. Pixar-quality, subsurface scattering, googly eyes.",
    },
    {
        "id": "cartoon_02_cat_chef",
        "prompt": "Ultra-cute 3D kawaii scene of a chubby orange tabby cat wearing chef hat and apron, presenting tall stack of rainbow macarons. Enormous sparkly anime eyes, rosy cheeks. Kitchen with miniature copper pots, floating hearts. Clay-like matte texture, warm bakery lighting, tilt-shift effect.",
    },
    {
        "id": "cartoon_03_frog_influencer",
        "prompt": "Hilarious 3D rendered scene of a photogenic tree frog as social media influencer. Sitting on tiny director's chair wearing oversized round glasses and designer hoodie, taking selfie. Ring light in glossy eyes. Aesthetic desk with tiny laptop, succulents, neon VIBES sign, matcha latte. Funko Pop style, 8K.",
    },
]


def main():
    print("=" * 60)
    print("  Flux 2 Dev — Test Image Generation")
    print("=" * 60)

    client = ComfyUIClient()
    results = {}

    for scene in PROMPTS:
        print(f"\n[{scene['id']}] Generating...")
        try:
            prompt = Flux2PromptBuilder.image(
                text=scene["prompt"],
                seed=42,
                filename_prefix=f"flux2_{scene['id']}",
            )
            result = client.queue(prompt)
            output = ROOT / "comfyui" / "output"
            images = result.get("outputs", {}).get("8", {}).get("images", [])
            if images:
                results[scene["id"]] = f"OK: {images[0]['filename']}"
                print(f"  -> {images[0]['filename']}")
            else:
                results[scene["id"]] = "OK (cached)"
                print("  -> (cached)")
        except Exception as e:
            results[scene["id"]] = f"FAIL: {e}"
            print(f"  -> FAILED: {e}")

    print(f"\n{'=' * 60}")
    print("  RESULTS")
    print(f"{'=' * 60}")
    for sid, r in results.items():
        print(f"  {sid}: {r}")


if __name__ == "__main__":
    main()

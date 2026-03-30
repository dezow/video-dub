#!/usr/bin/env python3
"""
generate_flux2_tests.py — Generate test images with Flux 2 Dev via ComfyUI API.

Generates 6 images:
  - 3 ultra-realistic historical scenes
  - 3 cartoon/kawaii stylized scenes (fake fruits/animals like @meowmeowaiart)

Usage:
  source .venv_comfyui/bin/activate
  python generate_flux2_tests.py
"""
import json
import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8188"
ROOT = Path(__file__).resolve().parent

# ── Prompts ──────────────────────────────────────────────────────────────────

HISTORICAL_SCENES = [
    {
        "id": "hist_01_moon_landing",
        "prompt": (
            "Ultra-realistic photograph of the Apollo 11 moon landing, July 20 1969. "
            "Astronaut Neil Armstrong in full EVA spacesuit stepping onto the lunar surface, "
            "boot print visible in fine grey regolith dust. The Lunar Module Eagle in background "
            "with golden foil panels reflecting harsh unfiltered sunlight. Earth visible as a "
            "blue marble in the pitch-black sky. Hasselblad camera quality, film grain, "
            "slightly overexposed highlights typical of 1960s space photography. "
            "Dramatic side lighting casting long sharp shadows on the barren moonscape."
        ),
        "negative": "cartoon, painting, illustration, CGI, blurry, watermark, text",
    },
    {
        "id": "hist_02_fall_of_berlin_wall",
        "prompt": (
            "Photojournalistic photograph of the fall of the Berlin Wall, November 9 1989. "
            "Massive crowd of East and West Germans celebrating on top of the concrete wall "
            "near Brandenburg Gate at night. People hugging, crying with joy, waving flags, "
            "spraying champagne. Graffiti-covered wall sections being chipped away with hammers. "
            "TV news camera floodlights illuminating the scene. Cold breath visible in November air. "
            "Kodak Tri-X 400 film grain, photojournalism style, decisive moment, "
            "shot from ground level looking up at the crowd on the wall."
        ),
        "negative": "cartoon, painting, clean, modern, CGI, watermark",
    },
    {
        "id": "hist_03_renaissance_workshop",
        "prompt": (
            "Hyper-realistic reconstruction of Leonardo da Vinci's workshop in Florence, circa 1490. "
            "The maestro himself, bearded man in his late 30s wearing a rose-colored Renaissance tunic, "
            "hunched over a large oak drafting table covered in anatomical sketches and mechanical drawings. "
            "Afternoon light streaming through a tall arched window with hand-blown glass panes, "
            "casting warm golden rays across scattered tools: compasses, quills, ink pots, a human skull. "
            "Wooden flying machine prototype hanging from ceiling beams. Candle wax drippings on surfaces. "
            "Oil painting textures, chiaroscuro lighting reminiscent of Caravaggio, extraordinary detail "
            "in fabric folds, skin pores, wood grain, and aged paper."
        ),
        "negative": "modern, plastic, cartoon, anime, clean digital look, watermark",
    },
]

CARTOON_SCENES = [
    {
        "id": "cartoon_01_fruit_drama",
        "prompt": (
            "Adorable 3D rendered scene of anthropomorphic fruits having a dramatic reality TV argument. "
            "A furious strawberry wearing designer sunglasses pointing accusingly at a smug avocado "
            "in a leather jacket. A shocked banana dropping its tiny coffee cup. A pineapple judge "
            "sitting behind a mahogany desk with a gavel. Pastel pink studio background with "
            "sparkly lights. Pixar-quality rendering, subsurface scattering on fruit skin, "
            "exaggerated facial expressions, googly cartoon eyes, tiny hands and feet. "
            "Soft studio lighting, depth of field, miniature scale feeling."
        ),
        "negative": "realistic, photograph, dark, horror, scary, blurry",
    },
    {
        "id": "cartoon_02_cat_chef",
        "prompt": (
            "Ultra-cute 3D kawaii scene of a chubby orange tabby cat wearing a tiny white chef hat "
            "and apron, proudly presenting an impossibly tall stack of rainbow-colored macarons "
            "on a golden plate. The cat has enormous sparkling anime eyes and rosy cheeks. "
            "Kitchen background with miniature copper pots, floating hearts and sparkles. "
            "Clay-like material, soft matte texture, rounded shapes, no sharp edges. "
            "Warm bakery lighting, shallow depth of field, tilt-shift miniature effect. "
            "Instagram aesthetic, pastel color palette, professionally lit product photography."
        ),
        "negative": "realistic cat, scary, dark, blurry, ugly, deformed",
    },
    {
        "id": "cartoon_03_frog_influencer",
        "prompt": (
            "Hilarious 3D rendered scene of a photogenic tree frog as a social media influencer. "
            "The frog sits on a tiny director's chair wearing trendy oversized round glasses "
            "and a miniature designer hoodie, taking a selfie with a tiny smartphone. "
            "Ring light reflecting in its enormous glossy eyes. Background is a perfectly "
            "arranged 'aesthetic' desk with a tiny laptop showing Instagram, succulents in "
            "ceramic pots, a neon sign reading 'VIBES', and a matcha latte. "
            "Hyper-detailed clay/vinyl toy aesthetic, Funko Pop style proportions, "
            "perfect studio lighting, vibrant saturated colors, 8K detail."
        ),
        "negative": "realistic, scary, dark, blurry, deformed hands",
    },
]


def generate_image(prompt_data: dict, width: int = 1024, height: int = 1024,
                   steps: int = 28, cfg: float = 3.5, seed: int = 42) -> str:
    """Submit a Flux 2 image generation to ComfyUI and return the output path."""

    # Check which files are available
    cache = ROOT / "workspace" / ".cache" / "comfyui"
    diffusion = cache / "split_files" / "diffusion_models" / "flux2_dev_fp8mixed.safetensors"
    text_enc = cache / "split_files" / "text_encoders" / "mistral_3_small_flux2_fp8.safetensors"
    vae_file = cache / "split_files" / "vae" / "flux2-vae.safetensors"

    # Also check direct paths
    if not diffusion.exists():
        diffusion = cache / "diffusion_models" / "flux2_dev_fp8mixed.safetensors"
    if not text_enc.exists():
        text_enc = cache / "text_encoders" / "mistral_3_small_flux2_fp8.safetensors"
    if not vae_file.exists():
        vae_file = cache / "vae" / "flux2-vae.safetensors"

    for f in [diffusion, text_enc, vae_file]:
        if not f.exists():
            raise FileNotFoundError(f"Model file not found: {f}")

    prompt = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": diffusion.name,
                "weight_dtype": "fp8_e4m3fn",
            },
        },
        "2": {
            "class_type": "CLIPLoader",
            "inputs": {
                "clip_name": text_enc.name,
                "type": "flux2",
            },
        },
        "3": {
            "class_type": "VAELoader",
            "inputs": {
                "vae_name": vae_file.name,
            },
        },
        "4": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": prompt_data["prompt"],
                "clip": ["2", 0],
            },
        },
        "5": {
            "class_type": "EmptyFlux2LatentImage",
            "inputs": {
                "width": width,
                "height": height,
                "batch_size": 1,
            },
        },
        "6": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["1", 0],
                "positive": ["4", 0],
                "negative": ["4", 0],  # Flux 2 ignores negative, use same
                "latent_image": ["5", 0],
                "seed": seed,
                "steps": steps,
                "cfg": cfg,
                "sampler_name": "euler",
                "scheduler": "simple",
                "denoise": 1.0,
            },
        },
        "7": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["6", 0],
                "vae": ["3", 0],
            },
        },
        "8": {
            "class_type": "SaveImage",
            "inputs": {
                "images": ["7", 0],
                "filename_prefix": f"flux2_{prompt_data['id']}",
            },
        },
    }

    resp = requests.post(f"{API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"ComfyUI rejected: {json.dumps(data)[:500]}")

    pid = data["prompt_id"]
    print(f"  prompt_id: {pid}")

    # Wait for completion
    for _ in range(300):
        time.sleep(3)
        hist = requests.get(f"{API}/history/{pid}").json()
        if pid in hist:
            status = hist[pid].get("status", {})
            if status.get("completed"):
                outputs = hist[pid].get("outputs", {}).get("8", {})
                images = outputs.get("images", [])
                if images:
                    return images[0].get("filename", "")
                return ""
            if status.get("status_str") == "error":
                msgs = status.get("messages", [])
                for m in msgs:
                    if m[0] == "execution_error":
                        print(f"  ERROR: {m[1].get('exception_message', '')[:200]}")
                raise RuntimeError("ComfyUI execution error")
    raise TimeoutError(f"Timeout waiting for {pid}")


def main():
    print("=" * 60)
    print("  Flux 2 Dev — Test Image Generation")
    print("=" * 60)

    all_scenes = HISTORICAL_SCENES + CARTOON_SCENES
    results = {}

    for scene in all_scenes:
        print(f"\n[{scene['id']}] Generating...")
        try:
            filename = generate_image(scene, seed=42)
            results[scene["id"]] = f"OK: {filename}"
            print(f"  -> {filename}")
        except Exception as e:
            results[scene["id"]] = f"FAIL: {e}"
            print(f"  -> FAILED: {e}")

    print(f"\n{'=' * 60}")
    print("  RESULTS")
    print(f"{'=' * 60}")
    for scene_id, result in results.items():
        print(f"  {scene_id}: {result}")
    print(f"\nImages saved to: comfyui/output/")


if __name__ == "__main__":
    main()

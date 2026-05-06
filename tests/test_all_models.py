#!/usr/bin/env python3
"""
test_all_models.py — Batch testing for all installed models.

Usage:
  source .venv_comfyui/bin/activate
  python test_all_models.py [--skip-flux] [--skip-wan] [--skip-voxtral]
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

WAN_NEGATIVE = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，"
    "整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，"
    "画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
    "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走，裸露，NSFW"
)


def test_wan_t2v(client: ComfyUIClient):
    print("\n" + "=" * 60)
    print("  WAN 2.2 T2V — Test (640x640, 81 frames, 20 steps)")
    print("=" * 60)

    prompt = {
        "1": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors",
                "weight_dtype": "default",
            },
        },
        "2": {
            "class_type": "UNETLoader",
            "inputs": {
                "unet_name": "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors",
                "weight_dtype": "default",
            },
        },
        "3": {
            "class_type": "CLIPLoader",
            "inputs": {"clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan"},
        },
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": "wan_2.1_vae.safetensors"}},
        "5": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": "A professional French TV news presenter delivers breaking news. Cinematic lighting.",
                "clip": ["3", 0],
            },
        },
        "6": {"class_type": "CLIPTextEncode", "inputs": {"text": WAN_NEGATIVE, "clip": ["3", 0]}},
        "7": {
            "class_type": "EmptyHunyuanLatentVideo",
            "inputs": {"width": 640, "height": 640, "length": 49, "batch_size": 1},
        },
        "8": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["1", 0], "shift": 8.0}},
        "9": {"class_type": "ModelSamplingSD3", "inputs": {"model": ["2", 0], "shift": 8.0}},
        "10": {
            "class_type": "KSamplerAdvanced",
            "inputs": {
                "model": ["8", 0],
                "add_noise": "enable",
                "noise_seed": 42,
                "steps": 20,
                "cfg": 3.5,
                "sampler_name": "euler",
                "scheduler": "simple",
                "positive": ["5", 0],
                "negative": ["6", 0],
                "latent_image": ["7", 0],
                "start_at_step": 0,
                "end_at_step": 10,
                "return_with_leftover_noise": "enable",
            },
        },
        "11": {
            "class_type": "KSamplerAdvanced",
            "inputs": {
                "model": ["9", 0],
                "add_noise": "disable",
                "noise_seed": 42,
                "steps": 20,
                "cfg": 3.5,
                "sampler_name": "euler",
                "scheduler": "simple",
                "positive": ["5", 0],
                "negative": ["6", 0],
                "latent_image": ["10", 0],
                "start_at_step": 10,
                "end_at_step": 20,
                "return_with_leftover_noise": "disable",
            },
        },
        "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["4", 0]}},
        "13": {
            "class_type": "SaveAnimatedWEBP",
            "inputs": {
                "images": ["12", 0],
                "filename_prefix": "wan22_t2v_test",
                "fps": 24.0,
                "lossless": False,
                "quality": 90,
                "method": "default",
            },
        },
    }
    try:
        client.queue(prompt, timeout=900)
        print("  ✅ Wan T2V: OK")
    except Exception as e:
        print(f"  ❌ Wan T2V: {e}")


def test_voxtral():
    print("\n" + "=" * 60)
    print("  VOXTRAL TTS — Voice test")
    print("=" * 60)

    voxtral_python = str(ROOT / ".venv_voxtral" / "bin" / "python")
    voxtral_script = str(ROOT / "04_tts" / "tts_voxtral_raw.py")
    output_path = str(ROOT / "workspace" / "output" / "voxtral_test.wav")

    if not Path(voxtral_python).exists():
        print("  ⏭ .venv_voxtral not found, skipping")
        return

    try:
        result = subprocess.run(
            [
                voxtral_python,
                voxtral_script,
                "--text",
                "Bonjour, ceci est un test.",
                "--voice",
                "casual_male",
                "--language",
                "fr",
                "--output",
                output_path,
            ],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode == 0:
            print(f"  ✅ Voxtral: OK → {output_path}")
        else:
            print(f"  ❌ Voxtral: {result.stderr[-200:]}")
    except Exception as e:
        print(f"  ❌ Voxtral: {e}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-flux", action="store_true")
    parser.add_argument("--skip-wan", action="store_true")
    parser.add_argument("--skip-voxtral", action="store_true")
    args = parser.parse_args()

    client = ComfyUIClient()

    if not args.skip_flux:
        print("\n" + "=" * 60)
        print("  FLUX 2 — Quick image test")
        print("=" * 60)
        try:
            prompt = Flux2PromptBuilder.image(
                text="A beautiful sunset over the ocean, photorealistic",
                seed=42,
                filename_prefix="flux2_quicktest",
            )
            client.queue(prompt, timeout=600)
            print("  ✅ Flux 2: OK")
        except Exception as e:
            print(f"  ❌ Flux 2: {e}")

    if not args.skip_wan:
        test_wan_t2v(client)

    if not args.skip_voxtral:
        test_voxtral()

    print("\n" + "=" * 60)
    print("  ALL TESTS COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()

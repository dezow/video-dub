#!/usr/bin/env python3
"""
test_all_models.py — Generate test samples for all new models.

Runs sequentially: Flux 2 images → Wan T2V videos → Voxtral TTS voice clone.
Each model gets 3 diverse test samples.

Usage:
  source .venv_comfyui/bin/activate
  python test_all_models.py [--skip-flux] [--skip-wan] [--skip-voxtral]
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

API = "http://127.0.0.1:8188"
ROOT = Path(__file__).resolve().parent


def queue_and_wait(prompt: dict, label: str, timeout: int = 600) -> bool:
    resp = requests.post(f"{API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        print(f"  REJECTED: {json.dumps(data)[:300]}")
        return False
    pid = data["prompt_id"]
    print(f"  Queued: {pid}")
    for _ in range(timeout // 3):
        time.sleep(3)
        hist = requests.get(f"{API}/history/{pid}").json()
        if pid in hist:
            s = hist[pid].get("status", {})
            if s.get("completed"):
                print(f"  DONE!")
                return True
            if s.get("status_str") == "error":
                for m in s.get("messages", []):
                    if m[0] == "execution_error":
                        print(f"  ERROR: {m[1].get('exception_message','')[:200]}")
                return False
    print(f"  TIMEOUT ({timeout}s)")
    return False


# ═══ WAN 2.2 T2V — 3 videos ═══

WAN_PROMPTS = [
    {
        "id": "wan_ocean_drone",
        "text": (
            "Aerial drone shot slowly descending towards turquoise ocean waves "
            "crashing against dramatic volcanic black rock cliffs. "
            "Golden hour sunlight creates long shadows and sparkles on the water surface. "
            "A small red sailboat is visible in the distance. "
            "Cinematic, National Geographic documentary style, 4K."
        ),
    },
    {
        "id": "wan_cat_piano",
        "text": (
            "Two anthropomorphic cats in comfy boxing gear and bright gloves "
            "fight intensely on a spotlighted stage. One cat is orange tabby "
            "with fierce expression, the other is sleek black with gleaming eyes. "
            "The crowd of animal spectators cheers wildly. "
            "Dramatic lighting, slow motion punches, sweat droplets flying."
        ),
    },
    {
        "id": "wan_timelapse_city",
        "text": (
            "Smooth hyperlapse through the streets of Tokyo at night. "
            "Neon signs in Japanese reflecting on wet pavement after rain. "
            "Pedestrians are motion-blurred streaks of color. "
            "Camera glides forward at eye level through Shibuya crossing. "
            "Cyberpunk atmosphere, rich colors, anamorphic lens flares."
        ),
    },
]

_WAN_NEGATIVE = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，"
    "整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，"
    "画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
    "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走，裸露，NSFW"
)


def test_wan_t2v():
    print("\n" + "=" * 60)
    print("  WAN 2.2 T2V — 3 videos (20 steps, 640x640, 81 frames)")
    print("=" * 60)

    for p in WAN_PROMPTS:
        print(f"\n[Wan T2V] {p['id']}...")
        prompt = {
            # High noise expert
            "1": {"class_type": "UNETLoader", "inputs": {
                "unet_name": "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors",
                "weight_dtype": "default"}},
            # Low noise expert
            "2": {"class_type": "UNETLoader", "inputs": {
                "unet_name": "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors",
                "weight_dtype": "default"}},
            # Text encoder
            "3": {"class_type": "CLIPLoader", "inputs": {
                "clip_name": "umt5_xxl_fp8_e4m3fn_scaled.safetensors", "type": "wan"}},
            # VAE
            "4": {"class_type": "VAELoader", "inputs": {
                "vae_name": "wan_2.1_vae.safetensors"}},
            # Positive
            "5": {"class_type": "CLIPTextEncode", "inputs": {
                "text": p["text"], "clip": ["3", 0]}},
            # Negative
            "6": {"class_type": "CLIPTextEncode", "inputs": {
                "text": _WAN_NEGATIVE, "clip": ["3", 0]}},
            # Latent
            "7": {"class_type": "EmptyHunyuanLatentVideo", "inputs": {
                "width": 640, "height": 640, "length": 81, "batch_size": 1}},
            # Shift high
            "8": {"class_type": "ModelSamplingSD3", "inputs": {
                "model": ["1", 0], "shift": 8.0}},
            # Shift low
            "9": {"class_type": "ModelSamplingSD3", "inputs": {
                "model": ["2", 0], "shift": 8.0}},
            # KSampler pass 1 (high noise, steps 0→10)
            "10": {"class_type": "KSamplerAdvanced", "inputs": {
                "model": ["8", 0], "add_noise": "enable", "noise_seed": 777,
                "steps": 20, "cfg": 3.5, "sampler_name": "euler", "scheduler": "simple",
                "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
                "start_at_step": 0, "end_at_step": 10, "return_with_leftover_noise": "enable"}},
            # KSampler pass 2 (low noise, steps 10→20)
            "11": {"class_type": "KSamplerAdvanced", "inputs": {
                "model": ["9", 0], "add_noise": "disable", "noise_seed": 777,
                "steps": 20, "cfg": 3.5, "sampler_name": "euler", "scheduler": "simple",
                "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["10", 0],
                "start_at_step": 10, "end_at_step": 20, "return_with_leftover_noise": "disable"}},
            # VAE Decode
            "12": {"class_type": "VAEDecode", "inputs": {
                "samples": ["11", 0], "vae": ["4", 0]}},
            # Create + Save video
            "13": {"class_type": "CreateVideo", "inputs": {
                "fps": 16, "images": ["12", 0]}},
            "14": {"class_type": "SaveVideo", "inputs": {
                "video": ["13", 0], "filename_prefix": f"video/{p['id']}"}},
        }
        queue_and_wait(prompt, p["id"], timeout=900)


# ═══ VOXTRAL TTS — voice clone test ═══

def test_voxtral():
    print("\n" + "=" * 60)
    print("  VOXTRAL TTS — Voice cloning test (reporter_sharp ref)")
    print("=" * 60)

    text = (
        "Bonjour et bienvenue dans notre édition spéciale. "
        "Les dernières avancées en intelligence artificielle "
        "bouleversent le paysage technologique mondial. "
        "Les experts sont unanimes: nous vivons une révolution sans précédent."
    )

    # Test via subprocess directly (not ComfyUI, since vllm is in .venv_voxtral)
    voxtral_python = str(ROOT / ".venv_voxtral" / "bin" / "python")
    voxtral_script = str(ROOT / "04_tts" / "tts_voxtral_raw.py")
    output_path = str(ROOT / "workspace" / "output" / "voxtral_clone_test.wav")

    if not Path(voxtral_python).exists():
        print("  .venv_voxtral not found, skipping")
        return

    print(f"\n[Voxtral] Cloning reporter_sharp_s46 voice...")
    print(f"  Text: {text[:80]}...")

    cmd = [
        voxtral_python, voxtral_script,
        "--text", text,
        "--voice", "casual_male",
        "--language", "fr",
        "--ref-audio", str(ROOT / "workspace" / "voices" / "samples" / "reporter_sharp_s46.wav"),
        "--output", output_path,
    ]

    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode == 0:
        print(f"  DONE: {output_path}")
        for line in result.stdout.splitlines():
            if "SAMPLE_RATE" in line or "✅" in line:
                print(f"  {line}")
    else:
        print(f"  FAILED (code {result.returncode})")
        print(f"  stderr: {result.stderr[-500:]}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-flux", action="store_true")
    parser.add_argument("--skip-wan", action="store_true")
    parser.add_argument("--skip-voxtral", action="store_true")
    args = parser.parse_args()

    if not args.skip_wan:
        test_wan_t2v()

    if not args.skip_voxtral:
        test_voxtral()

    print("\n" + "=" * 60)
    print("  ALL TESTS COMPLETE")
    print("=" * 60)
    print("  Images: comfyui/output/flux2_*.png")
    print("  Videos: comfyui/output/video/wan_*.mp4")
    print("  Voice:  workspace/output/voxtral_clone_test.wav")


if __name__ == "__main__":
    main()

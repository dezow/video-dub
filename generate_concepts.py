#!/usr/bin/env python3
"""
generate_concepts.py — Produit 2 concepts vidéo complets.

Concept 1 : Reconstitution historique — Agora d'Athènes
  Flux 2 (image) → Qwen3 TTS (narration) → LTX-2.3 (vidéo audio-conditioned)

Concept 2 : Dialogue Fraise vs Avocat — technique "relay frame"
  Flux 2 (image duo) → TTS voix 1 → LTX vidéo A →
  dernière frame A → TTS voix 2 → LTX vidéo B → concat A+B

Usage:
  source .venv_comfyui/bin/activate
  python generate_concepts.py [--concept 1|2|both]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8188"
VENV_QWEN = ROOT / ".venv_qwen_tts" / "bin" / "python"
TTS_QWEN_RAW = ROOT / "04_tts" / "tts_qwen_raw.py"
OUTPUT_DIR = ROOT / "workspace" / "output" / "concepts"


def queue_and_wait(prompt: dict, timeout: int = 900) -> dict:
    resp = requests.post(f"{API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"Rejected: {json.dumps(data)[:500]}")
    pid = data["prompt_id"]
    print(f"    prompt_id: {pid}")
    for _ in range(timeout // 3):
        time.sleep(3)
        hist = requests.get(f"{API}/history/{pid}").json()
        if pid in hist:
            s = hist[pid].get("status", {})
            if s.get("completed"):
                return hist[pid]
            if s.get("status_str") == "error":
                for m in s.get("messages", []):
                    if m[0] == "execution_error":
                        raise RuntimeError(m[1].get("exception_message", "")[:300])
    raise TimeoutError(f"Timeout {timeout}s")


def generate_flux2_image(prompt_text: str, filename: str,
                         width: int = 1024, height: int = 1024, seed: int = 42) -> Path:
    """Generate image with Flux 2 Dev."""
    print(f"  [Flux 2] Generating {filename}...")
    prompt = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": "flux2_dev_fp8mixed.safetensors", "weight_dtype": "fp8_e4m3fn"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "mistral_3_small_flux2_fp8.safetensors", "type": "flux2"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_text, "clip": ["2", 0]}},
        "5": {"class_type": "EmptyFlux2LatentImage", "inputs": {
            "width": width, "height": height, "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["4", 0], "negative": ["4", 0],
            "latent_image": ["5", 0], "seed": seed, "steps": 28, "cfg": 3.5,
            "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {
            "images": ["7", 0], "filename_prefix": f"concepts/{filename}"}},
    }
    result = queue_and_wait(prompt)
    # Find output file
    images = result.get("outputs", {}).get("8", {}).get("images", [])
    if images:
        src = ROOT / "comfyui" / "output" / images[0]["subfolder"] / images[0]["filename"]
        dst = OUTPUT_DIR / f"{filename}.png"
        shutil.copy2(str(src), str(dst))
        print(f"    → {dst}")
        return dst
    raise RuntimeError("No image output")


def generate_tts(text: str, filename: str, instruct: str,
                 seed: int = 46, language: str = "French") -> Path:
    """Generate TTS with Qwen3 VoiceDesign."""
    print(f"  [Qwen3 TTS] {filename}...")
    output_path = OUTPUT_DIR / f"{filename}.wav"
    cmd = [
        str(VENV_QWEN), str(TTS_QWEN_RAW),
        "--text", text, "--instruct", instruct,
        "--language", language, "--output", str(output_path),
        "--temperature", "1.05", "--repetition-penalty", "1.10",
        "--seed", str(seed),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"TTS failed: {result.stderr[-500:]}")
    info = sf.info(str(output_path))
    print(f"    → {output_path.name} ({info.duration:.1f}s)")
    return output_path


def generate_ltx_video(image_path: Path, audio_path: Path,
                       filename: str, duration: float = 0,
                       width: int = 1280, height: int = 720) -> Path:
    """Generate video with LTX-2.3 (audio-conditioned img2vid)."""
    print(f"  [LTX-2.3] {filename} ({width}×{height})...")

    # Copy image and audio to comfyui/input
    comfyui_input = ROOT / "comfyui" / "input"
    img_name = f"concept_{filename}.png"
    audio_name = f"concept_{filename}.wav"
    shutil.copy2(str(image_path), str(comfyui_input / img_name))
    shutil.copy2(str(audio_path), str(comfyui_input / audio_name))

    # Use the existing LTX workflow
    wf_path = ROOT / "comfyui" / "user" / "default" / "workflows" / "CC1_copy_and_present.json"
    sys.path.insert(0, str(ROOT / "comfyui"))
    from run_workflow import get_object_info, expand_workflow

    with open(wf_path) as f:
        wf = json.load(f)
    object_info = get_object_info(API)
    prompt = expand_workflow(wf, object_info)

    # Remove pipeline nodes
    for nid in ["366", "368", "367", "369"]:
        prompt.pop(nid, None)

    # Add LoadImage + LoadAudio
    prompt["9990"] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
    prompt["9991"] = {"class_type": "LoadAudio", "inputs": {"audio": audio_name}}

    # Rewire: image → node 269 was LoadImage, replace refs
    # Audio → replace refs to node 369
    for nid, node in prompt.items():
        for inp_name, val in list(node["inputs"].items()):
            if isinstance(val, list):
                if str(val[0]) == "269":
                    node["inputs"][inp_name] = ["9990", val[1]]
                elif str(val[0]) == "369":
                    node["inputs"][inp_name] = ["9991", 0]
                elif str(val[0]) in ["366", "367", "368"]:
                    del node["inputs"][inp_name]

    # Set duration
    if duration > 0 and "331" in prompt:
        prompt["331"]["inputs"]["value"] = duration

    # Override resolution (nodes 330=width, 324=height in the LTX component)
    if "330" in prompt:
        prompt["330"]["inputs"]["value"] = width
    if "324" in prompt:
        prompt["324"]["inputs"]["value"] = height

    result = queue_and_wait(prompt, timeout=1800)

    # Find output video
    video_dir = ROOT / "comfyui" / "output" / "video"
    videos = sorted(video_dir.glob("LTX_2.3_ia2v_*.mp4"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if videos:
        dst = OUTPUT_DIR / f"{filename}.mp4"
        shutil.copy2(str(videos[0]), str(dst))
        print(f"    → {dst}")
        return dst
    raise RuntimeError("No video output")


def extract_last_frame(video_path: Path, output_path: Path) -> Path:
    """Extract last frame from video."""
    subprocess.run([
        "ffmpeg", "-y", "-sseof", "-0.1", "-i", str(video_path),
        "-frames:v", "1", "-q:v", "2", str(output_path),
    ], capture_output=True)
    print(f"    Last frame → {output_path.name}")
    return output_path


def concat_videos(video_a: Path, video_b: Path, output: Path) -> Path:
    """Concatenate two videos."""
    list_file = output.parent / "concat_list.txt"
    list_file.write_text(f"file '{video_a}'\nfile '{video_b}'\n")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(output),
    ], capture_output=True)
    list_file.unlink()
    print(f"    Concat → {output.name}")
    return output


# ═══════════════════════════════════════════════════════════════════════════
# CONCEPT 1 : Agora d'Athènes
# ═══════════════════════════════════════════════════════════════════════════

def concept_1_agora():
    print("\n" + "=" * 70)
    print("  CONCEPT 1 : Reconstitution historique — Agora d'Athènes")
    print("=" * 70)

    # Step 1: Generate image
    image = generate_flux2_image(
        prompt_text=(
            "Hyper-realistic photographic reconstruction of the ancient Athenian Agora, "
            "circa 430 BCE, at golden hour. First-person perspective as if walking through "
            "the bustling marketplace. In the foreground, two philosophers in flowing white "
            "chitons debate passionately, one gesturing emphatically with weathered hands. "
            "The Stoa of Attalos stretches along the left, its Doric columns casting long "
            "warm shadows. The Parthenon crowns the Acropolis in the background, pristine "
            "white marble with traces of original paint — red, blue, gold on the pediment. "
            "Market stalls with terracotta amphorae, olive oil, figs, and fresh fish. "
            "Athenian citizens in sandals, some carrying scrolls. A young boy leads a donkey "
            "laden with goods. Dust motes float in the amber light. "
            "Shot on ARRI Alexa 65, Zeiss Master Prime 25mm, shallow depth of field, "
            "anamorphic lens flares, film grain. Ultra-photorealistic, 8K detail."
        ),
        filename="agora_athens",
        width=1280, height=720, seed=314,
    )

    # Step 2: Generate narration
    narration = generate_tts(
        text=(
            "Athènes, quatre cent trente avant notre ère. "
            "Au cœur de l'Agora, les philosophes débattent du sens de la démocratie. "
            "Socrate interpelle les passants, remettant en question leurs certitudes. "
            "Le parfum des olives se mêle au bruit des sandales sur le marbre."
        ),
        filename="agora_narration",
        instruct=(
            "A deep, calm male French documentary narrator in his 50s. "
            "Gravelly baritone voice with measured, contemplative pacing. "
            "Like a David Attenborough for history — authoritative yet intimate. "
            "Speaks slowly, letting each sentence breathe."
        ),
        seed=100,
    )

    # Step 3: Generate video
    audio_info = sf.info(str(narration))
    video = generate_ltx_video(
        image_path=image,
        audio_path=narration,
        filename="agora_video",
        duration=audio_info.duration,
    )

    print(f"\n  ✅ CONCEPT 1 TERMINÉ : {video}")
    return video


# ═══════════════════════════════════════════════════════════════════════════
# CONCEPT 2 : Dialogue Fraise vs Avocat
# ═══════════════════════════════════════════════════════════════════════════

def concept_2_dialogue():
    print("\n" + "=" * 70)
    print("  CONCEPT 2 : Dialogue — Fraise vs Avocat (télé-réalité)")
    print("=" * 70)

    # Step 1: Generate scene image (both characters)
    image = generate_flux2_image(
        prompt_text=(
            "3D Pixar-quality render of a dramatic reality TV confrontation scene. "
            "On the left: a giant anthropomorphic strawberry with huge angry cartoon eyes, "
            "long eyelashes, wearing a sparkly pink designer dress and gold hoop earrings, "
            "pointing accusingly with a tiny hand. Tears of juice streaming down her red face. "
            "On the right: a smug anthropomorphic avocado in a leather jacket and gold chain, "
            "arms crossed, wearing aviator sunglasses pushed up on his head, smirking. "
            "Between them: a shattered champagne glass on the floor. "
            "Background: luxury reality TV set with plush white couches, dramatic pink and "
            "purple mood lighting, 'LOVE ISLAND KITCHEN' neon sign on the wall. "
            "Camera angle: medium shot, slightly low angle for dramatic effect. "
            "Hyper-detailed textures, subsurface scattering on fruit skin, "
            "exaggerated expressions, professional studio lighting, bokeh background."
        ),
        filename="fraise_avocat_scene",
        width=1280, height=720, seed=555,
    )

    # Step 2: TTS — Fraise speaks
    audio_a = generate_tts(
        text=(
            "Non mais attends, tu te moques de moi là ? "
            "La banane m'a tout raconté ! Tu crois que je suis aveugle ? "
            "Trois semaines que tu me mens, trois semaines !"
        ),
        filename="fraise_voice",
        instruct=(
            "A high-pitched, dramatic young French woman, early 20s. "
            "Reality TV contestant voice — shrill, emotional, on the verge of tears "
            "but also furious. Exaggerated French accent. Speaking fast with "
            "rising intonation, voice cracking with emotion."
        ),
        seed=200,
    )

    # Step 3: Video A — Fraise speaks, Avocat listens
    audio_a_info = sf.info(str(audio_a))
    video_a = generate_ltx_video(
        image_path=image,
        audio_path=audio_a,
        filename="fraise_parle",
        duration=audio_a_info.duration,
    )

    # Step 4: Extract last frame
    last_frame = OUTPUT_DIR / "fraise_avocat_last_frame.png"
    extract_last_frame(video_a, last_frame)

    # Step 5: TTS — Avocat responds
    audio_b = generate_tts(
        text=(
            "Écoute ma chérie, calme-toi. "
            "La banane raconte n'importe quoi, c'est une mythomane. "
            "Tu sais très bien que je n'ai d'yeux que pour toi."
        ),
        filename="avocat_voice",
        instruct=(
            "A smooth, deep French male voice, late 20s. Charming and manipulative. "
            "Reality TV player voice — calm under pressure, slightly condescending, "
            "with a seductive undertone. Slow, deliberate pacing. "
            "Sounds like someone who has rehearsed his excuses."
        ),
        seed=300,
    )

    # Step 6: Video B — Avocat speaks, using last frame as start
    audio_b_info = sf.info(str(audio_b))
    video_b = generate_ltx_video(
        image_path=last_frame,
        audio_path=audio_b,
        filename="avocat_repond",
        duration=audio_b_info.duration,
    )

    # Step 7: Concat A + B
    final = OUTPUT_DIR / "fraise_vs_avocat_dialogue.mp4"
    concat_videos(video_a, video_b, final)

    print(f"\n  ✅ CONCEPT 2 TERMINÉ : {final}")
    return final


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--concept", default="both", choices=["1", "2", "both"])
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    if args.concept in ("1", "both"):
        concept_1_agora()

    if args.concept in ("2", "both"):
        concept_2_dialogue()

    print("\n" + "=" * 70)
    print("  TOUS LES CONCEPTS TERMINÉS")
    print(f"  Résultats : {OUTPUT_DIR}")
    print("=" * 70)


if __name__ == "__main__":
    main()

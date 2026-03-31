#!/usr/bin/env python3
"""
generate_project.py — Génère un épisode complet d'un projet vidéo.

Pipeline : Flux 2 (image scène) → Qwen3 TTS (voix par personnage) →
           LTX-2.3 (vidéo relay-frame par réplique) → FFmpeg (concat)

Usage :
  source .venv_comfyui/bin/activate
  python generate_project.py --project fraise_vs_avocat --episode s01e01
  python generate_project.py --project bebe_animaux --episode s01e01 --skip-image
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8188"
PROJECTS_DIR = ROOT / "projects"
VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
TTS_QWEN_RAW = str(ROOT / "04_tts" / "tts_qwen_raw.py")


def queue_and_wait(prompt: dict, timeout: int = 1800) -> dict:
    resp = requests.post(f"{API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"Rejected: {json.dumps(data)[:500]}")
    pid = data["prompt_id"]
    print(f"      queued: {pid}")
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


def generate_scene_image(config: dict, output_path: Path) -> Path:
    """Generate the scene image with Flux 2."""
    if output_path.exists():
        print(f"    (cached) {output_path.name}")
        return output_path

    print(f"    Generating scene image...")
    prompt = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": "flux2_dev_fp8mixed.safetensors", "weight_dtype": "fp8_e4m3fn"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "mistral_3_small_flux2_fp8.safetensors", "type": "flux2"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {
            "text": config["image_prompt"], "clip": ["2", 0]}},
        "5": {"class_type": "EmptyFlux2LatentImage", "inputs": {
            "width": config.get("image_width", 1280),
            "height": config.get("image_height", 720),
            "batch_size": 1}},
        "6": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["4", 0], "negative": ["4", 0],
            "latent_image": ["5", 0], "seed": config.get("image_seed", 42),
            "steps": 28, "cfg": 3.5, "sampler_name": "euler",
            "scheduler": "simple", "denoise": 1.0}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {
            "images": ["7", 0],
            "filename_prefix": f"projects/{config['project_id']}/scene"}},
    }
    result = queue_and_wait(prompt)
    images = result.get("outputs", {}).get("8", {}).get("images", [])
    if images:
        src = ROOT / "comfyui" / "output" / images[0].get("subfolder", "") / images[0]["filename"]
        shutil.copy2(str(src), str(output_path))
        print(f"    → {output_path.name}")
    return output_path


def generate_tts(text: str, speaker_config: dict, output_path: Path) -> Path:
    """Generate TTS audio for a speaker line. Skips if file already exists."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path
    cmd = [
        VENV_QWEN, TTS_QWEN_RAW,
        "--text", text,
        "--instruct", speaker_config["instruct"],
        "--language", speaker_config.get("language", "French"),
        "--output", str(output_path),
        "--temperature", str(speaker_config.get("temperature", 1.0)),
        "--repetition-penalty", str(speaker_config.get("repetition_penalty", 1.05)),
        "--seed", str(speaker_config.get("seed", -1)),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"TTS failed: {result.stderr[-300:]}")
    return output_path


def generate_ltx_segment(image_path: Path, audio_path: Path,
                         ltx_prompt: str, config: dict,
                         output_path: Path) -> Path:
    """Generate one video segment with LTX-2.3."""
    comfyui_input = ROOT / "comfyui" / "input"
    img_name = f"proj_{output_path.stem}_img.png"
    audio_name = f"proj_{output_path.stem}_audio.wav"
    shutil.copy2(str(image_path), str(comfyui_input / img_name))
    shutil.copy2(str(audio_path), str(comfyui_input / audio_name))

    audio_info = sf.info(str(audio_path))

    sys.path.insert(0, str(ROOT / "comfyui"))
    from run_workflow import get_object_info, expand_workflow

    wf_path = ROOT / "comfyui" / "user" / "default" / "workflows" / "CC1_copy_and_present.json"
    with open(wf_path) as f:
        wf = json.load(f)
    object_info = get_object_info(API)
    prompt = expand_workflow(wf, object_info)

    for nid in ["366", "368", "367", "369"]:
        prompt.pop(nid, None)

    prompt["9990"] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
    prompt["9991"] = {"class_type": "LoadAudio", "inputs": {"audio": audio_name}}

    for nid, node in prompt.items():
        for inp_name, val in list(node["inputs"].items()):
            if isinstance(val, list):
                if str(val[0]) == "269":
                    node["inputs"][inp_name] = ["9990", val[1]]
                elif str(val[0]) == "369":
                    node["inputs"][inp_name] = ["9991", 0]
                elif str(val[0]) in ["366", "367", "368"]:
                    del node["inputs"][inp_name]

    if "331" in prompt:
        prompt["331"]["inputs"]["value"] = audio_info.duration
    if "330" in prompt:
        prompt["330"]["inputs"]["value"] = config.get("ltx_width", 1280)
    if "324" in prompt:
        prompt["324"]["inputs"]["value"] = config.get("ltx_height", 720)
    if "319" in prompt:
        prompt["319"]["inputs"]["value"] = ltx_prompt

    result = queue_and_wait(prompt, timeout=1800)

    video_dir = ROOT / "comfyui" / "output" / "video"
    videos = sorted(video_dir.glob("LTX_2.3_ia2v_*.mp4"),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    if videos:
        shutil.copy2(str(videos[0]), str(output_path))
    return output_path


def extract_last_frame(video_path: Path, output_path: Path) -> Path:
    subprocess.run([
        "ffmpeg", "-y", "-sseof", "-0.1", "-i", str(video_path),
        "-frames:v", "1", "-q:v", "2", str(output_path),
    ], capture_output=True)
    return output_path


def concat_segments(segment_paths: list, output_path: Path) -> Path:
    list_file = output_path.parent / "concat_list.txt"
    list_file.write_text("\n".join(f"file '{p}'" for p in segment_paths))
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(output_path),
    ], capture_output=True)
    list_file.unlink()
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate a project episode")
    parser.add_argument("--project", required=True, help="Project ID (folder name)")
    parser.add_argument("--episode", default="s01e01", help="Episode ID")
    parser.add_argument("--skip-image", action="store_true", help="Skip scene image generation")
    parser.add_argument("--start-from", type=int, default=0, help="Start from line N (0-based)")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / args.project
    config = json.loads((project_dir / "config.json").read_text(encoding="utf-8"))
    script = json.loads((project_dir / f"script_{args.episode}.json").read_text(encoding="utf-8"))
    segments_dir = project_dir / "segments" / args.episode
    segments_dir.mkdir(parents=True, exist_ok=True)
    output_dir = project_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    lines = script["lines"]
    speakers = config["speakers"]

    print("=" * 70)
    print(f"  Projet : {config['title']}")
    print(f"  Épisode : {script.get('title', args.episode)}")
    print(f"  Répliques : {len(lines)}")
    print(f"  Personnages : {', '.join(s['name'] for s in speakers.values())}")
    print("=" * 70)

    # Step 1: Pre-generate speaker images (one per speaker, not one scene)
    speaker_images = {}
    if not args.skip_image:
        for sid, sp in speakers.items():
            img_path = segments_dir / f"speaker_{sid}.png"
            if sp.get("image_prompt") and not img_path.exists():
                print(f"\n[IMAGE] {sp['name']}...")
                generate_scene_image(
                    {**config, "image_prompt": sp["image_prompt"],
                     "image_seed": sp.get("image_seed", config.get("image_seed", 42))},
                    img_path,
                )
            elif img_path.exists():
                print(f"[IMAGE] {sp['name']}: cached")
            speaker_images[sid] = img_path

        # Fallback: if no per-speaker images, use scene.png
        if not any(p.exists() for p in speaker_images.values()):
            scene_path = project_dir / "scene.png"
            if not scene_path.exists():
                print("\n[IMAGE] Génération scène globale...")
                generate_scene_image(config, scene_path)
            for sid in speakers:
                speaker_images[sid] = scene_path
    else:
        print("\n[IMAGE] (skip)")
        for sid in speakers:
            img = segments_dir / f"speaker_{sid}.png"
            if not img.exists():
                img = project_dir / "scene.png"
            speaker_images[sid] = img

    # Step 2: Generate each line (TTS + LTX)
    current_frame = None
    prev_speaker = None
    segment_paths = []
    ltx_prompt_fixed = config.get("ltx_prompt", config.get("ltx_prompt_prefix", ""))

    for i, line in enumerate(lines):
        if i < args.start_from:
            # Check if segment already exists
            seg_path = segments_dir / f"{i:03d}_{line['speaker']}.mp4"
            if seg_path.exists():
                segment_paths.append(seg_path)
                frame_path = segments_dir / f"{i:03d}_lastframe.png"
                if frame_path.exists():
                    current_frame = frame_path
            continue

        speaker_id = line["speaker"]
        speaker = speakers[speaker_id]
        text = line["text"]

        print(f"\n[{i+1}/{len(lines)}] {speaker['name']}: \"{text}\"")

        # TTS
        audio_path = segments_dir / f"{i:03d}_{speaker_id}.wav"
        print(f"    TTS...", end=" ", flush=True)
        generate_tts(text, speaker, audio_path)
        audio_info = sf.info(str(audio_path))
        print(f"({audio_info.duration:.1f}s)")

        # Determine input frame: new speaker image or relay-frame from previous
        if speaker_id != prev_speaker and speaker_id in speaker_images and speaker_images[speaker_id].exists():
            # New speaker → fresh image
            current_frame = speaker_images[speaker_id]
            print(f"    Image: {current_frame.name} (speaker change)")
        elif current_frame is None:
            # First segment, no relay frame yet
            current_frame = speaker_images.get(speaker_id, list(speaker_images.values())[0])
            print(f"    Image: {current_frame.name} (initial)")
        else:
            print(f"    Image: relay-frame (same speaker continues)")

        # LTX prompt — simple and fixed, no complex scene description
        ltx_prompt = ltx_prompt_fixed

        # LTX video
        seg_path = segments_dir / f"{i:03d}_{speaker_id}.mp4"
        print(f"    LTX ({config.get('ltx_width',1280)}×{config.get('ltx_height',720)})...")
        generate_ltx_segment(current_frame, audio_path, ltx_prompt, config, seg_path)
        segment_paths.append(seg_path)

        # Extract last frame for next segment
        frame_path = segments_dir / f"{i:03d}_lastframe.png"
        extract_last_frame(seg_path, frame_path)
        current_frame = frame_path

        # Save metadata incrementally
        meta = {"segments": []}
        meta_path = segments_dir / "metadata.json"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["segments"].append({
            "index": i,
            "speaker": speaker_id,
            "speaker_name": speaker["name"],
            "text": text,
            "tts_instruct": speaker.get("instruct", ""),
            "tts_seed": speaker.get("seed", -1),
            "ltx_prompt": ltx_prompt,
            "duration_s": round(audio_info.duration, 1),
        })
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

        prev_speaker = speaker_id
        print(f"    ✓ segment {i:03d} done")

    # Step 3: Concat all segments
    if segment_paths:
        final_path = output_dir / f"{args.episode}_final.mp4"
        print(f"\n[CONCAT] {len(segment_paths)} segments → {final_path.name}")
        concat_segments(segment_paths, final_path)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(final_path)],
            capture_output=True, text=True,
        )
        duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

        print(f"\n{'=' * 70}")
        print(f"  ✅ ÉPISODE TERMINÉ")
        print(f"  Fichier : {final_path}")
        print(f"  Durée : {duration:.1f}s")
        print(f"  Segments : {len(segment_paths)}")
        print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

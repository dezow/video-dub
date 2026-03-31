#!/usr/bin/env python3
"""
generate_linkedin.py — Génère une vidéo "talking selfie" LinkedIn.

Pipeline : XTTS2 (clonage vocal) → LTX-2.3 (animation lip-sync) → FFmpeg (concat)

Usage :
  bash launch_comfyui.sh  # d'abord lancer ComfyUI
  source .venv_comfyui/bin/activate
  python generate_linkedin.py --project julien_song
  python generate_linkedin.py --project julien_song --skip-tts  # relance LTX seulement
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.ffmpeg_utils import extract_last_frame, concat_segments
from shared.workflow_builder import LTXWorkflowBuilder

PROJECTS_DIR = ROOT / "projects" / "linkedin_talking_selfie"


def generate_tts_xtts2(client: ComfyUIClient, text: str,
                       reference_voice: str, output_path: Path,
                       language: str = "fr", speed: float = 1.15) -> Path:
    """Generate TTS via ComfyUI XTTS2 node (voice cloning)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path

    prompt = {
        "1": {
            "class_type": "PipelineTTSXTTS2",
            "inputs": {
                "text": text,
                "reference_voice": reference_voice,
                "language": language,
                "speed": speed,
                "max_chars_per_chunk": 250,
            },
        },
        "2": {
            "class_type": "SaveAudio",
            "inputs": {
                "audio": ["1", 0],
                "filename_prefix": f"linkedin_tts",
            },
        },
    }

    result = client.queue(prompt)
    client.extract_audio(result, "2", output_path, filename_prefix="linkedin_tts")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate LinkedIn talking selfie")
    parser.add_argument("--project", required=True, help="Project subfolder name")
    parser.add_argument("--skip-tts", action="store_true", help="Skip TTS, use cached WAVs")
    parser.add_argument("--start-from", type=int, default=0, help="Start from segment N")
    parser.add_argument("--speed", type=float, default=1.15, help="TTS speed (1.0=normal, 1.15=slightly faster)")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / "segments" / args.project
    script_path = PROJECTS_DIR / f"script_{args.project}.json"
    output_dir = PROJECTS_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    script = json.loads(script_path.read_text(encoding="utf-8"))
    segments = script["segments"]

    # Find selfie image: prefer LTX-ready, then original PNG, then JPEG
    selfie = project_dir / "selfie_ltx.png"
    if not selfie.exists():
        selfie = project_dir / "selfie.png"
    if not selfie.exists():
        selfie = project_dir / "selfie.jpeg"
    if not selfie.exists():
        raise FileNotFoundError(f"No selfie image found in {project_dir}")

    voice_ref = project_dir / "voice_reference.wav"
    if not voice_ref.exists():
        raise FileNotFoundError(f"No voice reference found: {voice_ref}")

    client = ComfyUIClient()
    if not client.is_running():
        print("ERROR: ComfyUI is not running. Start it with: bash launch_comfyui.sh")
        sys.exit(1)

    # Get dimensions from image (use original aspect ratio)
    from PIL import Image as PILImage
    with PILImage.open(selfie) as img:
        w, h = img.size
    # Ensure div-by-8 for LTX
    w = (w // 8) * 8
    h = (h // 8) * 8
    ltx_prompt = script.get("ltx_prompt", (
        "A man speaks directly to camera with authentic emotion. "
        "His mouth opens and closes as he talks, visible lip movements "
        "synchronized with speech. Thoughtful expressions, slight head nods. "
        "Static camera, very slow subtle zoom in. No lateral movement."
    ))

    print("=" * 70)
    print(f"  LinkedIn Talking Selfie: {script.get('author', args.project)}")
    print(f"  Segments: {len(segments)}")
    print(f"  Selfie: {selfie.name}")
    print(f"  Voice ref: {voice_ref.name}")
    print("=" * 70)

    # ── Step 1: Generate all TTS segments (XTTS2 voice cloning) ────────
    print("\n[PHASE 1] TTS — Clonage vocal XTTS2")
    tts_paths = []
    for i, seg in enumerate(segments):
        audio_path = project_dir / f"tts_{i:03d}.wav"
        text = seg["text"]

        if args.skip_tts and audio_path.exists():
            info = sf.info(str(audio_path))
            print(f"  [{i+1}/{len(segments)}] cached ({info.duration:.1f}s): {text[:50]}...")
        else:
            print(f"  [{i+1}/{len(segments)}] generating: {text[:50]}...")
            client.free_memory()
            generate_tts_xtts2(client, text, str(voice_ref), audio_path, speed=args.speed)
            info = sf.info(str(audio_path))
            print(f"    → {info.duration:.1f}s")

        tts_paths.append(audio_path)

    # Free XTTS2 VRAM before LTX
    client.free_memory()

    # ── Step 2: Generate LTX video segments (relay-frame) ──────────────
    print(f"\n[PHASE 2] LTX — Animation lip-sync ({w}×{h})")
    current_frame = selfie
    segment_videos = []
    metadata = {"segments": []}

    for i, seg in enumerate(segments):
        if i < args.start_from:
            seg_path = project_dir / f"seg_{i:03d}.mp4"
            if seg_path.exists():
                segment_videos.append(seg_path)
                frame = project_dir / f"seg_{i:03d}_lastframe.png"
                if frame.exists():
                    current_frame = frame
            continue

        audio_path = tts_paths[i]
        audio_info = sf.info(str(audio_path))
        seg_path = project_dir / f"seg_{i:03d}.mp4"

        print(f"\n  [{i+1}/{len(segments)}] \"{seg['text'][:50]}...\"")
        print(f"    Audio: {audio_info.duration:.1f}s, Image: {current_frame.name}")

        client.free_memory()

        img_name = client.copy_to_input(current_frame, f"linkedin_{i:03d}_img.png")
        aud_name = client.copy_to_input(audio_path, f"linkedin_{i:03d}_aud.wav")

        builder = LTXWorkflowBuilder()
        prompt = (builder
            .set_image(img_name)
            .set_audio(aud_name)
            .set_dimensions(w, h)
            .set_duration(audio_info.duration)
            .set_prompt(ltx_prompt)
            .build())

        print(f"    LTX ({w}×{h}, {audio_info.duration:.1f}s)...")
        result = client.queue(prompt, timeout=600)
        client.extract_latest_video(seg_path)
        segment_videos.append(seg_path)

        # Relay frame
        frame_path = project_dir / f"seg_{i:03d}_lastframe.png"
        extract_last_frame(seg_path, frame_path)
        current_frame = frame_path

        metadata["segments"].append({
            "index": i, "text": seg["text"],
            "emotion": seg.get("emotion", ""),
            "duration_s": round(audio_info.duration, 1),
        })
        (project_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")

        print(f"    ✓ segment {i:03d} done")

    # ── Step 3: Concat ──────────────────────────────────────────────────
    if segment_videos:
        final_path = output_dir / f"{args.project}_final.mp4"
        print(f"\n[CONCAT] {len(segment_videos)} segments → {final_path.name}")
        concat_segments(segment_videos, final_path)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(final_path)],
            capture_output=True, text=True,
        )
        duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

        print(f"\n{'=' * 70}")
        print(f"  VIDÉO TERMINÉE")
        print(f"  Fichier : {final_path}")
        print(f"  Durée : {duration:.1f}s")
        print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

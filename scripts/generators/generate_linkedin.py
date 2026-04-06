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

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient
from shared.ffmpeg_utils import extract_last_frame, concat_segments, pad_audio_start
from shared.workflow_builder import LTXWorkflowBuilder

PROJECTS_DIR = ROOT / "projects" / "linkedin_talking_selfie"
VENV_QWEN = ROOT / ".venv_qwen_tts" / "bin" / "python"
TTS_QWEN_CLONE = ROOT / "04_tts" / "tts_qwen_clone.py"


def generate_tts_qwen3_clone(text: str, reference_voice: str,
                             output_path: Path, language: str = "French",
                             temperature: float = 0.9, seed: int = 42) -> Path:
    """Generate TTS via Qwen3 Base voice clone (subprocess, x-vector mode)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path

    cmd = [
        str(VENV_QWEN), str(TTS_QWEN_CLONE),
        "--text", text,
        "--ref-audio", reference_voice,
        "--language", language,
        "--output", str(output_path),
        "--temperature", str(temperature),
        "--repetition-penalty", "1.05",
        "--seed", str(seed),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"Qwen3 Clone failed: {result.stderr[-500:] if result.stderr else 'unknown'}")
    return output_path


def generate_tts_xtts2(client: ComfyUIClient, text: str,
                       reference_voice: str, output_path: Path,
                       language: str = "fr", speed: float = 1.15) -> Path:
    """Generate TTS via ComfyUI XTTS2 node (voice cloning). Legacy fallback."""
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


def stop_comfyui():
    """Stop ComfyUI to free VRAM for Qwen3 subprocess."""
    import signal, os as _os, time
    try:
        result = subprocess.run(["pgrep", "-f", "comfyui/main.py"],
                                capture_output=True, text=True)
        for pid in result.stdout.strip().split("\n"):
            if pid:
                _os.kill(int(pid), signal.SIGTERM)
        time.sleep(3)
    except Exception:
        pass


def ensure_comfyui():
    """Start ComfyUI if not running."""
    import time
    client = ComfyUIClient()
    if client.is_running():
        return
    print("  [ComfyUI] Starting...")
    subprocess.Popen(
        ["python", "comfyui/main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--extra-model-paths-config", "comfyui/extra_model_paths.yaml"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        cwd=str(ROOT),
    )
    for _ in range(60):
        time.sleep(2)
        if client.is_running():
            print("  [ComfyUI] Ready")
            return
    raise RuntimeError("ComfyUI failed to start")


def main():
    parser = argparse.ArgumentParser(description="Generate LinkedIn talking selfie")
    parser.add_argument("--project", required=True, help="Project subfolder name")
    parser.add_argument("--skip-tts", action="store_true", help="Skip TTS, use cached audio")
    parser.add_argument("--skip-ltx", action="store_true", help="Skip LTX, use cached video")
    parser.add_argument("--audio-pad", type=float, default=1.0, help="Seconds of silence prepended (LTX warm-up)")
    parser.add_argument("--tts-backend", choices=["qwen3", "xtts2"], default="qwen3",
                        help="TTS backend: qwen3 (voice clone, best FR) or xtts2 (legacy)")
    parser.add_argument("--speed", type=float, default=1.15, help="XTTS2 speed (ignored for qwen3)")
    parser.add_argument("--subtitles", action="store_true", help="Add subtitles to final video")
    parser.add_argument("--subtitle-style", default="hormozi", help="Subtitle style (hormozi, tiktok, youtube, minimal)")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / "segments" / args.project
    script_path = PROJECTS_DIR / f"script_{args.project}.json"
    output_dir = PROJECTS_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    registry = AssetRegistry("linkedin_talking_selfie")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    segments = script["segments"]

    # Find selfie image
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

    # Get dimensions from image
    from PIL import Image as PILImage
    with PILImage.open(selfie) as img:
        w, h = img.size
    w = (w // 8) * 8
    h = (h // 8) * 8

    ltx_prompt = script.get("ltx_prompt", (
        "The man is talking, giving a speech to camera. His mouth opens wide and "
        "closes rhythmically as he pronounces words, jaw moving up and down, lips "
        "forming syllables. His facial expression shifts between serious and warm. "
        "Slight head nods when emphasizing points. Minimal body movement, focused "
        "on face and mouth. Static camera, no movement, no zoom, no lateral motion."
    ))

    print("=" * 70)
    print(f"  LinkedIn Talking Selfie: {script.get('author', args.project)}")
    print(f"  Segments: {len(segments)}, TTS: {args.tts_backend}, Image: {w}x{h}")
    print(f"  Selfie: {selfie.name}, Voice ref: {voice_ref.name}")
    print("=" * 70)

    # ── Step 1: Generate TTS (full text, 1 pass) ──────────────────────
    full_text = " ".join(seg["text"] for seg in segments)
    tts_path = project_dir / f"tts_{args.tts_backend}_full.wav"

    if not args.skip_tts:
        if tts_path.exists() and tts_path.stat().st_size > 100:
            info = sf.info(str(tts_path))
            print(f"\n[PHASE 1] TTS cached ({info.duration:.1f}s)")
        else:
            if args.tts_backend == "qwen3":
                print(f"\n[PHASE 1] TTS — Qwen3 Clone (x-vector)")
                stop_comfyui()  # Free VRAM for Qwen3
                generate_tts_qwen3_clone(full_text, str(voice_ref), tts_path)
            else:
                print(f"\n[PHASE 1] TTS — XTTS2 Clone")
                client = ComfyUIClient()
                if not client.is_running():
                    ensure_comfyui()
                generate_tts_xtts2(client, full_text, str(voice_ref), tts_path, speed=args.speed)

            info = sf.info(str(tts_path))
            print(f"  → {info.duration:.1f}s")
            registry.register_asset(
                file_path=str(tts_path.relative_to(PROJECTS_DIR)),
                asset_type="tts",
                model="qwen3_clone" if args.tts_backend == "qwen3" else "xtts2",
                prompt=full_text,
                seed=42 if args.tts_backend == "qwen3" else -1,
                params={
                    "temperature": 0.9 if args.tts_backend == "qwen3" else 0.0,
                    "speed": args.speed if args.tts_backend == "xtts2" else 0.0,
                    "ref_audio": str(voice_ref.name),
                    "duration": info.duration,
                },
                sources=[str(voice_ref.name)],
            )
    else:
        print(f"\n[PHASE 1] TTS skipped")

    # Pad audio
    import numpy as np
    padded_path = project_dir / f"tts_{args.tts_backend}_full_padded.wav"
    if not padded_path.exists() or padded_path.stat().st_size < 100:
        pad_audio_start(tts_path, padded_path, pad_seconds=args.audio_pad)
    audio_info = sf.info(str(padded_path))
    print(f"  Padded: {audio_info.duration:.1f}s ({args.audio_pad}s silence + audio)")
    registry.register_asset(
        file_path=str(padded_path.relative_to(PROJECTS_DIR)),
        asset_type="padded_audio",
        model="ffmpeg",
        params={"pad_seconds": args.audio_pad, "duration": audio_info.duration},
        sources=[str(tts_path.relative_to(PROJECTS_DIR))],
    )

    # ── Step 2: Generate LTX video (1 pass) ───────────────────────────
    video_path = output_dir / f"{args.project}_{args.tts_backend}.mp4"

    if not args.skip_ltx:
        ensure_comfyui()
        client = ComfyUIClient()
        client.free_memory()

        print(f"\n[PHASE 2] LTX — 1-pass ({w}x{h}, {audio_info.duration:.1f}s, 30fps)")

        img_name = client.copy_to_input(selfie, f"linkedin_img.png")
        aud_name = client.copy_to_input(padded_path, f"linkedin_aud.wav")

        builder = LTXWorkflowBuilder()
        prompt = (builder
            .set_image(img_name)
            .set_audio(aud_name)
            .set_dimensions(w, h)
            .set_duration(audio_info.duration)
            .set_prompt(ltx_prompt)
            .set_fps(30)
            .build())

        result = client.queue(prompt, timeout=1800)
        client.extract_latest_video(video_path)
        print(f"  → {video_path.name} ({video_path.stat().st_size / 1e6:.1f} MB)")
        registry.register_asset(
            file_path=str(video_path.relative_to(PROJECTS_DIR)),
            asset_type="ltx_video",
            model="ltx_2.3_fp8",
            prompt=ltx_prompt,
            params={
                "width": w, "height": h, "fps": 30,
                "duration": audio_info.duration,
                "file_size_mb": round(video_path.stat().st_size / 1e6, 1),
            },
            sources=[selfie.name, str(padded_path.relative_to(PROJECTS_DIR))],
        )
    else:
        print(f"\n[PHASE 2] LTX skipped")

    # ── Step 3: Subtitles (optional) ─────────────────────────────────
    subs_path = None
    if not args.subtitles:
        print(f"\n[PHASE 3] Sous-titres: skipped (use --subtitles to enable)")
    else:
        print(f"\n[PHASE 3] Sous-titres ({args.subtitle_style})")
        sys.path.insert(0, str(ROOT / "05_aligner"))
        try:
            from aligner import align

            transcript = [{"text": full_text, "start": args.audio_pad, "end": audio_info.duration, "words": []}]
            transcript_path = project_dir / "transcript_for_subs.json"
            transcript_path.write_text(json.dumps(transcript, indent=2, ensure_ascii=False), encoding="utf-8")

            align_result = align(
                audio_path=str(padded_path),
                text_path=str(transcript_path),
                job_id=args.project,
                language="fr",
                subtitle_style=args.subtitle_style,
            )
            print(f"  → {align_result.subtitles_ass}")
            subs_path = Path(align_result.subtitles_ass)
        except Exception as e:
            print(f"  Subtitles failed: {e}")

    # ── Step 4: Burn subtitles into video ─────────────────────────────
    if subs_path and subs_path.exists() and video_path.exists():
        final_path = output_dir / f"{args.project}_final.mp4"
        print(f"\n[PHASE 4] Burn subtitles → {final_path.name}")
        subprocess.run([
            "ffmpeg", "-y", "-i", str(video_path),
            "-vf", f"subtitles={subs_path}",
            "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "aac",
            str(final_path),
        ], capture_output=True)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(final_path)],
            capture_output=True, text=True,
        )
        duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0
        print(f"  → {final_path.name} ({duration:.1f}s)")
        registry.register_asset(
            file_path=str(final_path.relative_to(PROJECTS_DIR)),
            asset_type="final_video",
            model="ffmpeg",
            params={
                "subtitle_style": args.subtitle_style,
                "duration": duration,
            },
            sources=[
                str(video_path.relative_to(PROJECTS_DIR)),
                str(subs_path.relative_to(PROJECTS_DIR)) if subs_path else "",
            ],
        )
    else:
        final_path = video_path

    # ── Done ──────────────────────────────────────────────────────────
    print(f"\n{'=' * 70}")
    print(f"  VIDÉO TERMINÉE")
    print(f"  Fichier : {final_path}")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

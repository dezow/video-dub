#!/usr/bin/env python3
"""
deep_video_analysis.py — Analyse profonde de vidéo pour storyboard reproductible.

Pipeline :
  1. Download vidéo (yt-dlp)
  2. Extract frames (OpenCV, every N seconds)
  3. ASR dialogue (Whisper large-v3, word timestamps)
  4. Describe frames (Ollama vision model)
  5. Merge dialogue + descriptions → storyboard JSON
  6. Export HTML preview via storyboard_viewer.py

Usage :
  source .venv_comfyui/bin/activate
  python deep_video_analysis.py \\
    --url "https://www.youtube.com/watch?v=mRPNgawWJTA" \\
    --output projects/tentafruits_analysis \\
    --frame-interval 2.0 \\
    --vision-model gemma3:12b

Pré-requis :
  - Ollama running avec un modèle vision (ollama serve + ollama pull gemma3:12b)
  - .venv_comfyui activé (pour Whisper ASR)
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.frame_extractor import extract_frames_dialogue, extract_frames_timed, get_video_duration


def step_1_download(url: str, output_dir: Path) -> Path:
    """Download video via yt-dlp."""
    video_path = output_dir / "source.mp4"
    if video_path.exists():
        print(f"[1/5] Download: cached ({video_path.name})")
        return video_path

    print(f"[1/5] Downloading: {url}")
    output_dir.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            "yt-dlp",
            "-f",
            "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--merge-output-format",
            "mp4",
            "-o",
            str(video_path),
            url,
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {result.stderr[-500:]}")
    print(f"    → {video_path.name}")
    return video_path


def step_2_extract_frames(
    video_path: Path,
    output_dir: Path,
    interval_s: float = 15.0,
    frame_mode: str = "time",
    transcript: list = None,
) -> list:
    """Extract frames. mode=time (every Ns) or mode=dialogue (1 per ASR segment)."""
    frames_dir = output_dir / "frames"
    frames_cache = output_dir / "frames_index.json"

    if frames_cache.exists():
        frames = json.loads(frames_cache.read_text(encoding="utf-8"))
        print(f"[2/5] Frames: cached ({len(frames)} frames)")
        return frames

    if frame_mode == "dialogue" and transcript:
        print(f"[2/5] Extracting frames (dialogue-based, {len(transcript)} segments)...")
        frames = extract_frames_dialogue(str(video_path), str(frames_dir), transcript)
    else:
        print(f"[2/5] Extracting frames (every {interval_s}s)...")
        frames = extract_frames_timed(str(video_path), str(frames_dir), interval_s=interval_s)

    frames_cache.write_text(json.dumps(frames, indent=2), encoding="utf-8")
    return frames


def step_3_asr(video_path: Path, output_dir: Path, language: str = "fr") -> list:
    """Transcribe audio with Whisper."""
    transcript_path = output_dir / "transcript.json"

    if transcript_path.exists():
        segments = json.loads(transcript_path.read_text(encoding="utf-8"))
        print(f"[3/5] ASR: cached ({len(segments)} segments)")
        return segments

    print("[3/5] ASR (Whisper large-v3)...")

    # Extract audio first
    audio_path = output_dir / "audio.wav"
    if not audio_path.exists():
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(video_path),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "24000",
                "-sample_fmt",
                "s16",
                str(audio_path),
            ],
            capture_output=True,
        )

    # Use our ASR brick directly
    sys.path.insert(0, str(ROOT / "02_asr"))
    os.environ.setdefault("HF_HOME", str(ROOT / "workspace" / ".cache" / "huggingface"))

    from asr import transcribe

    result = transcribe(
        audio_path=str(audio_path),
        job_id="analysis",
        language=language,
    )

    # Read segments from the output file
    segments = json.loads(Path(result.transcript_path).read_text(encoding="utf-8"))

    # Save to our output dir
    transcript_path.write_text(json.dumps(segments, indent=2, ensure_ascii=False), encoding="utf-8")

    # Free Whisper VRAM
    import gc

    import torch

    try:
        import asr as _asr

        if _asr._model is not None:
            if hasattr(_asr._model, "model") and hasattr(_asr._model.model, "unload_model"):
                _asr._model.model.unload_model()
            del _asr._model
            _asr._model = None
            gc.collect()
            torch.cuda.empty_cache()
    except Exception:
        pass

    print(f"    → {len(segments)} segments")
    return segments


def step_4_describe_frames(
    frames: list, output_dir: Path, vision_model: str = "gemma3:12b"
) -> list:
    """Describe each frame using Ollama vision model."""
    descriptions_path = output_dir / "descriptions.json"

    print(f"[4/5] Describing {len(frames)} frames ({vision_model})...")
    from shared.vision_describer import describe_frames_batch

    results = describe_frames_batch(
        frames,
        model=vision_model,
        results_path=str(descriptions_path),
    )
    return results


def step_5_merge_storyboard(
    frames_described: list,
    transcript: list,
    output_dir: Path,
    source_url: str = "",
    video_duration: float = 0,
) -> dict:
    """Merge frame descriptions with ASR transcript into storyboard."""
    print("[5/5] Building storyboard...")

    storyboard = {
        "source": source_url,
        "duration": video_duration,
        "segments": [],
    }

    # For each ASR segment, find the closest frame
    for seg_idx, seg in enumerate(transcript):
        seg_start = seg.get("start", 0)
        seg_end = seg.get("end", seg_start + 1)
        seg_mid = (seg_start + seg_end) / 2

        # Find closest frame by timestamp
        closest_frame = None
        min_dist = float("inf")
        for frame in frames_described:
            dist = abs(frame["timestamp"] - seg_mid)
            if dist < min_dist:
                min_dist = dist
                closest_frame = frame

        segment = {
            "index": seg_idx,
            "start": seg_start,
            "end": seg_end,
            "dialogue": seg.get("text", ""),
            "words": seg.get("words", []),
            "frame_path": closest_frame["path"] if closest_frame else "",
            "frame_timestamp": closest_frame["timestamp"] if closest_frame else 0,
            "scene_description": closest_frame.get("description", "") if closest_frame else "",
            "reconstruction_prompt": closest_frame.get("reconstruction_prompt", "")
            if closest_frame
            else "",
        }
        storyboard["segments"].append(segment)

    # Save
    storyboard_path = output_dir / "storyboard.json"
    storyboard_path.write_text(
        json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"    → {storyboard_path} ({len(storyboard['segments'])} segments)")

    return storyboard


def main():
    parser = argparse.ArgumentParser(description="Deep video analysis → storyboard")
    parser.add_argument("--url", default="", help="YouTube URL")
    parser.add_argument("--video", default="", help="Local video path (alternative to --url)")
    parser.add_argument("--output", required=True, help="Output directory")
    parser.add_argument(
        "--frame-interval", type=float, default=15.0, help="Seconds between frames (time mode)"
    )
    parser.add_argument(
        "--frame-mode",
        default="time",
        choices=["time", "dialogue"],
        help="time=every Ns, dialogue=1 frame per ASR segment",
    )
    parser.add_argument("--language", default="fr", help="Audio language for ASR")
    parser.add_argument("--vision-model", default="gemma3:12b", help="Ollama vision model")
    parser.add_argument("--skip-asr", action="store_true", help="Skip ASR step")
    parser.add_argument("--skip-vision", action="store_true", help="Skip frame description")
    parser.add_argument(
        "--max-duration",
        type=float,
        default=0,
        help="Limit analysis to first N seconds (0=full video)",
    )
    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 60)
    print("  Deep Video Analysis")
    print(f"  Source: {args.url or args.video}")
    print(f"  Output: {output_dir}")
    print("=" * 60)

    # Step 1: Download
    if args.url:
        video_path = step_1_download(args.url, output_dir)
    elif args.video:
        video_path = Path(args.video)
        if not video_path.exists():
            raise FileNotFoundError(f"Video not found: {video_path}")
        print(f"[1/5] Using local video: {video_path}")
    else:
        raise ValueError("Provide --url or --video")

    duration = get_video_duration(str(video_path))
    print(f"    Duration: {duration:.1f}s")

    # Step 3: ASR (before frames if dialogue mode needs it)
    if not args.skip_asr:
        transcript = step_3_asr(video_path, output_dir, language=args.language)
    else:
        transcript_path = output_dir / "transcript.json"
        if transcript_path.exists():
            transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
            print(f"[3/5] ASR: loaded ({len(transcript)} segments)")
        else:
            transcript = []
            print("[3/5] ASR: skipped (no transcript)")

    # Filter to --max-duration if specified
    if args.max_duration > 0 and transcript:
        full_count = len(transcript)
        transcript = [s for s in transcript if s.get("start", 0) < args.max_duration]
        duration = min(duration, args.max_duration)
        print(
            f"    Filtered to first {args.max_duration:.0f}s: {len(transcript)}/{full_count} segments"
        )

    # Step 2: Extract frames (after ASR if dialogue mode)
    frames = step_2_extract_frames(
        video_path,
        output_dir,
        interval_s=args.frame_interval,
        frame_mode=args.frame_mode,
        transcript=transcript if args.frame_mode == "dialogue" else None,
    )

    # Step 4: Describe frames
    if not args.skip_vision:
        frames_described = step_4_describe_frames(
            frames, output_dir, vision_model=args.vision_model
        )
    else:
        frames_described = frames
        print("[4/5] Vision: skipped")

    # Step 5: Merge storyboard
    storyboard = step_5_merge_storyboard(
        frames_described,
        transcript,
        output_dir,
        source_url=args.url,
        video_duration=duration,
    )

    print(f"\n{'=' * 60}")
    print("  ANALYSE TERMINÉE")
    print(f"  Storyboard: {output_dir / 'storyboard.json'}")
    print(f"  Segments: {len(storyboard['segments'])}")
    print(f"  Frames: {len(frames)}")
    print(
        f"  Visualiser: python storyboard_viewer.py --storyboard {output_dir / 'storyboard.json'}"
    )
    print(f"{'=' * 60}")


if __name__ == "__main__":
    main()

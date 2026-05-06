"""
shared/frame_extractor.py
─────────────────────────
Extraction de frames depuis une vidéo.

Deux modes :
  - time-based : 1 frame tous les N secondes (défaut 15s)
  - dialogue-based : 1 frame au milieu de chaque segment ASR

Usage :
  from shared.frame_extractor import extract_frames_timed, extract_frames_dialogue
"""

import subprocess
from pathlib import Path


def extract_frames_timed(
    video_path: str,
    output_dir: str,
    interval_s: float = 15.0,
    max_frames: int = 500,
) -> list[dict]:
    """Extract frames at regular time intervals using FFmpeg."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Use FFmpeg (handles AV1 and all codecs, unlike OpenCV)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            video_path,
            "-vf",
            f"fps=1/{interval_s}",
            "-q:v",
            "2",
            str(output_dir / "frame_%04d.png"),
        ],
        capture_output=True,
    )

    frames = []
    for f in sorted(output_dir.glob("frame_*.png")):
        idx = int(f.stem.split("_")[1]) - 1  # FFmpeg starts at 1
        if idx >= max_frames:
            break
        frames.append(
            {
                "index": idx,
                "timestamp": round(idx * interval_s, 2),
                "path": str(f),
            }
        )

    print(f"[frame-extractor] {len(frames)} frames (every {interval_s}s)")
    return frames


def extract_frames_dialogue(
    video_path: str,
    output_dir: str,
    transcript: list[dict],
) -> list[dict]:
    """Extract 1 frame per ASR segment (at midpoint of each segment)."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect midpoint timestamps
    timestamps = []
    for seg in transcript:
        start = seg.get("start", 0)
        end = seg.get("end", start + 1)
        mid = (start + end) / 2
        timestamps.append(mid)

    return extract_frames_at_timestamps(video_path, str(output_dir), timestamps)


def extract_frames_at_timestamps(
    video_path: str,
    output_dir: str,
    timestamps: list[float],
) -> list[dict]:
    """Extract frames at specific timestamps using FFmpeg."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    frames = []
    for i, ts in enumerate(timestamps):
        output_path = output_dir / f"frame_{i:04d}.png"
        if output_path.exists():
            frames.append({"index": i, "timestamp": round(ts, 2), "path": str(output_path)})
            continue

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.2f}",
                "-i",
                video_path,
                "-frames:v",
                "1",
                "-q:v",
                "2",
                str(output_path),
            ],
            capture_output=True,
        )

        if output_path.exists():
            frames.append({"index": i, "timestamp": round(ts, 2), "path": str(output_path)})

    print(f"[frame-extractor] {len(frames)} frames at dialogue midpoints")
    return frames


def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds via ffprobe."""
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip()) if result.returncode == 0 else 0.0

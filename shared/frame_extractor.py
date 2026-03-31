"""
shared/frame_extractor.py
─────────────────────────
Extraction de frames depuis une vidéo à intervalles réguliers.

Usage :
  from shared.frame_extractor import extract_frames
  frames = extract_frames("video.mp4", output_dir="frames/", interval_s=2.0)
"""
import subprocess
from pathlib import Path

import cv2


def extract_frames(
    video_path: str,
    output_dir: str,
    interval_s: float = 2.0,
    max_frames: int = 500,
) -> list[dict]:
    """
    Extract frames from a video at regular intervals.

    Returns list of {"index": int, "timestamp": float, "path": str}
    """
    video_path = str(Path(video_path).resolve())
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total_frames / fps
    frame_interval = int(fps * interval_s)

    print(f"[frame-extractor] {duration:.1f}s, {fps:.0f}fps, extracting every {interval_s}s")

    frames = []
    frame_idx = 0
    extracted = 0

    while cap.isOpened() and extracted < max_frames:
        ret, frame = cap.read()
        if not ret:
            break

        if frame_idx % frame_interval == 0:
            timestamp = frame_idx / fps
            filename = f"frame_{extracted:04d}.png"
            filepath = output_dir / filename
            cv2.imwrite(str(filepath), frame)
            frames.append({
                "index": extracted,
                "timestamp": round(timestamp, 2),
                "path": str(filepath),
            })
            extracted += 1

        frame_idx += 1

    cap.release()
    print(f"[frame-extractor] {extracted} frames extracted")
    return frames


def get_video_duration(video_path: str) -> float:
    """Get video duration in seconds via ffprobe."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", video_path],
        capture_output=True, text=True,
    )
    return float(result.stdout.strip()) if result.returncode == 0 else 0.0


def extract_frames_ffmpeg(
    video_path: str,
    output_dir: str,
    interval_s: float = 2.0,
) -> list[dict]:
    """Extract frames using FFmpeg (handles AV1 and other codecs OpenCV can't)."""
    import subprocess
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        ["ffmpeg", "-i", video_path, "-vf", f"fps=1/{interval_s}",
         "-q:v", "2", str(output_dir / "frame_%04d.png")],
        capture_output=True, text=True,
    )

    frames = []
    for f in sorted(output_dir.glob("frame_*.png")):
        idx = int(f.stem.split("_")[1]) - 1
        frames.append({"index": idx, "timestamp": round(idx * interval_s, 2), "path": str(f)})

    print(f"[frame-extractor] {len(frames)} frames extracted (FFmpeg)")
    return frames

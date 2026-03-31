"""
shared/ffmpeg_utils.py
──────────────────────
FFmpeg utility functions used across generation scripts.

Provides:
  - extract_last_frame: grab the last frame of a video as PNG
  - concat_segments: concatenate a list of video segments
"""
import subprocess
from pathlib import Path


def extract_last_frame(video_path: Path, output_path: Path) -> Path:
    """Extract the last frame of a video as a PNG image."""
    subprocess.run([
        "ffmpeg", "-y", "-sseof", "-0.1", "-i", str(video_path),
        "-frames:v", "1", "-q:v", "2", str(output_path),
    ], capture_output=True)
    return output_path


def concat_segments(segment_paths: list, output_path: Path) -> Path:
    """Concatenate a list of video files using FFmpeg concat demuxer."""
    list_file = output_path.parent / "concat_list.txt"
    list_file.write_text("\n".join(f"file '{p}'" for p in segment_paths))
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(output_path),
    ], capture_output=True)
    list_file.unlink()
    return output_path

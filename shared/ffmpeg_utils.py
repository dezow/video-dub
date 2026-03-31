"""
shared/ffmpeg_utils.py
──────────────────────
FFmpeg utility functions used across generation scripts.

Provides:
  - extract_last_frame: grab the last frame of a video as PNG
  - concat_segments: concatenate a list of video segments
  - pad_audio_start: prepend silence to an audio file
"""
import subprocess
from pathlib import Path


def _run_ffmpeg(cmd: list) -> subprocess.CompletedProcess:
    """Run an FFmpeg command and raise on failure."""
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed (exit {result.returncode}): {result.stderr[-500:]}")
    return result


def extract_last_frame(video_path: Path, output_path: Path) -> Path:
    """Extract the last frame of a video as a PNG image."""
    _run_ffmpeg([
        "ffmpeg", "-y", "-sseof", "-0.1", "-i", str(video_path),
        "-frames:v", "1", "-q:v", "2", str(output_path),
    ])
    return output_path


def pad_audio_start(audio_path: Path, output_path: Path,
                    pad_seconds: float = 1.0) -> Path:
    """Prepend silence to an audio file. LTX needs ~1s to warm up the image."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path
    _run_ffmpeg([
        "ffmpeg", "-y",
        "-i", str(audio_path),
        "-af", f"adelay={int(pad_seconds * 1000)}|{int(pad_seconds * 1000)}",
        str(output_path),
    ])
    return output_path


def concat_segments(segment_paths: list, output_path: Path) -> Path:
    """Concatenate a list of video files using FFmpeg concat demuxer."""
    list_file = output_path.parent / "concat_list.txt"
    list_file.write_text("\n".join(f"file '{p}'" for p in segment_paths))
    _run_ffmpeg([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(output_path),
    ])
    list_file.unlink()
    return output_path

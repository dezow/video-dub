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


def replace_audio(video_path: Path, audio_path: Path, output_path: Path) -> Path:
    """Replace audio track of a video with a WAV file. Keeps video codec intact.
    Uses -shortest to match the shorter of the two — prevents desync."""
    _run_ffmpeg([
        "ffmpeg", "-y",
        "-i", str(video_path), "-i", str(audio_path),
        "-c:v", "copy", "-map", "0:v", "-map", "1:a",
        "-shortest",
        str(output_path),
    ])
    return output_path


def replace_audio_per_segment(ltx_segments: list, audio_segments: list,
                              output_path: Path) -> Path:
    """Replace audio in each LTX segment BEFORE concatenating.
    This prevents audio desync that occurs when replacing audio post-concat.

    ltx_segments: list of LTX video Paths
    audio_segments: list of corresponding WAV Paths (same order, same count)
    output_path: final concatenated video
    """
    clean_segments = []
    for vid, aud in zip(ltx_segments, audio_segments):
        clean = vid.parent / (vid.stem + "_clean.mp4")
        replace_audio(vid, aud, clean)
        clean_segments.append(clean)
    return concat_segments(clean_segments, output_path)


def concat_segments(segment_paths: list, output_path: Path) -> Path:
    """Concatenate a list of video files using FFmpeg concat demuxer."""
    # Use absolute paths to avoid relative path issues
    abs_paths = [Path(p).resolve() for p in segment_paths]
    list_file = output_path.parent / "concat_list.txt"
    list_file.write_text("\n".join(f"file '{p}'" for p in abs_paths))
    _run_ffmpeg([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(output_path),
    ])
    list_file.unlink()
    return output_path

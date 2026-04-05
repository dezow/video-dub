"""
shared/ffmpeg_utils.py
──────────────────────
FFmpeg utility functions used across generation scripts.

Provides:
  - extract_last_frame: grab the last frame of a video as PNG
  - concat_segments: concatenate a list of video segments
  - pad_audio_start: prepend silence to an audio file
  - pad_audio: add silence at start AND end of an audio file
  - depad_video: remove padding from start and end of a video (mode cut)
  - replace_audio: swap audio track of a video
  - replace_audio_per_segment: fix desync by replacing audio per-segment before concat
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


def pad_audio(audio_path: Path, output_path: Path,
              pad_start: float = 0.5, pad_end: float = 0.5) -> Path:
    """Add silence at start AND end of audio. Used for mode cut (LTX warm-up + breathing room)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path
    import soundfile as sf
    import numpy as np
    data, sr = sf.read(str(audio_path))
    silence_start = np.zeros(int(sr * pad_start), dtype=data.dtype)
    silence_end = np.zeros(int(sr * pad_end), dtype=data.dtype)
    padded = np.concatenate([silence_start, data, silence_end])
    sf.write(str(output_path), padded, sr)
    return output_path


def depad_video(video_path: Path, output_path: Path,
                pad_start: float = 0.5, pad_end: float = 0.5) -> Path:
    """Remove padding from start and end of a video (mode cut dé-padding).
    Cuts pad_start seconds from the beginning and pad_end seconds from the end."""
    # Get video duration first
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video_path)],
        capture_output=True, text=True,
    )
    duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0
    if duration <= pad_start + pad_end:
        # Video too short to depad, just copy
        import shutil
        shutil.copy2(str(video_path), str(output_path))
        return output_path

    target_duration = duration - pad_start - pad_end
    _run_ffmpeg([
        "ffmpeg", "-y",
        "-ss", str(pad_start),
        "-i", str(video_path),
        "-t", str(target_duration),
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-c:a", "aac",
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
    """Concatenate a list of video files using FFmpeg.

    Normalizes each segment to uniform H264 + AAC 44100Hz mono first,
    then concat-demuxes with stream copy. This avoids audio/video format
    mismatches between segments (clean vs raw LTX output).
    """
    import shutil
    import subprocess

    tmp_dir = output_path.parent / "_tmp_concat"
    tmp_dir.mkdir(exist_ok=True)

    try:
        for i, seg in enumerate(segment_paths):
            dst = tmp_dir / f"{i:03d}.mp4"
            _run_ffmpeg([
                "ffmpeg", "-y", "-i", str(Path(seg).resolve()),
                "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                "-c:a", "aac", "-ar", "44100", "-ac", "1", "-b:a", "128k",
                "-shortest",
                str(dst),
            ])

        list_file = tmp_dir / "list.txt"
        list_file.write_text(
            "\n".join(f"file '{(tmp_dir / f'{i:03d}.mp4').resolve()}'" for i in range(len(segment_paths)))
        )
        _run_ffmpeg([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file), "-c", "copy", str(output_path),
        ])
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    return output_path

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
  - apply_zoom_crop: center crop + scale to apply viewer zoom level
  - get_assembly_image: get final image for assembly (with zoom if locked)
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


def pad_audio_end(audio_path: Path, output_path: Path,
                  pad_end: float = 0.3) -> Path:
    """Append silence at END of audio only (used to match depadded video end).

    Standard v2 (17/04/2026): pad_end=0.3s keeps LTX smooth-close without
    brutal-cut audio. This is called on the CLEAN TTS audio before
    `replace_audio` so the final replaced audio matches the depadded video
    end exactly (no truncation, no brutal cut)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path
    import soundfile as sf
    import numpy as np
    data, sr = sf.read(str(audio_path))
    silence_end = np.zeros(int(sr * pad_end), dtype=data.dtype)
    padded = np.concatenate([data, silence_end])
    sf.write(str(output_path), padded, sr)
    return output_path


def depad_video(video_path: Path, output_path: Path,
                pad_start: float = 0.5, pad_end: float = 0.0) -> Path:
    """Remove padding from a video (mode cut dé-padding).

    New default (17/04/2026): pad_end=0. We only trim the beginning (LTX warm-up silence).
    The end is left intact — the clean TTS audio replacement in replace_audio_per_segment
    determines the effective final duration.

    Why: historically pad_end > 0 caused "seg cut too early" bugs whenever LTX produced
    slightly shorter video than padded audio (~0.1-0.5s). Keeping the end intact means
    the video has more frames than needed; ffmpeg concat + audio replace with the clean
    TTS audio (exact duration) will trim naturally without truncating speech content.
    """
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(video_path)],
        capture_output=True, text=True,
    )
    duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0
    if duration <= pad_start + max(pad_end, 0):
        import shutil
        shutil.copy2(str(video_path), str(output_path))
        return output_path

    ffmpeg_cmd = [
        "ffmpeg", "-y",
        "-ss", str(pad_start),
        "-i", str(video_path),
    ]
    if pad_end > 0:
        target_duration = duration - pad_start - pad_end
        ffmpeg_cmd.extend(["-t", str(target_duration)])
    ffmpeg_cmd.extend([
        "-c:v", "libx264", "-crf", "18", "-preset", "fast",
        "-c:a", "aac",
        str(output_path),
    ])
    _run_ffmpeg(ffmpeg_cmd)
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
                              output_path: Path,
                              audio_end_pad: float = 0.0) -> Path:
    """Replace audio in each LTX segment BEFORE concatenating.
    This prevents audio desync that occurs when replacing audio post-concat.

    ltx_segments: list of LTX video Paths
    audio_segments: list of corresponding WAV Paths (same order, same count)
    output_path: final concatenated video
    audio_end_pad: silence seconds to append to each clean audio before
                   replace. Standard v2 = 0.3 to match depadded video end
                   (LTX smooth-close) and avoid brutal-cut audio.
    """
    clean_segments = []
    for vid, aud in zip(ltx_segments, audio_segments):
        if audio_end_pad > 0:
            padded_aud = vid.parent / (aud.stem + f"_endpad_{int(audio_end_pad*1000)}ms.wav")
            pad_audio_end(aud, padded_aud, pad_end=audio_end_pad)
            src_aud = padded_aud
        else:
            src_aud = aud
        clean = vid.parent / (vid.stem + "_clean.mp4")
        replace_audio(vid, src_aud, clean)
        clean_segments.append(clean)
    return concat_segments(clean_segments, output_path)


def apply_zoom_crop(image_path: Path, output_path: Path, zoom_level: float) -> Path:
    """Apply a center crop + scale to simulate the zoom locked in the viewer.

    The zoom level (e.g. 1.5) means the viewer showed the image at 150% scale,
    cropping the edges. We replicate this by extracting the center portion
    and scaling back to the original resolution.

    Args:
        image_path: Source image (e.g. 1024x576 Flux render)
        output_path: Destination for the cropped/scaled image
        zoom_level: Float > 1.0 (1.0 = no crop, 2.0 = 50% center crop)
    """
    if zoom_level <= 1.0:
        import shutil
        shutil.copy2(str(image_path), str(output_path))
        return output_path

    # Probe original dimensions
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x",
         str(image_path)],
        capture_output=True, text=True,
    )
    if probe.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {image_path}: {probe.stderr}")
    orig_w, orig_h = [int(x) for x in probe.stdout.strip().split("x")]

    crop_w = int(orig_w / zoom_level)
    crop_h = int(orig_h / zoom_level)
    # Ensure even dimensions (required by many codecs)
    crop_w = crop_w - (crop_w % 2)
    crop_h = crop_h - (crop_h % 2)
    offset_x = (orig_w - crop_w) // 2
    offset_y = (orig_h - crop_h) // 2

    _run_ffmpeg([
        "ffmpeg", "-y", "-i", str(image_path),
        "-vf", f"crop={crop_w}:{crop_h}:{offset_x}:{offset_y},scale={orig_w}:{orig_h}",
        "-q:v", "2", str(output_path),
    ])
    return output_path


def get_assembly_image(image_path: Path, zoom_level: float,
                       cache_dir: Path = None) -> Path:
    """Get the final image for assembly, applying zoom crop if needed.

    Returns the original image if zoom_level <= 1.0, otherwise returns
    a cached cropped version. Cached files are named with the zoom level
    to avoid regeneration.
    """
    if zoom_level <= 1.0:
        return image_path

    if cache_dir is None:
        cache_dir = image_path.parent / "_zoomed"
    cache_dir.mkdir(exist_ok=True)

    zoom_tag = f"z{zoom_level:.2f}".replace(".", "")
    cached = cache_dir / f"{image_path.stem}_{zoom_tag}{image_path.suffix}"
    if cached.exists():
        return cached

    return apply_zoom_crop(image_path, cached, zoom_level)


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

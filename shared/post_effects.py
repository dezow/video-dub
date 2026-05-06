"""
shared/post_effects.py
──────────────────────
Post-production effects for video: transitions, zoom, color grading.

All effects use FFmpeg filters — no external dependencies.

Usage:
    from shared.post_effects import apply_transition, apply_zoom, apply_lut
    from shared.post_effects import concat_with_transitions

    # Crossfade between segments
    concat_with_transitions(segments, output, transition="fade", duration=0.3)

    # Ken Burns zoom on a single video
    apply_zoom(video, output, zoom_factor=1.05)

    # Color grading with LUT
    apply_lut(video, output, lut_path="workspace/luts/warm_cinematic.cube")
"""

import subprocess
from pathlib import Path


def _run_ffmpeg(cmd: list) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr[-500:]}")
    return result


def _get_duration(video_path: Path) -> float:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(video_path),
        ],
        capture_output=True,
        text=True,
    )
    return float(probe.stdout.strip()) if probe.returncode == 0 else 0


def concat_with_transitions(
    segment_paths: list,
    output_path: Path,
    transition: str = "fade",
    duration: float = 0.3,
) -> Path:
    """Concatenate video segments with crossfade transitions between them.

    transition: fade, dissolve, wipeleft, wiperight, slideup, slidedown, circlecrop
    duration: transition duration in seconds (0.2-1.0 recommended)
    """
    if len(segment_paths) < 2:
        # Single segment — just copy
        if segment_paths:
            import shutil

            shutil.copy2(str(segment_paths[0]), str(output_path))
        return output_path

    # Build xfade filter chain
    # FFmpeg xfade needs: [v0][v1]xfade=transition=fade:duration=0.3:offset=X[v01]
    # Then [v01][v2]xfade=... etc.
    durations = [_get_duration(p) for p in segment_paths]

    inputs = []
    filter_parts = []
    offset = 0

    for i, path in enumerate(segment_paths):
        inputs.extend(["-i", str(path)])

    # Build chained xfade
    prev_label = "[0:v]"
    for i in range(1, len(segment_paths)):
        offset = sum(durations[:i]) - (duration * i)
        out_label = f"[v{i}]" if i < len(segment_paths) - 1 else "[vout]"
        filter_parts.append(
            f"{prev_label}[{i}:v]xfade=transition={transition}:duration={duration}:offset={offset}{out_label}"
        )
        prev_label = out_label

    # Audio: concat all audio tracks
    audio_inputs = "".join(f"[{i}:a]" for i in range(len(segment_paths)))
    filter_parts.append(f"{audio_inputs}concat=n={len(segment_paths)}:v=0:a=1[aout]")

    filter_complex = ";".join(filter_parts)

    cmd = (
        ["ffmpeg", "-y"]
        + inputs
        + [
            "-filter_complex",
            filter_complex,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            str(output_path),
        ]
    )

    _run_ffmpeg(cmd)
    return output_path


def apply_zoom(
    video_path: Path,
    output_path: Path,
    zoom_factor: float = 1.05,
    direction: str = "in",
) -> Path:
    """Apply Ken Burns zoom effect (gradual zoom in or out).

    zoom_factor: final zoom level (1.05 = 5% zoom in)
    direction: "in" (1.0→factor) or "out" (factor→1.0)
    """
    dur = _get_duration(video_path)
    if dur <= 0:
        return video_path

    # zoompan: zoom from 1.0 to zoom_factor over the duration
    # z='min(zoom+0.0001,1.05)' zooms in gradually
    if direction == "in":
        zoom_expr = f"min(zoom+{(zoom_factor - 1) / (dur * 30):.8f},{zoom_factor})"
    else:
        zoom_expr = f"max(zoom-{(zoom_factor - 1) / (dur * 30):.8f},1.0)"

    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=iw+0x0+ih:fps=30",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "copy",
            str(output_path),
        ]
    )
    return output_path


def apply_lut(
    video_path: Path,
    output_path: Path,
    lut_path: str = "",
) -> Path:
    """Apply a .cube LUT for color grading."""
    if not lut_path or not Path(lut_path).exists():
        raise FileNotFoundError(f"LUT file not found: {lut_path}")

    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"lut3d={lut_path}",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "copy",
            str(output_path),
        ]
    )
    return output_path


def burn_subtitles(
    video_path: Path,
    subtitles_path: Path,
    output_path: Path,
) -> Path:
    """Burn ASS/SRT subtitles into a video."""
    _run_ffmpeg(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_path),
            "-vf",
            f"subtitles={subtitles_path}",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "copy",
            str(output_path),
        ]
    )
    return output_path

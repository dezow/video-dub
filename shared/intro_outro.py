"""
shared/intro_outro.py
─────────────────────
Intro and outro generation for video episodes.

Creates title cards (static image + text + music) and appends them
before/after the main episode video.

Usage:
    from shared.intro_outro import create_intro, create_outro, wrap_episode

    # Create a simple intro (title card image + jingle)
    create_intro(title_image, jingle_audio, output, duration=3.0)

    # Wrap an episode with intro and outro
    wrap_episode(episode_video, intro_video, outro_video, output)
"""

import subprocess
from pathlib import Path


def _run_ffmpeg(cmd: list) -> subprocess.CompletedProcess:
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg failed: {result.stderr[-500:]}")
    return result


def create_intro(
    title_image: Path,
    output_path: Path,
    jingle_audio: Path = None,
    duration: float = 3.0,
    fps: int = 30,
    title_text: str = "",
    subtitle_text: str = "",
    font_size: int = 60,
    font_color: str = "white",
) -> Path:
    """Create an intro video from a title card image.

    title_image: background image (720x1280 or matching episode format)
    jingle_audio: optional audio file for the intro
    duration: intro duration in seconds
    title_text: optional overlay text (episode title)
    subtitle_text: optional subtitle (series name)
    """
    # Build video from static image
    vf_filters = []

    if title_text:
        # Centered title with shadow
        vf_filters.append(
            f"drawtext=text='{title_text}':"
            f"fontsize={font_size}:fontcolor={font_color}:"
            f"x=(w-text_w)/2:y=(h-text_h)/2-40:"
            f"shadowcolor=black:shadowx=3:shadowy=3:"
            f"font='Arial Black'"
        )

    if subtitle_text:
        vf_filters.append(
            f"drawtext=text='{subtitle_text}':"
            f"fontsize={font_size // 2}:fontcolor={font_color}@0.8:"
            f"x=(w-text_w)/2:y=(h/2)+40:"
            f"shadowcolor=black:shadowx=2:shadowy=2:"
            f"font='Arial'"
        )

    # Fade in effect
    vf_filters.append("fade=t=in:st=0:d=0.5")

    vf = ",".join(vf_filters) if vf_filters else "null"

    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(title_image),
        "-t",
        str(duration),
        "-vf",
        f"fps={fps},{vf}",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
    ]

    if jingle_audio and Path(jingle_audio).exists():
        cmd.extend(["-i", str(jingle_audio), "-c:a", "aac", "-shortest"])
    else:
        # Generate silent audio
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-c:a", "aac", "-shortest"])

    cmd.append(str(output_path))
    _run_ffmpeg(cmd)
    return output_path


def create_outro(
    background_image: Path,
    output_path: Path,
    music_audio: Path = None,
    duration: float = 4.0,
    fps: int = 30,
    cta_text: str = "Abonnez-vous !",
    series_text: str = "",
    font_size: int = 50,
) -> Path:
    """Create an outro video with CTA."""
    vf_filters = []

    if cta_text:
        vf_filters.append(
            f"drawtext=text='{cta_text}':"
            f"fontsize={font_size}:fontcolor=white:"
            f"x=(w-text_w)/2:y=(h-text_h)/2:"
            f"shadowcolor=black:shadowx=3:shadowy=3:"
            f"font='Arial Black':"
            f"enable='gte(t,0.5)'"
        )

    if series_text:
        vf_filters.append(
            f"drawtext=text='{series_text}':"
            f"fontsize={font_size // 2}:fontcolor=white@0.7:"
            f"x=(w-text_w)/2:y=h-100:"
            f"font='Arial'"
        )

    # Fade out
    vf_filters.append(f"fade=t=out:st={max(0, duration - 1.0)}:d=1.0")

    vf = ",".join(vf_filters) if vf_filters else "null"

    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(background_image),
        "-t",
        str(duration),
        "-vf",
        f"fps={fps},{vf}",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-preset",
        "fast",
        "-pix_fmt",
        "yuv420p",
    ]

    if music_audio and Path(music_audio).exists():
        cmd.extend(
            [
                "-i",
                str(music_audio),
                "-af",
                f"afade=t=out:st={max(0, duration - 1.5)}:d=1.5",
                "-c:a",
                "aac",
                "-shortest",
            ]
        )
    else:
        cmd.extend(["-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-c:a", "aac", "-shortest"])

    cmd.append(str(output_path))
    _run_ffmpeg(cmd)
    return output_path


def wrap_episode(
    episode_path: Path,
    output_path: Path,
    intro_path: Path = None,
    outro_path: Path = None,
) -> Path:
    """Wrap an episode video with intro and/or outro.

    Uses FFmpeg concat demuxer for seamless joining.
    """
    from shared.ffmpeg_utils import concat_segments

    parts = []
    if intro_path and intro_path.exists():
        parts.append(intro_path)
    parts.append(episode_path)
    if outro_path and outro_path.exists():
        parts.append(outro_path)

    if len(parts) == 1:
        import shutil

        shutil.copy2(str(parts[0]), str(output_path))
        return output_path

    return concat_segments(parts, output_path)

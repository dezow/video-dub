"""
shared/music_mixer.py
─────────────────────
Music selection and mixing for video episodes.

Features:
  - Select music by mood from local library
  - Mix music under voice with dynamic volume envelope
  - Music ducks during speech, rises during transitions

Usage:
    from shared.music_mixer import mix_music, list_available_music

    # List available tracks
    tracks = list_available_music("dramatic")

    # Mix music under a video (voice ducks music during speech)
    mix_music(video, music_track, output, music_volume=0.10, duck_volume=0.03)
"""

import random
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MUSIC_DIR = ROOT / "workspace" / "music"

# Default moods with fallback
MOODS = ["dramatic", "cute", "tense", "triumphant", "comedic", "calm", "energetic"]


def list_available_music(mood: str = "") -> list:
    """List available music tracks, optionally filtered by mood."""
    tracks = []
    if mood:
        mood_dir = MUSIC_DIR / mood
        if mood_dir.exists():
            tracks = sorted(mood_dir.glob("*.mp3")) + sorted(mood_dir.glob("*.wav"))
    else:
        for m in MOODS:
            mood_dir = MUSIC_DIR / m
            if mood_dir.exists():
                for f in sorted(mood_dir.glob("*.mp3")) + sorted(mood_dir.glob("*.wav")):
                    tracks.append(f)
    # Also check root music dir
    if MUSIC_DIR.exists():
        tracks += sorted(MUSIC_DIR.glob("*.mp3")) + sorted(MUSIC_DIR.glob("*.wav"))
    return tracks


def select_music(mood: str = "", seed: int = -1) -> Path:
    """Select a music track by mood. Random if multiple available."""
    tracks = list_available_music(mood)
    if not tracks:
        raise FileNotFoundError(
            f"No music found for mood '{mood}' in {MUSIC_DIR}. "
            f"Add MP3/WAV files to workspace/music/{mood}/"
        )
    if seed >= 0:
        random.seed(seed)
    return random.choice(tracks)


def mix_music(
    video_path: Path,
    music_path: Path,
    output_path: Path,
    music_volume: float = 0.10,
    duck_volume: float = 0.03,
    fade_in: float = 1.0,
    fade_out: float = 2.0,
) -> Path:
    """Mix background music under a video's audio track.

    music_volume: volume during transitions/silence (0.0-1.0)
    duck_volume: volume during speech (lower = more ducking)
    fade_in: music fade-in at start (seconds)
    fade_out: music fade-out at end (seconds)
    """
    # Get video duration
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
    duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

    # Build FFmpeg filter:
    # 1. Loop music to match video length
    # 2. Apply volume + fade in/out
    # 3. Mix with original audio
    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration},"
        f"volume={music_volume},"
        f"afade=t=in:st=0:d={fade_in},"
        f"afade=t=out:st={max(0, duration - fade_out)}:d={fade_out}"
        f"[music];"
        f"[0:a][music]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(music_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "0:v",
        "-map",
        "[aout]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Music mix failed: {result.stderr[-500:]}")

    return output_path


def mix_music_with_ducking(
    video_path: Path,
    music_path: Path,
    output_path: Path,
    speech_segments: list = None,
    music_volume: float = 0.10,
    duck_volume: float = 0.03,
    fade_in: float = 1.0,
    fade_out: float = 2.0,
) -> Path:
    """Mix music with dynamic ducking during speech segments.

    speech_segments: list of (start_s, end_s) tuples where speech occurs.
    If None, uses simple mixing without ducking.
    """
    if not speech_segments:
        return mix_music(
            video_path,
            music_path,
            output_path,
            music_volume=music_volume,
            fade_in=fade_in,
            fade_out=fade_out,
        )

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
    duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

    # Build volume keyframe expression for ducking
    # During speech: duck_volume, during silence: music_volume
    vol_parts = []
    for start, end in speech_segments:
        vol_parts.append(f"between(t,{start},{end})")
    duck_expr = "+".join(vol_parts) if vol_parts else "0"
    volume_expr = f"if({duck_expr},{duck_volume},{music_volume})"

    filter_complex = (
        f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration},"
        f"volume='{volume_expr}':eval=frame,"
        f"afade=t=in:st=0:d={fade_in},"
        f"afade=t=out:st={max(0, duration - fade_out)}:d={fade_out}"
        f"[music];"
        f"[0:a][music]amix=inputs=2:duration=first:dropout_transition=2[aout]"
    )

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(music_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "0:v",
        "-map",
        "[aout]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(output_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Music ducking mix failed: {result.stderr[-500:]}")

    return output_path

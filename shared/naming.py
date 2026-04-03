"""
shared/naming.py
────────────────
Single source of truth for all asset file naming conventions.

Used by CLI generation scripts AND referenced by ComfyUI UI workflows.
All file naming in the pipeline MUST go through these functions.

RULES:
  - Lines are zero-indexed, zero-padded to 3 digits: 000, 001, ...
  - Scenes are one-indexed, zero-padded to 2 digits: 01, 02, ...
  - Versions are integers starting at 1: _v1, _v2, ...
  - Speaker IDs are lowercase slugs: luna, kiwi, mango, pepper
  - ComfyUI inputs use seg_ prefix to avoid collisions
"""
from pathlib import Path


# ── Segment assets ──────────────────────────────────────────────────────

def tts_audio(line: int, speaker: str) -> str:
    """TTS output audio: 000_luna.wav"""
    return f"{line:03d}_{speaker}.wav"


def padded_audio(line: int, speaker: str, version: int) -> str:
    """Padded audio for LTX: 000_luna_padded_v3.wav"""
    return f"{line:03d}_{speaker}_padded_v{version}.wav"


def ltx_video(line: int, speaker: str, version: int) -> str:
    """LTX video segment: 000_luna_ltx_v3.mp4"""
    return f"{line:03d}_{speaker}_ltx_v{version}.mp4"


def ltx_video_clean(line: int, speaker: str, version: int) -> str:
    """LTX video with clean audio: 000_luna_ltx_v3_clean.mp4"""
    return f"{line:03d}_{speaker}_ltx_v{version}_clean.mp4"


def speaker_image(speaker: str) -> str:
    """Per-speaker generated image: speaker_luna.png"""
    return f"speaker_{speaker}.png"


def scene_image(scene: int) -> str:
    """Per-scene storyboard image: scene_01.png"""
    return f"scene_{scene:02d}.png"


def last_frame(line: int) -> str:
    """Relay-frame extracted from end of video: 000_lastframe.png"""
    return f"{line:03d}_lastframe.png"


def voice_ref(speaker: str) -> str:
    """Voice reference audio: voice_ref_luna.wav"""
    return f"voice_ref_{speaker}.wav"


# ── ComfyUI input naming (avoids collisions between concurrent jobs) ──

def comfyui_input_image(line: int) -> str:
    """Image copied to comfyui/input/: seg_000_img.png"""
    return f"seg_{line:03d}_img.png"


def comfyui_input_audio(line: int) -> str:
    """Audio copied to comfyui/input/: seg_000_aud.wav"""
    return f"seg_{line:03d}_aud.wav"


# ── Version resolution ─────────────────────────────────────────────────

# Patterns used to search for versioned files (ordered newest-first preference)
LTX_VIDEO_SUFFIXES = ["_ltx_v4.mp4", "_ltx_v3.mp4", "_ltx_v2.mp4", "_ltx_hd.mp4", "_ltx.mp4"]


def find_latest_version(directory: Path, line: int, speaker: str,
                        suffix: str = "_ltx") -> tuple:
    """Find the highest-versioned file for a line.

    Returns (path, version_number) or (None, 0) if no versioned file exists.
    """
    best_path = None
    best_version = 0

    for f in directory.glob(f"{line:03d}_{speaker}{suffix}_v*.mp4"):
        stem = f.stem
        # Extract version number from end: 000_luna_ltx_v3 → 3
        parts = stem.rsplit("_v", 1)
        if len(parts) == 2 and parts[1].isdigit():
            v = int(parts[1])
            if v > best_version:
                best_version = v
                best_path = f

    # Also check unversioned (legacy): 000_luna_ltx.mp4
    legacy = directory / f"{line:03d}_{speaker}{suffix}.mp4"
    if legacy.exists() and best_version == 0:
        return (legacy, 0)

    return (best_path, best_version)


def next_version(directory: Path, line: int, speaker: str,
                 suffix: str = "_ltx") -> int:
    """Return the next available version number for a line."""
    _, current = find_latest_version(directory, line, speaker, suffix)
    return max(current + 1, 1)


def find_best_video(directory: Path, line: int, speaker: str) -> Path:
    """Find the best available video for a line (highest version, any naming).

    Search order: _ltx_v{N} (highest first), _ltx_hd, _ltx, _ltx_v{N}_clean
    Returns None if nothing found.
    """
    # Check versioned files first (highest version wins)
    path, version = find_latest_version(directory, line, speaker, "_ltx")
    if path and path.exists():
        return path

    # Fallback to legacy naming
    for suffix in ["_ltx_hd.mp4", "_ltx.mp4"]:
        candidate = directory / f"{line:03d}_{speaker}{suffix}"
        if candidate.exists():
            return candidate

    return None

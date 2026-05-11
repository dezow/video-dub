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


def find_latest_version(directory: Path, line: int, speaker: str, suffix: str = "_ltx") -> tuple:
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


def next_version(directory: Path, line: int, speaker: str, suffix: str = "_ltx") -> int:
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


# ─────────────────────────────────────────────────────────────────────────
# MICROLEARNING — Petit Malin naming conventions (T13 2026-05-11)
# ─────────────────────────────────────────────────────────────────────────
#
# Microlearning uses its OWN naming, distinct from the dialogue convention
# above. Documented here so a new agent doesn't have to grep the codebase :
#
#   - shot_id is **1-based**, zero-padded to 2 digits for image files
#     (shot_01..shot_99 for episodes ≤ 99 shots ; shot_100..shot_146 emit
#     3 digits naturally via Python's :02d). Image filenames :
#       shot_NN_flux_{X}.png            (canonical channel X)
#       shot_NN_flux_{X}_v{N}.png       (versioned)
#       shot_NN_flux_{X}_s{SEED}.png    (seeded variant)
#       shot_NN_word_{SLUG}.png         (user-generated word-image — channel W)
#
#   - scene files use **3 digits zero-padded** for shot_id, plus a
#     layout/transition suffix :
#       shot_NNN_text_below_fade_slide_up.mp4
#       shot_NNN_text_below_fade_slide_up_poster.png
#       shot_NNN_text_below_fade_slide_up_manifest.json
#       shot_NNN_word_image_fade_slide_up.mp4   (W word-image scene)
#
#   - list-card files use the technique number (1-5) :
#       technique_N.mp4, technique_N_poster.png, technique_N_manifest.json
#
#   - voice assets :
#       _chunk_{voice}_{idx}.wav        (TTS chunks before concat)
#       full_voice_{voice}.wav          (concatenated continuous voice)
#       voice_timings_{voice}.json      (per-shot start/end from Whisper)
#       voice_manifest_{voice}.json     (params, full_text_chars, lineage)
#
#   - thumbnails (per variant) :
#       projects/<proj>/youtube_preview/variants/<variant>/assets/thumbnails/
#         <episode>.png
#         <episode>_shot<NN>.png        (multi-candidate)
#
# All helpers below build/parse those filenames. Generators and the viewer
# MUST go through them rather than inlining glob patterns.


import re as _re


def microlearning_image(shot_id: int, channel: str,
                        version: int | None = None,
                        seed: int | None = None) -> str:
    """Microlearning image variant filename.

    Examples :
      shot_01_flux_F.png              (canonical)
      shot_57_flux_B_v2.png           (versioned)
      shot_42_flux_C_s700.png         (seeded)

    `version` and `seed` are mutually exclusive — pass one or neither.
    """
    if version is not None and seed is not None:
        raise ValueError("microlearning_image: pass version OR seed, not both")
    base = f"shot_{shot_id:02d}_flux_{channel}"
    if version is not None:
        return f"{base}_v{version}.png"
    if seed is not None:
        return f"{base}_s{seed}.png"
    return f"{base}.png"


def microlearning_word_image(shot_id: int, word: str) -> str:
    """Microlearning word-image PNG (channel W).

    The slug is sanitized to A-Z0-9_- and capped at 24 chars to keep
    filenames manageable. Same sanitization rule as
    `storyboard_viewer.py:/api/word_image_generate`.

    Examples :
      shot_57_word_10_POMPES.png
      shot_04_word_PAS_ENVIE.png
    """
    slug = _re.sub(r"[^A-Za-z0-9_-]+", "_", word)[:24].strip("_") or "word"
    return f"shot_{shot_id:02d}_word_{slug}.png"


def microlearning_scene(shot_id: int, layout: str, transition: str,
                        word_image: bool = False) -> str:
    """Microlearning scene MP4 filename (after generate_scenes.py).

    Examples :
      shot_001_text_below_fade_slide_up.mp4
      shot_057_word_image_fade_slide_up.mp4   (word_image=True)

    Note : shot_id is 3-digit zero-padded for scenes (different from
    images' 2-digit) because scenes are sorted alphabetically and 3
    digits keep the order monotonic up to 999 shots.
    """
    mid = "word_image" if word_image else layout
    return f"shot_{shot_id:03d}_{mid}_{transition}.mp4"


def microlearning_scene_poster(shot_id: int, layout: str, transition: str,
                                word_image: bool = False) -> str:
    """Poster PNG (one frame from the scene MP4)."""
    mid = "word_image" if word_image else layout
    return f"shot_{shot_id:03d}_{mid}_{transition}_poster.png"


def microlearning_scene_manifest(shot_id: int, layout: str, transition: str,
                                  word_image: bool = False) -> str:
    """Lineage manifest sidecar for the scene."""
    mid = "word_image" if word_image else layout
    return f"shot_{shot_id:03d}_{mid}_{transition}_manifest.json"


def microlearning_list_card(n: int, ext: str = "mp4") -> str:
    """List-card filename for technique intro `n` (1-based).

    `ext` ∈ {"mp4", "poster.png", "manifest.json"}.
    """
    if ext == "mp4":
        return f"technique_{n}.mp4"
    if ext == "poster.png":
        return f"technique_{n}_poster.png"
    if ext == "manifest.json":
        return f"technique_{n}_manifest.json"
    raise ValueError(f"microlearning_list_card: unknown ext {ext!r}")


def microlearning_voice_chunk(voice: str, idx: int) -> str:
    """TTS chunk WAV — _chunk_{voice}_{idx}.wav (idx 1-based)."""
    return f"_chunk_{voice}_{idx}.wav"


def microlearning_voice_full(voice: str) -> str:
    return f"full_voice_{voice}.wav"


def microlearning_voice_timings(voice: str) -> str:
    return f"voice_timings_{voice}.json"


def microlearning_voice_manifest(voice: str) -> str:
    return f"voice_manifest_{voice}.json"


# ── Parsing helpers (inverse of the builders) ────────────────────────────

_MICRO_IMAGE_RE = _re.compile(
    r"^shot_(\d{2,3})_flux_(?P<chan>[A-Z])"
    r"(?:_(?P<suffix>v\d+|s\d+))?"
    r"\.png$"
)
_MICRO_WORD_RE = _re.compile(
    r"^shot_(\d{2,3})_word_(?P<slug>[A-Za-z0-9_-]+)\.png$"
)
# Scene filenames are `shot_NNN_{layout}_{transition}.mp4` where both
# layout and transition contain underscores. Without an unambiguous
# separator we need a known-suffix list to split correctly.
# Transitions enum (see SceneSpec.enter_transition / exit_transition in
# shared/scene_renderer.py) :
_MICRO_TRANSITIONS = (
    "fade_slide_up", "fade_slide_down",
    "slide_left", "slide_right",
    "scale", "fade", "none",
)
# Layouts enum (see _layout_slots in shared/scene_renderer.py + the
# special "word_image" middle marker used for W scenes) :
_MICRO_LAYOUTS = (
    "text_below", "image_below", "text_right", "text_left",
    "full_image", "text_overlay_bottom", "text_overlay_top",
    "word_image",
)
_MICRO_SCENE_HEAD_RE = _re.compile(r"^shot_(\d{3})_(?P<tail>.+)\.mp4$")


def parse_microlearning_image(filename: str) -> dict | None:
    """Parse an image filename. Returns dict or None.

    Returns :
      {"shot_id": int, "channel": str, "version": int | None,
       "seed": int | None}  on flux images
      {"shot_id": int, "channel": "W", "word_slug": str}  on word images
      None  on unrecognized.
    """
    m = _MICRO_IMAGE_RE.match(filename)
    if m:
        suffix = m.group("suffix") or ""
        version = int(suffix[1:]) if suffix.startswith("v") else None
        seed = int(suffix[1:]) if suffix.startswith("s") else None
        return {
            "shot_id": int(m.group(1)),
            "channel": m.group("chan"),
            "version": version,
            "seed": seed,
        }
    m = _MICRO_WORD_RE.match(filename)
    if m:
        return {
            "shot_id": int(m.group(1)),
            "channel": "W",
            "word_slug": m.group("slug"),
        }
    return None


def parse_microlearning_scene(filename: str) -> dict | None:
    """Parse a scene MP4 / poster / manifest filename.

    Returns {"shot_id": int, "layout": str, "transition": str,
             "word_image": bool} or None.

    Disambiguates `layout_transition` (both contain underscores) by
    trying each known transition as suffix in longest-first order — the
    remaining prefix is the layout. The "word_image" pseudo-layout is
    surfaced as `word_image=True` for callers' convenience.
    """
    # Strip optional suffix (_poster.png, _manifest.json)
    base = filename
    for stripped in ("_poster.png", "_manifest.json"):
        if base.endswith(stripped):
            base = base[: -len(stripped)] + ".mp4"
            break
    m = _MICRO_SCENE_HEAD_RE.match(base)
    if not m:
        return None
    shot_id = int(m.group(1))
    tail = m.group("tail")  # e.g. "text_below_fade_slide_up"
    # Try transitions longest-first to handle fade_slide_up before fade
    for trans in sorted(_MICRO_TRANSITIONS, key=len, reverse=True):
        suffix = f"_{trans}"
        if tail.endswith(suffix):
            layout = tail[: -len(suffix)]
            if layout in _MICRO_LAYOUTS:
                return {
                    "shot_id": shot_id,
                    "layout": layout,
                    "transition": trans,
                    "word_image": layout == "word_image",
                }
    return None

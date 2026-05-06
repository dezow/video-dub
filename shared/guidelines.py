"""
shared/guidelines.py
────────────────────
Production guidelines — hard-coded rules, not dead documentation.
Each rule has a validator that raises ValueError if violated.

These are ENFORCED at generation time. Do not bypass.
To change a rule, change it HERE — this is the single source of truth.
"""

# ── Visual ──────────────────────────────────────────────────────────────

MAX_CHARACTERS_PER_FRAME = 2
"""LTX lip-sync breaks with more than 2 visible characters.
All mouths move → viewer can't tell who's speaking."""

IMAGE_WIDTH = 720
IMAGE_HEIGHT = 1280
"""9:16 vertical TikTok/Reels/Shorts format."""

# ── Segment timing ─────────────────────────────────────────────────────

MIN_SEGMENT_DURATION_S = 2.0
"""LTX needs warm-up frames. Below 2s the video is mostly static."""

MAX_SEGMENT_DURATION_S = 15.0
"""Viewer attention drops. Also LTX quality degrades on very long clips."""

# ── Audio ───────────────────────────────────────────────────────────────

LTX_AUDIO_PAD_START_S = 0.5
"""Silence before speech for LTX warm-up (first frames are always bad)."""

LTX_AUDIO_PAD_END_S = 0.3
"""Silence after speech to avoid hard audio cut at end."""

TTS_MAX_CHARS_PER_CHUNK = 120
"""Anti-hallucination ceiling for Qwen3/Chatterbox TTS.
Above this, models repeat words or produce garbage.
SOURCE UNIQUE — shared/config.py and 04_tts/tts.py must import from here."""

TTS_MAX_PROMPT_SECONDS = 15
"""Maximum reference audio length for voice cloning."""

# ── Production rules ────────────────────────────────────────────────────

RELAY_FRAME_ON_SAME_SPEAKER = True
"""When the same speaker continues, reuse last frame (relay-frame).
New image only on speaker change."""

SPEAKER_CHANGE_FORCES_NEW_IMAGE = True
"""On speaker change, always use the speaker's dedicated image.
Never carry relay-frame across speaker boundaries."""

# ── LTX lip-sync prompt suffix ──────────────────────────────────────────

LTX_LIPSYNC_SUFFIX = (
    " The character's mouth opens and closes as they talk, visible lip movements "
    "synchronized with speech. Animated facial expressions. "
    "Expressive body language, gestures with hands, slight head turns. "
    "Static camera, very slow subtle zoom in. No lateral movement."
)
"""Appended to every LTX prompt to enforce lip-sync behavior."""


# ── Validators ──────────────────────────────────────────────────────────


def validate_segment(duration_s: float, text: str, n_characters: int = 1):
    """Validate a segment before generation. Raises ValueError on violation."""
    errors = []
    if duration_s < MIN_SEGMENT_DURATION_S:
        errors.append(f"Segment too short: {duration_s:.1f}s < {MIN_SEGMENT_DURATION_S}s")
    if duration_s > MAX_SEGMENT_DURATION_S:
        errors.append(f"Segment too long: {duration_s:.1f}s > {MAX_SEGMENT_DURATION_S}s")
    if n_characters > MAX_CHARACTERS_PER_FRAME:
        errors.append(f"Too many characters: {n_characters} > {MAX_CHARACTERS_PER_FRAME}")
    if len(text) > TTS_MAX_CHARS_PER_CHUNK * 3:
        errors.append(f"Text too long for single segment: {len(text)} chars")
    if errors:
        raise ValueError("Production guidelines violated:\n  " + "\n  ".join(errors))


def validate_image_prompt(prompt: str):
    """Verify image prompt follows foreground/close-up convention."""
    lower = prompt.lower()
    if "in the foreground" not in lower and "close-up" not in lower and "close up" not in lower:
        raise ValueError(
            "Image prompt must specify IN THE FOREGROUND or close-up. "
            "Without this, LTX can't determine who is speaking."
        )


def warn_segment(duration_s: float, text: str, n_characters: int = 1) -> list:
    """Like validate_segment but returns warnings instead of raising."""
    warnings = []
    if duration_s < MIN_SEGMENT_DURATION_S:
        warnings.append(f"Segment short: {duration_s:.1f}s (min {MIN_SEGMENT_DURATION_S}s)")
    if duration_s > MAX_SEGMENT_DURATION_S:
        warnings.append(f"Segment long: {duration_s:.1f}s (max {MAX_SEGMENT_DURATION_S}s)")
    if n_characters > MAX_CHARACTERS_PER_FRAME:
        warnings.append(f"Many characters: {n_characters} (max {MAX_CHARACTERS_PER_FRAME})")
    return warnings

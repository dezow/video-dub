"""Subtitle-layer text normalisations.

The script's `text` field is the canonical TTS input — never mutated.
These functions clean ONLY the subtitle layer at render time so the visual
reads cleaner than the raw script :

  - Trailing lone period stripped : "Hello." → "Hello" (ellipsis preserved).
  - Em/en-dashes replaced by commas : "A — B" → "A, B".

Used by both:
  - `scripts/generators/generate_scenes.py` (production scene render)
  - `storyboard_viewer.py::_handle_preview_render` (viewer preview)

Centralising here means a future tweak ships to both pipelines simultaneously
— no more "the period strip works in prod but not in preview" drift.
"""
from __future__ import annotations

import re

_DASH_RE = re.compile(r"\s*[—–]\s*")
_DOUBLE_COMMA_RE = re.compile(r",\s*,")
_MULTI_SPACE_RE = re.compile(r"\s{2,}")


def strip_trailing_period(text: str) -> str:
    """Drop the final lone period from displayed subtitle text.

    Rules :
      - "Hello."     → "Hello"      (single trailing `.` stripped)
      - "Hello..."   → "Hello..."   (ellipsis kept — 3 dots = pause)
      - "Hello!"     → "Hello!"     (kept)
      - "Hello?"     → "Hello?"     (kept)
      - "Tu... rien." → "Tu... rien" (mid `...` stays, final `.` stripped)
      - "Hello.."    → "Hello.."    (preserved — treat as intentional)
    """
    s = text.rstrip()
    if not s:
        return s
    if s[-1] == "." and (len(s) < 2 or s[-2] != "."):
        return s[:-1].rstrip()
    return s


def strip_em_dashes(text: str) -> str:
    """Replace em-dashes with commas for cleaner subtitle rendering.

    LLM-generated text over-uses em-dashes (`—`, U+2014). Petit Malin DA
    prefers natural FR punctuation — commas for parentheticals.
    """
    s = _DASH_RE.sub(", ", text)
    s = _DOUBLE_COMMA_RE.sub(",", s)
    s = _MULTI_SPACE_RE.sub(" ", s)
    return s.strip()


def clean_subtitle(text: str) -> str:
    """Apply the full subtitle normalisation pipeline in canonical order :

      raw script text → em-dash collapse → trailing-period strip → final text

    This is the single source of truth — production and preview both call
    this function so they always render the same string.
    """
    return strip_trailing_period(strip_em_dashes(text))

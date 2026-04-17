"""
shared/text_splitter.py
───────────────────────
Split text into timed segments for mode cut video generation.

Uses Ollama (local SLM) to intelligently split text at natural pauses,
targeting 6-20 second segments (~90-300 chars in French).

Triple protection against splitting mid-enumeration:
  1. SLM prompt explicitly forbids ending a segment with ':'
  2. Rule-based fallback splits only on .!? (never on ':')
  3. Post-split validator merges any segment that still ends with ':'

Usage:
    from shared.text_splitter import split_text_for_cut
    segments = split_text_for_cut("Long text...", language="fr")
    # Returns: [{"text": "First part...", "est_duration": 8.5}, ...]
"""
import json
import re
import requests

OLLAMA_HOST = "http://localhost:11434"

CHARS_PER_SECOND = 15
MIN_SEGMENT_SECONDS = 6
MAX_SEGMENT_SECONDS = 20
MIN_CHARS = MIN_SEGMENT_SECONDS * CHARS_PER_SECOND   # ~90
MAX_CHARS = MAX_SEGMENT_SECONDS * CHARS_PER_SECOND   # ~300


def split_text_for_cut(
    text: str,
    language: str = "fr",
    min_seconds: float = MIN_SEGMENT_SECONDS,
    max_seconds: float = MAX_SEGMENT_SECONDS,
    model: str = "gemma3:12b",
    host: str = OLLAMA_HOST,
) -> list:
    """Split text into segments suitable for mode cut video generation.

    Uses a local SLM to find natural split points.
    Falls back to rule-based splitting if Ollama is unavailable.

    Returns list of dicts: [{"text": str, "est_duration": float}, ...]
    """
    min_chars = int(min_seconds * CHARS_PER_SECOND)
    max_chars = int(max_seconds * CHARS_PER_SECOND)

    try:
        segments = _split_with_slm(text, min_chars, max_chars, model, host)
    except Exception as e:
        print(f"[text_splitter] SLM unavailable ({e}), using rule-based fallback")
        segments = _split_rule_based(text, min_chars, max_chars)

    segments = _fix_colon_endings(segments, max_chars)
    segments = _merge_short_segments(segments, min_chars, max_chars)

    return [
        {"text": seg.strip(), "est_duration": round(len(seg.strip()) / CHARS_PER_SECOND, 1)}
        for seg in segments
        if seg.strip()
    ]


def _split_with_slm(text: str, min_chars: int, max_chars: int,
                    model: str, host: str) -> list[str]:
    """Use Ollama SLM to split text at natural pause points."""
    prompt = f"""Split the following French text into segments for video narration.
Each segment should be between {min_chars} and {max_chars} characters.

CRITICAL RULES — violation of any of these is unacceptable:
1. A segment MUST NEVER end with ":" (colon). A colon introduces a list or explanation
   and must stay attached to what follows it in the same segment.
2. Never split between a colon and the list items it introduces. Keep the colon on the
   same segment as the items or sentences that follow.
3. Enumerated lists (multiple short items introduced by a colon) must stay together
   when possible. If a list is too long to fit in one segment, split BEFORE the
   introducing sentence (at the previous full-stop), not after the colon.
4. Split at natural full-stops: end of sentences (.!?), never mid-sentence.
5. Vary the segment lengths for dynamic pacing (don't make them all the same length).

Return ONLY a JSON array of strings, nothing else. Example:
["First segment text here.", "Second segment text here.", "Third segment."]

Text to split:
{text}"""

    resp = requests.post(
        f"{host}/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1, "num_predict": 2048},
        },
        timeout=60,
    )
    resp.raise_for_status()
    response_text = resp.json().get("response", "").strip()

    start = response_text.find("[")
    end = response_text.rfind("]") + 1
    if start >= 0 and end > start:
        segments = json.loads(response_text[start:end])
        return [seg.strip() for seg in segments if seg.strip()]

    raise ValueError("SLM did not return valid JSON array")


def _split_rule_based(text: str, min_chars: int, max_chars: int) -> list[str]:
    """Fallback: split at sentence boundaries within char limits.

    IMPORTANT: splits only on .!? — never on ':' to avoid breaking list introductions.
    """
    sentences = re.split(r'(?<=[.!?]) +', text)

    segments: list[str] = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = (current + " " + sentence).strip()
        else:
            if len(current) >= min_chars:
                segments.append(current)
                current = sentence
            elif len(current) + len(sentence) + 1 <= max_chars * 1.2:
                current = (current + " " + sentence).strip()
            else:
                segments.append(current)
                current = sentence

    if current.strip():
        if len(current) < min_chars and segments:
            segments[-1] = segments[-1] + " " + current
        else:
            segments.append(current)

    return segments


def _merge_short_segments(segments: list[str], min_chars: int, max_chars: int) -> list[str]:
    """Merge segments below min_chars into their neighbor.

    Prefers merging with the next segment; falls back to previous if next would
    exceed max_chars * 1.3. A single-item list stays as-is.
    """
    if len(segments) <= 1:
        return segments

    merged: list[str] = []
    i = 0
    while i < len(segments):
        seg = segments[i].strip()
        if len(seg) >= min_chars or i == len(segments) - 1 and merged:
            if len(seg) < min_chars and merged:
                merged[-1] = merged[-1] + " " + seg
            else:
                merged.append(seg)
            i += 1
            continue

        nxt = segments[i + 1].strip() if i + 1 < len(segments) else ""
        combined_next = seg + " " + nxt if nxt else seg
        if nxt and len(combined_next) <= max_chars * 1.3:
            merged.append(combined_next)
            i += 2
        elif merged:
            merged[-1] = merged[-1] + " " + seg
            i += 1
        else:
            merged.append(seg)
            i += 1

    return merged


def _fix_colon_endings(segments: list[str], max_chars: int) -> list[str]:
    """Post-split validator: no segment may end with ':'.

    If a segment ends with a colon, merge it with the next segment. If merging
    exceeds max_chars * 1.3, we still merge (a long segment is better than a
    broken list intro).
    """
    if not segments:
        return segments

    fixed: list[str] = []
    i = 0
    while i < len(segments):
        seg = segments[i].strip()
        if seg.rstrip().endswith(":") and i + 1 < len(segments):
            merged = seg + " " + segments[i + 1].strip()
            fixed.append(merged)
            i += 2
        else:
            fixed.append(seg)
            i += 1

    return fixed

"""
shared/text_splitter.py
───────────────────────
Split text into timed segments for mode cut video generation.

Uses Ollama (local SLM) to intelligently split text at natural pauses,
targeting 6-20 second segments (~90-300 chars in French).

Usage:
    from shared.text_splitter import split_text_for_cut
    segments = split_text_for_cut("Long text...", language="fr")
    # Returns: [{"text": "First part...", "est_duration": 8.5}, ...]
"""
import json
import requests

OLLAMA_HOST = "http://localhost:11434"

# ~15 chars/second for French speech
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

    # Try SLM-based splitting first
    try:
        return _split_with_slm(text, min_chars, max_chars, model, host)
    except Exception as e:
        print(f"[text_splitter] SLM unavailable ({e}), using rule-based fallback")
        return _split_rule_based(text, min_chars, max_chars)


def _split_with_slm(text: str, min_chars: int, max_chars: int,
                    model: str, host: str) -> list:
    """Use Ollama SLM to split text at natural pause points."""
    prompt = f"""Split the following French text into segments for video narration.
Each segment should be between {min_chars} and {max_chars} characters.
Split at natural pauses: end of sentences, after colons, after list items.
Vary the segment lengths for dynamic pacing (don't make them all the same length).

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

    # Extract JSON array from response
    start = response_text.find("[")
    end = response_text.rfind("]") + 1
    if start >= 0 and end > start:
        segments = json.loads(response_text[start:end])
        return [
            {"text": seg.strip(), "est_duration": round(len(seg.strip()) / CHARS_PER_SECOND, 1)}
            for seg in segments
            if seg.strip()
        ]

    raise ValueError("SLM did not return valid JSON array")


def _split_rule_based(text: str, min_chars: int, max_chars: int) -> list:
    """Fallback: split at sentence boundaries within char limits."""
    # Split into sentences
    import re
    sentences = re.split(r'(?<=[.!?:]) +', text)

    segments = []
    current = ""

    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= max_chars:
            current = (current + " " + sentence).strip()
        else:
            if len(current) >= min_chars:
                segments.append(current)
                current = sentence
            elif len(current) + len(sentence) + 1 <= max_chars * 1.2:
                # Allow slight overflow to avoid tiny orphans
                current = (current + " " + sentence).strip()
            else:
                segments.append(current)
                current = sentence

    if current.strip():
        # Merge with previous if too short
        if len(current) < min_chars and segments:
            segments[-1] = segments[-1] + " " + current
        else:
            segments.append(current)

    return [
        {"text": seg.strip(), "est_duration": round(len(seg.strip()) / CHARS_PER_SECOND, 1)}
        for seg in segments
        if seg.strip()
    ]

"""Strict text-match detection for list-card intro shots.

A list-card intro shot is a shot whose `text` explicitly starts with a
section keyword like "Technique numéro X", "Étape 2", "Règle 3" — not
just shots that *happen to be* in a `technique_N` section. This stricter
rule avoids the false positives that the section-based detector in
`scripts/generators/generate_list_cards._extract_list_cards` produces
for filler shots (e.g. v06 #95 "Andrew Huberman..." or v07 #32 "Un
étudiant en médecine...").

Audited 2026-05-10 against the 6 primary microlearning scripts (v02-v07) —
0 false positives, 27 true positives.

Public API
----------
::

    from shared.list_card_intro_detect import (
        detect_list_card_intros,
        list_card_intros_by_shot_id,
    )

    intros = detect_list_card_intros(script_dict)
    # → [{'shot_id': 53, 'n': 2, 'idx': 2,
    #     'text': 'Technique numéro deux : les micro-victoires.',
    #     'section': 'technique_2',
    #     'short_label': '2. Les micro-victoires'}, ...]

    by_id = list_card_intros_by_shot_id(script_dict)
    # → {53: {...}, 67: {...}}  for fast lookup during render
"""
from __future__ import annotations

import re

# Strict regex : the text MUST begin with a section keyword followed by a
# numeral (FR word or digit). Optional leading "et" handles the "Et
# technique numéro cinq" pattern seen in v03_anxiete #115.
_INTRO_RE = re.compile(
    r"^\s*(?:et\s+)?"
    r"(?P<keyword>technique|[ée]tape|raison|secret|astuce|pi[èe]ge|signe|"
    r"r[èe]gle|conseil|m[ée]thode|principe)\s+"
    r"(?:num[ée]ro\s+)?"
    r"(?P<num>un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|\d+)\b"
    r"\s*[:\-—]?\s*"
    r"(?P<rest>.*?)\s*$",
    flags=re.IGNORECASE,
)

_FR_NUMERAL = {
    "un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5,
    "six": 6, "sept": 7, "huit": 8, "neuf": 9, "dix": 10,
}


def _short_label(n: int, rest: str) -> str:
    """Turn the verbose intro into a punchy "N. Title" form.

    Strips the trailing period (list-card titles aren't full sentences).
    Capitalises the first letter of `rest` ("le jeûne…" → "Le jeûne…").
    """
    rest = rest.strip().rstrip(".")
    if rest:
        rest = rest[0].upper() + rest[1:]
    return f"{n}. {rest}" if rest else f"{n}."


def detect_list_card_intros(script: dict) -> list[dict]:
    """Detect list-card intros by STRICT text-match.

    Returns a list (in shot order) of dicts with :
      - shot_id : the shot id (matches script.shots[].id)
      - n       : the technique number extracted from the text
      - idx     : 1-based sequential index (same as n in well-formed scripts)
      - text    : the original shot text
      - section : the shot section (informational only — not used to detect)
      - short_label : "N. Title" form (Title-cased, no trailing period)
    """
    out: list[dict] = []
    seq = 0
    for s in script.get("shots", []):
        text = (s.get("text") or "").strip()
        if not text:
            continue
        m = _INTRO_RE.match(text)
        if not m:
            continue
        raw_num = m.group("num").lower()
        n = int(raw_num) if raw_num.isdigit() else _FR_NUMERAL.get(raw_num)
        if n is None:
            continue
        seq += 1
        out.append({
            "shot_id": s.get("id"),
            "n": n,
            "idx": seq,
            "text": text,
            "section": s.get("section", ""),
            "short_label": _short_label(n, m.group("rest")),
        })
    return out


def list_card_intros_by_shot_id(script: dict) -> dict[int, dict]:
    """Convenience : return the same data as a {shot_id: entry} dict."""
    return {entry["shot_id"]: entry for entry in detect_list_card_intros(script)}

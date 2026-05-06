"""
shared/tts_text_normalizer.py
─────────────────────────────
Pre-TTS text normalization for Qwen3 Clone (French).

Main helper: `normalize_acronyms_for_tts(text)` — forces letter-by-letter
pronunciation of ALL-CAPS acronyms by inserting dots between letters.

Why: Qwen3 Clone in French context reads "TRI" as the word "tri" instead
of spelling it out "T-R-I". This is contextual — Qwen3 tries to pronounce
all-caps tokens as words when they form valid French syllables.

Discovered: 17/04/2026, Mounir LinkedIn post seg 2 ("...le TRI ou le CAGR.").
Previous feedback (feedback_tts_uppercase.md) claimed the opposite — verified
now that Qwen3 behavior is context-dependent on pronounceable sequences.

Fix: insert dots between letters → "T.R.I." forces each letter to be a
separate token/pause → Qwen3 spells them out.

Usage:
    from shared.tts_text_normalizer import normalize_acronyms_for_tts
    clean = normalize_acronyms_for_tts("Ajout d'indicateurs comme le TRI ou le CAGR.")
    # → "Ajout d'indicateurs comme le T.R.I. ou le C.A.G.R."
"""

import re

DEFAULT_NOT_ACRONYMS = {
    "OK",
    "AM",
    "PM",
    "I",
    "A",
    "FRANCE",
    "PARIS",
    "USA",
    "UK",
}

DEFAULT_KEEP_AS_WORD = {
    "SNCF",
    "SNC",
}


def normalize_acronyms_for_tts(
    text: str,
    min_len: int = 2,
    max_len: int = 5,
    extra_keep_as_word: set[str] | None = None,
    extra_not_acronyms: set[str] | None = None,
) -> str:
    """Insert dots between letters of ALL-CAPS acronyms to force letter-by-letter TTS.

    Args:
        text: input raw text (may contain sigles like "TRI", "CAGR", "CEO", ...)
        min_len: minimum length for acronym detection (default 2 — skip single letters)
        max_len: maximum length (default 5 — skip long words like "RESEAU" which are
                 typically not acronyms even in uppercase)
        extra_keep_as_word: acronyms to LEAVE as normal word (e.g. {"SNCF"} if you
                            want "esseenncéef" pronunciation — but Qwen3 usually
                            handles this OK with dots too)
        extra_not_acronyms: extra words to ignore (on top of DEFAULT_NOT_ACRONYMS)

    Returns:
        text with acronyms normalized: "TRI" → "T.R.I.", "CAGR" → "C.A.G.R."

    Examples:
        >>> normalize_acronyms_for_tts("Le TRI et le CAGR sont des indicateurs.")
        'Le T.R.I. et le C.A.G.R. sont des indicateurs.'

        >>> normalize_acronyms_for_tts("OK pour le CEO.")
        'OK pour le C.E.O.'

        >>> normalize_acronyms_for_tts("Moi au PEA tant attendu.")
        'Moi au P.E.A. tant attendu.'
    """
    not_acros = DEFAULT_NOT_ACRONYMS | (extra_not_acronyms or set())
    keep_word = DEFAULT_KEEP_AS_WORD | (extra_keep_as_word or set())

    pattern = re.compile(
        r"\b([A-ZÉÈÊÀÙÛÎÔÇ]{" + str(min_len) + r"," + str(max_len) + r"})\b(?=([.,;:!?\)\]]|\s|$))"
    )

    def _replace(match: re.Match) -> str:
        word = match.group(1)
        follower = match.group(2) or ""
        if word in not_acros or word in keep_word:
            return word
        dotted = ".".join(word)
        # avoid double period when acronym is immediately followed by a period
        # ("TRI." → "T.R.I." not "T.R.I..")
        # Keep trailing dot before ! or ? so Qwen3 still sees the acronym-end cue.
        if follower == ".":
            return dotted
        return dotted + "."

    return pattern.sub(_replace, text)


def _smoke_test():
    assert normalize_acronyms_for_tts("Le TRI ou le CAGR.") == "Le T.R.I. ou le C.A.G.R."
    assert normalize_acronyms_for_tts("PEA tant attendu") == "P.E.A. tant attendu"
    assert normalize_acronyms_for_tts("OK pour ça") == "OK pour ça"
    assert normalize_acronyms_for_tts("ROI KPI et CEO") == "R.O.I. K.P.I. et C.E.O."
    assert normalize_acronyms_for_tts("Mangue et BBL") == "Mangue et B.B.L."
    print("smoke OK")


if __name__ == "__main__":
    _smoke_test()

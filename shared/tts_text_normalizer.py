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


SYMBOL_FR_MAP: dict[str, str] = {
    "=": "égal",
    "≠": "différent de",
    "≈": "environ",
    "<": "inférieur à",
    ">": "supérieur à",
    "≤": "inférieur ou égal à",
    "≥": "supérieur ou égal à",
    "+": "plus",
    "*": "fois",
    "×": "fois",
    "÷": "divisé par",
    "/": "sur",
    "%": "pour cent",
    "&": "et",
    "@": "arobase",
    "#": "dièse",
    "$": "dollars",
    "€": "euros",
    "£": "livres",
    "→": "vers",
    "←": "depuis",
    "^": "puissance",
}


def normalize_symbols_for_tts(text: str, *, keep_percent_attached: bool = True) -> str:
    """Replace TTS-unsafe symbols by their French verbal equivalent.

    Why: Qwen3 Clone (FR) sometimes mispronounces ASCII symbols. E.g. "ok = ok"
    is read as "ok eq ok" (English math), not "ok égal ok". `%` may be read as
    "pour cent" OR "percent" — non-deterministic. `*` reads "asterisk". `#` reads
    "hashtag". Better : substitute pre-TTS to control pronunciation.

    Args:
        text: input raw spoken text.
        keep_percent_attached: if True, only replace `%` when it follows a digit
                               sequence and surround with space (e.g. "23%" → "23 pour cent").
                               If False, replace every `%`.

    Returns:
        text with symbols replaced. Numbers + units preserved.

    Examples:
        >>> normalize_symbols_for_tts("ok = ok")
        'ok égal ok'
        >>> normalize_symbols_for_tts("23% des étudiants")
        '23 pour cent des étudiants'
        >>> normalize_symbols_for_tts("vrai & beau")
        'vrai et beau'
        >>> normalize_symbols_for_tts("2 * 3 = 6")
        '2 fois 3 égal 6'
    """
    if not text:
        return text

    # Strip markdown bold/italic markers — they're for the visual layer, not TTS.
    out = text.replace("**", "").replace("__", "")

    # Replace em-dash / en-dash by comma+space — Qwen3 FR reads them "tiret".
    # In the middle of a sentence "X — Y" becomes "X, Y" (preserves rhythm).
    # At start "— X" becomes ", X" (then stripped by leading-punct rule below).
    out = re.sub(r"\s*[—–]\s*", ", ", out)
    out = re.sub(r"^,\s*", "", out)  # drop leading comma left by start-dash

    # Symbols handled in priority order. Note `%` is contextual (digit-attached).
    for sym, word in SYMBOL_FR_MAP.items():
        if sym == "%":
            if keep_percent_attached:
                # "23%" → "23 pour cent" but "%" alone (rare) stays as fallback
                out = re.sub(r"(\d+(?:[.,]\d+)?)\s*%", rf"\1 {word}", out)
            else:
                out = out.replace(sym, f" {word} ")
            continue
        if sym == "*":
            # only the spoken "fois" sense — leave `**` markdown alone (already stripped above)
            out = re.sub(r"(?<=\s)\*(?=\s)|(?<=\d)\s*\*\s*(?=\d)", f" {word} ", out)
            continue
        if sym == "/":
            # "/" is risky : dates (12/05) vs fractions. Only replace when whitespace around.
            out = re.sub(r"\s/\s", f" {word} ", out)
            continue
        if sym in {"+", "<", ">", "^", "=", "&", "@", "#", "$", "€", "£", "→", "←",
                   "≠", "≈", "≤", "≥", "×", "÷"}:
            out = out.replace(sym, f" {word} ")
    # Collapse double spaces
    out = re.sub(r"\s+", " ", out).strip()
    return out


def normalize_for_tts(
    text: str,
    *,
    min_len: int = 2,
    max_len: int = 5,
    extra_keep_as_word: set[str] | None = None,
    extra_not_acronyms: set[str] | None = None,
    keep_percent_attached: bool = True,
) -> str:
    """Full pre-TTS normalization pipeline : symbols → acronyms.

    Compose `normalize_symbols_for_tts` then `normalize_acronyms_for_tts`. This
    is the canonical entry point for ALL TTS engines in this repo (Qwen3 Clone,
    Chatterbox, VoiceDesign, F5-TTS).

    Why this is the entry point :
        - The acronym pass might miss symbols if invoked alone.
        - The symbol pass might leave acronym-style residues like 'I.R.M.' OK to
          re-run safely (idempotent on dotted forms).
        - One single call site reduces "I forgot to normalize" bugs.

    Examples:
        >>> normalize_for_tts("Le PEA & le TRI = la richesse.")
        'Le P.E.A. et le T.R.I. égal la richesse.'
        >>> normalize_for_tts("23% des CEO ont un T.D.A.H.")
        '23 pour cent des C.E.O. ont un T.D.A.H.'
    """
    out = normalize_symbols_for_tts(text, keep_percent_attached=keep_percent_attached)
    out = normalize_acronyms_for_tts(
        out,
        min_len=min_len,
        max_len=max_len,
        extra_keep_as_word=extra_keep_as_word,
        extra_not_acronyms=extra_not_acronyms,
    )
    return out


def _smoke_test():
    # Acronyms
    assert normalize_acronyms_for_tts("Le TRI ou le CAGR.") == "Le T.R.I. ou le C.A.G.R."
    assert normalize_acronyms_for_tts("PEA tant attendu") == "P.E.A. tant attendu"
    assert normalize_acronyms_for_tts("OK pour ça") == "OK pour ça"
    assert normalize_acronyms_for_tts("ROI KPI et CEO") == "R.O.I. K.P.I. et C.E.O."
    assert normalize_acronyms_for_tts("Mangue et BBL") == "Mangue et B.B.L."

    # Symbols
    assert normalize_symbols_for_tts("ok = ok") == "ok égal ok"
    assert normalize_symbols_for_tts("23% des étudiants") == "23 pour cent des étudiants"
    assert normalize_symbols_for_tts("vrai & beau") == "vrai et beau"
    assert normalize_symbols_for_tts("**bold** stays clean") == "bold stays clean"
    assert normalize_symbols_for_tts("a < b > c") == "a inférieur à b supérieur à c"

    # Combined
    assert "P.E.A." in normalize_for_tts("23% des PEA")
    assert "pour cent" in normalize_for_tts("23% des PEA")
    print("smoke OK")


if __name__ == "__main__":
    _smoke_test()

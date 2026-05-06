"""Tests for shared.audio_segmenter — period-counting matcher pivot.

Critical because a regression here causes shot 1 to collapse to 5ms (= the
exact bug we resolved 2026-05-01 by replacing LCS with period-counting).
"""
import pytest

from shared.audio_segmenter import (
    _match_shots_by_punctuation,
    _match_shots_to_words,
)


def _whisper_word(token: str, start: float, end: float) -> dict:
    """Helper: build a Whisper-shaped word dict."""
    return {"word": token, "start": start, "end": end}


# ── _match_shots_by_punctuation — primary matcher ─────────────────────────

class TestPunctuationMatcher:
    def test_basic_three_shots_three_periods(self):
        """Standard case: 3 shots ending with .  → 3 . tokens in transcript."""
        shots = [
            {"id": 1, "text": "Tu te réveilles."},
            {"id": 2, "text": "T'as pas envie."},
            {"id": 3, "text": "Pas envie de te lever."},
        ]
        words = [
            _whisper_word("Tu", 0.0, 0.2),
            _whisper_word("te", 0.2, 0.3),
            _whisper_word("réveilles.", 0.3, 0.7),
            _whisper_word("T", 0.8, 0.9),
            _whisper_word("'as", 0.9, 1.0),
            _whisper_word("pas", 1.0, 1.2),
            _whisper_word("envie.", 1.2, 1.6),
            _whisper_word("Pas", 1.7, 1.9),
            _whisper_word("envie", 1.9, 2.1),
            _whisper_word("de", 2.1, 2.2),
            _whisper_word("te", 2.2, 2.3),
            _whisper_word("lever.", 2.3, 2.8),
        ]
        timings = _match_shots_by_punctuation(shots, words)
        assert timings is not None
        assert len(timings) == 3
        assert timings[0].end == 0.7   # "réveilles." end
        assert timings[1].end == 1.6   # "envie." end
        assert timings[2].end == 2.8   # "lever." end
        assert timings[0].start == 0.0  # first word "Tu" start
        # No shot < 0.3s
        assert all(t.end - t.start >= 0.3 for t in timings)

    def test_handles_repeated_bigrams(self):
        """Repeated 'pas envie' bigrams (the v02 hook bug) — period count
        unambiguous, robust to repetitions."""
        shots = [
            {"id": 1, "text": "Tu te réveilles."},
            {"id": 2, "text": "T'as pas envie."},
            {"id": 3, "text": "Pas envie de te lever."},
            {"id": 4, "text": "Pas envie de bosser."},
        ]
        words = [
            _whisper_word("Tu", 0.0, 0.2),
            _whisper_word("te", 0.2, 0.3),
            _whisper_word("réveilles.", 0.3, 0.7),  # period 1 → end shot 1
            _whisper_word("T", 0.8, 0.9),
            _whisper_word("'as", 0.9, 1.0),
            _whisper_word("pas", 1.0, 1.2),
            _whisper_word("envie.", 1.2, 1.6),  # period 2 → end shot 2
            _whisper_word("Pas", 1.7, 1.9),
            _whisper_word("envie", 1.9, 2.1),
            _whisper_word("de", 2.1, 2.2),
            _whisper_word("te", 2.2, 2.3),
            _whisper_word("lever.", 2.3, 2.8),  # period 3 → end shot 3
            _whisper_word("Pas", 2.9, 3.1),
            _whisper_word("envie", 3.1, 3.3),
            _whisper_word("de", 3.3, 3.4),
            _whisper_word("bosser.", 3.4, 3.9),  # period 4 → end shot 4
        ]
        timings = _match_shots_by_punctuation(shots, words)
        assert timings is not None
        assert len(timings) == 4
        # Each shot has positive duration (the LCS bug collapsed shot 1 to 5ms here)
        for t in timings:
            assert t.end - t.start > 0.3, f"Shot {t.id} collapsed: {t.start}→{t.end}"

    def test_handles_digit_word_mismatch(self):
        """v03 #49 case: '1 goût.' transcribed as 'un goût.' by Whisper.
        Period counting doesn't care about token content."""
        shots = [
            {"id": 1, "text": "Trois saveurs."},
            {"id": 2, "text": "1 goût."},
            {"id": 3, "text": "Beaucoup de plaisir."},
        ]
        words = [
            _whisper_word("Trois", 0.0, 0.3),
            _whisper_word("saveurs.", 0.3, 0.8),
            _whisper_word("un", 0.9, 1.1),  # NOT "1" — Whisper transcribes as word
            _whisper_word("goût.", 1.1, 1.5),  # period 2 → end shot 2 OK
            _whisper_word("Beaucoup", 1.6, 2.0),
            _whisper_word("de", 2.0, 2.1),
            _whisper_word("plaisir.", 2.1, 2.7),
        ]
        timings = _match_shots_by_punctuation(shots, words)
        assert timings is not None
        # shot 2 "1 goût." should span 0.8 → 1.5 = 0.7s, NOT 0.18s like the LCS bug
        assert timings[1].end - timings[1].start > 0.5

    def test_returns_none_on_count_mismatch(self):
        """When Whisper drops a sentence boundary, period count != n_shots
        → return None to trigger fallback LCS."""
        shots = [
            {"id": 1, "text": "Salut."},
            {"id": 2, "text": "Ça va."},
        ]
        words = [
            _whisper_word("Salut", 0.0, 0.3),  # NO terminal punct
            _whisper_word("ça", 0.4, 0.5),
            _whisper_word("va.", 0.5, 0.9),
        ]
        # only 1 period in transcript, 2 expected → mismatch
        result = _match_shots_by_punctuation(shots, words)
        assert result is None

    def test_supports_question_exclamation_colon(self):
        """All accepted terminators: . ? ! … : ;"""
        shots = [
            {"id": 1, "text": "Tu sais quoi ?"},
            {"id": 2, "text": "Voilà !"},
            {"id": 3, "text": "Tu te dis :"},
        ]
        words = [
            _whisper_word("Tu", 0.0, 0.1),
            _whisper_word("sais", 0.1, 0.3),
            _whisper_word("quoi?", 0.3, 0.7),
            _whisper_word("Voilà!", 0.8, 1.3),
            _whisper_word("Tu", 1.4, 1.5),
            _whisper_word("te", 1.5, 1.6),
            _whisper_word("dis:", 1.6, 2.0),
        ]
        timings = _match_shots_by_punctuation(shots, words)
        assert timings is not None
        assert len(timings) == 3


# ── Top-level _match_shots_to_words (cascade primary → fallback) ──────────

class TestMatcherCascade:
    def test_uses_primary_when_periods_match(self):
        shots = [{"id": 1, "text": "Bonjour."}, {"id": 2, "text": "Au revoir."}]
        words = [
            _whisper_word("Bonjour.", 0.0, 0.5),
            _whisper_word("Au", 0.6, 0.7),
            _whisper_word("revoir.", 0.7, 1.2),
        ]
        timings = _match_shots_to_words(shots, words)
        assert len(timings) == 2
        assert timings[0].end == 0.5
        assert timings[1].end == 1.2

    def test_falls_back_to_lcs_on_mismatch(self):
        """Whisper missed a period → LCS fallback runs, returns something usable."""
        shots = [{"id": 1, "text": "Bonjour."}, {"id": 2, "text": "Au revoir."}]
        words = [
            _whisper_word("Bonjour", 0.0, 0.5),  # NO terminal punct (Whisper miss)
            _whisper_word("Au", 0.6, 0.7),
            _whisper_word("revoir.", 0.7, 1.2),
        ]
        timings = _match_shots_to_words(shots, words)
        # LCS fallback produces N timings; durations may be imprecise but no crash
        assert len(timings) == 2

    def test_empty_words(self):
        shots = [{"id": 1, "text": "Hello."}]
        timings = _match_shots_to_words(shots, [])
        assert len(timings) == 1
        assert timings[0].start == 0
        assert timings[0].end == 0

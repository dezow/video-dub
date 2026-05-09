"""Tests for shared.audio_utils — adaptive silence-onset trim."""
import numpy as np
import pytest

from shared.audio_utils import detect_speech_onset_s, trim_to_speech_onset


SR = 24000


def _silence(seconds: float, sr: int = SR) -> np.ndarray:
    return np.zeros(int(seconds * sr), dtype=np.float32)


def _tone(seconds: float, freq_hz: float = 200.0, amp: float = 0.3,
          sr: int = SR) -> np.ndarray:
    t = np.linspace(0, seconds, int(seconds * sr), endpoint=False, dtype=np.float32)
    return amp * np.sin(2 * np.pi * freq_hz * t)


def _click(seconds: float = 0.05, amp: float = 0.05, sr: int = SR) -> np.ndarray:
    """Quiet click — energy above noise floor but below typical speech."""
    return _tone(seconds, freq_hz=2000, amp=amp, sr=sr)


# ── detect_speech_onset_s ────────────────────────────────────────────────────


class TestDetectOnset:
    def test_silence_then_speech(self):
        audio = np.concatenate([_silence(0.3), _tone(0.5)])
        onset = detect_speech_onset_s(audio, SR)
        # Onset should be detected near 0.3 s, allow ±10 ms tolerance
        assert 0.29 <= onset <= 0.31

    def test_speech_at_zero(self):
        audio = _tone(0.5)
        onset = detect_speech_onset_s(audio, SR)
        assert onset == 0.0

    def test_only_silence_returns_none(self):
        audio = _silence(1.0)
        assert detect_speech_onset_s(audio, SR) is None

    def test_max_lookahead_limits_search(self):
        # Need ≥ min_sustained_s of speech past the onset for detection to fire.
        # Silence 0.6 s + tone 0.5 s : onset at 0.6 s, sustain 0.5 s available.
        audio = np.concatenate([_silence(0.6), _tone(0.5)])
        # Lookahead 0.2 s: doesn't reach the onset → None
        assert detect_speech_onset_s(audio, SR, max_lookahead_s=0.2) is None
        # Lookahead 1.0 s: reaches onset + has 0.4 s of tone past it → detected
        assert detect_speech_onset_s(audio, SR, max_lookahead_s=1.0) is not None

    def test_quiet_click_below_threshold_ignored(self):
        # Click at amp=0.005 → ~-46 dB, below default -40 dB → should be skipped
        audio = np.concatenate([_silence(0.1), _click(amp=0.005),
                                _silence(0.1), _tone(0.4)])
        onset = detect_speech_onset_s(audio, SR)
        # Should land near 0.25 s (silence + click + silence), not 0.10 s
        assert onset is not None and onset > 0.20

    def test_stereo_averaged(self):
        mono = np.concatenate([_silence(0.2), _tone(0.3)])
        stereo = np.stack([mono, mono], axis=1)
        onset = detect_speech_onset_s(stereo, SR)
        assert 0.19 <= onset <= 0.21


# ── trim_to_speech_onset ─────────────────────────────────────────────────────


class TestTrim:
    def test_leaves_target_lead(self):
        # Onset at 0.40 s → comfortably within default max_trim_s=0.5 lookahead
        audio = np.concatenate([_silence(0.40), _tone(0.5)])
        trimmed, applied = trim_to_speech_onset(audio, SR, target_lead_s=0.05)
        # 0.40 s onset - 0.05 s lead = trim 0.35 s
        assert 0.33 <= applied <= 0.36
        expected_len = int((0.40 + 0.5 - 0.35) * SR)
        assert abs(len(trimmed) - expected_len) <= int(0.02 * SR)

    def test_never_eats_real_content(self):
        """The deep800 case: speech starts at 0.15 s, 0.4 s blind trim ate 0.25 s
        of real content. With adaptive trim and target_lead_s=0.05, we keep at
        least 0.10 s of audio before the speech window."""
        audio = np.concatenate([_silence(0.15), _tone(2.0)])
        trimmed, applied = trim_to_speech_onset(audio, SR, target_lead_s=0.05)
        # Trim should be at most 0.10 s (0.15 - 0.05)
        assert applied <= 0.11
        # Speech (tone) duration must be preserved (roughly)
        # Original tone: 2.0 s. Trimmed audio includes ~0.05 s lead + 2.0 s tone
        assert len(trimmed) >= int(2.0 * SR)

    def test_speech_at_zero_no_trim(self):
        audio = _tone(0.5)
        trimmed, applied = trim_to_speech_onset(audio, SR)
        assert applied == 0.0
        assert len(trimmed) == len(audio)

    def test_only_silence_returns_unchanged(self):
        audio = _silence(0.6)
        trimmed, applied = trim_to_speech_onset(audio, SR)
        assert applied == 0.0
        assert len(trimmed) == len(audio)

    def test_max_trim_safety_floor(self):
        """If onset is past max_trim_s, treat as 'no speech found' and keep all."""
        audio = np.concatenate([_silence(0.8), _tone(0.5)])
        trimmed, applied = trim_to_speech_onset(audio, SR, max_trim_s=0.3)
        # Onset at 0.8 s, but lookahead capped at 0.3 s → no speech found → no trim
        assert applied == 0.0
        assert len(trimmed) == len(audio)

    def test_negative_max_trim_raises(self):
        with pytest.raises(ValueError):
            trim_to_speech_onset(_tone(0.1), SR, max_trim_s=-1.0)

    def test_realistic_deep800_pattern(self):
        """Mimic deep800_chunk_1: 0.10 s silence, then immediate loud speech."""
        audio = np.concatenate([_silence(0.10), _tone(2.0, amp=0.35)])
        trimmed, applied = trim_to_speech_onset(
            audio, SR, target_lead_s=0.05, max_trim_s=0.5,
        )
        # Trim ~0.05 s, NOT 0.4 s — content preserved
        assert 0.03 <= applied <= 0.07

    def test_realistic_youtube500_pattern(self):
        """youtube500_chunk_1 pattern: short click, long silence, then speech.
        With sustain detection, the brief click is rejected and onset is
        correctly placed at the start of real speech."""
        audio = np.concatenate([
            _click(0.10, amp=0.04),    # ~-28 dB click — brief, NOT sustained
            _silence(0.50),
            _tone(2.0, amp=0.30),      # speech at 0.60 s — sustained
        ])
        trimmed, applied = trim_to_speech_onset(
            audio, SR, target_lead_s=0.05, max_trim_s=0.7,
        )
        # Speech at 0.60 s, lead 0.05 s → trim ~0.55 s. Click skipped.
        assert 0.50 <= applied <= 0.60, f"got {applied}"
        # Speech (2 s of tone) preserved
        assert len(trimmed) >= int(2.0 * SR)

    def test_brief_click_alone_skipped(self):
        """A 50 ms click followed by silence → no sustained speech → no trim."""
        audio = np.concatenate([_click(0.05, amp=0.05), _silence(0.5)])
        trimmed, applied = trim_to_speech_onset(audio, SR, max_trim_s=0.4)
        assert applied == 0.0  # detector returns None → no trim
        assert len(trimmed) == len(audio)

"""Tests for shared.ffmpeg_utils — anchor frame detection pivot.

`find_anchor_audio_time` is the heart of the B3 anchor-frame strategy
(LinkedIn cut-mode). A regression here regresses Mounir-quality output.
"""

import pytest

from shared.ffmpeg_utils import find_anchor_audio_time


class TestFindAnchorAudioTime:
    def test_picks_last_inter_phrase_silence(self, synth_audio_factory):
        """3 speech segments separated by 2 silences. Anchor = last silence midpoint."""
        # Speech at 0-1s, 2-3s, 4-5s. Silences: 1-2s and 3-4s. Total 6s.
        audio = synth_audio_factory(
            duration_s=6.0,
            segments=[(0.0, 1.0), (2.0, 1.0), (4.0, 1.0)],
        )
        # pad_end=0.3 → exclude region after t=5.6s. Both gaps are well before.
        # Last gap is 3.0-4.0s → midpoint 3.5s
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.2)
        assert 3.3 < t < 3.7, f"expected ~3.5s, got {t}"

    def test_excludes_fade_zone(self, synth_audio_factory):
        """Silence near the end (in fade zone) must be excluded."""
        # Speech at 0-1s, 2-3s. Last gap = 3.0-5.0s but inside fade zone (last 0.4s)
        # cutoff = duration - pad_end - 0.1 = 5.0 - 0.3 - 0.1 = 4.6s
        # So gap 3.0-5.0s is NOT acceptable (ends after 4.6).
        # But there's an earlier gap 1.0-2.0s — should pick THAT.
        audio = synth_audio_factory(
            duration_s=5.0,
            segments=[(0.0, 1.0), (2.0, 1.0)],
        )
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.2)
        # Earlier gap 1.0-2.0s → midpoint 1.5s
        assert 1.3 < t < 1.7

    def test_returns_negative_when_no_acceptable_silence(self, synth_audio_factory):
        """Continuous speech with no inter-phrase gap → no anchor → -1."""
        audio = synth_audio_factory(
            duration_s=3.0,
            segments=[(0.0, 3.0)],  # pure speech, no silence
        )
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.2)
        assert t < 0, f"expected -1 (no silence found), got {t}"

    def test_min_silence_dur_filter(self, synth_audio_factory):
        """Tiny gaps (<min_silence_dur) must be filtered out."""
        # Speech 0-1s, tiny pause 1-1.1s (only 0.1s), speech 1.1-3s
        audio = synth_audio_factory(
            duration_s=3.0,
            segments=[(0.0, 1.0), (1.1, 1.9)],
        )
        # Default min=0.2 → 0.1s gap rejected → no anchor
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.2)
        assert t < 0

        # min=0.05 → accepts → midpoint ~1.05s
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.05)
        assert 1.0 < t < 1.1

    def test_skips_initial_silence(self, synth_audio_factory):
        """Silence before t=0.5s (warm-up zone) must NOT be picked."""
        # Pure silence 0-2s, speech 2-3s. Cutoff < 2.7s. The "initial" silence
        # 0-2s starts at 0, which fails the s > 0.5 filter.
        audio = synth_audio_factory(
            duration_s=3.0,
            segments=[(2.0, 1.0)],  # speech only at the end
        )
        t = find_anchor_audio_time(audio, pad_end=0.3, min_silence_dur=0.2)
        # The big silence 0-2s starts at 0 → filtered (s > 0.5 required)
        # So only candidates would be... none → -1
        assert t < 0

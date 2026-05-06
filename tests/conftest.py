"""Shared pytest fixtures."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def root_dir() -> Path:
    """Project root directory."""
    return ROOT


@pytest.fixture
def fixtures_dir(tmp_path: Path) -> Path:
    """Per-test temporary fixtures directory (auto-cleaned)."""
    d = tmp_path / "fixtures"
    d.mkdir()
    return d


def synth_silence_audio(path: Path, duration_s: float = 3.0, sr: int = 24000) -> Path:
    """Synthesize a flat silent WAV file (used by ffmpeg_utils tests)."""
    import numpy as np
    import soundfile as sf

    n = int(duration_s * sr)
    sf.write(str(path), np.zeros(n, dtype=np.float32), sr)
    return path


def synth_speech_with_gaps(
    path: Path,
    segments: list[tuple[float, float]],  # list of (start, duration) for "speech" tones
    total_dur: float,
    sr: int = 24000,
    tone_freq: float = 220.0,
    amplitude: float = 0.3,
) -> Path:
    """Synthesize a fake "speech" WAV: tones at given segments, silence elsewhere.

    Used to test inter-phrase silence detection (find_anchor_audio_time).
    """
    import numpy as np
    import soundfile as sf

    n_total = int(total_dur * sr)
    data = np.zeros(n_total, dtype=np.float32)
    for start, dur in segments:
        s_idx = int(start * sr)
        e_idx = min(int((start + dur) * sr), n_total)
        t = np.arange(e_idx - s_idx) / sr
        data[s_idx:e_idx] = amplitude * np.sin(2 * np.pi * tone_freq * t)
    sf.write(str(path), data, sr)
    return path


@pytest.fixture
def synth_audio_factory(fixtures_dir: Path):
    """Factory: build synthetic WAV files for tests."""
    counter = [0]

    def _make(*, duration_s: float = 3.0, segments: list[tuple[float, float]] | None = None):
        counter[0] += 1
        path = fixtures_dir / f"synth_{counter[0]:03d}.wav"
        if segments is None:
            return synth_silence_audio(path, duration_s=duration_s)
        return synth_speech_with_gaps(path, segments=segments, total_dur=duration_s)

    return _make

"""Audio helpers shared across the project (TTS post-processing, silence detection).

`trim_to_speech_onset` was added 2026-05-09 after a v02 deep800 microlearning
incident: the previous blind ``TRIM_S = 0.4`` in ``clone_icl_all.py`` ate the
first words ('Tu te ré…') because Qwen3 happened to start speaking at 0.15 s
on that seed, while it normally starts ~0.65 s in. See the rejection note in
``projects/microlearning_youtube/output/output_manifest.json`` for the full
post-mortem. The adaptive trim below replaces that fragile assumption with a
silence-energy detector that never crosses the speech onset.
"""
from __future__ import annotations

import numpy as np


def detect_speech_onset_s(
    data: np.ndarray,
    sr: int,
    *,
    silence_thresh_db: float = -40.0,
    win_s: float = 0.01,
    max_lookahead_s: float | None = None,
    min_sustained_s: float = 0.30,
    sustain_min_ratio: float = 0.80,
) -> float | None:
    """Return the time (s) where speech starts (first window with sustained energy).

    A window qualifies as the speech onset if its RMS exceeds the threshold
    AND at least ``sustain_min_ratio`` of the following ``min_sustained_s``
    seconds of windows are also above the threshold. This filters out brief
    TTS click/breath artifacts (typically <100 ms) while still detecting real
    speech which sustains energy >150 ms even on a short syllable.

    Returns ``None`` if no speech is found within ``max_lookahead_s`` (or in
    the whole file if None). Multi-channel input is averaged across channels.
    """
    if data.ndim > 1:
        data = data.mean(axis=1)
    win = max(1, int(win_s * sr))
    n_total = len(data) // win
    if max_lookahead_s is not None:
        n_total = min(n_total, int(max_lookahead_s / win_s))
    if n_total <= 0:
        return None

    # Pre-compute RMS dB per window (vectorized → fast on long files)
    usable = n_total * win
    frames = data[:usable].astype(np.float64).reshape(n_total, win)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    rms_db = 20 * np.log10(np.maximum(rms, 1e-9))
    above = rms_db > silence_thresh_db

    sustain_wins = max(1, int(min_sustained_s / win_s))
    if n_total < sustain_wins:
        return None
    # Slide a window of `sustain_wins` and find first index where the leading
    # frame is above + ≥ sustain_min_ratio of frames in the window are above
    for i in range(n_total - sustain_wins + 1):
        if above[i] and above[i:i + sustain_wins].mean() >= sustain_min_ratio:
            return i * win_s
    return None


def trim_to_speech_onset(
    data: np.ndarray,
    sr: int,
    *,
    target_lead_s: float = 0.05,
    max_trim_s: float = 0.5,
    silence_thresh_db: float = -40.0,
    win_s: float = 0.01,
) -> tuple[np.ndarray, float]:
    """Trim leading silence/click to leave ``target_lead_s`` of pre-speech silence.

    Behaviour
    ---------
    - If speech is found within ``max_trim_s``, trims up to
      ``onset - target_lead_s`` (clamped to ≥ 0). The returned audio always
      contains every sample at and after the speech onset → no content loss.
    - If no speech is found in ``max_trim_s``, returns the audio unchanged.
      We prefer keeping content over a blind safety trim.
    - Multi-channel input is preserved (trim applied to leading frames only).

    Returns ``(trimmed_data, trim_seconds_applied)``.
    """
    if max_trim_s < 0:
        raise ValueError("max_trim_s must be ≥ 0")
    # Look further than max_trim_s so the sustain-detector has room to confirm
    # speech *past* the trim boundary (the onset could land at exactly max_trim_s).
    SUSTAIN_MARGIN_S = 0.30
    onset_s = detect_speech_onset_s(
        data, sr,
        silence_thresh_db=silence_thresh_db,
        win_s=win_s,
        max_lookahead_s=max_trim_s + SUSTAIN_MARGIN_S,
    )
    if onset_s is None or onset_s > max_trim_s:
        return data, 0.0
    trim_s = max(0.0, onset_s - target_lead_s)
    trim_samples = int(trim_s * sr)
    if trim_samples <= 0:
        return data, 0.0
    return data[trim_samples:], trim_s

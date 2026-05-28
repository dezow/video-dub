"""
shared/audio_segmenter.py
─────────────────────────
Segment a full narration audio into per-shot clips using Whisper word timestamps.

Pipeline:
  1. Transcribe full audio with faster-whisper (word-level timestamps)
  2. Match each shot's text to the transcript using fuzzy word matching
  3. Cut the audio at matched boundaries with small padding
  4. Save per-shot clips + timings JSON

Usage:
    from shared.audio_segmenter import segment_narration

    timings = segment_narration(
        audio_path="segments/v02/full_voice.wav",
        shots=[{"id": 1, "text": "Tu te réveilles..."}, ...],
        output_dir="segments/v02/",
        voice_name="podcast100",
    )

CLI:
    python shared/audio_segmenter.py \\
        --audio segments/v02/full_voice_podcast100.wav \\
        --script scripts/script_v02_dopamine.json \\
        --voice-name podcast100 \\
        --output-dir segments/v02/
"""

import argparse
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class ShotTiming:
    id: int
    start: float
    end: float
    text: str
    n_words_matched: int = 0
    output_file: str = ""


def _transcribe_with_timestamps(audio_path: str, language: str = "fr") -> list[dict]:
    """Transcribe audio with faster-whisper and return word-level timestamps.

    Returns list of {"word": str, "start": float, "end": float}
    """
    # Use faster-whisper directly (same as 02_asr)
    os.environ.setdefault("HF_HOME", str(ROOT / "workspace" / ".cache" / "huggingface"))

    from faster_whisper import WhisperModel

    model = WhisperModel(
        "large-v3",
        device="cuda",
        compute_type="float16",
        download_root=str(ROOT / "workspace" / ".cache" / "huggingface"),
    )

    segments, info = model.transcribe(
        audio_path,
        language=language,
        word_timestamps=True,
        vad_filter=True,
    )

    words = []
    for segment in segments:
        for word in segment.words:
            words.append(
                {
                    "word": word.word.strip(),
                    "start": round(word.start, 3),
                    "end": round(word.end, 3),
                }
            )

    return words


def _normalize_text(text: str) -> list[str]:
    """Normalize text into words for matching (lowercase, strip punctuation)."""
    import re

    text = text.lower()
    text = re.sub(r"[«»\"'`\-—…,;:!?.()\[\]{}]", " ", text)
    return [w for w in text.split() if w]


_TERMINAL_PUNCT = (".", "?", "!", "…", ":", ";")


def _match_shots_by_punctuation(shots: list[dict], words: list[dict]) -> list[ShotTiming] | None:
    """Map shots to Whisper words by ordinal terminal-punctuation boundaries.

    Microlearning shots end with a pause-inducing punctuation (. ? ! … : ;).
    TTS produces a natural silence at each such boundary, and Whisper preserves
    the punctuation attached to the final token (`réveilles.`, `dis :`). The
    N-th terminal-punctuation token in the chunk transcript marks the end of
    the N-th shot.

    This is the primary matcher because it's deterministic: it doesn't depend
    on token-level fuzzy matching, so it survives:
      - Repeated bigrams ("pas envie" × 4) that confuse LCS
      - Digits transcribed as words ("1" → "un")
      - Apostrophe asymmetry between script ("T'as" → tas) and Whisper
        (emits "T", "'as" as separate tokens)
      - Voice-pace differences (deep800 6% faster than deep600)

    Returns None when count of terminal-punctuation tokens != len(shots),
    so the caller can fall back to LCS.
    """
    period_idx = []
    for i, w in enumerate(words):
        token = w["word"].strip().rstrip("\"'")
        if token and any(token.endswith(p) for p in _TERMINAL_PUNCT):
            period_idx.append(i)

    if len(period_idx) != len(shots):
        return None

    timings = []
    cursor = round(words[0]["start"], 3) if words else 0.0
    for shot, p_i in zip(shots, period_idx):
        end_time = round(words[p_i]["end"], 3)
        timings.append(
            ShotTiming(
                id=shot["id"],
                start=cursor,
                end=end_time,
                text=shot["text"],
                n_words_matched=len(shot["text"].split()),  # all matched ordinally
            )
        )
        cursor = end_time
    return timings


def _match_shots_to_words(shots: list[dict], words: list[dict]) -> list[ShotTiming]:
    """Match shots to Whisper words.

    Two-tier strategy:
      1. Ordinal punctuation matcher (`_match_shots_by_punctuation`) — primary.
         Robust to repeated tokens, digits, voice-pace variations.
      2. SequenceMatcher LCS — fallback when Whisper drops a sentence boundary
         (rare, fast speech or merged punctuation).

    The LCS fallback uses global sequence alignment so insertions/deletions
    don't cascade. Replaced the proportional matcher (commit c0de56b) which
    spread error uniformly. Replaced the pre-13/04 greedy matcher which drifted
    on long inputs.
    """
    primary = _match_shots_by_punctuation(shots, words)
    if primary is not None:
        return primary
    # Fallback to LCS when punctuation count mismatches
    import re as _re
    from difflib import SequenceMatcher

    timings = []
    total_words = len(words)

    if total_words == 0:
        for shot in shots:
            timings.append(
                ShotTiming(id=shot["id"], start=0, end=0, text=shot["text"], n_words_matched=0)
            )
        return timings

    _STRIP_RE = _re.compile(r"[«»\"'’`\-—…,;:!?.()\[\]{} ]+")

    def _tokens(text: str) -> list[str]:
        # Single canonical tokenizer: lowercase, strip ALL punctuation including
        # apostrophes (so "T'as" → "tas"), split on whitespace remnants.
        s = _STRIP_RE.sub(" ", text.lower())
        return [w for w in s.split() if w]

    flat_script: list[tuple[str, int]] = []
    for shot_idx, shot in enumerate(shots):
        for w in _tokens(shot["text"]):
            flat_script.append((w, shot_idx))
    if not flat_script:
        for shot in shots:
            timings.append(
                ShotTiming(id=shot["id"], start=0, end=0, text=shot["text"], n_words_matched=0)
            )
        return timings

    script_norm = [w for w, _ in flat_script]
    whisper_norm = [_tokens(w["word"])[0] if _tokens(w["word"]) else "" for w in words]

    matcher = SequenceMatcher(a=script_norm, b=whisper_norm, autojunk=False)
    script_to_whisper = [-1] * len(flat_script)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                script_to_whisper[i1 + k] = j1 + k

    # Forward-fill then backward-fill unaligned positions, preserving monotonic
    # order across the script. Each unaligned word inherits the next aligned
    # neighbor's index (clamped to be ≥ previous), which guarantees that shot
    # boundaries never go backwards in time.
    next_aligned = [-1] * len(flat_script)
    nxt = -1
    for k in range(len(flat_script) - 1, -1, -1):
        if script_to_whisper[k] >= 0:
            nxt = script_to_whisper[k]
        next_aligned[k] = nxt

    prev_aligned = [-1] * len(flat_script)
    prv = -1
    for k in range(len(flat_script)):
        if script_to_whisper[k] >= 0:
            prv = script_to_whisper[k]
        prev_aligned[k] = prv

    resolved = [0] * len(flat_script)
    last_idx = 0
    for k in range(len(flat_script)):
        if script_to_whisper[k] >= 0:
            cand = script_to_whisper[k]
        elif next_aligned[k] >= 0:
            cand = next_aligned[k]
        elif prev_aligned[k] >= 0:
            cand = prev_aligned[k]
        else:
            cand = 0
        cand = max(cand, last_idx)
        cand = min(cand, total_words - 1)
        resolved[k] = cand
        last_idx = cand

    # Each shot's start = its first script word's mapped Whisper word time.
    # Each shot's end = next shot's start (or end of last Whisper word for the
    # final shot). This means a shot's END is naturally the next shot's START,
    # so a partially-unaligned shot (last word missed) inherits the correct end
    # from the next shot's first word — no fragile last-word lookup.
    shot_first_aligned: list[bool] = []
    shot_first_wi: list[int] = []
    shot_n_matched: list[int] = []
    for i, shot in enumerate(shots):
        my_indices = [k for k, (_, sid) in enumerate(flat_script) if sid == i]
        if not my_indices:
            shot_first_aligned.append(False)
            shot_first_wi.append(shot_first_wi[-1] if shot_first_wi else 0)
            shot_n_matched.append(0)
            continue
        first_k = my_indices[0]
        shot_first_aligned.append(script_to_whisper[first_k] >= 0)
        shot_first_wi.append(resolved[first_k])
        shot_n_matched.append(sum(1 for k in my_indices if script_to_whisper[k] >= 0))

    # End-time strategy (single source of truth, no double assignment).
    # See refactor notes (T3 2026-05-11) :
    #   - Aligned next shot → use next.first_word.start (clean boundary).
    #   - Unaligned next shot → use end of the last word in this shot's
    #     range (.end, never .start — `.start` collapses to start_time when
    #     wi_end == wi_start, producing zero-duration shots that
    #     `_redistribute_unreliable` then has to paper over).
    #   - Floor : if math still collapses (single-word shot with adjacent
    #     unaligned next), force minimum 0.01s duration to keep the
    #     shot present in the timeline rather than zero-len.
    for i, shot in enumerate(shots):
        wi_start = shot_first_wi[i]
        if i + 1 < len(shots):
            if shot_first_aligned[i + 1]:
                # Next shot's first matched word marks our clean boundary.
                end_time = round(words[shot_first_wi[i + 1]]["start"], 3)
            else:
                # Next shot unaligned : fall back to .end of last word in
                # our shot's range. `.start` here is wrong because it
                # equals start_time when wi_end == wi_start.
                wi_end = max(wi_start, shot_first_wi[i + 1] - 1)
                end_time = round(words[wi_end]["end"], 3)
        else:
            end_time = round(words[total_words - 1]["end"], 3)

        start_time = round(words[wi_start]["start"], 3)
        # Zero-duration guard : force at least 10 ms so downstream
        # consumers (scene renderer, ffmpeg) never see end == start.
        if end_time <= start_time:
            end_time = round(words[min(wi_start, total_words - 1)]["end"], 3)
            if end_time <= start_time:
                end_time = round(start_time + 0.01, 3)

        timings.append(
            ShotTiming(
                id=shot["id"],
                start=start_time,
                end=end_time,
                text=shot["text"],
                n_words_matched=shot_n_matched[i],
            )
        )

    return timings


def _redistribute_unreliable(timings: list, shots: list, audio_end: float) -> None:
    """Spread runs of unreliable shots proportionally across reliable anchors.

    A shot is "reliable" only when a substantial fraction of its script words
    got matched to Whisper words (≥50%, floor 2). A single match in a 10-word
    shot is likely a false positive on a common token (un/le/à) and shouldn't
    anchor the timeline. Unreliable runs get redistributed proportionally to
    their character count between the nearest reliable anchors. Trailing runs
    use `audio_end` as the anchor-after.
    """
    n = len(timings)

    def _shot_word_count(text: str) -> int:
        import re as _re

        s = _re.sub(r"[«»\"'’`\-—…,;:!?.()\[\]{} ]+", " ", text.lower())
        return len([w for w in s.split() if w])

    reliable = []
    for i in range(n):
        wc = _shot_word_count(shots[i]["text"]) if i < len(shots) else 0
        if wc == 0:
            reliable.append(False)
            continue
        threshold = max(2, wc // 2) if wc > 2 else 1
        reliable.append(timings[i].n_words_matched >= threshold)

    j = 0
    while j < n:
        if reliable[j]:
            j += 1
            continue
        run_start = j
        while j < n and not reliable[j]:
            j += 1
        run_end = j  # exclusive
        anchor_before = timings[run_start - 1].end if run_start > 0 else timings[run_start].start
        if run_end < n:
            anchor_after = timings[run_end].start
        else:
            anchor_after = audio_end
        if anchor_after <= anchor_before:
            anchor_after = anchor_before + 0.01
        run_chars = [max(1, len(timings[k].text)) for k in range(run_start, run_end)]
        total_chars = sum(run_chars)
        cursor = anchor_before
        budget = anchor_after - anchor_before
        for idx, k in enumerate(range(run_start, run_end)):
            slice_dur = budget * run_chars[idx] / total_chars
            timings[k].start = round(cursor, 3)
            timings[k].end = round(cursor + slice_dur, 3)
            cursor += slice_dur

    # Snap shot boundaries: shot N+1.start must equal shot N.end (no gap, no
    # overlap). Silence between phrases is absorbed by the earlier shot so the
    # image stays on screen until the next phrase starts.
    for k in range(n - 1):
        if timings[k].end > timings[k + 1].start:
            mid = round((timings[k].end + timings[k + 1].start) / 2, 3)
            timings[k].end = mid
            timings[k + 1].start = mid
        elif timings[k].end < timings[k + 1].start:
            timings[k].end = timings[k + 1].start


def _cut_audio(
    audio_path: str,
    timings: list[ShotTiming],
    output_dir: str,
    voice_name: str,
    padding: float = 0.05,
) -> list[ShotTiming]:
    """Cut the full audio into per-shot clips based on timings."""
    import soundfile as sf

    data, sr = sf.read(audio_path)
    total_duration = len(data) / sr

    for i, timing in enumerate(timings):
        # Apply small padding to avoid cutting mid-phoneme
        start = max(0, timing.start - padding)
        # End: use next shot's start if available, else timing.end + padding
        if i + 1 < len(timings):
            end = min(total_duration, timings[i + 1].start)
        else:
            end = total_duration

        start_sample = int(start * sr)
        end_sample = int(end * sr)

        clip = data[start_sample:end_sample]
        out_path = Path(output_dir) / f"shot_{timing.id:02d}_voice_{voice_name}.wav"
        sf.write(str(out_path), clip, sr)

        timing.start = round(start, 3)
        timing.end = round(end, 3)
        timing.output_file = out_path.name

    return timings


def segment_narration(
    audio_path: str,
    shots: list[dict],
    output_dir: str,
    voice_name: str = "podcast100",
    language: str = "fr",
    padding: float = 0.05,
) -> list[ShotTiming]:
    """Full pipeline: transcribe → match → cut → save timings.

    Args:
        audio_path: Path to full narration WAV
        shots: List of {"id": int, "text": str} dicts (from script)
        output_dir: Where to save per-shot clips
        voice_name: Voice identifier for file naming
        language: Language code for Whisper
        padding: Seconds of padding before each cut point

    Returns:
        List of ShotTiming with start/end times and output file paths
    """
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    # Step 1: Transcribe
    print(f"  Transcribing {Path(audio_path).name}...", flush=True)
    words = _transcribe_with_timestamps(audio_path, language=language)
    print(f"  → {len(words)} words detected", flush=True)

    # Step 2: Match shots to word timestamps
    print(f"  Matching {len(shots)} shots to transcript...", flush=True)
    timings = _match_shots_to_words(shots, words)

    # Step 3: Cut audio
    print(f"  Cutting {len(timings)} clips...", flush=True)
    timings = _cut_audio(audio_path, timings, output_dir, voice_name, padding)

    # Step 4: Save timings JSON
    # Voice-scoped filename so episodes with multiple voices (youtube500 /
    # deep600 / deep800) don't clobber each other. Generic
    # `voice_timings.json` is also written for legacy callers but the
    # voice-scoped one is the canonical path used by the assembler.
    timings_path = Path(output_dir) / f"voice_timings_{voice_name}.json"
    timings_data = {
        "source": Path(audio_path).name,
        "voice_name": voice_name,
        "language": language,
        "n_transcript_words": len(words),
        "shots": [asdict(t) for t in timings],
    }
    timings_path.write_text(
        json.dumps(timings_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    # Legacy mirror — keep the unsuffixed file in sync so older tooling
    # still finds it. The assembler MUST read the voice-scoped one.
    legacy_path = Path(output_dir) / "voice_timings.json"
    legacy_path.write_text(
        json.dumps(timings_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(f"  → Saved {timings_path.name} (+legacy mirror)", flush=True)

    # Step 5: Validation
    import soundfile as sf

    total_dur = sf.info(audio_path).duration
    covered = sum(t.end - t.start for t in timings)
    print(
        f"  Total audio: {total_dur:.1f}s | Covered: {covered:.1f}s | Gap: {total_dur - covered:.1f}s"
    )

    low_match = [t for t in timings if t.n_words_matched < len(_normalize_text(t.text)) * 0.4]
    if low_match:
        print(f"  ⚠ {len(low_match)} shots with low match rate: {[t.id for t in low_match]}")

    return timings


def segment_narration_chunked(
    chunk_dir: str,
    voice_name: str,
    shots: list[dict],
    trim_s: float = 0.4,
    language: str = "fr",
    trim_method: str = "blind",
    adaptive_lead_first_s: float = 0.15,
    adaptive_lead_other_s: float = 0.25,
    adaptive_max_trim_s: float = 1.5,
    adaptive_thresh_db: float = -40.0,
) -> list[ShotTiming]:
    """Segment narration using individual chunk files for accurate per-shot timing.

    Instead of transcribing the full concatenated audio (which fails with 100+
    shots due to cascading matching errors), this function:
      1. Detects chunk files (_chunk_{voice}_{i}.wav) on disk
      2. Reconstructs the same shot-to-chunk mapping used by clone_icl_all.py
      3. Transcribes each chunk independently with Whisper
      4. Matches the chunk's shots to the chunk's words (small window = reliable)
      5. Applies cumulative offset to reconstruct global timestamps

    Args:
        chunk_dir: Directory containing _chunk_{voice}_{i}.wav files
        voice_name: Voice identifier (e.g. "deep600")
        shots: Full list of shot dicts from script
        trim_s: Seconds trimmed from start of each chunk (used when
            ``trim_method=="blind"``). Must match the value baked into
            ``full_voice_<voice>.wav``.
        language: Language code for Whisper
        trim_method: ``"blind"`` for legacy uniform trim, ``"adaptive"`` to
            apply silence-onset detection per chunk (must match the method
            used to build ``full_voice_<voice>.wav`` — see clone_icl_all.py).
        adaptive_lead_first_s, adaptive_lead_other_s, adaptive_max_trim_s,
        adaptive_thresh_db: pass-through to ``trim_to_speech_onset`` when
            ``trim_method=="adaptive"`` — keep these in sync with the values
            in clone_icl_all.py so timings match the audio.

    Returns:
        List of ShotTiming with accurate global timestamps
    """
    import soundfile as sf

    chunk_dir = Path(chunk_dir)

    # Detect chunk files (exclude _best backup files from retries)
    import re as _re

    chunk_files = sorted(
        [
            f
            for f in chunk_dir.glob(f"_chunk_{voice_name}_*.wav")
            if _re.match(r"_chunk_.+_\d+\.wav$", f.name)
        ],
        key=lambda f: int(f.stem.split("_")[-1]),
    )
    n_chunks = len(chunk_files)
    if n_chunks == 0:
        raise FileNotFoundError(f"No chunk files found: _chunk_{voice_name}_*.wav in {chunk_dir}")

    # Reconstruct shot-to-chunk mapping (same logic as clone_icl_all.split_into_chunks)
    chunk_size = len(shots) // n_chunks
    ranges = []
    for i in range(n_chunks):
        start = i * chunk_size
        end = (i + 1) * chunk_size if i < n_chunks - 1 else len(shots)
        ranges.append((start, end))

    if trim_method == "adaptive":
        from shared.audio_utils import trim_to_speech_onset
        trim_label = (
            f"adaptive (thresh={adaptive_thresh_db}dB, "
            f"max={adaptive_max_trim_s}s, "
            f"lead1={adaptive_lead_first_s}s, leadN={adaptive_lead_other_s}s)"
        )
    elif trim_method == "blind":
        trim_label = f"blind {trim_s}s"
    else:
        raise ValueError(f"trim_method must be 'blind' or 'adaptive', got {trim_method!r}")

    print(
        f"  Chunked segmentation: {n_chunks} chunks, {len(shots)} shots, "
        f"trim={trim_label}",
        flush=True,
    )

    # Load Whisper model once for all chunks
    os.environ.setdefault("HF_HOME", str(ROOT / "workspace" / ".cache" / "huggingface"))
    from faster_whisper import WhisperModel

    _model = WhisperModel(
        "large-v3",
        device="cuda",
        compute_type="float16",
        download_root=str(ROOT / "workspace" / ".cache" / "huggingface"),
    )

    all_timings = []
    cumulative_offset = 0.0

    # PID-keyed tmp file so two concurrent runs (different processes on
    # the same voice/episode) never overwrite each other's trimmed WAV
    # mid-transcribe. T9 fix 2026-05-11. The collision was a pure race
    # window (file written → Whisper read) so it surfaced rarely, but
    # could silently corrupt timings if it hit.
    # Same-process threading is NOT safe (same PID, same filename) —
    # callers must serialize or use multiprocessing.
    import os as _os
    tmp_path = chunk_dir / f"_tmp_trimmed_{voice_name}_pid{_os.getpid()}.wav"

    try:
        for chunk_idx, (chunk_file, (shot_start, shot_end)) in enumerate(
            zip(chunk_files, ranges)
        ):
            chunk_shots = shots[shot_start:shot_end]

            # Read chunk, trim, write temp for Whisper
            data, sr = sf.read(str(chunk_file))
            if trim_method == "adaptive":
                lead = (adaptive_lead_first_s if chunk_idx == 0
                        else adaptive_lead_other_s)
                trimmed_data, _applied = trim_to_speech_onset(
                    data, sr,
                    target_lead_s=lead,
                    max_trim_s=adaptive_max_trim_s,
                    silence_thresh_db=adaptive_thresh_db,
                )
            else:
                trim_samples = int(trim_s * sr)
                trimmed_data = data[trim_samples:]
            trimmed_duration = len(trimmed_data) / sr

            sf.write(str(tmp_path), trimmed_data, sr)

            # Transcribe trimmed chunk with Whisper
            segments_iter, _info = _model.transcribe(
                str(tmp_path),
                language=language,
                word_timestamps=True,
                vad_filter=False,
                beam_size=5,
            )
            words = []
            for seg in segments_iter:
                for w in seg.words:
                    words.append(
                        {"word": w.word.strip(),
                         "start": round(w.start, 3),
                         "end": round(w.end, 3)}
                    )

            # Match shots to words using proportional budget (robust, no cascade)
            chunk_timings = _match_shots_to_words(chunk_shots, words)

            # Apply cumulative offset for global timestamps
            for t in chunk_timings:
                t.start = round(t.start + cumulative_offset, 3)
                t.end = round(t.end + cumulative_offset, 3)

            print(
                f"    Chunk {chunk_idx + 1}/{n_chunks}: "
                f"shots {shot_start + 1}-{shot_end}, "
                f"{len(chunk_shots)} shots, {trimmed_duration:.1f}s, "
                f"offset={cumulative_offset:.1f}s",
                flush=True,
            )

            all_timings.extend(chunk_timings)
            cumulative_offset += trimmed_duration
    finally:
        # Always clean up the PID-keyed tmp WAV, even if Whisper raised
        # mid-loop. Otherwise a transcribe crash leaves a multi-MB file
        # in chunk_dir for every interrupted run. T9 fix 2026-05-11.
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass  # cleanup failure is non-fatal — file lingers, that's it

    # Redistribute unreliable runs across reliable anchors using global
    # timestamps (after cumulative offset). audio_end = total trimmed duration.
    _redistribute_unreliable(all_timings, shots, audio_end=cumulative_offset)

    # Fix shot boundaries: ensure no overlaps, each shot ends at next shot's start
    for i in range(len(all_timings) - 1):
        if all_timings[i].end > all_timings[i + 1].start:
            all_timings[i].end = all_timings[i + 1].start

    # Anchor first shot at t=0. After trim, the audio starts with shot 1's
    # first phoneme — any positive offset is Whisper's word-onset detection,
    # not silence we want to skip.
    if all_timings and all_timings[0].start > 0:
        all_timings[0].start = 0.0

    # Safety net for the LCS fallback path: any shot < MIN_SHOT_DUR steals
    # from the next shot. The primary punctuation matcher does not produce
    # short shots, so this is essentially a no-op when periods aligned.
    MIN_SHOT_DUR = 0.4
    n = len(all_timings)
    for i in range(n):
        dur = all_timings[i].end - all_timings[i].start
        if dur >= MIN_SHOT_DUR:
            continue
        if i + 1 < n:
            next_dur = all_timings[i + 1].end - all_timings[i + 1].start
            available = next_dur - MIN_SHOT_DUR
            if available > 0:
                steal = min(MIN_SHOT_DUR - dur, available)
                new_boundary = round(all_timings[i].end + steal, 3)
                all_timings[i].end = new_boundary
                all_timings[i + 1].start = new_boundary

    # Save timings JSON
    timings_path = chunk_dir / f"voice_timings_{voice_name}.json"
    timings_data = {
        "source": f"full_voice_{voice_name}.wav",
        "voice_name": voice_name,
        "language": language,
        "method": "chunked_whisper_punctuation_v2",
        "trim_method": trim_method,
        "trim_params": (
            {
                "silence_thresh_db": adaptive_thresh_db,
                "max_trim_s": adaptive_max_trim_s,
                "lead_first_chunk_s": adaptive_lead_first_s,
                "lead_other_chunk_s": adaptive_lead_other_s,
            }
            if trim_method == "adaptive"
            else {"trim_s": trim_s}
        ),
        "n_chunks": n_chunks,
        "total_duration": round(cumulative_offset, 3),
        "shots": [asdict(t) for t in all_timings],
    }
    timings_path.write_text(
        json.dumps(timings_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(
        f"  → Saved {timings_path.name} ({len(all_timings)} shots, {cumulative_offset:.1f}s)",
        flush=True,
    )

    # Validation
    durations = [t.end - t.start for t in all_timings]
    short = [t for t in all_timings if (t.end - t.start) < 0.3]
    if short:
        print(f"  ⚠ {len(short)} shots < 0.3s: {[t.id for t in short[:10]]}")
    else:
        print(
            f"  ✅ All {len(all_timings)} shots >= 0.3s (min={min(durations):.2f}s, max={max(durations):.2f}s)"
        )

    return all_timings


def main():
    parser = argparse.ArgumentParser(description="Segment narration audio into per-shot clips")
    parser.add_argument("--audio", required=True, help="Full narration WAV path")
    parser.add_argument("--script", required=True, help="Script JSON path")
    parser.add_argument(
        "--voice-name", default="podcast100", help="Voice identifier for file naming"
    )
    parser.add_argument("--output-dir", help="Output directory (default: same as audio)")
    parser.add_argument("--language", default="fr", help="Language for Whisper")
    args = parser.parse_args()

    script = json.loads(Path(args.script).read_text(encoding="utf-8"))
    shots = script.get("shots", [])
    if not shots:
        # Try scenes format
        for sc in script.get("scenes", []):
            for ln in sc.get("lines", []):
                shots.append({"id": len(shots) + 1, "text": ln["text"]})

    output_dir = args.output_dir or str(Path(args.audio).parent)

    timings = segment_narration(args.audio, shots, output_dir, args.voice_name, args.language)

    print(f"\nDone: {len(timings)} clips saved to {output_dir}")
    for t in timings:
        print(
            f"  Shot {t.id:02d}: {t.start:.1f}s → {t.end:.1f}s ({t.end - t.start:.1f}s) [{t.n_words_matched} words matched]"
        )


if __name__ == "__main__":
    main()

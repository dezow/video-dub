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
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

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

    model = WhisperModel("large-v3", device="cuda", compute_type="float16",
                         download_root=str(ROOT / "workspace" / ".cache" / "huggingface"))

    segments, info = model.transcribe(
        audio_path,
        language=language,
        word_timestamps=True,
        vad_filter=True,
    )

    words = []
    for segment in segments:
        for word in segment.words:
            words.append({
                "word": word.word.strip(),
                "start": round(word.start, 3),
                "end": round(word.end, 3),
            })

    return words


def _normalize_text(text: str) -> list[str]:
    """Normalize text into words for matching (lowercase, strip punctuation)."""
    import re
    text = text.lower()
    text = re.sub(r"[«»\"'`\-—…,;:!?.()\[\]{}]", " ", text)
    return [w for w in text.split() if w]


def _match_shots_to_words(shots: list[dict], words: list[dict]) -> list[ShotTiming]:
    """Match each shot's text to consecutive words in the transcript.

    Uses greedy sequential matching: shot 1 consumes words from the start,
    shot 2 picks up where shot 1 left off, etc.
    """
    timings = []
    word_idx = 0
    total_words = len(words)

    for shot in shots:
        shot_words = _normalize_text(shot["text"])
        n_shot_words = len(shot_words)

        if word_idx >= total_words:
            # No more transcript words — extrapolate from last known position
            last_end = words[-1]["end"] if words else 0
            timings.append(ShotTiming(
                id=shot["id"], start=last_end, end=last_end,
                text=shot["text"], n_words_matched=0,
            ))
            continue

        start_time = words[word_idx]["start"]

        # Consume approximately n_shot_words from the transcript
        # Use fuzzy matching: try to match at least 60% of words
        matched = 0
        scan_idx = word_idx
        transcript_words_norm = [w["word"].strip().lower().strip(".,;:!?") for w in words]

        for sw in shot_words:
            # Find this word in upcoming transcript words (look ahead up to 5 positions)
            found = False
            for look_ahead in range(min(5, total_words - scan_idx)):
                tw = transcript_words_norm[scan_idx + look_ahead] if (scan_idx + look_ahead) < total_words else ""
                if sw in tw or tw in sw or (len(sw) > 2 and sw[:3] == tw[:3]):
                    scan_idx = scan_idx + look_ahead + 1
                    matched += 1
                    found = True
                    break
            if not found:
                # Skip this shot word, advance transcript by 1
                scan_idx = min(scan_idx + 1, total_words)

        end_idx = min(scan_idx, total_words) - 1
        end_time = words[end_idx]["end"] if end_idx >= 0 and end_idx < total_words else start_time

        timings.append(ShotTiming(
            id=shot["id"], start=start_time, end=end_time,
            text=shot["text"], n_words_matched=matched,
        ))

        word_idx = scan_idx

    return timings


def _cut_audio(audio_path: str, timings: list[ShotTiming], output_dir: str,
               voice_name: str, padding: float = 0.05) -> list[ShotTiming]:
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


def segment_narration(audio_path: str, shots: list[dict], output_dir: str,
                      voice_name: str = "podcast100", language: str = "fr",
                      padding: float = 0.05) -> list[ShotTiming]:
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
    timings_path = Path(output_dir) / "voice_timings.json"
    timings_data = {
        "source": Path(audio_path).name,
        "voice_name": voice_name,
        "language": language,
        "n_transcript_words": len(words),
        "shots": [asdict(t) for t in timings],
    }
    timings_path.write_text(json.dumps(timings_data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  → Saved {timings_path.name}", flush=True)

    # Step 5: Validation
    import soundfile as sf
    total_dur = sf.info(audio_path).duration
    covered = sum(t.end - t.start for t in timings)
    print(f"  Total audio: {total_dur:.1f}s | Covered: {covered:.1f}s | Gap: {total_dur - covered:.1f}s")

    low_match = [t for t in timings if t.n_words_matched < len(_normalize_text(t.text)) * 0.4]
    if low_match:
        print(f"  ⚠ {len(low_match)} shots with low match rate: {[t.id for t in low_match]}")

    return timings


def main():
    parser = argparse.ArgumentParser(description="Segment narration audio into per-shot clips")
    parser.add_argument("--audio", required=True, help="Full narration WAV path")
    parser.add_argument("--script", required=True, help="Script JSON path")
    parser.add_argument("--voice-name", default="podcast100", help="Voice identifier for file naming")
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
        print(f"  Shot {t.id:02d}: {t.start:.1f}s → {t.end:.1f}s ({t.end-t.start:.1f}s) [{t.n_words_matched} words matched]")


if __name__ == "__main__":
    main()

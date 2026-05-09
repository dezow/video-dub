#!/usr/bin/env python3
"""Re-trim existing TTS chunks with the adaptive silence-onset detector.

Use this when ``clone_icl_all.py``'s trim logic was changed and you want to
re-derive ``full_voice_<voice>.wav`` from the already-generated raw chunks
WITHOUT re-running Qwen3 (saves GPU + preserves the exact same TTS output).

Backups of the previous full_voice and voice_timings files are kept under
``_pretrim_v<N>.<ext>`` (versioned, never deleted).

Usage::

    python scripts/batch/retrim_episode_voice.py --episode v02_dopamine --voice deep800
"""
from __future__ import annotations

import argparse
import shutil
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.audio_utils import trim_to_speech_onset

SEGMENTS = ROOT / "projects" / "microlearning_youtube" / "segments"

# Mirror the values used in clone_icl_all.py
SILENCE_THRESH_DB = -40.0
MAX_TRIM_S = 1.5
LEAD_FIRST_CHUNK_S = 0.15
LEAD_OTHER_CHUNK_S = 0.25


def _next_pretrim_version(seg_dir: Path, voice: str) -> int:
    """Find the next free _pretrim_v<N> suffix for backups."""
    n = 1
    while (seg_dir / f"full_voice_{voice}_pretrim_v{n}.wav").exists():
        n += 1
    return n


def retrim(episode: str, voice: str, dry_run: bool = False) -> Path | None:
    seg_dir = SEGMENTS / episode
    if not seg_dir.exists():
        sys.exit(f"ERROR: {seg_dir} not found")

    chunks = sorted(seg_dir.glob(f"_chunk_{voice}_*.wav"),
                    key=lambda p: int(p.stem.rsplit("_", 1)[-1]))
    if not chunks:
        sys.exit(f"ERROR: no _chunk_{voice}_*.wav under {seg_dir}")

    full_wav = seg_dir / f"full_voice_{voice}.wav"
    print(f"[retrim] {episode}/{voice}: {len(chunks)} chunks, "
          f"current full_voice = {full_wav.name}")

    # Apply adaptive trim
    trimmed = []
    sr = None
    trim_log: list[tuple[int, float, float, float]] = []  # (idx, dur, applied, new_dur)
    for i, cp in enumerate(chunks):
        data, csr = sf.read(str(cp))
        if sr is None:
            sr = csr
        elif csr != sr:
            sys.exit(f"ERROR: sample-rate mismatch on {cp.name}: {csr} vs {sr}")
        lead = LEAD_FIRST_CHUNK_S if i == 0 else LEAD_OTHER_CHUNK_S
        new_data, applied = trim_to_speech_onset(
            data, sr,
            target_lead_s=lead,
            max_trim_s=MAX_TRIM_S,
            silence_thresh_db=SILENCE_THRESH_DB,
        )
        old_dur = len(data) / sr
        new_dur = len(new_data) / sr
        trim_log.append((i + 1, old_dur, applied, new_dur))
        print(f"  chunk {i + 1}: {old_dur:.2f}s → {new_dur:.2f}s "
              f"(trim {applied:.3f}s, lead {lead:.2f}s)")
        trimmed.append(new_data)

    full_data = np.concatenate(trimmed)
    new_total = len(full_data) / sr
    print(f"[retrim] new full_voice duration: {new_total:.2f}s "
          f"(vs old {sf.info(str(full_wav)).duration:.2f}s) "
          f"diff {new_total - sf.info(str(full_wav)).duration:+.2f}s")

    if dry_run:
        print("[retrim] DRY-RUN — no files written")
        return None

    # Backup current full_voice + voice_timings before overwriting
    n = _next_pretrim_version(seg_dir, voice)
    backup_wav = seg_dir / f"full_voice_{voice}_pretrim_v{n}.wav"
    shutil.copy2(str(full_wav), str(backup_wav))
    print(f"[retrim] backup: {full_wav.name} → {backup_wav.name}")

    timings_path = seg_dir / f"voice_timings_{voice}.json"
    if timings_path.exists():
        backup_t = seg_dir / f"voice_timings_{voice}_pretrim_v{n}.json"
        shutil.copy2(str(timings_path), str(backup_t))
        print(f"[retrim] backup: {timings_path.name} → {backup_t.name}")

    # Write new full_voice
    sf.write(str(full_wav), full_data, sr)
    print(f"[retrim] wrote {full_wav}")

    # Update / create a small note file recording the operation
    note_path = seg_dir / f"voice_manifest_{voice}_retrim_log.txt"
    with note_path.open("a") as f:
        f.write(f"\n{datetime.now().isoformat()} — adaptive retrim "
                f"(thresh={SILENCE_THRESH_DB}dB, max={MAX_TRIM_S}s, "
                f"lead1={LEAD_FIRST_CHUNK_S}s, leadN={LEAD_OTHER_CHUNK_S}s)\n")
        for idx, old, applied, new in trim_log:
            f.write(f"  chunk {idx}: {old:.2f} → {new:.2f}s, trim {applied:.3f}s\n")
        f.write(f"  total: {new_total:.2f}s\n")

    return full_wav


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--episode", required=True,
                   help="Episode dir name (e.g. v02_dopamine)")
    p.add_argument("--voice", required=True,
                   help="Voice tag (e.g. deep800)")
    p.add_argument("--dry-run", action="store_true",
                   help="Compute new durations but write nothing")
    args = p.parse_args()
    retrim(args.episode, args.voice, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())

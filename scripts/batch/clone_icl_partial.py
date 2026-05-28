"""Re-roll specific chunks of an episode's TTS (keeps the others intact).

Use case: phonetic fixes — edit the script for a few shots, then regenerate
ONLY the chunks that contain those shots. Avoids re-rolling the whole episode
(8 chunks × 30 s ≈ 4 min) when you only need to fix 5 shots.

Usage:
    .venv/bin/python scripts/batch/clone_icl_partial.py \\
        --episode v05_procrastination \\
        --voice youtube500 \\
        --chunks 1,2,3,5,7

The script reads the same VOICES + EPISODES + split_into_chunks logic as
clone_icl_all.py, so chunk boundaries stay consistent. After regen, it
re-concatenates ALL 8 chunks → full_voice_<voice>.wav.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from scripts.batch.clone_icl_all import (  # noqa: E402
    VOICES,
    EPISODES,
    PROJECTS,
    split_into_chunks,
    clone_icl_chunk,
    get_ref_text,
    MAX_CHARS_PER_CHUNK,
)


def parse_chunks(spec: str) -> list[int]:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-")
            out.extend(range(int(a), int(b) + 1))
        elif part:
            out.append(int(part))
    return sorted(set(out))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True, choices=list(EPISODES))
    ap.add_argument("--voice", required=True, choices=list(VOICES))
    ap.add_argument("--chunks", required=True,
                    help="Comma-separated 1-based chunk ids (e.g. 1,3,5 or 1-3,5)")
    ap.add_argument("--seed", type=int, default=-1,
                    help="Fixed seed (-1 = auto-retry 0,1,2)")
    ap.add_argument("--no-concat", action="store_true",
                    help="Skip full_voice rebuild after chunk regen")
    args = ap.parse_args()

    import soundfile as sf
    import numpy as np

    script_path = EPISODES[args.episode]
    script = json.loads(script_path.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    n_chunks = max(4, len(full_text) // MAX_CHARS_PER_CHUNK + 1)
    chunks = split_into_chunks(shots, n_chunks)

    target = parse_chunks(args.chunks)
    invalid = [c for c in target if c < 1 or c > n_chunks]
    if invalid:
        sys.exit(f"Invalid chunk ids {invalid} (have {n_chunks} chunks)")

    seg_dir = PROJECTS / "segments" / args.episode
    voice = args.voice
    ref_path = VOICES[voice]["ref"]
    ref_text = get_ref_text(ref_path)

    print(f"Episode: {args.episode}  Voice: {voice}")
    print(f"Total chunks: {n_chunks}  Re-rolling: {target}")
    print(f"Ref: {ref_path.name}  ({len(ref_text)} chars text)")

    for ci in target:
        chunk = chunks[ci - 1]
        chunk_text = chunk["text"]
        chunk_path = seg_dir / f"_chunk_{voice}_{ci}.wav"
        backup = seg_dir / f"_chunk_{voice}_{ci}_pre_phonetic_fix.wav"
        if chunk_path.exists() and not backup.exists():
            shutil.copy2(chunk_path, backup)
            print(f"  chunk {ci}: backup → {backup.name}")
        print(f"\n[chunk {ci}] shots {chunk['from']}-{chunk['to']} "
              f"({len(chunk_text)} chars)")
        print(f"  text preview: {chunk_text[:160]!r}…")

        # Retry seeds 0,1,2 if too long
        MAX_RETRIES = 3 if args.seed < 0 else 1
        expected = len(chunk_text) / 20
        max_dur = expected * 2.5
        t0 = time.time()
        success = False
        for attempt in range(MAX_RETRIES):
            seed = args.seed if args.seed >= 0 else attempt
            clone_icl_chunk(chunk_text, ref_path, ref_text, chunk_path, seed=seed)
            info = sf.info(str(chunk_path))
            print(f"    seed={seed}: {info.duration:.1f}s in {time.time()-t0:.0f}s")
            if info.duration <= max_dur:
                success = True
                break
            print(f"    -> TOO LONG (max {max_dur:.0f}s), retry")
        if not success:
            print(f"  ⚠ all retries hit cap, kept last result")

    if args.no_concat:
        return 0

    # Re-concat all chunks → full_voice
    print(f"\n[concat] All {n_chunks} chunks → full_voice_{voice}.wav")
    parts = []
    sr = None
    for ci in range(1, n_chunks + 1):
        p = seg_dir / f"_chunk_{voice}_{ci}.wav"
        a, this_sr = sf.read(str(p))
        if sr is None:
            sr = this_sr
        parts.append(a)
    full = np.concatenate(parts) if parts else np.array([])
    full_wav = seg_dir / f"full_voice_{voice}.wav"
    sf.write(str(full_wav), full, sr)
    print(f"  → {full_wav.name}  ({len(full)/sr:.1f}s)")
    print(f"\nNext: re-segment with shared.audio_segmenter to update voice_timings.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

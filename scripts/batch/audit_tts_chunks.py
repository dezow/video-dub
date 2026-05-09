#!/usr/bin/env python3
"""Audit TTS chunks for past truncations caused by the blind TRIM_S=0.4 logic.

For every ``_chunk_<voice>_<N>.wav`` under ``projects/microlearning_youtube/segments/``,
detect the actual speech onset and compare it to the historical 0.4 s blind trim.

Verdicts
--------
- **TRUNCATED**: speech onset < 0.40 s → the blind trim ate ``(0.40 - onset)`` s
  of the chunk's first word(s). For chunk 1 this means missing content at the
  episode start; for chunks 2+ it means a missing first word at a chunk
  boundary (mid-episode glitch).
- **RISK**:      0.40 ≤ onset < 0.50 — narrow margin, may sound clipped.
- **OK**:        onset ≥ 0.50 — safe.
- **NO_SPEECH**: no window above the silence threshold within ``--max-lookahead``.

The audit is read-only. It prints a summary table; pass ``--csv path.csv`` to
also write a machine-readable file (path stays under /media/adam/ssd1to/).

Usage
-----
    python scripts/batch/audit_tts_chunks.py
    python scripts/batch/audit_tts_chunks.py --episode v02_dopamine
    python scripts/batch/audit_tts_chunks.py --csv projects/_tts_chunks_audit.csv
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.audio_utils import detect_speech_onset_s

SEGMENTS = ROOT / "projects" / "microlearning_youtube" / "segments"

CHUNK_PATTERN = re.compile(r"_chunk_(?P<voice>[^_]+)_(?P<idx>\d+)\.wav$")

HISTORICAL_TRIM_S = 0.4   # what clone_icl_all.py used to apply, blindly
RISK_MARGIN_S = 0.10      # onset between 0.4 and 0.5 = narrow margin


def classify(onset_s: float | None) -> str:
    if onset_s is None:
        return "NO_SPEECH"
    if onset_s < HISTORICAL_TRIM_S:
        return "TRUNCATED"
    if onset_s < HISTORICAL_TRIM_S + RISK_MARGIN_S:
        return "RISK"
    return "OK"


def audit_chunk(path: Path, max_lookahead_s: float, thresh_db: float) -> dict:
    data, sr = sf.read(str(path))
    onset_s = detect_speech_onset_s(
        data, sr,
        silence_thresh_db=thresh_db,
        max_lookahead_s=max_lookahead_s,
    )
    return {
        "path": str(path.relative_to(ROOT)),
        "episode": path.parent.name,
        "voice": CHUNK_PATTERN.search(path.name).group("voice"),
        "chunk_idx": int(CHUNK_PATTERN.search(path.name).group("idx")),
        "duration_s": round(len(data) / sr, 2),
        "onset_s": round(onset_s, 3) if onset_s is not None else None,
        "historical_trim_s": HISTORICAL_TRIM_S,
        "ate_content_s": (
            round(HISTORICAL_TRIM_S - onset_s, 3)
            if onset_s is not None and onset_s < HISTORICAL_TRIM_S
            else 0.0
        ),
        "verdict": classify(onset_s),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--episode", help="Restrict to one episode dir (e.g. v02_dopamine)")
    p.add_argument("--voice", help="Restrict to one voice (e.g. deep800)")
    p.add_argument("--csv", help="Optional CSV output path (must be under /media/adam/ssd1to/)")
    p.add_argument("--max-lookahead", type=float, default=2.0,
                   help="Search range in seconds (default 2.0). Some TTS chunks "
                        "have >1 s of click+silence before real speech.")
    p.add_argument("--thresh-db", type=float, default=-40.0,
                   help="Silence threshold in dB (default -40)")
    args = p.parse_args()

    if not SEGMENTS.exists():
        print(f"ERROR: {SEGMENTS} not found", file=sys.stderr)
        return 2

    chunks: list[Path] = []
    eps = [SEGMENTS / args.episode] if args.episode else sorted(SEGMENTS.iterdir())
    for ep_dir in eps:
        if not ep_dir.is_dir():
            continue
        for f in sorted(ep_dir.glob("_chunk_*_*.wav")):
            m = CHUNK_PATTERN.search(f.name)
            if not m:
                continue
            if args.voice and m.group("voice") != args.voice:
                continue
            chunks.append(f)

    if not chunks:
        print("No chunks matched. Nothing to audit.")
        return 0

    rows = [audit_chunk(c, args.max_lookahead, args.thresh_db) for c in chunks]

    # Print summary table
    counts = {"TRUNCATED": 0, "RISK": 0, "OK": 0, "NO_SPEECH": 0}
    print(f"{'episode':<24} {'voice':<12} {'#':>3} {'dur':>6} "
          f"{'onset':>7} {'ate':>6} verdict")
    print("-" * 75)
    for r in rows:
        counts[r["verdict"]] += 1
        onset_str = f"{r['onset_s']:.3f}" if r["onset_s"] is not None else "  -  "
        print(f"{r['episode']:<24} {r['voice']:<12} {r['chunk_idx']:>3} "
              f"{r['duration_s']:>6.1f} {onset_str:>7} "
              f"{r['ate_content_s']:>5.3f}  {r['verdict']}")
    print("-" * 75)
    print(f"Total {len(rows)} chunks: "
          + " | ".join(f"{k}={v}" for k, v in counts.items()))

    # Per-episode breakdown of TRUNCATED chunks
    if counts["TRUNCATED"]:
        print("\nTRUNCATED chunks (action needed):")
        for r in rows:
            if r["verdict"] == "TRUNCATED":
                print(f"  - {r['episode']} / {r['voice']} chunk {r['chunk_idx']}: "
                      f"ate {r['ate_content_s']*1000:.0f} ms of speech")

    if args.csv:
        out = Path(args.csv).resolve()
        if not str(out).startswith("/media/adam/ssd1to/"):
            print(f"ERROR: CSV must be under /media/adam/ssd1to/ — got {out}",
                  file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV written: {out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

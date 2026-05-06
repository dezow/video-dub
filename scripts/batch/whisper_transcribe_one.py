#!/usr/bin/env python3
"""Transcribe a single audio file with faster-whisper large-v3.

Defaults to GPU + int8_float16 (low VRAM ~1.5 GB) so it can coexist with
ComfyUI's Flux 2 batches. Falls back to CPU automatically if CUDA OOMs.

Outputs next to the input:
  - <input>.txt   — plain transcript (one line per segment)
  - <input>.json  — full segments with timestamps + lineage
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from faster_whisper import WhisperModel

# CRITICAL: keep model cache on ssd1to, NEVER on OS disk (~/.cache/huggingface)
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
MODEL_CACHE = REPO_ROOT / "workspace" / ".cache" / "whisper"


def transcribe(
    input_path: Path,
    model_size: str = "large-v3",
    device: str = "cuda",
    compute_type: str = "int8_float16",
    language: str | None = None,
) -> None:
    print(f"[whisper] input: {input_path}")
    print(f"[whisper] model={model_size} device={device} compute={compute_type}")
    print(f"[whisper] cache: {MODEL_CACHE} (ssd1to)")
    t0 = time.time()
    try:
        model = WhisperModel(
            model_size, device=device, compute_type=compute_type, download_root=str(MODEL_CACHE)
        )
    except Exception as e:
        if device == "cuda":
            print(f"[whisper] CUDA load failed ({e}), falling back to CPU")
            device = "cpu"
            compute_type = "int8"
            model = WhisperModel(
                model_size, device=device, compute_type=compute_type, download_root=str(MODEL_CACHE)
            )
        else:
            raise
    load_s = time.time() - t0
    print(f"[whisper] model loaded in {load_s:.1f}s")

    t0 = time.time()
    segments, info = model.transcribe(
        str(input_path),
        language=language,
        beam_size=5,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )
    seg_list = []
    for seg in segments:
        seg_list.append(
            {
                "start": round(seg.start, 2),
                "end": round(seg.end, 2),
                "text": seg.text.strip(),
            }
        )
        print(f"  [{seg.start:7.2f} → {seg.end:7.2f}] {seg.text.strip()}")
    elapsed = time.time() - t0
    print(f"[whisper] transcribed in {elapsed:.1f}s")
    print(f"[whisper] detected language={info.language} (prob={info.language_probability:.2f})")

    txt_path = input_path.with_suffix(input_path.suffix + ".txt")
    json_path = input_path.with_suffix(input_path.suffix + ".json")
    txt_path.write_text("\n".join(s["text"] for s in seg_list) + "\n", encoding="utf-8")
    full_text = " ".join(s["text"] for s in seg_list)
    json_path.write_text(
        json.dumps(
            {
                "input_file": str(input_path),
                "model": model_size,
                "device": device,
                "compute_type": compute_type,
                "language": info.language,
                "language_probability": round(info.language_probability, 3),
                "duration_s": round(info.duration, 2),
                "transcription_elapsed_s": round(elapsed, 2),
                "full_text": full_text,
                "segments": seg_list,
                "transcribed_at": datetime.now().isoformat(timespec="seconds"),
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"[whisper] ✓ {txt_path.name}  ({len(full_text)} chars, {len(seg_list)} segments)")
    print(f"[whisper] ✓ {json_path.name}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("input", help="path to audio file (m4a/wav/mp3/...)")
    p.add_argument("--model", default="large-v3")
    p.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    p.add_argument(
        "--compute-type",
        default="int8_float16",
        help="cuda: int8_float16 (low VRAM) / float16 / float32 ; cpu: int8 / float32",
    )
    p.add_argument("--language", default=None, help="auto-detect if omitted (e.g. fr, en)")
    args = p.parse_args()

    input_path = Path(args.input).resolve()
    if not input_path.exists():
        sys.exit(f"❌ input not found: {input_path}")

    transcribe(
        input_path,
        model_size=args.model,
        device=args.device,
        compute_type=args.compute_type,
        language=args.language,
    )


if __name__ == "__main__":
    main()

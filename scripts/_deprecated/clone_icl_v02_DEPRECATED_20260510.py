#!/usr/bin/env python3
"""Clone ICL voices for V02 Dopamine — chunked method (validated on deep800).

Pipeline per ref:
  1. Transcribe 14s ref WAV with faster-whisper -> ref_text (persisted to .txt)
  2. Split script into 4 chunks at shot boundaries (~700 chars each)
  3. Clone ICL each chunk (max_tokens=2048, avoids hallucination/stretching)
  4. Concatenate 4 chunks -> full audio
  5. Segment via Whisper -> 24 per-shot clips + manifest

Usage:
  python scripts/batch/clone_icl_v02.py

Requires:
  - .venv/ for faster-whisper transcription
  - .venv_qwen_tts/ for Qwen3 Clone (subprocess)
  - ~8 GB VRAM (ComfyUI must be stopped)
"""

import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

SCRIPT_PATH = ROOT / "projects/microlearning_youtube/scripts/script_v02_dopamine.json"
SEG_DIR = ROOT / "projects/microlearning_youtube/segments/v02_dopamine"
TESTS_DIR = SEG_DIR / "_voice_tests"
VENV_QWEN = str(ROOT / ".venv_qwen_tts/bin/python")
CLONE_SCRIPT = str(ROOT / "04_tts/tts_qwen_clone.py")

MAX_TOKENS = 2048
N_CHUNKS = 4

REFS = {
    "youtube500": TESTS_DIR / "_ref_youtube500_14s.wav",
    "deep600": TESTS_DIR / "_ref_deep600_14s.wav",
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def split_into_chunks(shots, n_chunks=4):
    """Split shots into N chunks at shot boundaries. Returns list of text strings."""
    chunk_size = len(shots) // n_chunks
    chunks = []
    for i in range(n_chunks):
        start = i * chunk_size
        end = (i + 1) * chunk_size if i < n_chunks - 1 else len(shots)
        text = " ".join(s["text"] for s in shots[start:end])
        chunks.append({"text": text, "shots_from": start + 1, "shots_to": end})
    return chunks


def transcribe_ref(ref_path: Path) -> str:
    """Transcribe a ref WAV with faster-whisper, return full text."""
    from shared.audio_segmenter import _transcribe_with_timestamps

    words = _transcribe_with_timestamps(str(ref_path), language="fr")
    return " ".join(w["word"] for w in words)


def clone_icl(text: str, ref_audio: Path, ref_text: str, output: Path):
    """Run Qwen3 Clone ICL via subprocess (max_tokens=2048)."""
    result = subprocess.run(
        [
            VENV_QWEN,
            CLONE_SCRIPT,
            "--text",
            text,
            "--ref-audio",
            str(ref_audio),
            "--ref-text",
            ref_text,
            "--language",
            "French",
            "--max-tokens",
            str(MAX_TOKENS),
            "--temperature",
            "0.9",
            "--repetition-penalty",
            "1.05",
            "--output",
            str(output),
        ],
        capture_output=True,
        text=True,
        cwd=str(ROOT),
        timeout=600,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Clone ICL failed: {result.stderr[-500:]}")
    return output


def concat_wavs(parts: list[Path], output: Path):
    """Concatenate WAV files using ffmpeg."""
    list_file = output.parent / "_concat_list.txt"
    list_file.write_text("\n".join(f"file '{p.resolve()}'" for p in parts))
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(list_file),
            "-c",
            "copy",
            str(output),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    list_file.unlink()


def main():
    log(f"=== V02 ICL CLONE — CHUNKED ({N_CHUNKS} chunks, max_tokens={MAX_TOKENS}) ===")

    script = json.loads(SCRIPT_PATH.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    chunks = split_into_chunks(shots, N_CHUNKS)
    log(f"Script: {len(shots)} shots, {len(full_text)} chars")
    for i, c in enumerate(chunks):
        log(f"  Chunk {i + 1}: shots {c['shots_from']}-{c['shots_to']}, {len(c['text'])} chars")

    # Check ComfyUI
    try:
        r = subprocess.run(["pgrep", "-f", "comfyui/main.py"], capture_output=True, text=True)
        if r.stdout.strip():
            log("ERROR: ComfyUI running — kill it first (needs ~8GB VRAM)")
            sys.exit(1)
    except Exception:
        pass

    TESTS_DIR.mkdir(parents=True, exist_ok=True)
    import soundfile as sf

    for voice_name, ref_path in REFS.items():
        log(f"\n{'=' * 50}")
        log(f"Voice: {voice_name} | Ref: {ref_path.name}")

        if not ref_path.exists():
            log(f"  ERROR: ref not found: {ref_path}")
            continue

        # Step 1: Transcribe ref (or load cached)
        txt_path = ref_path.with_suffix(".txt")
        if txt_path.exists() and txt_path.stat().st_size > 10:
            ref_text = txt_path.read_text().strip()
            log(f"  Ref text (cached): {len(ref_text)} chars")
        else:
            log("  Transcribing ref...")
            t0 = time.time()
            ref_text = transcribe_ref(ref_path)
            txt_path.write_text(ref_text)
            log(f"  Ref text: {len(ref_text)} chars in {time.time() - t0:.0f}s")

        # Step 2: Clone each chunk
        output_path = TESTS_DIR / f"full_clone_{voice_name}_icl_v3.wav"
        if output_path.exists():
            info = sf.info(str(output_path))
            log(f"  Already exists: {output_path.name} ({info.duration:.1f}s) — skipping")
            continue

        chunk_paths = []
        total_t0 = time.time()
        for i, chunk in enumerate(chunks):
            chunk_path = TESTS_DIR / f"_chunk_{voice_name}_{i + 1}.wav"
            log(
                f"  Chunk {i + 1}/{N_CHUNKS}: {len(chunk['text'])} chars (shots {chunk['shots_from']}-{chunk['shots_to']})..."
            )
            t0 = time.time()
            clone_icl(chunk["text"], ref_path, ref_text, chunk_path)
            info = sf.info(str(chunk_path))
            log(f"    -> {info.duration:.1f}s in {time.time() - t0:.0f}s")
            chunk_paths.append(chunk_path)

        # Step 3: Concatenate
        log(f"  Concatenating {N_CHUNKS} chunks...")
        concat_wavs(chunk_paths, output_path)
        info = sf.info(str(output_path))
        log(
            f"  Full: {info.duration:.1f}s ({output_path.stat().st_size // 1024}K) in {time.time() - total_t0:.0f}s"
        )

        # Cleanup temp chunks
        for p in chunk_paths:
            p.unlink(missing_ok=True)

        # Step 4: Manifest
        chunk_durations = []
        # Re-read before cleanup... actually they're deleted. Log from memory.
        manifest = {
            "source_method": "qwen3_clone_icl_chunked",
            "ref_audio": ref_path.name,
            "ref_text_file": txt_path.name,
            "episode": "v02_dopamine",
            "voice_name": voice_name,
            "n_shots": len(shots),
            "n_chunks": N_CHUNKS,
            "full_text_chars": len(full_text),
            "max_tokens_per_chunk": MAX_TOKENS,
            "total_duration": round(info.duration, 2),
            "sample_rate": info.samplerate,
            "temperature": 0.9,
            "repetition_penalty": 1.05,
            "generated_at": datetime.now().isoformat(),
        }
        manifest_path = TESTS_DIR / f"manifest_clone_{voice_name}_icl_v3.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
        log(f"  Manifest: {manifest_path.name}")

    log("\n=== DONE ===")
    log("Listen in viewer, then promote good voices:")
    log("  cp _voice_tests/full_clone_X_icl_v3.wav full_voice_X.wav")
    log("  python shared/audio_segmenter.py --audio ... --script ... --voice-name X")


if __name__ == "__main__":
    main()

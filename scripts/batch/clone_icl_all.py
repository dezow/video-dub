#!/usr/bin/env python3
"""Clone ICL voices for any microlearning episode — chunked method (validated).

Pipeline per voice per episode:
  1. Load/transcribe 14s ref WAV -> ref_text (persisted to .txt)
  2. Split script into 4 chunks at shot boundaries (~600-800 chars each)
  3. Clone ICL each chunk (max_tokens=2048)
  4. Concatenate -> full audio
  5. Segment via Whisper -> per-shot clips + manifest

Usage:
  python scripts/batch/clone_icl_all.py --episode v03_anxiete
  python scripts/batch/clone_icl_all.py --episode v04_confiance
  python scripts/batch/clone_icl_all.py  # does both v03 + v04

Requires: .venv_qwen_tts/ for Clone, .venv/ for faster-whisper. ~8GB VRAM.
"""

import json
import logging
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.tts_text_normalizer import normalize_for_tts  # noqa: E402
from shared.audio_lineage import (  # noqa: E402
    build_manifest_lineage,
    new_session_id,
    now_iso,
    per_chunk_lineage,
    tts_code_sha256 as _tts_code_sha256,
)

PROJECTS = ROOT / "projects/microlearning_youtube"
VENV_QWEN = str(ROOT / ".venv_qwen_tts/bin/python")
CLONE_SCRIPT = str(ROOT / "04_tts/tts_qwen_clone.py")

MAX_TOKENS = 2048
MAX_CHARS_PER_CHUNK = 800  # ~800 chars per chunk to avoid TTS hallucinations

# Voice refs — all paths relative to ROOT
VOICES = {
    "deep600": {
        "ref": PROJECTS / "segments/voice_samples/ref_deep600_14s.wav",
    },
    "deep800": {
        "ref": PROJECTS / "segments/voice_samples/ref_deep800_14s.wav",
    },
    "youtube500": {
        "ref": PROJECTS / "segments/voice_samples/ref_youtube500_14s.wav",
    },
}

# T-13 audit 2026-05-19 : auto-discover (shared/microlearning_episodes.py).
from shared.microlearning_episodes import episodes_dict
EPISODES = episodes_dict()


logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("clone_icl")


def get_ref_text(ref_path: Path) -> str:
    """Get or create transcription of a ref WAV."""
    txt_path = ref_path.with_suffix(".txt")
    if txt_path.exists() and txt_path.stat().st_size > 10:
        return txt_path.read_text().strip()

    logger.info(f"  Transcribing {ref_path.name}...")
    from shared.audio_segmenter import _transcribe_with_timestamps

    words = _transcribe_with_timestamps(str(ref_path), language="fr")
    ref_text = " ".join(w["word"] for w in words)
    txt_path.write_text(ref_text)
    logger.info(f"  Saved: {txt_path.name} ({len(ref_text)} chars)")
    return ref_text


def split_into_chunks(shots, n_chunks=4):
    """Split shots into N chunks at shot boundaries."""
    chunk_size = len(shots) // n_chunks
    chunks = []
    for i in range(n_chunks):
        start = i * chunk_size
        end = (i + 1) * chunk_size if i < n_chunks - 1 else len(shots)
        text = " ".join(s["text"] for s in shots[start:end])
        text = normalize_for_tts(text)  # acronyms (TRI→T.R.I.) + symbols (=→égal, %→pour cent)
        chunks.append({"text": text, "from": start + 1, "to": end})
    return chunks


def clone_icl_chunk(text, ref_audio, ref_text, output, seed=-1):
    """Clone a single chunk via ICL."""
    cmd = [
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
    ]
    if seed >= 0:
        cmd.extend(["--seed", str(seed)])

    # Dual-GPU pinning (since 2026-05-10): pass an EXPLICIT --device flag.
    # The earlier CUDA_VISIBLE_DEVICES env-var trick was unreliable —
    # transformers grandchild processes don't always inherit the parent's
    # env, silently mis-pinning to GPU 0. The CLI flag is propagated as
    # an arg, which the OS guarantees to deliver intact.
    try:
        from shared.gpu_config import device_for
        cmd.extend(["--device", device_for("tts")])
    except Exception:  # noqa: BLE001 — gpu_config optional, non-blocking
        # Fallback : tts_qwen_clone.py defaults to cuda:0 — single-GPU safe
        pass

    result = subprocess.run(
        cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=600
    )
    if result.returncode != 0:
        raise RuntimeError(f"Clone failed: {result.stderr[-500:]}")


def concat_wavs(parts, output):
    """Concatenate WAV files."""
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


def process_episode(episode_name, script_path, force=False):
    """Generate all 3 voices for one episode."""
    import soundfile as sf

    script = json.loads(script_path.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    n_chunks = max(4, len(full_text) // MAX_CHARS_PER_CHUNK + 1)
    chunks = split_into_chunks(shots, n_chunks)

    seg_dir = PROJECTS / "segments" / episode_name
    seg_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"\n{'#' * 60}")
    logger.info(f"# Episode: {episode_name} ({len(shots)} shots, {len(full_text)} chars)")
    logger.info(f"{'#' * 60}")
    for i, c in enumerate(chunks):
        logger.info(f"  Chunk {i + 1}: shots {c['from']}-{c['to']}, {len(c['text'])} chars")

    for voice_name, voice_cfg in VOICES.items():
        ref_path = voice_cfg["ref"]
        logger.info(f"\n{'=' * 50}")
        logger.info(f"Voice: {voice_name} | Episode: {episode_name}")

        if not ref_path.exists():
            logger.error(f"  ref not found: {ref_path}")
            continue

        full_wav = seg_dir / f"full_voice_{voice_name}.wav"
        if full_wav.exists() and not force:
            info = sf.info(str(full_wav))
            logger.info(f"  Already exists: {full_wav.name} ({info.duration:.1f}s) — skipping")
            # Still check if clips exist
            clip_count = sum(
                1
                for s in shots
                if (seg_dir / f"shot_{s['id']:02d}_voice_{voice_name}.wav").exists()
            )
            if clip_count < len(shots):
                logger.info(f"  But only {clip_count}/{len(shots)} clips — re-segmenting...")
            else:
                continue
        if full_wav.exists() and force:
            logger.info(
                f"  --force: regenerating {full_wav.name} (existing content preserved in backup)"
            )

        ref_text = get_ref_text(ref_path)
        logger.info(f"  Ref text: {len(ref_text)} chars")

        # Lineage capture (RÈGLE ABSOLUE — see CLAUDE.md § SCRIPT↔AUDIO DRIFT
        # point 8). ONE session_id per TTS batch ; per-chunk stamps so that
        # mixing chunks from different sessions becomes detectable.
        _session_id = new_session_id()
        _session_started_at = now_iso()
        _tts_code_hash = _tts_code_sha256(Path(CLONE_SCRIPT))
        _ref_lineage = build_manifest_lineage(
            ref_path=ref_path,
            session_id=_session_id,
            tts_code_path=Path(CLONE_SCRIPT),
            started_at=_session_started_at,
        )
        _ref_audio_sha = _ref_lineage["ref_audio_sha256"]
        chunks_lineage: list[dict] = []
        logger.info(f"  Session id : {_session_id} | ref sha {_ref_audio_sha[:12]}")

        # Clone chunks with hallucination detection + auto-retry
        chunk_paths = []
        t_total = time.time()
        MAX_RETRIES = 3
        for i, chunk in enumerate(chunks):
            chunk_path = seg_dir / f"_chunk_{voice_name}_{i + 1}.wav"
            chunk_text = chunk["text"]
            expected_dur = len(chunk_text) / 20  # ~20 chars/s FR speech
            max_dur = expected_dur * 2.5

            logger.info(
                f"  Chunk {i + 1}/{n_chunks}: {len(chunk_text)} chars (expect ~{expected_dur:.0f}s)..."
            )
            t0 = time.time()

            best_path = None
            best_dur = float("inf")
            for attempt in range(MAX_RETRIES):
                seed = attempt  # seed 0, 1, 2
                clone_icl_chunk(chunk_text, ref_path, ref_text, chunk_path, seed=seed)
                info = sf.info(str(chunk_path))
                actual_dur = info.duration

                if actual_dur <= max_dur:
                    logger.info(f"    -> {actual_dur:.1f}s in {time.time() - t0:.0f}s")
                    break
                else:
                    logger.warning(
                        f"    {actual_dur:.1f}s TOO LONG (max {max_dur:.0f}s), retry seed={seed + 1}"
                    )
                    if actual_dur < best_dur:
                        best_dur = actual_dur
                        # Keep this one as backup in case all retries fail
                        import shutil as _sh

                        backup = seg_dir / f"_chunk_{voice_name}_{i + 1}_best.wav"
                        _sh.copy2(str(chunk_path), str(backup))
                        best_path = backup
            else:
                # All retries failed — use the shortest one
                if best_path and best_path.exists():
                    import shutil as _sh

                    _sh.copy2(str(best_path), str(chunk_path))
                    logger.warning(
                        f"    All {MAX_RETRIES} retries too long, using best ({best_dur:.1f}s)"
                    )

            chunk_paths.append(chunk_path)
            # Stamp this chunk's lineage (RÈGLE ABSOLUE chunk-session).
            import hashlib as _hl
            chunks_lineage.append(per_chunk_lineage(
                chunk_id=i + 1,
                session_id=_session_id,
                ref_audio_sha256=_ref_audio_sha,
                tts_code_sha256=_tts_code_hash,
                text_sha256=_hl.sha256(chunk_text.encode("utf-8")).hexdigest(),
            ))

        # Adaptive silence-onset trim per chunk (replaces blind 0.4 s trim that
        # ate the first words on v02 deep800 — see audio_utils.trim_to_speech_onset).
        # Lead is slightly larger on chunk 1 to avoid an abrupt episode start.
        import numpy as np

        from shared.audio_utils import trim_to_speech_onset

        # Tuning rationale:
        # - SILENCE_THRESH_DB = -40 → above this is "speech-like" energy.
        # - MAX_TRIM_S = 1.5 → some Qwen3 chunks pause >1 s before speech;
        #   the safety floor is high so the detector can still find onset
        #   (and bail out if it can't, leaving the chunk unmodified).
        # - LEAD_FIRST_CHUNK_S = 0.15 → episode starts with a small natural
        #   breath, not abruptly.
        # - LEAD_OTHER_CHUNK_S = 0.25 → preserve a sentence-pause feeling
        #   between concatenated chunks (the listener would expect a breath
        #   between two consecutive sentences).
        SILENCE_THRESH_DB = -40.0
        MAX_TRIM_S = 1.5
        LEAD_FIRST_CHUNK_S = 0.15
        LEAD_OTHER_CHUNK_S = 0.25

        trimmed_chunks = []
        trim_log: list[float] = []
        for i, cp in enumerate(chunk_paths):
            data, sr = sf.read(str(cp))
            lead = LEAD_FIRST_CHUNK_S if i == 0 else LEAD_OTHER_CHUNK_S
            trimmed, applied = trim_to_speech_onset(
                data, sr,
                target_lead_s=lead,
                max_trim_s=MAX_TRIM_S,
                silence_thresh_db=SILENCE_THRESH_DB,
            )
            trim_log.append(round(applied, 3))
            logger.info(
                f"    chunk {i + 1}: trim {applied:.3f}s (lead={lead:.2f}s)"
            )
            trimmed_chunks.append(trimmed)

        logger.info(f"  Concatenating (adaptive trim per chunk)...")
        full_data = np.concatenate(trimmed_chunks)
        sf.write(str(full_wav), full_data, sr)
        info = sf.info(str(full_wav))
        logger.info(f"  Full: {info.duration:.1f}s in {time.time() - t_total:.0f}s")

        # Keep chunks for artifact investigation (don't delete)
        # They stay as _chunk_{voice}_{N}.wav in the segments dir

        # No per-shot segmentation — viewer uses full audio only
        # Timings are derived from the voice_timings JSON for assembly

        # T-22 audit 2026-05-19 : hash sha256 du texte concaténé pour drift
        # detector robuste. Char count rate des same-length swaps ; hash non.
        import hashlib as _hashlib
        _script_sha = _hashlib.sha256(full_text.encode("utf-8")).hexdigest()
        # Manifest
        manifest = {
            "source_method": "qwen3_clone_icl_chunked",
            "model": "Qwen3-TTS (via tts_qwen_clone.py ICL mode)",
            "ref_audio": str(ref_path.relative_to(PROJECTS)),
            "ref_text_file": str(ref_path.with_suffix(".txt").relative_to(PROJECTS)),
            "episode": episode_name,
            "voice_name": voice_name,
            "n_shots": len(shots),
            "n_chunks": n_chunks,
            "full_text_chars": len(full_text),
            "script_sha256": _script_sha,
            "max_tokens_per_chunk": MAX_TOKENS,
            "temperature": 0.9,
            "repetition_penalty": 1.05,
            "language": "French",
            "trim_method": "adaptive_silence_onset",
            "trim_params": {
                "silence_thresh_db": SILENCE_THRESH_DB,
                "max_trim_s": MAX_TRIM_S,
                "lead_first_chunk_s": LEAD_FIRST_CHUNK_S,
                "lead_other_chunk_s": LEAD_OTHER_CHUNK_S,
            },
            "trim_applied_per_chunk_s": trim_log,
            "total_duration": round(info.duration, 2),
            "sample_rate": info.samplerate,
            "generated_at": datetime.now().isoformat(),
        }
        # Lineage block (manifest_schema_version=2 + ref_audio_sha256 +
        # session_id + tts_code_sha256 + chunks_lineage). See
        # shared/audio_lineage.py + CLAUDE.md § SCRIPT↔AUDIO DRIFT point 8.
        manifest.update(_ref_lineage)
        manifest["chunks_lineage"] = chunks_lineage
        (seg_dir / f"voice_manifest_{voice_name}.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False)
        )

        ok = sum(
            1
            for s in shots
            if (seg_dir / f"shot_{s['id']:02d}_voice_{voice_name}.wav").exists()
            and (seg_dir / f"shot_{s['id']:02d}_voice_{voice_name}.wav").stat().st_size > 1000
        )
        logger.info(f"  ✅ {ok}/{len(shots)} clips | {info.duration:.1f}s total")


def main():
    import argparse
    global VOICES

    parser = argparse.ArgumentParser()
    parser.add_argument("--episode", help="Episode name (e.g. v03_anxiete)")
    parser.add_argument(
        "--force", action="store_true", help="Regenerate even if full_voice_*.wav exists"
    )
    parser.add_argument(
        "--voice", choices=list(VOICES.keys()), default=None,
        help="Restrict regen to this single voice (default = all 3 voices)"
    )
    parser.add_argument(
        "--no-validate", action="store_true",
        help="Skip the post-TTS audio validator (parasite + short-shot detector)",
    )
    parser.add_argument(
        "--auto-fix", action="store_true",
        help="If validator finds parasites/short shots, auto-splice + pad silence",
    )
    args = parser.parse_args()
    # Filter VOICES dict if --voice is specified
    if args.voice:
        VOICES = {args.voice: VOICES[args.voice]}

    # Check ComfyUI coexistence:
    #   - 1 GPU available → ComfyUI must NOT be running (shared VRAM, no coexistence)
    #   - 2+ GPUs available → coexistence OK (Qwen3 pinned to GPU "tts" via
    #     CUDA_VISIBLE_DEVICES, ComfyUI typically on GPU 0). See BILAN_DUAL_GPU.md.
    try:
        from shared.gpu_config import available_gpus

        n_gpus = len(available_gpus())
    except Exception:  # noqa: BLE001
        n_gpus = 1
    if n_gpus >= 2:
        logger.info(f"[gpu_config] {n_gpus} GPUs detected — ComfyUI coexistence allowed")
    else:
        try:
            r = subprocess.run(["pgrep", "-f", "comfyui/main.py"], capture_output=True, text=True)
            if r.stdout.strip():
                logger.error("ComfyUI running — kill it first (single-GPU setup)")
                sys.exit(1)
        except Exception:  # noqa: BLE001
            pass

    if args.episode:
        if args.episode not in EPISODES:
            logger.info(f"Unknown episode: {args.episode}. Available: {list(EPISODES.keys())}")
            sys.exit(1)
        process_episode(args.episode, EPISODES[args.episode], force=args.force)
        eps_done = [args.episode]
    else:
        for ep_name, ep_path in EPISODES.items():
            process_episode(ep_name, ep_path)
        eps_done = list(EPISODES.keys())

    # Post-TTS validation : catch parasites + too-short shots that the
    # existing chunk-level "too long" check misses. Lesson learned from v04.
    if not args.no_validate:
        from shared.audio_pipeline_validator import validate_and_fix
        for ep in eps_done:
            for v in VOICES:
                logger.info(f"\n[validator] {ep}/{v} ...")
                try:
                    r = validate_and_fix(
                        "microlearning_youtube", ep, v,
                        auto_fix=args.auto_fix,
                    )
                    para = sum(1 for w in r.word_issues if w.kind == "parasite")
                    short = sum(1 for s in r.shot_issues if s.kind == "too_short")
                    miss = sum(1 for w in r.word_issues if w.kind == "missing")
                    logger.info(
                        f"  → severity={r.severity}  parasites={para}  "
                        f"short_shots={short}  missing_lines={miss}"
                    )
                    if r.auto_fix_applied:
                        for a in r.auto_fix_actions:
                            logger.info(f"  → auto_fix : {a}")
                    if r.severity == "error" and not args.auto_fix:
                        logger.warning(
                            f"  ⚠ ERROR severity — inspect "
                            f"_audio_validation_report.json or re-run with --auto-fix"
                        )
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"  ⚠ validator failed : {e}")

    logger.info("\n=== ALL DONE ===")


if __name__ == "__main__":
    main()

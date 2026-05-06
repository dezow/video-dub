#!/usr/bin/env python3
"""
generate_linkedin_cut.py — Mode Cut : vidéo LinkedIn segmentée avec transitions dynamiques.

Pipeline : SLM split → TTS Qwen3 Clone → Pad → LTX vidéo → Dé-pad → Concat → Audio clean

Le "mode cut" découpe un long texte en sous-scènes de 6-20s, génère chaque segment
séparément avec padding (LTX warm-up), puis retire le padding pour des transitions nettes.

Usage :
  # Avec Qwen3 (stop ComfyUI d'abord pour VRAM)
  python generate_linkedin_cut.py --project mounir_laggoune --pad-start 0.5 --pad-end 0.5

  # Skip TTS (réutiliser audio existant)
  python generate_linkedin_cut.py --project mounir_laggoune --skip-tts

  # Avec image unique (relay-frame, pas de PuLID)
  python generate_linkedin_cut.py --project mounir_laggoune --image-mode relay
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient, ensure_comfyui, stop_comfyui
from shared.ffmpeg_utils import (
    depad_video,
    extract_frame_at,
    find_anchor_audio_time,
    pad_audio,
    replace_audio_per_segment,
)
from shared.text_splitter import split_text_for_cut
from shared.tts_text_normalizer import normalize_acronyms_for_tts
from shared.workflow_builder import LTXWorkflowBuilder

# Standard v2 (17/04/2026): pad_start=0.5 (LTX warm-up), pad_end=0.3 (smooth close).
# pad_end=0 → brutal audio cut, pad_end=0.5 → too much trailing silence.
# Depadding keeps the 0.3s end intact; replace_audio uses audio + 0.3s silence tail
# to match the depadded video duration (no brutal cut, no truncation).
PAD_START_DEFAULT = 0.5
PAD_END_DEFAULT = 0.3

# Qwen3 Clone FR truncates silently on very long inputs. Empirical safe limit ~280 chars.
# Longer segments are chunk-split at sentence boundaries, TTSed per chunk, then concatenated.
MAX_QWEN3_CHARS = 280

# DA hard rule (17/04/2026 pm — user feedback Lucie): max 2 cuts per LinkedIn project.
# Each cut transition cumulates color drift / quality degradation via relay-frame.
# Verified: Lucie 6 segments → severe color drop on last segments.
# Strategy: prefer fewer, longer segments (LTX up to ~25s/seg before quality risk),
#   or use 1-pass mode (`generate_linkedin.py`) for ≤45s total texts.
MAX_SEGMENTS = 3


def _split_sentences(text: str, max_chars: int = MAX_QWEN3_CHARS) -> list[str]:
    """Split text into chunks <=max_chars at sentence boundaries (. ! ?).
    Guarantees every returned chunk is <= max_chars as long as sentences are."""
    import re

    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: list[str] = []
    buf = ""
    for p in parts:
        if not buf:
            buf = p
        elif len(buf) + 1 + len(p) <= max_chars:
            buf = buf + " " + p
        else:
            chunks.append(buf)
            buf = p
    if buf:
        chunks.append(buf)
    return chunks


def _tts_qwen_single(text: str, voice_ref, output) -> bool:
    """Single Qwen3 Clone call. Returns True on success."""
    cmd = [
        str(VENV_QWEN),
        str(TTS_QWEN_CLONE),
        "--text",
        text,
        "--ref-audio",
        str(voice_ref),
        "--language",
        "French",
        "--output",
        str(output),
        "--temperature",
        "0.9",
        "--repetition-penalty",
        "1.05",
        "--seed",
        "42",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        print(f"    FAILED: {r.stderr[-200:]}")
        return False
    return True


def _tts_chunked(text: str, voice_ref, tts_path) -> tuple[bool, list[str]]:
    """TTS long text via chunked Qwen3 + audio concat. Returns (ok, chunks_used)."""
    chunks = _split_sentences(text)
    if len(chunks) == 1:
        return _tts_qwen_single(chunks[0], voice_ref, tts_path), chunks
    print(f"    [chunked] {len(chunks)} sub-calls (max {MAX_QWEN3_CHARS} chars each)")
    chunk_paths = []
    base = tts_path.with_suffix("")
    for k, chunk in enumerate(chunks):
        cp = base.parent / f"{base.name}_chunk_{chr(ord('a') + k)}.wav"
        if not (cp.exists() and cp.stat().st_size > 100):
            print(f"      chunk {chr(ord('a') + k)}: {len(chunk)} chars — {chunk[:50]}...")
            if not _tts_qwen_single(chunk, voice_ref, cp):
                return False, chunks
        chunk_paths.append(cp)
    # Concat via soundfile
    import soundfile as sf_mod

    data_list = []
    sr = None
    for cp in chunk_paths:
        d, s = sf_mod.read(str(cp))
        if sr is None:
            sr = s
        data_list.append(d)
    concat = np.concatenate(data_list)
    sf_mod.write(str(tts_path), concat, sr)
    return True, chunks


PROJECTS_DIR = ROOT / "projects" / "linkedin_talking_selfie"
VENV_QWEN = ROOT / ".venv_qwen_tts" / "bin" / "python"
TTS_QWEN_CLONE = ROOT / "04_tts" / "tts_qwen_clone.py"


def main():
    parser = argparse.ArgumentParser(description="Mode Cut — LinkedIn video with dynamic cuts")
    parser.add_argument("--project", required=True, help="Project subfolder (e.g. mounir_laggoune)")
    parser.add_argument("--skip-tts", action="store_true", help="Skip TTS, use cached audio")
    parser.add_argument("--skip-ltx", action="store_true", help="Skip LTX, use cached video")
    parser.add_argument(
        "--pad-start",
        type=float,
        default=PAD_START_DEFAULT,
        help="Padding at start of each segment (s)",
    )
    parser.add_argument(
        "--pad-end", type=float, default=PAD_END_DEFAULT, help="Padding at end of each segment (s)"
    )
    parser.add_argument(
        "--no-relay",
        action="store_true",
        help="Disable relay-frame: use the original selfie_ltx.png for EVERY segment (prevents scene drift/object loss across segments)",
    )
    parser.add_argument(
        "--image-mode",
        choices=["relay", "pulid"],
        default="relay",
        help="relay=same image for all, pulid=identity-preserving variants (requires PuLID)",
    )
    parser.add_argument("--slm-model", default="gemma3:12b", help="Ollama model for text splitting")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / "segments" / args.project
    script_path = PROJECTS_DIR / f"script_{args.project}.json"
    output_dir = PROJECTS_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    cut_dir = project_dir / "cut_segments"
    cut_dir.mkdir(parents=True, exist_ok=True)

    registry = AssetRegistry("linkedin_talking_selfie")

    script = json.loads(script_path.read_text(encoding="utf-8"))
    full_text = " ".join(seg["text"] for seg in script["segments"])

    # Find selfie
    selfie = project_dir / "selfie_ltx.png"
    if not selfie.exists():
        selfie = project_dir / "selfie.png"
    if not selfie.exists():
        raise FileNotFoundError(f"No selfie in {project_dir}")

    voice_ref = project_dir / "voice_reference.wav"
    if not voice_ref.exists():
        # Try 15s cropped version
        voice_ref = project_dir / "voice_reference_15s.wav"
    if not voice_ref.exists():
        raise FileNotFoundError(f"No voice reference in {project_dir}")

    from PIL import Image

    with Image.open(selfie) as img:
        w, h = img.size
    w = (w // 8) * 8
    h = (h // 8) * 8

    ltx_prompt = script.get(
        "ltx_prompt",
        (
            "The man is talking, giving a speech to camera. His mouth opens wide and "
            "closes rhythmically as he pronounces words, jaw moving up and down, lips "
            "forming syllables. His facial expression shifts between serious and warm. "
            "Slight head nods when emphasizing points. Minimal body movement, focused "
            "on face and mouth. Static camera, no movement, no zoom, no lateral motion."
        ),
    )

    print("=" * 70)
    print(f"  MODE CUT — {script.get('author', args.project)}")
    print(f"  Text: {len(full_text)} chars, Image: {w}x{h}")
    print(f"  Padding: {args.pad_start}s start + {args.pad_end}s end")
    print("=" * 70)

    # ── Step 1: Split text into segments ─────────────────────────────
    segments_file = cut_dir / "segments.json"
    if segments_file.exists():
        segments = json.loads(segments_file.read_text())
        print(f"\n[STEP 1] Text split: cached ({len(segments)} segments)")
    else:
        print(f"\n[STEP 1] Splitting text ({len(full_text)} chars)...")
        segments = split_text_for_cut(full_text, model=args.slm_model)
        segments_file.write_text(json.dumps(segments, indent=2, ensure_ascii=False))
        for i, seg in enumerate(segments):
            print(f"  [{i + 1}] ~{seg['est_duration']}s: {seg['text'][:50]}...")
    print(f"  Total: {len(segments)} segments, ~{sum(s['est_duration'] for s in segments):.0f}s")

    # DA enforcement: max 2 cuts per LinkedIn project (3 segments).
    # Per-project override via script.json `max_segments` field (with rationale).
    project_max = script.get("max_segments", MAX_SEGMENTS)
    if len(segments) > project_max:
        raise SystemExit(
            f"\n[FATAL] {len(segments)} segments exceeds project max={project_max}.\n"
            f"  DA rule: MAX_SEGMENTS={MAX_SEGMENTS} (max 2 cuts, verified Lucie 6→color drift).\n"
            f"  Project override: {project_max} (set in script_{args.project}.json::max_segments).\n"
            f"  Action: edit {segments_file} manually to merge segments,\n"
            f"  OR raise script.json `max_segments` (with `_max_segments_rationale`),\n"
            f"  OR use 1-pass mode `generate_linkedin.py` (single LTX call) for ≤45s texts."
        )
    if project_max > MAX_SEGMENTS:
        print(
            f"  [WARN] project_max={project_max} > DA default MAX_SEGMENTS={MAX_SEGMENTS}; rationale: {script.get('_max_segments_rationale', 'NONE — please add')}"
        )

    # ── Step 2: TTS per segment (Qwen3 Clone) ───────────────────────
    if not args.skip_tts:
        stop_comfyui()
        print(f"\n[STEP 2] TTS — Qwen3 Clone ({len(segments)} segments)")
        for i, seg in enumerate(segments):
            tts_path = cut_dir / f"tts_{i:03d}.wav"
            if tts_path.exists() and tts_path.stat().st_size > 100:
                info = sf.info(str(tts_path))
                print(f"  [{i + 1}] cached ({info.duration:.1f}s)")
                continue
            tts_text = normalize_acronyms_for_tts(seg["text"])
            if tts_text != seg["text"]:
                print(f"    [norm] acronyms dotted: {tts_text[:60]}...")
            print(f"  [{i + 1}] cloning ({len(tts_text)} chars): {tts_text[:40]}...")
            ok, chunks = _tts_chunked(tts_text, voice_ref, tts_path)
            if not ok or not tts_path.exists():
                continue
            info = sf.info(str(tts_path))
            print(f"    -> {info.duration:.1f}s")
            registry.register_asset(
                file_path=str(tts_path.relative_to(PROJECTS_DIR)),
                asset_type="tts",
                model="qwen3_clone",
                prompt=tts_text,
                seed=42,
                params={
                    "temperature": 0.9,
                    "repetition_penalty": 1.05,
                    "ref_audio": voice_ref.name,
                    "duration": info.duration,
                    "segment_index": i,
                    "raw_text": seg["text"],
                    "normalized": tts_text != seg["text"],
                    "n_chunks": len(chunks),
                    "chars": len(tts_text),
                },
                sources=[voice_ref.name],
            )
    else:
        print("\n[STEP 2] TTS: skipped")

    # ── Step 3: Pad audio ────────────────────────────────────────────
    print(f"\n[STEP 3] Padding audio ({args.pad_start}s + {args.pad_end}s)")
    for i in range(len(segments)):
        tts_path = cut_dir / f"tts_{i:03d}.wav"
        padded_path = cut_dir / f"tts_{i:03d}_padded.wav"
        if not tts_path.exists():
            continue
        pad_audio(tts_path, padded_path, pad_start=args.pad_start, pad_end=args.pad_end)
        if padded_path.exists():
            padded_info = sf.info(str(padded_path))
            registry.register_asset(
                file_path=str(padded_path.relative_to(PROJECTS_DIR)),
                asset_type="padded_audio",
                model="ffmpeg",
                params={
                    "pad_start": args.pad_start,
                    "pad_end": args.pad_end,
                    "duration": padded_info.duration,
                    "segment_index": i,
                },
                sources=[str(tts_path.relative_to(PROJECTS_DIR))],
            )

    # ── Step 4: LTX video per segment ────────────────────────────────
    # Strategy v3 (2026-05-06): B3 anchor-frame.
    #   seg 0 starts from selfie (no choice).
    #   Anchor = single steady-state frame from seg 0 at an inter-phrase
    #   silence (mouth closed, neutral pose), used as init for ALL seg N≥1.
    #   Eliminates cumulative relay-chain drift (issue 2 in
    #   feedback_ltx_dark_tail_smooth_close.md) AND provides a graceful
    #   wraparound target at end of each segment (issue 4).
    #   Validated on Mounir v13 (canonical 06/05).
    # Override via --no-relay = always use selfie (legacy fallback).
    if not args.skip_ltx:
        ensure_comfyui()
        client = ComfyUIClient()
        print(f"\n[STEP 4] LTX — {len(segments)} segments ({w}x{h}, 30fps)")

        anchor_frame = None  # populated after seg 0 if --no-relay not set
        current_frame = selfie
        for i in range(len(segments)):
            padded_path = cut_dir / f"tts_{i:03d}_padded.wav"
            if not padded_path.exists():
                continue
            audio_info = sf.info(str(padded_path))

            ltx_path = cut_dir / f"ltx_{i:03d}.mp4"
            if ltx_path.exists() and ltx_path.stat().st_size > 1000:
                print(f"  [{i + 1}] cached")
                # If anchor not yet computed and seg 0 cached, recompute it
                if i == 0 and not args.no_relay and anchor_frame is None:
                    anchor_frame = cut_dir / "_anchor_seg0.png"
                    if not anchor_frame.exists():
                        clean_tts = cut_dir / "tts_000.wav"
                        if clean_tts.exists():
                            audio_t = find_anchor_audio_time(clean_tts, pad_end=args.pad_end)
                            if audio_t > 0:
                                extract_frame_at(ltx_path, anchor_frame, t=audio_t + args.pad_start)
                                print(
                                    f"    anchor extracted at ltx_t={audio_t + args.pad_start:.2f}s "
                                    f"(silence midpoint t={audio_t:.2f}s in tts_000)"
                                )
                if anchor_frame and anchor_frame.exists():
                    current_frame = anchor_frame
                continue

            print(f"  [{i + 1}] LTX ({audio_info.duration:.1f}s) init={current_frame.name}...")
            client.free_memory()
            img_name = client.copy_to_input(current_frame, f"cut_{i:03d}_img.png")
            aud_name = client.copy_to_input(padded_path, f"cut_{i:03d}_aud.wav")

            builder = LTXWorkflowBuilder()
            prompt = (
                builder.set_image(img_name)
                .set_audio(aud_name)
                .set_dimensions(w, h)
                .set_duration(audio_info.duration)
                .set_prompt(ltx_prompt)
                .set_fps(30)
                .build()
            )

            result = client.queue(prompt, timeout=2400)
            client.extract_latest_video(ltx_path)
            print(f"    -> {ltx_path.name} ({ltx_path.stat().st_size / 1e6:.1f} MB)")
            registry.register_asset(
                file_path=str(ltx_path.relative_to(PROJECTS_DIR)),
                asset_type="ltx_video",
                model="ltx_2.3_fp8",
                prompt=ltx_prompt,
                params={
                    "width": w,
                    "height": h,
                    "fps": 30,
                    "duration": audio_info.duration,
                    "segment_index": i,
                    "init_image": str(current_frame.name),
                    "file_size_mb": round(ltx_path.stat().st_size / 1e6, 1),
                },
                sources=[
                    str(current_frame.name),
                    str(padded_path.relative_to(PROJECTS_DIR)),
                ],
            )

            # After seg 0: extract anchor for all subsequent segs (B3 strategy).
            # --no-relay: keep selfie for every seg (legacy).
            if args.no_relay:
                current_frame = selfie
            else:
                if i == 0:
                    anchor_frame = cut_dir / "_anchor_seg0.png"
                    clean_tts = cut_dir / "tts_000.wav"
                    audio_t = find_anchor_audio_time(clean_tts, pad_end=args.pad_end)
                    if audio_t > 0:
                        ltx_t = audio_t + args.pad_start
                        extract_frame_at(ltx_path, anchor_frame, t=ltx_t)
                        print(
                            f"    anchor extracted at ltx_t={ltx_t:.2f}s "
                            f"(silence midpoint t={audio_t:.2f}s in tts_000)"
                        )
                        current_frame = anchor_frame
                    else:
                        # Fallback: clean lastframe of seg 0 (FIX A — before fade)
                        clean_lf = cut_dir / "ltx_000_lastframe_clean.png"
                        ltx_dur = float(
                            subprocess.run(
                                [
                                    "ffprobe",
                                    "-v",
                                    "error",
                                    "-show_entries",
                                    "format=duration",
                                    "-of",
                                    "csv=p=0",
                                    str(ltx_path),
                                ],
                                capture_output=True,
                                text=True,
                            ).stdout.strip()
                        )
                        clean_t = ltx_dur - args.pad_end - 0.05
                        extract_frame_at(ltx_path, clean_lf, t=clean_t)
                        print(
                            f"    [no anchor silence found] fallback clean lastframe at t={clean_t:.2f}s"
                        )
                        current_frame = clean_lf
                # else: keep current_frame = anchor (used for all i ≥ 1)
    else:
        print("\n[STEP 4] LTX: skipped")

    # ── Step 5: Adaptive depad + per-segment audio_end_pad + concat ───
    # Strategy v3 (2026-05-06): adaptive end_trim accounting for LTX truncation.
    # LTX 2.3 audio-conditioned exhibits 3 end-of-segment phenomena:
    #   1. Truncation: rendered video shorter than padded audio (0.05-0.2s).
    #   2. Pre-fade: LTX darkens 0.2-0.4s BEFORE silence pad (anticipating end).
    #   3. Wraparound: last 0.05-0.1s falls back toward init image.
    # See feedback_ltx_dark_tail_smooth_close.md.
    #
    # Adaptive logic:
    #   speech_end_t  = pad_start + clean_speech_dur     (where speech ends in LTX time)
    #   is_last       = (i == N-1)
    #   cut_t         = speech_end_t                     (internals: kill all post-speech fade)
    #                 | min(ltx_dur - 0.05,
    #                       speech_end_t + 0.15)         (last: keep 0.15s smooth-close, cut wraparound)
    #   end_trim      = ltx_dur - cut_t
    #   audio_end_pad = depadded_dur - clean_speech_dur  (exact match — no truncation, no brutal cut)
    LAST_KEEP_CLOSE = 0.15
    LAST_CUT_TAIL = 0.05

    print("\n[STEP 5] Adaptive depad + per-seg audio_end_pad + concat")
    depadded = []
    clean_audios = []
    audio_end_pads = []
    n_segs = len(segments)
    for i in range(n_segs):
        ltx_path = cut_dir / f"ltx_{i:03d}.mp4"
        tts_path = cut_dir / f"tts_{i:03d}.wav"
        if not ltx_path.exists() or not tts_path.exists():
            continue

        ltx_dur = float(
            subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(ltx_path),
                ],
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
        clean_dur = float(
            subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(tts_path),
                ],
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
        speech_end_t = args.pad_start + clean_dur
        is_last = i == n_segs - 1
        if is_last:
            cut_t = min(ltx_dur - LAST_CUT_TAIL, speech_end_t + LAST_KEEP_CLOSE)
        else:
            cut_t = speech_end_t
        cut_t = min(cut_t, ltx_dur)
        end_trim = ltx_dur - cut_t

        depadded_path = cut_dir / f"depadded_{i:03d}.mp4"
        depad_video(ltx_path, depadded_path, pad_start=args.pad_start, pad_end=end_trim)
        depadded_dur = float(
            subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "csv=p=0",
                    str(depadded_path),
                ],
                capture_output=True,
                text=True,
            ).stdout.strip()
        )
        audio_pad = max(0.0, depadded_dur - clean_dur)

        print(
            f"  seg {i}{' (last)' if is_last else ''}: ltx={ltx_dur:.3f}s speech={clean_dur:.3f}s "
            f"end_trim={end_trim:.3f}s depadded={depadded_dur:.3f}s audio_pad={audio_pad:.3f}s"
        )

        if depadded_path.exists():
            registry.register_asset(
                file_path=str(depadded_path.relative_to(PROJECTS_DIR)),
                asset_type="depadded_video",
                model="ffmpeg",
                params={
                    "pad_start": args.pad_start,
                    "pad_end_trim": round(end_trim, 3),
                    "audio_end_pad": round(audio_pad, 3),
                    "segment_index": i,
                    "is_last": is_last,
                    "ltx_truncation": round(
                        (args.pad_start + clean_dur + args.pad_end) - ltx_dur, 3
                    ),
                },
                sources=[str(ltx_path.relative_to(PROJECTS_DIR))],
            )
        depadded.append(depadded_path)
        clean_audios.append(tts_path)
        audio_end_pads.append(audio_pad)

    if depadded:
        # Replace audio per segment with per-segment exact-fit pad (no truncation).
        final = output_dir / f"{args.project}_cut.mp4"
        replace_audio_per_segment(depadded, clean_audios, final, audio_end_pad=audio_end_pads)

        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(final),
            ],
            capture_output=True,
            text=True,
        )
        dur = float(probe.stdout.strip()) if probe.returncode == 0 else 0
        registry.register_asset(
            file_path=str(final.relative_to(PROJECTS_DIR)),
            asset_type="final_video",
            model="ffmpeg",
            params={
                "duration": dur,
                "num_segments": len(depadded),
                "pad_start": args.pad_start,
                "pad_end": args.pad_end,
                "image_mode": args.image_mode,
            },
            sources=[str(d.relative_to(PROJECTS_DIR)) for d in depadded]
            + [str(a.relative_to(PROJECTS_DIR)) for a in clean_audios],
        )
        print(f"\n{'=' * 70}")
        print("  MODE CUT TERMINÉ")
        print(f"  Fichier : {final}")
        print(f"  Durée : {dur:.1f}s ({len(depadded)} segments)")
        print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

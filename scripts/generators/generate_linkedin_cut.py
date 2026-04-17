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
import time
from pathlib import Path

import soundfile as sf
import numpy as np

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient, stop_comfyui, ensure_comfyui
from shared.ffmpeg_utils import (
    extract_last_frame, concat_segments, pad_audio,
    depad_video, replace_audio, replace_audio_per_segment,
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
        str(VENV_QWEN), str(TTS_QWEN_CLONE),
        "--text", text, "--ref-audio", str(voice_ref),
        "--language", "French", "--output", str(output),
        "--temperature", "0.9", "--repetition-penalty", "1.05",
        "--seed", "42",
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
        cp = base.parent / f"{base.name}_chunk_{chr(ord('a')+k)}.wav"
        if not (cp.exists() and cp.stat().st_size > 100):
            print(f"      chunk {chr(ord('a')+k)}: {len(chunk)} chars — {chunk[:50]}...")
            if not _tts_qwen_single(chunk, voice_ref, cp):
                return False, chunks
        chunk_paths.append(cp)
    # Concat via soundfile
    import soundfile as sf_mod
    import numpy as np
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
    parser.add_argument("--pad-start", type=float, default=PAD_START_DEFAULT, help="Padding at start of each segment (s)")
    parser.add_argument("--pad-end", type=float, default=PAD_END_DEFAULT, help="Padding at end of each segment (s)")
    parser.add_argument("--no-relay", action="store_true",
        help="Disable relay-frame: use the original selfie_ltx.png for EVERY segment (prevents scene drift/object loss across segments)")
    parser.add_argument("--image-mode", choices=["relay", "pulid"], default="relay",
                        help="relay=same image for all, pulid=identity-preserving variants (requires PuLID)")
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

    ltx_prompt = script.get("ltx_prompt", (
        "The man is talking, giving a speech to camera. His mouth opens wide and "
        "closes rhythmically as he pronounces words, jaw moving up and down, lips "
        "forming syllables. His facial expression shifts between serious and warm. "
        "Slight head nods when emphasizing points. Minimal body movement, focused "
        "on face and mouth. Static camera, no movement, no zoom, no lateral motion."
    ))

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
            print(f"  [{i+1}] ~{seg['est_duration']}s: {seg['text'][:50]}...")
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
        print(f"  [WARN] project_max={project_max} > DA default MAX_SEGMENTS={MAX_SEGMENTS}; rationale: {script.get('_max_segments_rationale', 'NONE — please add')}")

    # ── Step 2: TTS per segment (Qwen3 Clone) ───────────────────────
    if not args.skip_tts:
        stop_comfyui()
        print(f"\n[STEP 2] TTS — Qwen3 Clone ({len(segments)} segments)")
        for i, seg in enumerate(segments):
            tts_path = cut_dir / f"tts_{i:03d}.wav"
            if tts_path.exists() and tts_path.stat().st_size > 100:
                info = sf.info(str(tts_path))
                print(f"  [{i+1}] cached ({info.duration:.1f}s)")
                continue
            tts_text = normalize_acronyms_for_tts(seg["text"])
            if tts_text != seg["text"]:
                print(f"    [norm] acronyms dotted: {tts_text[:60]}...")
            print(f"  [{i+1}] cloning ({len(tts_text)} chars): {tts_text[:40]}...")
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
        print(f"\n[STEP 2] TTS: skipped")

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
    if not args.skip_ltx:
        ensure_comfyui()
        client = ComfyUIClient()
        print(f"\n[STEP 4] LTX — {len(segments)} segments ({w}x{h}, 30fps)")

        current_frame = selfie
        for i in range(len(segments)):
            padded_path = cut_dir / f"tts_{i:03d}_padded.wav"
            if not padded_path.exists():
                continue
            audio_info = sf.info(str(padded_path))

            ltx_path = cut_dir / f"ltx_{i:03d}.mp4"
            if ltx_path.exists() and ltx_path.stat().st_size > 1000:
                print(f"  [{i+1}] cached")
                frame = cut_dir / f"ltx_{i:03d}_lastframe.png"
                if frame.exists() and not args.no_relay:
                    current_frame = frame
                continue

            print(f"  [{i+1}] LTX ({audio_info.duration:.1f}s)...")
            client.free_memory()
            img_name = client.copy_to_input(current_frame, f"cut_{i:03d}_img.png")
            aud_name = client.copy_to_input(padded_path, f"cut_{i:03d}_aud.wav")

            builder = LTXWorkflowBuilder()
            prompt = (builder.set_image(img_name).set_audio(aud_name)
                .set_dimensions(w, h).set_duration(audio_info.duration)
                .set_prompt(ltx_prompt).set_fps(30).build())

            result = client.queue(prompt, timeout=1800)
            client.extract_latest_video(ltx_path)
            print(f"    -> {ltx_path.name} ({ltx_path.stat().st_size / 1e6:.1f} MB)")
            registry.register_asset(
                file_path=str(ltx_path.relative_to(PROJECTS_DIR)),
                asset_type="ltx_video",
                model="ltx_2.3_fp8",
                prompt=ltx_prompt,
                params={
                    "width": w, "height": h, "fps": 30,
                    "duration": audio_info.duration,
                    "segment_index": i,
                    "file_size_mb": round(ltx_path.stat().st_size / 1e6, 1),
                },
                sources=[
                    str(current_frame.name),
                    str(padded_path.relative_to(PROJECTS_DIR)),
                ],
            )

            # Relay frame for next segment (or reset to selfie if --no-relay)
            frame = cut_dir / f"ltx_{i:03d}_lastframe.png"
            extract_last_frame(ltx_path, frame)
            if args.no_relay:
                current_frame = selfie
            else:
                current_frame = frame
    else:
        print(f"\n[STEP 4] LTX: skipped")

    # ── Step 5: Depad + replace audio + concat ───────────────────────
    print(f"\n[STEP 5] Depad + concat")
    depadded = []
    clean_audios = []
    for i in range(len(segments)):
        ltx_path = cut_dir / f"ltx_{i:03d}.mp4"
        tts_path = cut_dir / f"tts_{i:03d}.wav"
        if not ltx_path.exists() or not tts_path.exists():
            continue

        # Depad video: trim pad_start from beginning only. ALWAYS keep the end
        # intact — LTX generated the 0.3s smooth-close; replace_audio_per_segment
        # will pad the clean audio by args.pad_end so the final audio matches the
        # depadded video length exactly (no brutal cut, no truncation).
        depadded_path = cut_dir / f"depadded_{i:03d}.mp4"
        depad_video(ltx_path, depadded_path,
                    pad_start=args.pad_start, pad_end=0.0)
        if depadded_path.exists():
            registry.register_asset(
                file_path=str(depadded_path.relative_to(PROJECTS_DIR)),
                asset_type="depadded_video",
                model="ffmpeg",
                params={
                    "pad_start": args.pad_start,
                    "pad_end_trim": 0.0,
                    "audio_end_pad": args.pad_end,
                    "segment_index": i,
                },
                sources=[str(ltx_path.relative_to(PROJECTS_DIR))],
            )
        depadded.append(depadded_path)
        clean_audios.append(tts_path)

    if depadded:
        # Replace audio per segment (clean TTS + pad_end silence tail) then concat.
        # audio_end_pad matches the 0.3s LTX smooth-close kept by depad_video → no brutal cut.
        final = output_dir / f"{args.project}_cut.mp4"
        replace_audio_per_segment(depadded, clean_audios, final, audio_end_pad=args.pad_end)

        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(final)],
            capture_output=True, text=True,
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
            sources=[
                str(d.relative_to(PROJECTS_DIR)) for d in depadded
            ] + [
                str(a.relative_to(PROJECTS_DIR)) for a in clean_audios
            ],
        )
        print(f"\n{'=' * 70}")
        print(f"  MODE CUT TERMINÉ")
        print(f"  Fichier : {final}")
        print(f"  Durée : {dur:.1f}s ({len(depadded)} segments)")
        print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

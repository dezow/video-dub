#!/usr/bin/env python3
"""
run_overnight_batch.py
──────────────────────
Batch overnight production: reclone TTS (Kiwi/Mango new voices), generate ALL
LTX videos for bebe_animaux S01E01 + S00E01, plus fruit examples.

Phases:
  0. Preparation (copy voice refs, clean old TTS)
  1. TTS Clone — Qwen3 subprocess (ComfyUI OFF)
  2. LTX Video — ComfyUI (Qwen3 OFF)
  3. Clean audio + Concat
  4. Tracking + Registry update

Usage:
  python run_overnight_batch.py [--skip-tts] [--skip-ltx] [--skip-concat]
"""
import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import soundfile as sf

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import LTXWorkflowBuilder
from shared.ffmpeg_utils import (
    pad_audio, extract_last_frame, concat_segments, replace_audio,
)
from shared.asset_registry import AssetRegistry
from shared.tracking import load_tracking, save_tracking, mark_fix_done
from shared.guidelines import LTX_LIPSYNC_SUFFIX, LTX_AUDIO_PAD_START_S, LTX_AUDIO_PAD_END_S

VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
TTS_QWEN_CLONE = str(ROOT / "04_tts" / "tts_qwen_clone.py")
PROJECTS_DIR = ROOT / "projects"

# ── Logging ─────────────────────────────────────────────────────────────

LOG_FILE = None

def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    if LOG_FILE:
        LOG_FILE.write(line + "\n")
        LOG_FILE.flush()

# ── ComfyUI lifecycle ───────────────────────────────────────────────────

client = ComfyUIClient()

def stop_comfyui():
    try:
        result = subprocess.run(["pgrep", "-f", "comfyui/main.py"],
                                capture_output=True, text=True)
        for pid in result.stdout.strip().split("\n"):
            if pid.strip():
                os.kill(int(pid.strip()), signal.SIGTERM)
        time.sleep(5)
        log("ComfyUI stopped (VRAM freed)")
    except Exception:
        pass

VENV_COMFYUI = str(ROOT / ".venv_comfyui" / "bin" / "python")

def ensure_comfyui():
    if client.is_running():
        return
    log("Starting ComfyUI...")
    subprocess.Popen(
        [VENV_COMFYUI, "comfyui/main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--extra-model-paths-config", "comfyui/extra_model_paths.yaml"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(ROOT),
    )
    for _ in range(90):
        time.sleep(2)
        if client.is_running():
            log("ComfyUI ready")
            return
    raise RuntimeError("ComfyUI failed to start after 3 minutes")

# ── TTS Clone ───────────────────────────────────────────────────────────

def clone_tts(text: str, ref_audio: Path, output: Path, seed: int = 42):
    """Clone a voice reference for a single line."""
    if output.exists() and output.stat().st_size > 1000:
        info = sf.info(str(output))
        log(f"  CACHED {output.name} ({info.duration:.1f}s)")
        return
    cmd = [
        VENV_QWEN, TTS_QWEN_CLONE,
        "--text", text,
        "--ref-audio", str(ref_audio),
        "--language", "French",
        "--temperature", "0.9",
        "--repetition-penalty", "1.05",
        "--seed", str(seed),
        "--output", str(output),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=600)
    if result.returncode != 0:
        raise RuntimeError(f"Clone failed for {output.name}: {result.stderr[-300:]}")
    info = sf.info(str(output))
    log(f"  CLONED {output.name} ({info.duration:.1f}s)")

def pad_tts(tts_path: Path, padded_path: Path):
    """Pad audio with silence for LTX warm-up."""
    if padded_path.exists() and padded_path.stat().st_size > 1000:
        return
    pad_audio(tts_path, padded_path,
              pad_start=LTX_AUDIO_PAD_START_S, pad_end=LTX_AUDIO_PAD_END_S)
    log(f"  PADDED {padded_path.name}")

# ── LTX Render ──────────────────────────────────────────────────────────

def render_ltx(image_path: Path, audio_path: Path, output_path: Path,
               ltx_prompt: str, w: int = 720, h: int = 1280) -> bool:
    """Render one LTX video segment. Returns True on success."""
    if output_path.exists() and output_path.stat().st_size > 10000:
        log(f"  CACHED {output_path.name}")
        return True
    try:
        client.free_memory()
        time.sleep(1)

        img_name = client.copy_to_input(image_path, f"overnight_img.png")
        aud_name = client.copy_to_input(audio_path, f"overnight_aud.wav")

        audio_info = sf.info(str(audio_path))
        builder = LTXWorkflowBuilder()
        prompt = (builder
            .set_image(img_name)
            .set_audio(aud_name)
            .set_dimensions(w, h)
            .set_duration(audio_info.duration)
            .set_prompt(ltx_prompt)
            .build())

        result = client.queue(prompt, timeout=600)
        client.extract_video_from_result(result, output_path)
        log(f"  RENDERED {output_path.name} ({output_path.stat().st_size // 1024}K)")
        return True
    except Exception as e:
        log(f"  FAILED {output_path.name}: {e}")
        return False

# ── Script loaders ──────────────────────────────────────────────────────

def load_script_lines(script_path: Path) -> list:
    """Load script and flatten scenes into ordered line list with scene metadata."""
    data = json.loads(script_path.read_text(encoding="utf-8"))
    lines = []
    for scene in data.get("scenes", []):
        for ln in scene["lines"]:
            lines.append({
                "speaker": ln["speaker"],
                "text": ln["text"],
                "scene_id": scene["scene_id"],
                "ltx_prompt": scene.get("ltx_prompt", ""),
                "image_seed": scene.get("image_seed", 0),
            })
    return lines

# ════════════════════════════════════════════════════════════════════════
#  MAIN
# ════════════════════════════════════════════════════════════════════════

def main():
    global LOG_FILE

    parser = argparse.ArgumentParser(description="Overnight batch production")
    parser.add_argument("--skip-tts", action="store_true")
    parser.add_argument("--skip-ltx", action="store_true")
    parser.add_argument("--skip-concat", action="store_true")
    args = parser.parse_args()

    # Open log
    log_path = PROJECTS_DIR / "bebe_animaux" / "output" / "overnight_v5.log"
    LOG_FILE = open(log_path, "w", encoding="utf-8")

    log("=" * 70)
    log("OVERNIGHT BATCH v5 — started " + datetime.now().isoformat())
    log("=" * 70)

    # Load configs and scripts
    bebe_dir = PROJECTS_DIR / "bebe_animaux"
    bebe_config = json.loads((bebe_dir / "config.json").read_text(encoding="utf-8"))
    s01e01_lines = load_script_lines(bebe_dir / "script_s01e01.json")
    s00e01_lines = load_script_lines(bebe_dir / "scripts" / "script_s00e01_presentation.json")

    fruits_dir = PROJECTS_DIR / "fraise_vs_avocat"
    fruits_config = json.loads((fruits_dir / "config.json").read_text(encoding="utf-8"))
    fruits_s01e01_lines = load_script_lines(fruits_dir / "script_s01e01.json")

    bebe_registry = AssetRegistry("bebe_animaux")
    fruits_registry = AssetRegistry("fraise_vs_avocat")

    seg_s01 = bebe_dir / "segments" / "s01e01"
    seg_s00 = bebe_dir / "segments" / "s00e01_presentation"
    seg_fruits = fruits_dir / "segments" / "s01e01"

    # Voice refs
    voice_ref_kiwi = seg_s01 / "voice_ref_kiwi.wav"
    voice_ref_mango = seg_s01 / "voice_ref_mango.wav"
    voice_ref_fraise = seg_fruits / "voice_ref_fraise.wav"
    voice_ref_avocat = seg_fruits / "voice_ref_avocat.wav"

    # ── PHASE 0: Preparation ────────────────────────────────────────────
    log("\n══ PHASE 0: Preparation ══")

    # Copy new voice refs to S00 dirs
    for dest_dir in [seg_s00, bebe_dir / "segments" / "s00e01_presentation_hd"]:
        if dest_dir.exists():
            shutil.copy2(str(voice_ref_kiwi), str(dest_dir / "voice_ref_kiwi.wav"))
            shutil.copy2(str(voice_ref_mango), str(dest_dir / "voice_ref_mango.wav"))
            log(f"Copied voice refs to {dest_dir.name}")

    # ── PHASE 1: TTS Clone ──────────────────────────────────────────────
    if not args.skip_tts:
        log("\n══ PHASE 1: TTS Clone (Qwen3) ══")
        stop_comfyui()
        time.sleep(3)

        # S01E01 — Kiwi lines (6, 7, 12, 13) + Mango line (9)
        log("\n── S01E01 Kiwi + Mango ──")
        kiwi_lines_s01 = [6, 7, 12, 13]
        mango_lines_s01 = [9]

        for i in kiwi_lines_s01:
            ln = s01e01_lines[i]
            tts_path = seg_s01 / f"{i:03d}_{ln['speaker']}.wav"
            # Remove old TTS to force regen
            if tts_path.exists():
                tts_path.unlink()
            clone_tts(ln["text"], voice_ref_kiwi, tts_path, seed=42 + i)

        for i in mango_lines_s01:
            ln = s01e01_lines[i]
            tts_path = seg_s01 / f"{i:03d}_{ln['speaker']}.wav"
            if tts_path.exists():
                tts_path.unlink()
            clone_tts(ln["text"], voice_ref_mango, tts_path, seed=42 + i)

        # S00E01 — Kiwi lines (3, 4, 5) + Mango lines (9, 10, 11)
        log("\n── S00E01 Kiwi + Mango ──")
        kiwi_lines_s00 = [3, 4, 5]
        mango_lines_s00 = [9, 10, 11]

        for i in kiwi_lines_s00:
            ln = s00e01_lines[i]
            tts_path = seg_s00 / f"{i:03d}_{ln['speaker']}.wav"
            if tts_path.exists():
                tts_path.unlink()
            clone_tts(ln["text"], voice_ref_kiwi, tts_path, seed=42 + i)

        for i in mango_lines_s00:
            ln = s00e01_lines[i]
            tts_path = seg_s00 / f"{i:03d}_{ln['speaker']}.wav"
            if tts_path.exists():
                tts_path.unlink()
            clone_tts(ln["text"], voice_ref_mango, tts_path, seed=42 + i)

        # Fruits examples (lines 0, 1, 4, 5 — skip rejected 2, 3)
        log("\n── Fruits examples ──")
        for i in [0, 1, 4, 5]:
            if i >= len(fruits_s01e01_lines):
                continue
            ln = fruits_s01e01_lines[i]
            tts_path = seg_fruits / f"{i:03d}_{ln['speaker']}.wav"
            if tts_path.exists() and tts_path.stat().st_size > 1000:
                log(f"  CACHED {tts_path.name}")
                continue
            ref = voice_ref_fraise if ln["speaker"] == "fraise" else voice_ref_avocat
            if ref.exists():
                clone_tts(ln["text"], ref, tts_path, seed=42 + i)
            else:
                log(f"  SKIP {tts_path.name} (no voice ref)")

        # Pad ALL new TTS
        log("\n── Padding all audio ──")

        # S01E01 — pad all 16 lines (existing Luna/Pepper + new Kiwi/Mango)
        for i, ln in enumerate(s01e01_lines):
            tts_path = seg_s01 / f"{i:03d}_{ln['speaker']}.wav"
            padded_path = seg_s01 / f"{i:03d}_{ln['speaker']}_padded_v5.wav"
            if tts_path.exists():
                pad_tts(tts_path, padded_path)

        # S00E01 — pad Kiwi/Mango lines only
        for i in kiwi_lines_s00 + mango_lines_s00:
            ln = s00e01_lines[i]
            tts_path = seg_s00 / f"{i:03d}_{ln['speaker']}.wav"
            padded_path = seg_s00 / f"{i:03d}_{ln['speaker']}_padded_v2.wav"
            if tts_path.exists():
                pad_tts(tts_path, padded_path)

        # Fruits — pad examples
        for i in [0, 1, 4, 5]:
            if i >= len(fruits_s01e01_lines):
                continue
            ln = fruits_s01e01_lines[i]
            tts_path = seg_fruits / f"{i:03d}_{ln['speaker']}.wav"
            padded_path = seg_fruits / f"{i:03d}_{ln['speaker']}_padded_v5.wav"
            if tts_path.exists():
                pad_tts(tts_path, padded_path)

        log("\nPhase 1 complete — all TTS cloned and padded")

    # ── PHASE 2: LTX Video Generation ───────────────────────────────────
    if not args.skip_ltx:
        log("\n══ PHASE 2: LTX Video Generation (ComfyUI) ══")
        ensure_comfyui()
        time.sleep(5)

        # ── S01E01: ALL 16 segments ──
        log("\n── S01E01: 16 segments ──")

        # Image selection map (tracking.json selections + retouches)
        # Format: line_index → image path
        optB = bebe_dir / "segments" / "s01e01_optionB_seeds"
        optC = bebe_dir / "segments" / "s01e01_optionC_poses"

        image_map = {
            0:  optB / "scene_01.png",   # selected B
            1:  optC / "scene_02.png",   # selected C
            2:  optB / "scene_03.png",   # selected B
            3:  optB / "scene_04.png",   # selected B
            4:  optC / "scene_05.png",   # selected C
            5:  optC / "scene_06.png",   # selected C
            6:  optB / "scene_07.png",   # selected B
            7:  optC / "scene_08.png",   # selected C
            8:  seg_s01 / "scene_retouche_line08.png",  # retouche!
            9:  seg_s01 / "scene_retouche_line09.png",  # retouche!
            10: seg_s01 / "scene_05.png",  # selected A (original scene)
            11: optB / "scene_12.png",   # selected B
            12: optB / "scene_13.png",   # selected B
            13: seg_s01 / "scene_retouche_line13_v2.png",  # retouche v2!
            14: optB / "scene_15.png",   # selected B
            15: optC / "scene_16.png",   # selected C (FIX: force, not relay)
        }

        successes_s01 = []
        for i, ln in enumerate(s01e01_lines):
            speaker = ln["speaker"]
            scene = ln

            # Find padded audio (v5 first, then v4, then v3)
            padded = None
            for v in ["_padded_v5.wav", "_padded_v4.wav", "_padded_v3.wav"]:
                candidate = seg_s01 / f"{i:03d}_{speaker}{v}"
                if candidate.exists():
                    padded = candidate
                    break
            if padded is None:
                log(f"  SKIP L{i} {speaker} — no padded audio")
                continue

            # Find image
            img = image_map.get(i)
            if img is None or not img.exists():
                log(f"  SKIP L{i} {speaker} — image not found: {img}")
                continue

            # Build LTX prompt
            scene_ltx = scene.get("ltx_prompt", "")
            if scene_ltx:
                ltx_prompt = scene_ltx
            else:
                sp_name = bebe_config["speakers"][speaker]["name"]
                ltx_prompt = f"{sp_name} speaks directly to camera.{LTX_LIPSYNC_SUFFIX}"

            output = seg_s01 / f"{i:03d}_{speaker}_ltx_v5.mp4"
            log(f"\n[S01E01 {i+1}/16] L{i} {speaker} — {img.name}")

            ok = render_ltx(img, padded, output, ltx_prompt)
            if ok:
                # Extract last frame for reference
                frame = seg_s01 / f"{i:03d}_lastframe_v5.png"
                try:
                    extract_last_frame(output, frame)
                except Exception:
                    pass
                successes_s01.append((i, speaker, output))
                bebe_registry.register_asset(
                    file_path=str(output.relative_to(bebe_dir)),
                    asset_type="ltx_video", model="ltx_2.3_fp8",
                    prompt=ltx_prompt[:500],
                    params={"width": 720, "height": 1280},
                    sources=[str(img.relative_to(bebe_dir)), str(padded.relative_to(bebe_dir))],
                    episode="s01e01", line=i,
                )

        log(f"\nS01E01: {len(successes_s01)}/16 segments rendered")

        # ── S00E01: Kiwi (3-5) + Mango (9-11) ──
        log("\n── S00E01: 6 segments (Kiwi + Mango) ──")

        s00_scene_images = {
            3: seg_s00 / "scene_02.png",  # Kiwi scene
            9: seg_s00 / "scene_04.png",  # Mango scene
        }

        successes_s00 = []
        for i in [3, 4, 5, 9, 10, 11]:
            ln = s00e01_lines[i]
            speaker = ln["speaker"]

            padded = seg_s00 / f"{i:03d}_{speaker}_padded_v2.wav"
            if not padded.exists():
                log(f"  SKIP L{i} {speaker} — no padded v2")
                continue

            # Image: scene image for first line of each scene, relay for rest
            if i in s00_scene_images:
                img = s00_scene_images[i]
            else:
                # Use last frame from previous line
                prev = i - 1
                frame = seg_s00 / f"{prev:03d}_lastframe_v2.png"
                if frame.exists():
                    img = frame
                else:
                    # Fallback to scene image
                    scene_idx = 2 if speaker == "kiwi" else 4
                    img = seg_s00 / f"scene_{scene_idx:02d}.png"

            if not img.exists():
                log(f"  SKIP L{i} {speaker} — image not found: {img}")
                continue

            scene_ltx = ln.get("ltx_prompt", "")
            if not scene_ltx:
                sp_name = bebe_config["speakers"][speaker]["name"]
                scene_ltx = f"{sp_name} speaks directly to camera.{LTX_LIPSYNC_SUFFIX}"

            output = seg_s00 / f"{i:03d}_{speaker}_ltx_v2.mp4"
            log(f"\n[S00E01 {i+1}/12] L{i} {speaker}")

            ok = render_ltx(img, padded, output, scene_ltx)
            if ok:
                frame = seg_s00 / f"{i:03d}_lastframe_v2.png"
                try:
                    extract_last_frame(output, frame)
                except Exception:
                    pass
                successes_s00.append((i, speaker, output))

        log(f"\nS00E01: {len(successes_s00)}/6 segments rendered")

        # ── Fruits S01E01: 4 examples ──
        log("\n── Fruits S01E01: 4 examples ──")

        successes_fruits = []
        for i in [0, 1, 4, 5]:
            if i >= len(fruits_s01e01_lines):
                continue
            ln = fruits_s01e01_lines[i]
            speaker = ln["speaker"]

            padded = seg_fruits / f"{i:03d}_{speaker}_padded_v5.wav"
            if not padded.exists():
                # Try existing padded
                padded = seg_fruits / f"{i:03d}_{speaker}_padded.wav"
            if not padded.exists():
                log(f"  SKIP L{i} {speaker} — no padded audio")
                continue

            # Use existing scene images
            scene_idx = ln.get("scene_id", i + 1)
            img = seg_fruits / f"scene_{scene_idx:02d}.png"
            if not img.exists():
                log(f"  SKIP L{i} {speaker} — image not found")
                continue

            scene_ltx = ln.get("ltx_prompt", "")
            if not scene_ltx:
                scene_ltx = f"Character speaks to camera.{LTX_LIPSYNC_SUFFIX}"

            output = seg_fruits / f"{i:03d}_{speaker}_ltx_v5.mp4"
            log(f"\n[Fruits {i}] L{i} {speaker}")

            ok = render_ltx(img, padded, output, scene_ltx)
            if ok:
                successes_fruits.append((i, speaker, output))

        log(f"\nFruits: {len(successes_fruits)}/4 segments rendered")

    # ── PHASE 3: Clean audio + Concat ───────────────────────────────────
    if not args.skip_concat:
        log("\n══ PHASE 3: Clean audio + Concat ══")

        output_dir = bebe_dir / "output"
        output_dir.mkdir(exist_ok=True)

        # S01E01 v5 concat
        log("\n── S01E01 v5 concat ──")
        segments_v5 = []
        clean_segments = []

        for i, ln in enumerate(s01e01_lines):
            speaker = ln["speaker"]
            v5 = seg_s01 / f"{i:03d}_{speaker}_ltx_v5.mp4"

            if v5.exists():
                segments_v5.append(v5)

                # Clean audio version
                padded = None
                for v in ["_padded_v5.wav", "_padded_v4.wav", "_padded_v3.wav"]:
                    candidate = seg_s01 / f"{i:03d}_{speaker}{v}"
                    if candidate.exists():
                        padded = candidate
                        break

                if padded:
                    clean_path = seg_s01 / f"{i:03d}_{speaker}_ltx_v5_clean.mp4"
                    if not clean_path.exists():
                        try:
                            replace_audio(v5, padded, clean_path)
                        except Exception as e:
                            log(f"  Clean audio failed L{i}: {e}")
                            clean_path = v5  # Fallback to raw
                    clean_segments.append(clean_path)
                else:
                    clean_segments.append(v5)
            else:
                # Fallback to best existing version
                for suffix in ["_ltx_v4.mp4", "_ltx_v3_clean.mp4", "_ltx_v3.mp4"]:
                    fallback = seg_s01 / f"{i:03d}_{speaker}{suffix}"
                    if fallback.exists():
                        segments_v5.append(fallback)
                        clean_segments.append(fallback)
                        log(f"  L{i} fallback to {fallback.name}")
                        break
                else:
                    log(f"  L{i} NO VIDEO FOUND — gap in concat!")

        if len(segments_v5) == 16:
            final_raw = output_dir / "s01e01_v5_final.mp4"
            final_clean = output_dir / "s01e01_v5_final_clean.mp4"
            concat_segments(segments_v5, final_raw)
            log(f"S01E01 raw: {final_raw.name} ({final_raw.stat().st_size // 1024}K)")
            if len(clean_segments) == 16:
                concat_segments(clean_segments, final_clean)
                log(f"S01E01 clean: {final_clean.name} ({final_clean.stat().st_size // 1024}K)")
        else:
            log(f"S01E01 concat SKIPPED — only {len(segments_v5)}/16 segments")

        # S00E01 v2 concat
        log("\n── S00E01 v2 concat ──")
        segments_s00 = []
        for i, ln in enumerate(s00e01_lines):
            speaker = ln["speaker"]
            # New v2 for Kiwi/Mango
            v2 = seg_s00 / f"{i:03d}_{speaker}_ltx_v2.mp4"
            if v2.exists():
                segments_s00.append(v2)
            else:
                # Existing for Luna/Pepper
                for suffix in ["_ltx_hd_clean.mp4", "_ltx_hd.mp4", "_ltx.mp4"]:
                    existing = seg_s00 / f"{i:03d}_{speaker}{suffix}"
                    if existing.exists():
                        segments_s00.append(existing)
                        break
                else:
                    log(f"  S00 L{i} NO VIDEO — gap!")

        if len(segments_s00) == 12:
            final_s00 = output_dir / "s00e01_v2_final.mp4"
            concat_segments(segments_s00, final_s00)
            log(f"S00E01: {final_s00.name} ({final_s00.stat().st_size // 1024}K)")
        else:
            log(f"S00E01 concat SKIPPED — only {len(segments_s00)}/12 segments")

    # ── PHASE 4: Tracking + Registry ────────────────────────────────────
    log("\n══ PHASE 4: Tracking ══")

    tracking = load_tracking("bebe_animaux")
    mark_fix_done(tracking, "s01e01", 13, "A", "video")
    mark_fix_done(tracking, "s01e01", 15, "A", "video")
    mark_fix_done(tracking, "s00e01", 9, "A", "video")
    save_tracking("bebe_animaux", tracking)
    log("Tracking: 3 fixes marked done")

    # Final state
    from shared.project_state import print_global_state
    print_global_state()

    log("\n" + "=" * 70)
    log("OVERNIGHT BATCH COMPLETE — " + datetime.now().isoformat())
    log("=" * 70)

    if LOG_FILE:
        LOG_FILE.close()


if __name__ == "__main__":
    main()

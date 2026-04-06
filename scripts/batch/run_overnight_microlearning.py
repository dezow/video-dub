#!/usr/bin/env python3
"""
run_overnight_microlearning.py
──────────────────────────────
Overnight batch: TTS 3 voix + Mounir LTX + Flux images for micro-learning.

Phases:
  1. TTS — Generate full audio for 3 voices x 3 episodes + segment via Whisper
  2. Mounir LTX — Render 3 segments with new segmentation
  3. Flux images — Generate 213 images at 1280x720 (3 eps x 3 seeds)
  4. Finalize — Restart viewer, commit

Usage:
  python scripts/batch/run_overnight_microlearning.py [--skip-tts] [--skip-mounir] [--skip-flux]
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

# ── Logging ─────────────────────────────────────────────────────────

LOG_FILE = None

def log(msg: str):
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    if LOG_FILE:
        LOG_FILE.write(line + "\n")
        LOG_FILE.flush()

# ── ComfyUI lifecycle ───────────────────────────────────────────────

VENV_COMFYUI = str(ROOT / ".venv_comfyui" / "bin" / "python")

def stop_comfyui():
    try:
        result = subprocess.run(["pgrep", "-f", "comfyui/main.py"],
                                capture_output=True, text=True)
        for pid in result.stdout.strip().split("\n"):
            if pid.strip():
                os.kill(int(pid.strip()), signal.SIGTERM)
        time.sleep(5)
        log("ComfyUI stopped")
    except Exception:
        pass

def start_comfyui():
    subprocess.Popen(
        [VENV_COMFYUI, "comfyui/main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--extra-model-paths-config", "comfyui/extra_model_paths.yaml"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(ROOT),
    )
    for _ in range(90):
        time.sleep(2)
        try:
            import urllib.request
            urllib.request.urlopen("http://127.0.0.1:8188/system_stats", timeout=3)
            log("ComfyUI ready")
            return
        except Exception:
            pass
    raise RuntimeError("ComfyUI failed to start after 3 minutes")

# ── TTS ─────────────────────────────────────────────────────────────

VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
CLONE_SCRIPT = str(ROOT / "04_tts" / "tts_qwen_clone.py")

VOICES = {
    "podcast100": str(ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_podcast_s100.wav"),
    "podcast200": str(ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_podcast_s200.wav"),
    "docu150": str(ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_docu_s150.wav"),
}

EPISODES = {
    "v02_dopamine": "projects/microlearning_youtube/scripts/script_v02_dopamine.json",
    "v03_anxiete": "projects/microlearning_youtube/scripts/script_v03_anxiete.json",
    "v04_confiance": "projects/microlearning_youtube/scripts/script_v04_confiance.json",
}

def run_tts_phase():
    """Phase 1: Generate full TTS for 3 voices x 3 episodes, then segment."""
    log("═══ PHASE 1: TTS (3 voices x 3 episodes) ═══")

    for ep_name, script_path in EPISODES.items():
        script = json.loads((ROOT / script_path).read_text())
        shots = script["shots"]
        full_text = " ".join(s["text"] for s in shots)
        out_dir = ROOT / "projects/microlearning_youtube/segments" / ep_name
        out_dir.mkdir(parents=True, exist_ok=True)

        for voice_name, voice_ref in VOICES.items():
            full_wav = out_dir / f"full_voice_{voice_name}.wav"
            manifest_path = out_dir / f"voice_manifest_{voice_name}.json"

            # Check if already done and matches current script
            if full_wav.exists() and manifest_path.exists():
                manifest = json.loads(manifest_path.read_text())
                if manifest.get("full_text_chars") == len(full_text):
                    log(f"  CACHED {ep_name}/{voice_name} (manifest matches)")
                    # Still segment in case clips are missing
                    _segment_if_needed(full_wav, shots, out_dir, voice_name, ep_name)
                    continue

            # Generate full TTS
            log(f"  TTS {ep_name}/{voice_name} ({len(full_text)} chars)...")
            result = subprocess.run(
                [VENV_QWEN, CLONE_SCRIPT, "--text", full_text, "--ref-audio", voice_ref,
                 "--language", "French", "--output", str(full_wav)],
                capture_output=True, text=True, cwd=str(ROOT), timeout=900
            )

            if full_wav.exists() and full_wav.stat().st_size > 10000:
                info = sf.info(str(full_wav))
                log(f"    OK: {info.duration:.1f}s")

                # Save manifest
                manifest = {
                    "source_ref": f"voice_samples/{Path(voice_ref).name}",
                    "method": "qwen3_clone",
                    "episode": ep_name,
                    "voice_name": voice_name,
                    "n_shots": len(shots),
                    "full_text_chars": len(full_text),
                    "output": full_wav.name,
                    "total_duration": info.duration,
                    "generated_at": datetime.now().isoformat(),
                }
                manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

                # Segment
                _segment_if_needed(full_wav, shots, out_dir, voice_name, ep_name)
            else:
                log(f"    FAILED: {result.stderr[-200:] if result.stderr else 'unknown'}")

def _segment_if_needed(full_wav, shots, out_dir, voice_name, ep_name):
    """Segment full audio into per-shot clips if not already done."""
    first_clip = out_dir / f"shot_01_voice_{voice_name}.wav"
    timings_path = out_dir / f"voice_timings_{voice_name}.json"

    # Check if segmentation is needed
    if first_clip.exists() and timings_path.exists():
        log(f"    Segments exist for {voice_name}")
        return

    log(f"    Segmenting {voice_name}...")
    from shared.audio_segmenter import segment_narration
    shot_dicts = [{"id": s["id"], "text": s["text"]} for s in shots]
    segment_narration(str(full_wav), shot_dicts, str(out_dir), voice_name, "fr")
    # Rename timings file to include voice name
    default_timings = out_dir / "voice_timings.json"
    if default_timings.exists() and voice_name != "podcast100":
        shutil.move(str(default_timings), str(timings_path))
    log(f"    Segmented {voice_name}")

# ── Mounir LTX ──────────────────────────────────────────────────────

def run_mounir_phase():
    """Phase 2: Render 3 Mounir LTX segments."""
    log("═══ PHASE 2: MOUNIR LTX (3 segments) ═══")

    sys.path.insert(0, str(ROOT))
    from shared.comfyui_client import ComfyUIClient
    from shared.workflow_builder import LTXWorkflowBuilder
    from shared.ffmpeg_utils import extract_last_frame

    client = ComfyUIClient()
    cut_dir = ROOT / "projects/linkedin_talking_selfie/segments/mounir_laggoune/cut_segments"
    selfie = ROOT / "projects/linkedin_talking_selfie/segments/mounir_laggoune/selfie_ltx.png"
    script = json.loads((ROOT / "projects/linkedin_talking_selfie/script_mounir_laggoune.json").read_text())
    ltx_prompt = script.get("ltx_prompt", "")

    segs = json.loads((cut_dir / "segments.json").read_text())

    for i in range(len(segs)):
        padded = cut_dir / f"tts_{i:03d}_padded.wav"
        out = cut_dir / f"ltx_{i:03d}_v3.mp4"

        if out.exists() and out.stat().st_size > 50000:
            log(f"  CACHED seg {i}: {out.name}")
            continue

        if not padded.exists():
            log(f"  SKIP seg {i}: no padded audio")
            continue

        img = selfie if i == 0 else cut_dir / f"ltx_{i-1:03d}_v3_lastframe.png"
        if not img.exists():
            img = selfie

        dur = sf.info(str(padded)).duration
        log(f"  LTX seg {i}: {dur:.1f}s padded, image={img.name}")

        try:
            client.free_memory()
            time.sleep(2)
            img_name = client.copy_to_input(img, f"mounir_v3_{i}_img.png")
            aud_name = client.copy_to_input(padded, f"mounir_v3_{i}_aud.wav")

            builder = LTXWorkflowBuilder()
            prompt = (builder.set_image(img_name).set_audio(aud_name)
                      .set_dimensions(720, 1280).set_duration(dur)
                      .set_prompt(ltx_prompt).build())
            result = client.queue(prompt, timeout=1200)
            client.extract_video_from_result(result, out)
            extract_last_frame(out, cut_dir / f"ltx_{i:03d}_v3_lastframe.png")
            log(f"    OK: {out.name} ({out.stat().st_size // 1024}K)")
        except Exception as e:
            log(f"    FAILED seg {i}: {e}")

    # Depad + audio replace + concat
    log("  Depadding + concat...")
    import numpy as np
    concat_parts = []
    for i in range(len(segs)):
        ltx = cut_dir / f"ltx_{i:03d}_v3.mp4"
        tts = cut_dir / f"tts_{i:03d}.wav"
        dep = cut_dir / f"depadded_{i:03d}_v3_clean.mp4"

        if not ltx.exists():
            log(f"  SKIP depad seg {i}: no LTX")
            continue

        r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                            "-of", "csv=p=0", str(ltx)], capture_output=True, text=True)
        ltx_dur = float(r.stdout.strip())
        new_dur = ltx_dur - 0.5 - 0.3

        subprocess.run([
            "ffmpeg", "-y", "-ss", "0.5", "-i", str(ltx), "-i", str(tts),
            "-t", str(new_dur), "-c:v", "libx264", "-crf", "18", "-preset", "fast",
            "-c:a", "aac", "-b:a", "128k", "-map", "0:v:0", "-map", "1:a:0", "-shortest",
            str(dep)
        ], capture_output=True)
        concat_parts.append(dep)

    if concat_parts:
        concat_file = cut_dir / "concat_v3.txt"
        with open(concat_file, "w") as f:
            for p in concat_parts:
                f.write(f"file '{p.resolve()}'\n")
        final = ROOT / "projects/linkedin_talking_selfie/output/mounir_laggoune_cut_v3.mp4"
        final.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a", "128k",
            str(final)
        ], capture_output=True)
        if final.exists():
            r = subprocess.run(["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                                "-of", "csv=p=0", str(final)], capture_output=True, text=True)
            log(f"  FINAL: {final.name} ({float(r.stdout.strip()):.1f}s)")

# ── Flux images ─────────────────────────────────────────────────────

def run_flux_phase():
    """Phase 3: Generate Flux images for all 3 episodes."""
    log("═══ PHASE 3: FLUX IMAGES (213 images, 1280x720) ═══")

    sys.path.insert(0, str(ROOT))
    from shared.comfyui_client import ComfyUIClient
    from shared.workflow_builder import Flux2PromptBuilder

    client = ComfyUIClient()
    seeds = [42, 100, 200]

    for ep_name, script_path in EPISODES.items():
        script = json.loads((ROOT / script_path).read_text())
        shots = script["shots"]
        out_dir = ROOT / "projects/microlearning_youtube/segments" / ep_name
        total = len(shots) * len(seeds)
        done = 0

        log(f"  {ep_name}: {total} Flux images")

        for shot in shots:
            sid = shot["id"]
            flux_prompt = shot.get("flux_prompt", "")
            if not flux_prompt:
                done += len(seeds)
                continue

            for seed in seeds:
                fname = f"shot_{sid:02d}_flux_s{seed}"
                png = out_dir / f"{fname}.png"
                if png.exists() and png.stat().st_size > 10000:
                    done += 1
                    continue

                try:
                    # Clear any orphaned queue items before each prompt
                    import urllib.request
                    try:
                        req = urllib.request.Request(
                            "http://127.0.0.1:8188/queue",
                            data=b'{"clear": true}',
                            headers={"Content-Type": "application/json"},
                            method="POST")
                        urllib.request.urlopen(req, timeout=5)
                    except Exception:
                        pass
                    time.sleep(2)
                    client.free_memory()
                    time.sleep(3)
                    wf = Flux2PromptBuilder.image(
                        text=flux_prompt, width=1024, height=576,
                        seed=seed, steps=20, cfg=3.5,
                        filename_prefix=f"{ep_name}_{fname}")
                    result = client.queue(wf, timeout=900)
                    client.extract_image(result, "8", png)
                    done += 1
                    log(f"    OK {fname} ({png.stat().st_size // 1024}K)")
                except Exception as e:
                    done += 1
                    log(f"    FAILED {fname}: {e}")

            if done % 12 == 0:
                log(f"    [{done}/{total}]")

        log(f"  {ep_name}: {done}/{total} done")

# ── Main ────────────────────────────────────────────────────────────

def main():
    global LOG_FILE

    parser = argparse.ArgumentParser(description="Overnight micro-learning batch")
    parser.add_argument("--skip-tts", action="store_true")
    parser.add_argument("--skip-mounir", action="store_true")
    parser.add_argument("--skip-flux", action="store_true")
    args = parser.parse_args()

    log_path = ROOT / "projects/microlearning_youtube/output"
    log_path.mkdir(parents=True, exist_ok=True)
    LOG_FILE = open(log_path / "overnight_batch.log", "w")

    log("═══ OVERNIGHT MICRO-LEARNING BATCH ═══")
    log(f"Time: {datetime.now().isoformat()}")

    try:
        # Phase 1: TTS (no GPU needed for ComfyUI)
        if not args.skip_tts:
            stop_comfyui()
            run_tts_phase()

        # Phase 2: Mounir LTX
        if not args.skip_mounir:
            start_comfyui()
            run_mounir_phase()

        # Phase 3: Flux images
        if not args.skip_flux:
            if args.skip_mounir:
                start_comfyui()
            run_flux_phase()

        log("═══ ALL PHASES COMPLETE ═══")

    except Exception as e:
        log(f"FATAL ERROR: {e}")
        import traceback
        log(traceback.format_exc())
    finally:
        if LOG_FILE:
            LOG_FILE.close()


if __name__ == "__main__":
    main()

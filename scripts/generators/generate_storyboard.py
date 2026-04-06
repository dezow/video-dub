#!/usr/bin/env python3
"""
generate_storyboard.py — Génère le contenu de preview (voix + images) pour validation.

Produit tout SAUF la vidéo LTX (coûteuse en GPU).
Résultat visible dans le storyboard_viewer.py.

Pipeline :
  1. Voix de référence (Qwen3, 1 par speaker)
  2. TTS par réplique (XTTS2 clone de la ref)
  3. Images par scène (Flux 2)

Usage :
  bash launch_comfyui.sh
  source .venv_comfyui/bin/activate
  python generate_storyboard.py --project fraise_vs_avocat --episode s01e01
  python storyboard_viewer.py --project fraise_vs_avocat --episode s01e01
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROJECTS_DIR = ROOT / "projects"
VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
TTS_QWEN_RAW = str(ROOT / "04_tts" / "tts_qwen_raw.py")
TTS_QWEN_CLONE = str(ROOT / "04_tts" / "tts_qwen_clone.py")


def generate_voice_ref(text: str, speaker_config: dict, output_path: Path) -> Path:
    """Generate a voice reference WAV using Qwen3 (1 per speaker)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path

    tts_cfg = speaker_config.get("tts", speaker_config)
    cmd = [
        VENV_QWEN, TTS_QWEN_RAW,
        "--text", text,
        "--instruct", tts_cfg.get("instruct", speaker_config.get("instruct", "")),
        "--language", tts_cfg.get("language", speaker_config.get("language", "French")),
        "--output", str(output_path),
        "--temperature", str(tts_cfg.get("temperature", speaker_config.get("temperature", 1.0))),
        "--repetition-penalty", str(tts_cfg.get("repetition_penalty", speaker_config.get("repetition_penalty", 1.05))),
        "--seed", str(tts_cfg.get("seed", speaker_config.get("seed", -1))),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"Qwen3 TTS failed: {result.stderr[-500:] if result.stderr else 'unknown'}")
    return output_path


def generate_tts_qwen3_clone(text: str, reference_voice: str,
                             output_path: Path, language: str = "French",
                             temperature: float = 0.9, seed: int = 42) -> Path:
    """Clone a voice reference via Qwen3 Base (subprocess, x-vector mode)."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path
    cmd = [
        VENV_QWEN, TTS_QWEN_CLONE,
        "--text", text, "--ref-audio", reference_voice,
        "--language", language, "--output", str(output_path),
        "--temperature", str(temperature),
        "--repetition-penalty", "1.05",
        "--seed", str(seed),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=600)
    if result.returncode != 0:
        raise RuntimeError(f"Qwen3 Clone failed: {result.stderr[-500:] if result.stderr else 'unknown'}")
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate storyboard preview (voices + images)")
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", default="s01e01")
    parser.add_argument("--skip-voice-ref", action="store_true", help="Skip Qwen3 voice ref generation")
    parser.add_argument("--skip-tts", action="store_true", help="Skip TTS cloning")
    parser.add_argument("--skip-image", action="store_true", help="Skip Flux 2 image generation")
    parser.add_argument("--low-res", action="store_true", help="Generate images at half resolution (fast preview)")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / args.project
    config = json.loads((project_dir / "config.json").read_text(encoding="utf-8"))
    registry = AssetRegistry(args.project)

    # Find script: check scripts/ dir first, then root
    script_path = project_dir / "scripts" / f"script_{args.episode}.json"
    if not script_path.exists():
        script_path = project_dir / f"script_{args.episode}.json"
    if not script_path.exists():
        script_path = project_dir / "scripts" / f"{args.episode}.json"
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found for episode {args.episode} in {project_dir}")
    script = json.loads(script_path.read_text(encoding="utf-8"))

    segments_dir = project_dir / "segments" / args.episode
    segments_dir.mkdir(parents=True, exist_ok=True)

    speakers = config["speakers"]
    scenes = script.get("scenes", [])
    if not scenes:
        print("ERROR: Script must use scene-based format with 'scenes' key")
        sys.exit(1)

    # Flatten lines for TTS
    all_lines = []
    for sc in scenes:
        for ln in sc["lines"]:
            all_lines.append(ln)

    fmt = config.get("format", {})
    w = fmt.get("width", config.get("image_width", 720))
    h = fmt.get("height", config.get("image_height", 1280))

    client = ComfyUIClient()

    def ensure_comfyui():
        """Start ComfyUI if not running. Block until ready."""
        if client.is_running():
            return
        print("  [ComfyUI] Starting...")
        subprocess.Popen(
            ["python", "comfyui/main.py", "--listen", "127.0.0.1", "--port", "8188",
             "--extra-model-paths-config", "comfyui/extra_model_paths.yaml"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            cwd=str(ROOT),
        )
        for _ in range(60):
            time.sleep(2)
            if client.is_running():
                print("  [ComfyUI] Ready")
                return
        raise RuntimeError("ComfyUI failed to start")

    def stop_comfyui():
        """Stop ComfyUI to free VRAM for Qwen3."""
        try:
            result = subprocess.run(["pgrep", "-f", "comfyui/main.py"],
                                    capture_output=True, text=True)
            for pid in result.stdout.strip().split("\n"):
                if pid:
                    os.kill(int(pid), signal.SIGTERM)
            time.sleep(3)
            print("  [ComfyUI] Stopped (VRAM freed for Qwen3)")
        except Exception:
            pass

    print("=" * 70)
    print(f"  Storyboard Preview: {config['title']}")
    print(f"  Episode: {script.get('title', args.episode)}")
    print(f"  Scenes: {len(scenes)}, Lines: {len(all_lines)}, Format: {w}x{h}")
    print("=" * 70)

    # ── Phase 1: Voice references (Qwen3, 1 per speaker) ────────────
    voice_refs = {}
    if not args.skip_voice_ref:
        # Qwen3 needs full VRAM — stop ComfyUI if running
        if client.is_running():
            stop_comfyui()
        print(f"\n[PHASE 1] Voice references (Qwen3, ~11-14s each)")
        for sid, sp in speakers.items():
            ref_path = segments_dir / f"voice_ref_{sid}.wav"
            if ref_path.exists() and ref_path.stat().st_size > 100:
                info = sf.info(str(ref_path))
                if info.duration >= 10:
                    print(f"  {sp['name']}: cached ({info.duration:.1f}s)")
                    voice_refs[sid] = ref_path
                    continue
                else:
                    print(f"  {sp['name']}: cached but too short ({info.duration:.1f}s), regenerating...")
                    ref_path.unlink()

            # Build a coherent ~11-14s reference text.
            # Use a neutral intro sentence + speaker's lines for natural variety.
            speaker_lines = [ln["text"] for ln in all_lines if ln["speaker"] == sid]
            intro = f"Bonjour à tous, bienvenue dans cette émission. Aujourd'hui, je vais vous raconter ce qui s'est passé."
            ref_text = intro + " " + " ".join(speaker_lines)
            # Target ~180-240 chars for 11-14s
            if len(ref_text) > 260:
                cut = ref_text[:260].rfind(".")
                if cut < 0:
                    cut = ref_text[:260].rfind("!")
                if cut > 150:
                    ref_text = ref_text[:cut + 1]
                else:
                    ref_text = ref_text[:250]
            elif len(ref_text) < 170:
                ref_text += " Et franchement, moi j'en ai marre de tout ça, c'est incroyable."

            print(f"  {sp['name']}: generating ref ({len(ref_text)} chars)...")
            tts_cfg = sp.get("tts", sp)
            generate_voice_ref(ref_text, sp, ref_path)
            info = sf.info(str(ref_path))
            print(f"    -> {info.duration:.1f}s")
            registry.register_asset(
                file_path=str(ref_path.relative_to(project_dir)),
                asset_type="voice_ref",
                model="qwen3_raw",
                prompt=ref_text,
                seed=tts_cfg.get("seed", sp.get("seed", -1)),
                params={
                    "instruct": tts_cfg.get("instruct", sp.get("instruct", "")),
                    "language": tts_cfg.get("language", sp.get("language", "French")),
                    "temperature": tts_cfg.get("temperature", sp.get("temperature", 1.0)),
                    "repetition_penalty": tts_cfg.get("repetition_penalty", sp.get("repetition_penalty", 1.05)),
                    "duration": info.duration,
                },
                episode=args.episode,
            )
            voice_refs[sid] = ref_path
    else:
        for sid in speakers:
            ref_path = segments_dir / f"voice_ref_{sid}.wav"
            if ref_path.exists():
                voice_refs[sid] = ref_path

    # ── Phase 2: TTS cloning (Qwen3 Clone, subprocess) ────────────────
    if not args.skip_tts:
        # Qwen3 Clone needs VRAM — stop ComfyUI
        if client.is_running():
            stop_comfyui()
        print(f"\n[PHASE 2] TTS cloning (Qwen3 Clone, {len(all_lines)} lines)")
        for i, ln in enumerate(all_lines):
            sid = ln["speaker"]
            audio_path = segments_dir / f"{i:03d}_{sid}.wav"
            if audio_path.exists() and audio_path.stat().st_size > 100:
                info = sf.info(str(audio_path))
                print(f"  [{i+1}/{len(all_lines)}] cached ({info.duration:.1f}s): {ln['text'][:40]}...")
            else:
                if sid not in voice_refs:
                    print(f"  [{i+1}/{len(all_lines)}] SKIP (no voice ref for {sid})")
                    continue
                print(f"  [{i+1}/{len(all_lines)}] cloning: {ln['text'][:40]}...")
                generate_tts_qwen3_clone(
                    ln["text"], str(voice_refs[sid]), audio_path)
                info = sf.info(str(audio_path))
                print(f"    -> {info.duration:.1f}s")
                registry.register_asset(
                    file_path=str(audio_path.relative_to(project_dir)),
                    asset_type="tts",
                    model="qwen3_clone_xvector",
                    prompt=ln["text"],
                    seed=42,
                    params={
                        "temperature": 0.9,
                        "repetition_penalty": 1.05,
                        "language": "French",
                        "ref_audio": str(voice_refs[sid].relative_to(project_dir)),
                        "duration": info.duration,
                    },
                    sources=[str(voice_refs[sid].relative_to(project_dir))],
                    episode=args.episode,
                    line=i,
                )

    # ── Phase 3: Scene images (Flux 2 via ComfyUI) ─────────────────
    if not args.skip_image:
        ensure_comfyui()
        img_w = w // 2 if args.low_res else w
        img_h = h // 2 if args.low_res else h
        res_label = f"{img_w}x{img_h}" + (" (low-res)" if args.low_res else "")
        print(f"\n[PHASE 3] Scene images (Flux 2, {len(scenes)} scenes, {res_label})")
        for sc in scenes:
            sid = sc["scene_id"]
            img_path = segments_dir / f"scene_{sid:02d}.png"
            img_prompt = sc.get("image_prompt", "")
            img_seed = sc.get("image_seed", 42)

            if img_path.exists():
                print(f"  Scene {sid}: cached")
                continue

            if not img_prompt:
                print(f"  Scene {sid}: no image_prompt, skipping")
                continue

            print(f"  Scene {sid}: generating ({img_w}x{img_h})...")
            prompt = Flux2PromptBuilder.image(
                text=img_prompt, width=img_w, height=img_h, seed=img_seed,
                filename_prefix=f"storyboard_scene_{sid:02d}",
            )
            result = client.queue(prompt)
            client.extract_image(result, "8", img_path)
            print(f"    -> {img_path.name}")
            registry.register_asset(
                file_path=str(img_path.relative_to(project_dir)),
                asset_type="image",
                model="flux2_dev_fp8",
                prompt=img_prompt,
                seed=img_seed,
                params={"width": img_w, "height": img_h},
                sources=[str(script_path.relative_to(project_dir))],
                episode=args.episode,
            )

    # ── Summary ─────────────────────────────────────────────────────
    print(f"\n{'=' * 70}")
    print(f"  STORYBOARD PRÊT")
    print(f"  Dossier: {segments_dir}")

    # Count what's ready
    n_voice = sum(1 for sid in speakers if (segments_dir / f"voice_ref_{sid}.wav").exists())
    n_audio = sum(1 for i in range(len(all_lines))
                  if (segments_dir / f"{i:03d}_{all_lines[i]['speaker']}.wav").exists())
    n_images = sum(1 for sc in scenes
                   if (segments_dir / f"scene_{sc['scene_id']:02d}.png").exists())

    print(f"  Voice refs: {n_voice}/{len(speakers)}")
    print(f"  TTS audio: {n_audio}/{len(all_lines)}")
    print(f"  Scene images: {n_images}/{len(scenes)}")
    print(f"\n  Viewer: python storyboard_viewer.py --project {args.project} --episode {args.episode}")
    print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

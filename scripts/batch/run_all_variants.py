#!/usr/bin/env python3
"""
run_all_variants.py — Generate LTX videos for ALL B/C image variants.

For each line that has a B or C image, generate a video using the existing
padded audio + the variant image. This creates comparison videos for
the viewer (A/B/C columns).

Usage:
  python run_all_variants.py --project bebe_animaux --episode s01e01
  python run_all_variants.py --project fraise_vs_avocat --episode s01e01
  python run_all_variants.py --all
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import soundfile as sf

from shared.comfyui_client import ComfyUIClient
from shared.ffmpeg_utils import pad_audio
from shared.guidelines import LTX_LIPSYNC_SUFFIX
from shared.workflow_builder import LTXWorkflowBuilder

PROJECTS_DIR = ROOT / "projects"
client = ComfyUIClient()


def load_lines(script_path: Path) -> list:
    data = json.loads(script_path.read_text(encoding="utf-8"))
    lines = []
    for sc in data.get("scenes", []):
        for ln in sc["lines"]:
            lines.append(
                {
                    "speaker": ln["speaker"],
                    "text": ln["text"],
                    "ltx_prompt": sc.get("ltx_prompt", ""),
                    "scene_id": sc["scene_id"],
                }
            )
    return lines


def find_script(pdir: Path, episode: str) -> Path:
    for candidate in [
        pdir / f"script_{episode}.json",
        pdir / "scripts" / f"script_{episode}.json",
        pdir / "scripts" / f"{episode}.json",
    ]:
        if candidate.exists():
            return candidate
    return None


def render_ltx(image_path, audio_path, output_path, ltx_prompt):
    if output_path.exists() and output_path.stat().st_size > 10000:
        return True
    try:
        client.free_memory()
        time.sleep(1)
        img = client.copy_to_input(image_path, "var_img.png")
        aud = client.copy_to_input(audio_path, "var_aud.wav")
        info = sf.info(str(audio_path))
        prompt = (
            LTXWorkflowBuilder()
            .set_image(img)
            .set_audio(aud)
            .set_dimensions(720, 1280)
            .set_duration(info.duration)
            .set_prompt(ltx_prompt)
            .build()
        )
        result = client.queue(prompt, timeout=600)
        client.extract_video_from_result(result, output_path)
        print(f"  OK {output_path.name} ({output_path.stat().st_size // 1024}K)", flush=True)
        return True
    except Exception as e:
        print(f"  FAIL {output_path.name}: {e}", flush=True)
        return False


def process_variants(project_id: str, episode: str):
    pdir = PROJECTS_DIR / project_id
    script_path = find_script(pdir, episode)
    if not script_path:
        print(f"Script not found for {project_id}/{episode}")
        return

    lines = load_lines(script_path)
    base_seg = pdir / "segments" / episode

    for variant_name, variant_suffix in [("optionB_seeds", "B"), ("optionC_poses", "C")]:
        variant_dir = pdir / "segments" / f"{episode}_{variant_name}"
        if not variant_dir.exists():
            print(f"  No {variant_suffix} dir: {variant_dir.name}")
            continue

        print(f"\n{'=' * 60}", flush=True)
        print(f"  {project_id} / {episode} / Variant {variant_suffix}", flush=True)
        print(f"{'=' * 60}", flush=True)

        ok = 0
        for i, ln in enumerate(lines):
            sp = ln["speaker"]

            # Find variant image (1-indexed: line 0 -> scene_01.png)
            img = variant_dir / f"scene_{i + 1:02d}.png"
            if not img.exists():
                continue

            # Find padded audio (try v5 first, then any existing)
            padded = None
            for suffix in ["_padded_v5.wav", "_padded_v4.wav", "_padded_v3.wav", "_padded.wav"]:
                candidate = base_seg / f"{i:03d}_{sp}{suffix}"
                if candidate.exists():
                    padded = candidate
                    break

            if padded is None:
                # Try to create padded from raw TTS
                raw = base_seg / f"{i:03d}_{sp}.wav"
                if raw.exists():
                    padded = base_seg / f"{i:03d}_{sp}_padded_v5.wav"
                    pad_audio(raw, padded, pad_start=0.5, pad_end=0.3)
                else:
                    continue

            output = variant_dir / f"{i:03d}_{sp}_ltx_v5.mp4"

            ltx_prompt = (
                ln["ltx_prompt"] if ln["ltx_prompt"] else f"Character speaks.{LTX_LIPSYNC_SUFFIX}"
            )

            print(f"\n[{variant_suffix} L{i}] {sp} — {img.name}", flush=True)
            if render_ltx(img, padded, output, ltx_prompt):
                ok += 1

        print(f"\n{variant_suffix}: {ok} segments rendered", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", default="")
    parser.add_argument("--episode", default="s01e01")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    if not client.is_running():
        print("ComfyUI not running!")
        return

    print(f"Started: {datetime.now().isoformat()}", flush=True)

    if args.all:
        # Priority order: bebe_animaux first, then fruits
        for proj, ep in [
            ("bebe_animaux", "s01e01"),
            ("bebe_animaux", "s00e01_presentation"),
            ("fraise_vs_avocat", "s01e01"),
            ("fraise_vs_avocat", "s00e01_presentation"),
        ]:
            process_variants(proj, ep)
    elif args.project:
        process_variants(args.project, args.episode)
    else:
        print("Usage: --project X --episode Y  or  --all")

    print(f"\nDone: {datetime.now().isoformat()}", flush=True)


if __name__ == "__main__":
    main()

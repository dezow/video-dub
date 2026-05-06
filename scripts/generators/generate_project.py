#!/usr/bin/env python3
"""
generate_project.py — Génère un épisode complet d'un projet vidéo.

Pipeline : Flux 2 (image par speaker) → Qwen3 TTS (voix par personnage) →
           LTX-2.3 (vidéo relay-frame par réplique) → FFmpeg (concat)

Usage :
  source .venv_comfyui/bin/activate
  python generate_project.py --project fraise_vs_avocat --episode s01e01
  python generate_project.py --project bebe_animaux --episode s01e01 --skip-image
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient
from shared.ffmpeg_utils import concat_segments, depad_video, extract_last_frame, pad_audio
from shared.guidelines import (
    LTX_AUDIO_PAD_END_S,
    LTX_AUDIO_PAD_START_S,
    warn_segment,
)
from shared.script_schema import normalize_script
from shared.workflow_builder import Flux2PromptBuilder, LTXWorkflowBuilder

PROJECTS_DIR = ROOT / "projects"
VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
TTS_QWEN_RAW = str(ROOT / "04_tts" / "tts_qwen_raw.py")


def generate_tts(text: str, speaker_config: dict, output_path: Path) -> Path:
    """Generate TTS audio for a speaker line. Skips if file already exists."""
    if output_path.exists() and output_path.stat().st_size > 100:
        return output_path

    tts_cfg = speaker_config.get("tts", speaker_config)
    cmd = [
        VENV_QWEN,
        TTS_QWEN_RAW,
        "--text",
        text,
        "--instruct",
        tts_cfg.get("instruct", speaker_config.get("instruct", "")),
        "--language",
        tts_cfg.get("language", speaker_config.get("language", "French")),
        "--output",
        str(output_path),
        "--temperature",
        str(tts_cfg.get("temperature", speaker_config.get("temperature", 1.0))),
        "--repetition-penalty",
        str(tts_cfg.get("repetition_penalty", speaker_config.get("repetition_penalty", 1.05))),
        "--seed",
        str(tts_cfg.get("seed", speaker_config.get("seed", -1))),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"TTS failed: {result.stderr[-300:]}")
    return output_path


def crop_half(image_path: Path, zone: str, width: int, half_height: int, output_path: Path) -> Path:
    """Crop top or bottom half of an image using PIL."""
    if output_path.exists():
        return output_path
    from PIL import Image

    img = Image.open(image_path)
    if zone == "top":
        box = (0, 0, width, half_height)
    else:
        box = (0, half_height, width, half_height * 2)
    img.crop(box).save(output_path)
    return output_path


def composite_split_image(top_path: Path, bottom_path: Path, output_path: Path) -> Path:
    """Stack two half-images into one full frame using PIL."""
    if output_path.exists():
        return output_path
    from PIL import Image

    top = Image.open(top_path)
    bottom = Image.open(bottom_path)
    full = Image.new("RGB", (top.width, top.height + bottom.height))
    full.paste(top, (0, 0))
    full.paste(bottom, (0, top.height))
    full.save(output_path)
    return output_path


def composite_split_video(
    animated_video: Path, static_image: Path, output_path: Path, animated_zone: str
) -> Path:
    """Combine animated half-video + static half-image into full frame with audio."""
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(animated_video),
        ],
        capture_output=True,
        text=True,
    )
    duration = probe.stdout.strip()

    if animated_zone == "top":
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(animated_video),
            "-loop",
            "1",
            "-i",
            str(static_image),
            "-filter_complex",
            "[1:v]setpts=PTS-STARTPTS,fps=25[static];[0:v][static]vstack=inputs=2[v]",
            "-map",
            "[v]",
            "-map",
            "0:a",
            "-t",
            duration,
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            str(output_path),
        ]
    else:
        cmd = [
            "ffmpeg",
            "-y",
            "-loop",
            "1",
            "-i",
            str(static_image),
            "-i",
            str(animated_video),
            "-filter_complex",
            "[0:v]setpts=PTS-STARTPTS,fps=25[static];[static][1:v]vstack=inputs=2[v]",
            "-map",
            "[v]",
            "-map",
            "1:a",
            "-t",
            duration,
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-preset",
            "fast",
            "-c:a",
            "aac",
            str(output_path),
        ]

    subprocess.run(cmd, capture_output=True)
    return output_path


def main():
    parser = argparse.ArgumentParser(description="Generate a project episode")
    parser.add_argument("--project", required=True, help="Project ID (folder name)")
    parser.add_argument("--episode", default="s01e01", help="Episode ID")
    parser.add_argument("--skip-image", action="store_true")
    parser.add_argument("--start-from", type=int, default=0, help="Start from line N")
    args = parser.parse_args()

    project_dir = PROJECTS_DIR / args.project
    config = json.loads((project_dir / "config.json").read_text(encoding="utf-8"))
    script = json.loads((project_dir / f"script_{args.episode}.json").read_text(encoding="utf-8"))

    segments_dir = project_dir / "segments" / args.episode
    segments_dir.mkdir(parents=True, exist_ok=True)
    output_dir = project_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    registry = AssetRegistry(args.project)

    # Normalize script: supports both scenes[].lines[] and flat lines[] formats
    shots = normalize_script(script)
    lines = [
        {
            "speaker": s.speaker,
            "text": s.text,
            "image_prompt": s.image_prompt,
            "scene_id": s.scene_id,
        }
        for s in shots
    ]
    speakers = config["speakers"]
    fmt = config.get("format", {})
    w = fmt.get("width", config.get("ltx_width", config.get("image_width", 720)))
    h = fmt.get("height", config.get("ltx_height", config.get("image_height", 1280)))

    client = ComfyUIClient()

    print("=" * 70)
    print(f"  Projet : {config['title']}")
    print(f"  Épisode : {script.get('title', args.episode)}")
    print(f"  Répliques : {len(lines)}, Format : {w}×{h}")
    print(f"  Personnages : {', '.join(s['name'] for s in speakers.values())}")
    print("=" * 70)

    # ── Split-screen config ────────────────────────────────────────────
    is_split = config.get("dialogue_mode") == "split"
    split_zones = config.get("split_config", {}).get("speaker_zones", {})
    half_h = h // 2
    img_h = half_h if is_split else h
    split_master = segments_dir / "split_master.png"

    if is_split:
        # Validate split config — only check speakers that actually appear in the script
        script_speakers = {line["speaker"] for line in lines}
        missing_zones = script_speakers - set(split_zones.keys())
        if missing_zones:
            raise ValueError(
                f"Speakers {missing_zones} appear in script but are missing from "
                f"split_config.speaker_zones. Either add them or switch to close-up mode."
            )
        top_sids = [s for s, z in split_zones.items() if z == "top"]
        bot_sids = [s for s, z in split_zones.items() if z == "bottom"]
        if not top_sids or not bot_sids:
            raise ValueError(
                "split_config.speaker_zones must have at least one 'top' and one 'bottom'"
            )
        print(f"  Mode : SPLIT-SCREEN ({w}×{half_h} per speaker)")
        print(f"  Zones : {split_zones}")

    # ── Step 1: Generate speaker images ──────────────────────────────────
    speaker_images = {}
    if not args.skip_image:
        for sid, sp in speakers.items():
            img_path = segments_dir / f"speaker_{sid}.png"
            img_prompt = sp.get("image_prompt", config.get("image_prompt", ""))
            img_seed = sp.get("image_seed", config.get("image_seed", 42))

            if img_path.exists():
                print(f"[IMAGE] {sp['name']}: cached")
            elif img_prompt:
                print(f"[IMAGE] {sp['name']}: generating ({w}×{img_h})...")
                prompt = Flux2PromptBuilder.image(
                    text=img_prompt,
                    width=w,
                    height=img_h,
                    seed=img_seed,
                    filename_prefix=f"proj_{args.project}_{sid}",
                )
                result = client.queue(prompt)
                client.extract_image(result, "8", img_path)
                registry.register_asset(
                    file_path=str(img_path.relative_to(project_dir)),
                    asset_type="image",
                    model="flux2_dev_fp8",
                    prompt=img_prompt,
                    seed=img_seed,
                    params={"width": w, "height": img_h},
                    episode=args.episode,
                )
                print(f"    → {img_path.name}")
            speaker_images[sid] = img_path

        # Build split-screen master composite
        if is_split:
            composite_split_image(
                speaker_images[top_sids[0]], speaker_images[bot_sids[0]], split_master
            )
            registry.register_asset(
                file_path=str(split_master.relative_to(project_dir)),
                asset_type="image",
                model="pillow_composite",
                params={"width": w, "height": h, "type": "split_master"},
                sources=[
                    str(speaker_images[top_sids[0]].relative_to(project_dir)),
                    str(speaker_images[bot_sids[0]].relative_to(project_dir)),
                ],
                episode=args.episode,
            )
            print(f"[IMAGE] Split master: {split_master.name}")
    else:
        print("[IMAGE] (skip)")
        for sid in speakers:
            img = segments_dir / f"speaker_{sid}.png"
            if not img.exists():
                img = project_dir / "scene.png"
            speaker_images[sid] = img
        # Rebuild split master from cached images if needed
        if is_split and not split_master.exists():
            composite_split_image(
                speaker_images[top_sids[0]], speaker_images[bot_sids[0]], split_master
            )
            registry.register_asset(
                file_path=str(split_master.relative_to(project_dir)),
                asset_type="image",
                model="pillow_composite",
                params={"width": w, "height": h, "type": "split_master"},
                sources=[
                    str(speaker_images[top_sids[0]].relative_to(project_dir)),
                    str(speaker_images[bot_sids[0]].relative_to(project_dir)),
                ],
                episode=args.episode,
            )
            print(f"[IMAGE] Split master rebuilt: {split_master.name}")

    # ── Step 2: Generate each line (TTS + LTX relay-frame) ──────────────
    ltx_prompt_base = config.get("ltx_prompt", config.get("ltx", {}).get("prompt", ""))
    LTX_LIPSYNC_SUFFIX = (
        " The character's mouth opens and closes as they talk, visible lip movements "
        "synchronized with speech. Animated facial expressions. "
        "Expressive body language, gestures with hands, slight head turns, "
        "leans forward when making a point, shoulders move naturally. "
        "Static camera, very slow subtle zoom in. No lateral movement."
    )

    prev_speaker = None
    current_frame = None
    segment_paths = []
    metadata = {"segments": []}

    for i, line in enumerate(lines):
        if i < args.start_from:
            seg_path = segments_dir / f"{i:03d}_{line['speaker']}.mp4"
            if seg_path.exists():
                segment_paths.append(seg_path)
                frame = segments_dir / f"{i:03d}_lastframe.png"
                if frame.exists():
                    current_frame = frame
                prev_speaker = line["speaker"]
            continue

        speaker_id = line["speaker"]
        speaker = speakers[speaker_id]
        text = line["text"]

        print(f'\n[{i + 1}/{len(lines)}] {speaker["name"]}: "{text}"')

        # TTS
        audio_path = segments_dir / f"{i:03d}_{speaker_id}.wav"
        print("    TTS...", end=" ", flush=True)
        generate_tts(text, speaker, audio_path)
        raw_info = sf.info(str(audio_path))

        # Pad audio for LTX warm-up
        padded_path = segments_dir / f"{i:03d}_{speaker_id}_padded.wav"
        if not padded_path.exists() or padded_path.stat().st_size < 100:
            pad_audio(
                audio_path,
                padded_path,
                pad_start=LTX_AUDIO_PAD_START_S,
                pad_end=LTX_AUDIO_PAD_END_S,
            )
        audio_info = sf.info(str(padded_path))
        tts_cfg = speaker.get("tts", speaker)
        registry.register_asset(
            file_path=str(audio_path.relative_to(project_dir)),
            asset_type="tts",
            model="qwen3_tts_raw",
            prompt=text,
            seed=tts_cfg.get("seed", speaker.get("seed", -1)),
            params={
                "instruct": tts_cfg.get("instruct", speaker.get("instruct", "")),
                "language": tts_cfg.get("language", speaker.get("language", "French")),
                "temperature": tts_cfg.get("temperature", speaker.get("temperature", 1.0)),
                "repetition_penalty": tts_cfg.get(
                    "repetition_penalty", speaker.get("repetition_penalty", 1.05)
                ),
                "duration_s": round(raw_info.duration, 2),
            },
            episode=args.episode,
            line=i,
        )
        print(f"({raw_info.duration:.1f}s, padded {audio_info.duration:.1f}s)")

        # Validate segment
        for w_msg in warn_segment(raw_info.duration, text, n_characters=1):
            print(f"    ⚠ {w_msg}")

        # Choose input frame — use the SAME image the viewer shows for this shot
        # Priority: 1) scene image matching this shot, 2) line-specific, 3) speaker portrait
        if is_split:
            current_frame = split_master
            print(f"    Image: {split_master.name} (split)")
        else:
            found_image = False
            # 1) Scene-based image (what the viewer displays)
            scene_id = line.get("scene_id", 0)
            if scene_id:
                for suffix in ["_A", ""]:
                    scene_img = segments_dir / f"scene_{scene_id:02d}{suffix}.png"
                    if scene_img.exists():
                        current_frame = scene_img
                        print(f"    Image: {scene_img.name} (scene {scene_id})")
                        found_image = True
                        break
            # 2) Per-line image
            if not found_image:
                line_img = segments_dir / f"line_{i:03d}_{speaker_id}_A.png"
                if line_img.exists():
                    current_frame = line_img
                    print(f"    Image: {line_img.name} (per-line)")
                    found_image = True
            # 3) Speaker portrait fallback
            if not found_image:
                if speaker_id in speaker_images and speaker_images[speaker_id].exists():
                    current_frame = speaker_images[speaker_id]
                    print(f"    Image: {current_frame.name} (portrait)")
                    found_image = True
            if not found_image and current_frame is None:
                print(f"    ⚠ NO IMAGE FOUND for shot {i + 1}")

        # Build LTX prompt — use scene-specific ltx_prompt from script if available
        scene_id = line.get("scene_id", 0)
        scene_data = {sc["scene_id"]: sc for sc in script.get("scenes", [])}.get(scene_id, {})
        scene_ltx = scene_data.get("ltx_prompt", "")
        if scene_ltx:
            ltx_prompt = scene_ltx
        else:
            ltx_prompt = (
                f"{speaker['name']} speaks directly to camera in this scene. "
                f"{ltx_prompt_base} "
                f"{LTX_LIPSYNC_SUFFIX}"
            )

        # Free VRAM before LTX
        client.free_memory()

        seg_path = segments_dir / f"{i:03d}_{speaker_id}.mp4"

        if is_split:
            # ── Split-screen: crop → LTX half → composite ──────────────
            speaker_zone = split_zones[speaker_id]
            other_zone = "bottom" if speaker_zone == "top" else "top"

            # Crop speaker's half for LTX input
            cropped_frame = segments_dir / f"{i:03d}_cropped.png"
            crop_half(current_frame, speaker_zone, w, half_h, cropped_frame)
            registry.register_asset(
                file_path=str(cropped_frame.relative_to(project_dir)),
                asset_type="image",
                model="pillow_crop",
                params={"width": w, "height": half_h, "zone": speaker_zone},
                sources=[str(current_frame.relative_to(project_dir))],
                episode=args.episode,
                line=i,
            )

            # Crop static half
            static_img = segments_dir / f"{i:03d}_static.png"
            crop_half(current_frame, other_zone, w, half_h, static_img)
            registry.register_asset(
                file_path=str(static_img.relative_to(project_dir)),
                asset_type="image",
                model="pillow_crop",
                params={"width": w, "height": half_h, "zone": other_zone},
                sources=[str(current_frame.relative_to(project_dir))],
                episode=args.episode,
                line=i,
            )

            # LTX at half height
            half_video = segments_dir / f"{i:03d}_{speaker_id}_half.mp4"
            print(f"    LTX split ({w}×{half_h}, zone={speaker_zone})...")

            img_name = client.copy_to_input(cropped_frame, f"seg_{i:03d}_img.png")
            aud_name = client.copy_to_input(padded_path, f"seg_{i:03d}_aud.wav")

            builder = LTXWorkflowBuilder()
            prompt = (
                builder.set_image(img_name)
                .set_audio(aud_name)
                .set_dimensions(w, half_h)
                .set_duration(audio_info.duration)
                .set_prompt(ltx_prompt)
                .build()
            )

            result = client.queue(prompt)
            raw_half = segments_dir / f"{i:03d}_{speaker_id}_half_raw.mp4"
            client.extract_latest_video(raw_half)

            # Depad half video
            depad_video(
                raw_half, half_video, pad_start=LTX_AUDIO_PAD_START_S, pad_end=LTX_AUDIO_PAD_END_S
            )

            registry.register_asset(
                file_path=str(half_video.relative_to(project_dir)),
                asset_type="ltx_video",
                model="ltx_2.3_fp8",
                prompt=ltx_prompt,
                params={"width": w, "height": half_h, "duration_s": round(raw_info.duration, 2)},
                sources=[
                    str(cropped_frame.relative_to(project_dir)),
                    str(padded_path.relative_to(project_dir)),
                ],
                episode=args.episode,
                line=i,
            )

            # Composite: animated half + static half → full 720×1280
            print(f"    Composite ({speaker_zone} animated + {other_zone} static)...")
            composite_split_video(half_video, static_img, seg_path, speaker_zone)
            registry.register_asset(
                file_path=str(seg_path.relative_to(project_dir)),
                asset_type="ltx_video",
                model="ffmpeg_split_composite",
                params={"width": w, "height": h, "animated_zone": speaker_zone},
                sources=[
                    str(half_video.relative_to(project_dir)),
                    str(static_img.relative_to(project_dir)),
                ],
                episode=args.episode,
                line=i,
            )
            segment_paths.append(seg_path)

        else:
            # ── Close-up mode (original) ────────────────────────────────
            print(f"    LTX ({w}×{h})...")

            img_name = client.copy_to_input(current_frame, f"seg_{i:03d}_img.png")
            aud_name = client.copy_to_input(padded_path, f"seg_{i:03d}_aud.wav")

            builder = LTXWorkflowBuilder()
            prompt = (
                builder.set_image(img_name)
                .set_audio(aud_name)
                .set_dimensions(w, h)
                .set_duration(audio_info.duration)
                .set_prompt(ltx_prompt)
                .build()
            )

            result = client.queue(prompt)
            raw_video = segments_dir / f"{i:03d}_{speaker_id}_raw.mp4"
            client.extract_latest_video(raw_video)

            # Depad video (remove LTX warm-up silence)
            depad_video(
                raw_video, seg_path, pad_start=LTX_AUDIO_PAD_START_S, pad_end=LTX_AUDIO_PAD_END_S
            )

            registry.register_asset(
                file_path=str(seg_path.relative_to(project_dir)),
                asset_type="ltx_video",
                model="ltx_2.3_fp8",
                prompt=ltx_prompt,
                params={"width": w, "height": h, "duration_s": round(raw_info.duration, 2)},
                sources=[
                    str(current_frame.relative_to(project_dir)),
                    str(padded_path.relative_to(project_dir)),
                ],
                episode=args.episode,
                line=i,
            )
            segment_paths.append(seg_path)

        # Extract last frame for relay
        frame_path = segments_dir / f"{i:03d}_lastframe.png"
        extract_last_frame(seg_path, frame_path)
        registry.register_asset(
            file_path=str(frame_path.relative_to(project_dir)),
            asset_type="image",
            model="ffmpeg_extract_frame",
            params={"type": "last_frame"},
            sources=[str(seg_path.relative_to(project_dir))],
            episode=args.episode,
            line=i,
        )
        current_frame = frame_path
        prev_speaker = speaker_id

        # Save metadata
        metadata["segments"].append(
            {
                "index": i,
                "speaker": speaker_id,
                "text": text,
                "duration_s": round(audio_info.duration, 1),
                "ltx_prompt": ltx_prompt,
            }
        )
        (segments_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        print(f"    ✓ segment {i:03d} done")

    # ── Step 3: Concat ───────────────────────────────────────────────────
    if segment_paths:
        final_path = output_dir / f"{args.episode}_final.mp4"
        print(f"\n[CONCAT] {len(segment_paths)} segments → {final_path.name}")
        concat_segments(segment_paths, final_path)
        registry.register_asset(
            file_path=str(final_path.relative_to(project_dir)),
            asset_type="final_video",
            model="ffmpeg_concat",
            params={"segment_count": len(segment_paths), "width": w, "height": h},
            sources=[str(p.relative_to(project_dir)) for p in segment_paths],
            episode=args.episode,
        )

        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(final_path),
            ],
            capture_output=True,
            text=True,
        )
        duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

        print(f"\n{'=' * 70}")
        print("  ✅ ÉPISODE TERMINÉ")
        print(f"  Fichier : {final_path}")
        print(f"  Durée : {duration:.1f}s")
        print(f"{'=' * 70}")


if __name__ == "__main__":
    main()

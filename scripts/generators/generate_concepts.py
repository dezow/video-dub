#!/usr/bin/env python3
"""
generate_concepts.py — Produit des concepts vidéo (reconstitutions historiques, dialogues).

Usage:
  source .venv_comfyui/bin/activate
  python generate_concepts.py [--concept 1|2|both]
"""

import argparse
import subprocess
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient
from shared.ffmpeg_utils import concat_segments, extract_last_frame
from shared.workflow_builder import Flux2PromptBuilder, LTXWorkflowBuilder

VENV_QWEN = str(ROOT / ".venv_qwen_tts" / "bin" / "python")
TTS_QWEN_RAW = str(ROOT / "04_tts" / "tts_qwen_raw.py")
OUTPUT_DIR = ROOT / "workspace" / "output" / "concepts"

registry = None  # initialized in main()


def _rel(path: Path) -> str:
    """Return path relative to project dir (or ROOT fallback) for registry entries."""
    project_dir = ROOT / "projects" / "concepts"
    try:
        return str(path.relative_to(project_dir))
    except ValueError:
        # File is outside project dir (e.g. workspace/output/) — use ROOT-relative
        return str(path.relative_to(ROOT))


def generate_image(
    client: ComfyUIClient,
    prompt_text: str,
    output_path: Path,
    width: int = 1024,
    height: int = 1024,
    seed: int = 42,
) -> Path:
    """Generate image with Flux 2 Dev."""
    if output_path.exists():
        print(f"    (cached) {output_path.name}")
        return output_path
    print(f"  [Flux 2] {output_path.stem}...")
    prompt = Flux2PromptBuilder.image(
        text=prompt_text,
        width=width,
        height=height,
        seed=seed,
        filename_prefix=f"concepts/{output_path.stem}",
    )
    result = client.queue(prompt)
    client.extract_image(result, "8", output_path)
    print(f"    → {output_path.name}")
    registry.register_asset(
        file_path=_rel(output_path),
        asset_type="image",
        model="flux2_dev_fp8",
        prompt=prompt_text,
        seed=seed,
        params={"width": width, "height": height},
    )
    return output_path


def generate_tts(
    text: str,
    output_path: Path,
    instruct: str,
    seed: int = 46,
    temperature: float = 1.05,
    rep_penalty: float = 1.10,
) -> Path:
    """Generate TTS with Qwen3 VoiceDesign."""
    if output_path.exists() and output_path.stat().st_size > 100:
        info = sf.info(str(output_path))
        print(f"  [TTS] (cached) {output_path.name} ({info.duration:.1f}s)")
        return output_path
    print(f"  [TTS] {output_path.stem}...")
    cmd = [
        VENV_QWEN,
        TTS_QWEN_RAW,
        "--text",
        text,
        "--instruct",
        instruct,
        "--language",
        "French",
        "--output",
        str(output_path),
        "--temperature",
        str(temperature),
        "--repetition-penalty",
        str(rep_penalty),
        "--seed",
        str(seed),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
    if result.returncode != 0:
        raise RuntimeError(f"TTS failed: {result.stderr[-300:]}")
    info = sf.info(str(output_path))
    print(f"    → {output_path.name} ({info.duration:.1f}s)")
    registry.register_asset(
        file_path=_rel(output_path),
        asset_type="tts",
        model="qwen3_voicedesign",
        prompt=text,
        seed=seed,
        params={
            "instruct": instruct,
            "temperature": temperature,
            "repetition_penalty": rep_penalty,
            "language": "French",
            "duration": info.duration,
        },
    )
    return output_path


def generate_ltx_video(
    client: ComfyUIClient,
    image_path: Path,
    audio_path: Path,
    output_path: Path,
    ltx_prompt: str = "",
    width: int = 1280,
    height: int = 720,
) -> Path:
    """Generate video with LTX-2.3."""
    print(f"  [LTX-2.3] {output_path.stem} ({width}×{height})...")
    audio_info = sf.info(str(audio_path))

    img_name = client.copy_to_input(image_path, f"concept_{output_path.stem}_img.png")
    aud_name = client.copy_to_input(audio_path, f"concept_{output_path.stem}_aud.wav")

    builder = LTXWorkflowBuilder()
    prompt = (
        builder.set_image(img_name)
        .set_audio(aud_name)
        .set_dimensions(width, height)
        .set_duration(audio_info.duration)
        .set_prompt(ltx_prompt)
        .build()
    )

    client.queue(prompt)
    client.extract_latest_video(output_path)
    print(f"    → {output_path.name}")
    registry.register_asset(
        file_path=_rel(output_path),
        asset_type="ltx_video",
        model="ltx_2.3_fp8",
        prompt=ltx_prompt,
        seed=-1,
        params={
            "width": width,
            "height": height,
            "duration": audio_info.duration,
        },
        sources=[_rel(image_path), _rel(audio_path)],
    )
    return output_path


def concat_videos(video_a: Path, video_b: Path, output: Path) -> Path:
    return concat_segments([video_a, video_b], output)


# ═══════════════════════════════════════════════════════════════════════════
# CONCEPT 1 : Agora d'Athènes
# ═══════════════════════════════════════════════════════════════════════════


def concept_1_agora(client: ComfyUIClient):
    print("\n" + "=" * 70)
    print("  CONCEPT 1 : Reconstitution historique — Agora d'Athènes")
    print("=" * 70)

    image = generate_image(
        client,
        prompt_text=(
            "Hyper-realistic photographic reconstruction of the ancient Athenian Agora, "
            "circa 430 BCE, at golden hour. First-person perspective. Two philosophers in "
            "flowing white chitons debate passionately. The Parthenon crowns the Acropolis "
            "in the background. Market stalls with terracotta amphorae, olive oil, figs. "
            "Warm golden light. Shot on ARRI Alexa 65, 25mm, shallow depth of field."
        ),
        output_path=OUTPUT_DIR / "agora_athens.png",
        width=1280,
        height=720,
        seed=314,
    )

    narration = generate_tts(
        text=(
            "Athènes, quatre cent trente avant notre ère. "
            "Au cœur de l'Agora, les philosophes débattent du sens de la démocratie. "
            "Socrate interpelle les passants, remettant en question leurs certitudes."
        ),
        output_path=OUTPUT_DIR / "agora_narration.wav",
        instruct="A deep, calm male French documentary narrator. Gravelly baritone, contemplative.",
        seed=100,
        temperature=0.95,
        rep_penalty=1.05,
    )

    audio_info = sf.info(str(narration))
    video = generate_ltx_video(
        client,
        image,
        narration,
        output_path=OUTPUT_DIR / "agora_video.mp4",
        ltx_prompt="Ancient Greek philosophers debating. Slow pan. Golden hour. Documentary.",
        width=1280,
        height=720,
    )
    print(f"\n  ✅ CONCEPT 1 TERMINÉ : {video}")


# ═══════════════════════════════════════════════════════════════════════════
# CONCEPT 2 : Dialogue Fraise vs Avocat
# ═══════════════════════════════════════════════════════════════════════════


def concept_2_dialogue(client: ComfyUIClient):
    print("\n" + "=" * 70)
    print("  CONCEPT 2 : Dialogue — Fraise vs Avocat (télé-réalité)")
    print("=" * 70)

    image = generate_image(
        client,
        prompt_text=(
            "3D Pixar-quality render of a dramatic reality TV confrontation scene. "
            "Left: anthropomorphic strawberry, angry, pink dress, gold earrings. "
            "Right: smug avocado, leather jacket, gold chain. "
            "Luxury TV set, pink/purple mood lighting. Hyper-detailed textures."
        ),
        output_path=OUTPUT_DIR / "fraise_avocat_scene.png",
        width=1280,
        height=720,
        seed=555,
    )

    # Fraise speaks
    audio_a = generate_tts(
        text="Non mais attends, tu te moques de moi là ? La banane m'a tout raconté !",
        output_path=OUTPUT_DIR / "fraise_voice.wav",
        instruct="High-pitched dramatic French woman, 20s, reality TV, emotional.",
        seed=200,
    )

    video_a = generate_ltx_video(
        client,
        image,
        audio_a,
        output_path=OUTPUT_DIR / "fraise_parle.mp4",
        ltx_prompt="Angry strawberry speaks, avocado reacts. Static camera, slow zoom.",
        width=1280,
        height=720,
    )

    # Extract last frame
    last_frame = OUTPUT_DIR / "last_frame.png"
    extract_last_frame(video_a, last_frame)
    registry.register_asset(
        file_path=_rel(last_frame),
        asset_type="image",
        model="ffmpeg_extract",
        prompt="",
        seed=-1,
        params={"operation": "extract_last_frame"},
        sources=[_rel(video_a)],
    )

    # Avocat responds
    audio_b = generate_tts(
        text="Écoute ma chérie, calme-toi. La banane raconte n'importe quoi.",
        output_path=OUTPUT_DIR / "avocat_voice.wav",
        instruct="Smooth deep French male, 20s, charming manipulative, slow pacing.",
        seed=300,
    )

    video_b = generate_ltx_video(
        client,
        last_frame,
        audio_b,
        output_path=OUTPUT_DIR / "avocat_repond.mp4",
        ltx_prompt="Avocado responds calmly. Strawberry listens skeptically. Static camera.",
        width=1280,
        height=720,
    )

    final = OUTPUT_DIR / "fraise_vs_avocat_dialogue.mp4"
    concat_videos(video_a, video_b, final)
    registry.register_asset(
        file_path=_rel(final),
        asset_type="final_video",
        model="ffmpeg_concat",
        prompt="",
        seed=-1,
        params={"operation": "concat_segments"},
        sources=[_rel(video_a), _rel(video_b)],
    )
    print(f"\n  ✅ CONCEPT 2 TERMINÉ : {final}")


def main():
    global registry

    parser = argparse.ArgumentParser()
    parser.add_argument("--concept", default="both", choices=["1", "2", "both"])
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "projects" / "concepts").mkdir(parents=True, exist_ok=True)
    registry = AssetRegistry("concepts")
    client = ComfyUIClient()

    if args.concept in ("1", "both"):
        concept_1_agora(client)
    if args.concept in ("2", "both"):
        concept_2_dialogue(client)


if __name__ == "__main__":
    main()

"""
08_avatar/avatar.py — Brique 8 : Avatar IA parlant (MuseTalk v1.5)
───────────────────────────────────────────────────────────────────
Génère un avatar humain animé par l'audio doublé et l'incrustre
en bas à droite de la vidéo nette (zone de flou).

Entrées :
  - video_path        : vidéo nette sans sous-titres (clean_dubbed.mp4)
  - audio_path        : audio doublé (dubbed_audio.wav)
  - reference_image   : photo portrait du personnage (JPG/PNG)

Sortie :
  - workspace/output/<job_id>_avatar_dubbed.mp4

MuseTalk v1.5 tourne dans son propre venv (.venv_avatar) pour éviter
les conflits de dépendances (tensorflow, mmcv, etc.).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import os
import json
import tempfile
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.config import HF_HOME_DIR, TORCH_HOME_DIR

MUSETALK_DIR  = Path(__file__).resolve().parent / "MuseTalk"
AVATAR_VENV   = ROOT / ".venv_avatar"
MODELS_DIR    = MUSETALK_DIR / "models"

OUTPUT_DIR    = ROOT / "workspace" / "output"
INTER_DIR     = ROOT / "workspace" / "intermediate"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _avatar_python() -> str:
    """Retourne le Python du venv avatar (ou système si absent)."""
    candidates = [
        AVATAR_VENV / "bin" / "python",
        AVATAR_VENV / "bin" / "python3",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return sys.executable  # fallback : venv principal


def _check_musetalk_installed() -> bool:
    """Vérifie que MuseTalk est cloné et que les modèles principaux sont présents."""
    if not MUSETALK_DIR.exists():
        return False
    required = [
        MODELS_DIR / "musetalkV15" / "unet.pth",
        MODELS_DIR / "dwpose"      / "dw-ll_ucoco_384.pth",
        MODELS_DIR / "whisper"     / "pytorch_model.bin",  # format transformers (pas tiny.pt)
    ]
    return all(p.exists() for p in required)


def _get_video_duration(path: str) -> float:
    """Durée d'une vidéo via ffprobe."""
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", path],
            capture_output=True, text=True, check=True,
        )
        return float(result.stdout.strip())
    except Exception:
        return 0.0


def _composite_avatar(
    clean_video: str,
    avatar_video: str,
    output_path: str,
    x: int,
    y: int,
    width: int,
    height: int,
    background: bool,
    bg_color: str,
    bg_opacity: float,
    crf: int = 18,
    preset: str = "fast",
):
    """
    Incrustre la vidéo avatar sur la vidéo nette via ffmpeg.
    Si background=True, dessine un rectangle semi-transparent derrière l'avatar.
    """
    pad = 20  # padding du fond autour de l'avatar

    # Convertit #rrggbb → r:g:b pour drawbox
    hex_color = bg_color.lstrip("#")
    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)
    drawbox_color = f"#{hex_color}@{bg_opacity:.2f}"

    if background:
        filter_complex = (
            f"[0:v]drawbox="
            f"x={x - pad}:y={y - pad}:"
            f"w={width + 2*pad}:h={height + 2*pad}:"
            f"color={drawbox_color}:t=fill[bg];"
            f"[1:v]scale={width}:{height}[av];"
            f"[bg][av]overlay={x}:{y}[out]"
        )
    else:
        filter_complex = (
            f"[1:v]scale={width}:{height}[av];"
            f"[0:v][av]overlay={x}:{y}[out]"
        )

    cmd = [
        "ffmpeg", "-y",
        "-i", clean_video,
        "-i", avatar_video,
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-map", "0:a",
        "-c:v", "libx264",
        "-crf", str(crf),
        "-preset", preset,
        "-c:a", "copy",
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)


# ── Entrée principale ─────────────────────────────────────────────────────────

def compose(
    video_path: str,
    audio_path: str,
    job_id: str,
    reference_image: str,
    backend: str = "musetalk",
    x_position: int = 380,
    y_position: int = 1380,
    width: int = 320,
    height: int = 320,
    background: bool = True,
    bg_color: str = "#1a1a2e",
    bg_opacity: float = 0.80,
    bbox_shift: int = 0,
    fps: int = 25,
    batch_size: int = 16,
    parsing_mode: str = "jaw",
    extra_margin: int = 15,
    audio_padding_left: int = 2,
    audio_padding_right: int = 2,
    left_cheek_width: int = 90,
    right_cheek_width: int = 90,
    crf: int = 18,
    preset: str = "fast",
    output_name: str = "",
) -> "AvatarResult":
    """
    Génère l'avatar parlant et l'incrustre dans la vidéo nette.

    Parameters
    ----------
    video_path        : clean_dubbed.mp4 (fond de la vidéo)
    audio_path        : dubbed_audio.wav
    job_id            : identifiant du job
    reference_image   : photo portrait JPG/PNG
    backend           : "musetalk" (seul backend disponible actuellement)
    x_position        : bord gauche de l'avatar (px, repère 1080×1920)
    y_position        : bord supérieur de l'avatar (px)
    width/height      : taille finale de l'avatar dans la vidéo
    background        : fond rectangulaire semi-transparent
    bg_color          : couleur hex du fond (#rrggbb)
    bg_opacity        : opacité du fond (0–1)
    bbox_shift        : décalage bbox MuseTalk (négatif = plus bas, positif = plus haut)
    fps               : images/s de la vidéo avatar générée
    batch_size        : taille de lot MuseTalk
    """
    from shared.models import AvatarResult

    if not _check_musetalk_installed():
        raise RuntimeError(
            "MuseTalk n'est pas installé.\n"
            "Exécutez : bash 08_avatar/install_musetalk.sh\n"
            f"Répertoire attendu : {MUSETALK_DIR}\n"
            f"Modèles attendus dans : {MODELS_DIR}"
        )

    inter_dir = INTER_DIR / job_id
    inter_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # ── 1. Créer le fichier de config d'inférence MuseTalk ──────────────────
    inference_cfg = {
        "task_0": {
            "video_path": str(Path(reference_image).resolve()),
            "audio_path": str(Path(audio_path).resolve()),
        }
    }
    if bbox_shift != 0:
        inference_cfg["task_0"]["bbox_shift"] = bbox_shift

    cfg_path = inter_dir / "musetalk_inference.yaml"
    with open(cfg_path, "w") as f:
        yaml.dump(inference_cfg, f)

    # ── 2. Dossier de résultat MuseTalk ─────────────────────────────────────
    mt_result_dir = inter_dir / "musetalk_result"
    mt_result_dir.mkdir(exist_ok=True)

    # ── 3. Appel MuseTalk via subprocess ─────────────────────────────────────
    python_bin = _avatar_python()

    env = os.environ.copy()
    env["HF_HOME"]    = str(HF_HOME_DIR)
    env["TORCH_HOME"] = str(TORCH_HOME_DIR)

    cmd = [
        python_bin, "-m", "scripts.inference",
        "--inference_config",       str(cfg_path),
        "--result_dir",             str(mt_result_dir),
        "--unet_config",            str(MODELS_DIR / "musetalk" / "musetalk.json"),
        "--unet_model_path",        str(MODELS_DIR / "musetalkV15" / "unet.pth"),
        "--whisper_dir",            str(MODELS_DIR / "whisper"),
        "--vae_type",               "sd-vae",
        "--version",                "v15",
        "--fps",                    str(fps),
        "--batch_size",             str(batch_size),
        "--parsing_mode",           parsing_mode,
        "--extra_margin",           str(extra_margin),
        "--audio_padding_length_left",  str(audio_padding_left),
        "--audio_padding_length_right", str(audio_padding_right),
        "--left_cheek_width",       str(left_cheek_width),
        "--right_cheek_width",      str(right_cheek_width),
        "--bbox_shift",             str(bbox_shift),
        "--use_float16",
    ]

    print(f"   [avatar] Inférence MuseTalk v1.5 ({Path(reference_image).name})…")
    result = subprocess.run(
        cmd,
        cwd=str(MUSETALK_DIR),
        env=env,
        capture_output=False,   # affiche la sortie en temps réel
    )
    if result.returncode != 0:
        raise RuntimeError(f"MuseTalk inference failed (code {result.returncode})")

    # ── 4. Trouver la vidéo générée ──────────────────────────────────────────
    # Sortie MuseTalk : {result_dir}/v15/{video_stem}_{audio_stem}.mp4
    ref_stem   = Path(reference_image).stem
    audio_stem = Path(audio_path).stem
    expected   = mt_result_dir / "v15" / f"{ref_stem}_{audio_stem}.mp4"

    if not expected.exists():
        # Chercher le premier .mp4 produit si le nom ne correspond pas exactement
        mp4s = sorted((mt_result_dir / "v15").glob("*.mp4"))
        if not mp4s:
            raise RuntimeError(
                f"MuseTalk n'a produit aucun fichier MP4 dans {mt_result_dir / 'v15'}"
            )
        expected = mp4s[-1]  # prend le plus récent

    print(f"   [avatar] Vidéo avatar : {expected}")

    # ── 5. Incrustrer l'avatar dans la vidéo nette ──────────────────────────
    filename = f"{output_name}.mp4" if output_name else f"{job_id}_avatar_dubbed.mp4"
    output_path = str(OUTPUT_DIR / filename)
    print(f"   [avatar] Composition sur {Path(video_path).name}…")
    _composite_avatar(
        clean_video=video_path,
        avatar_video=str(expected),
        output_path=output_path,
        x=x_position,
        y=y_position,
        width=width,
        height=height,
        background=background,
        bg_color=bg_color,
        bg_opacity=bg_opacity,
        crf=crf,
        preset=preset,
    )

    duration = _get_video_duration(output_path)
    return AvatarResult(
        output_path=output_path,
        avatar_video_path=str(expected),
        duration_seconds=duration,
    )


def apply_overlay(
    base_video: str,
    avatar_video: str,
    output_path: str,
    x: int,
    y: int,
    width: int,
    height: int,
    background: bool,
    bg_color: str,
    bg_opacity: float,
    crf: int = 18,
    preset: str = "fast",
) -> str:
    """
    Composite a pre-generated avatar video onto a base video (no MuseTalk inference).
    Returns output_path.
    """
    _composite_avatar(
        clean_video=base_video,
        avatar_video=avatar_video,
        output_path=output_path,
        x=x, y=y, width=width, height=height,
        background=background,
        bg_color=bg_color,
        bg_opacity=bg_opacity,
        crf=crf,
        preset=preset,
    )
    return output_path


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Brique 08 — Avatar IA parlant (MuseTalk v1.5)"
    )
    parser.add_argument("--video",           required=True, help="Vidéo nette (clean_dubbed.mp4)")
    parser.add_argument("--audio",           required=True, help="Audio doublé (dubbed_audio.wav)")
    parser.add_argument("--reference-image", required=True, help="Photo portrait JPG/PNG")
    parser.add_argument("--job-id",          required=True)
    parser.add_argument("--x-position",      type=int,   default=740)
    parser.add_argument("--y-position",      type=int,   default=1380)
    parser.add_argument("--width",           type=int,   default=320)
    parser.add_argument("--height",          type=int,   default=480)
    parser.add_argument("--no-background",        action="store_true")
    parser.add_argument("--bg-color",             default="#1a1a2e")
    parser.add_argument("--bg-opacity",           type=float, default=0.80)
    parser.add_argument("--bbox-shift",           type=int,   default=0)
    parser.add_argument("--fps",                  type=int,   default=25)
    parser.add_argument("--batch-size",           type=int,   default=16)
    parser.add_argument("--parsing-mode",         default="jaw", choices=["jaw", "raw", "neck"])
    parser.add_argument("--extra-margin",         type=int,   default=15)
    parser.add_argument("--audio-padding-left",   type=int,   default=2)
    parser.add_argument("--audio-padding-right",  type=int,   default=2)
    parser.add_argument("--left-cheek-width",     type=int,   default=90)
    parser.add_argument("--right-cheek-width",    type=int,   default=90)
    args = parser.parse_args()

    r = compose(
        video_path=args.video,
        audio_path=args.audio,
        job_id=args.job_id,
        reference_image=args.reference_image,
        x_position=args.x_position,
        y_position=args.y_position,
        width=args.width,
        height=args.height,
        background=not args.no_background,
        bg_color=args.bg_color,
        bg_opacity=args.bg_opacity,
        bbox_shift=args.bbox_shift,
        fps=args.fps,
        batch_size=args.batch_size,
        parsing_mode=args.parsing_mode,
        extra_margin=args.extra_margin,
        audio_padding_left=args.audio_padding_left,
        audio_padding_right=args.audio_padding_right,
        left_cheek_width=args.left_cheek_width,
        right_cheek_width=args.right_cheek_width,
    )
    print(f"Avatar : {r.output_path}  ({r.duration_seconds:.1f}s)")


if __name__ == "__main__":
    main()

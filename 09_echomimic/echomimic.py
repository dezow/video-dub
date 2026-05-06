"""
09_echomimic/echomimic.py — Brique 9 : Avatar semi-corps EchoMimic V2
──────────────────────────────────────────────────────────────────────
Génère un avatar animé (tête + épaules + bras + mains) synchronisé à
l'audio doublé, puis l'incrustre dans la vidéo avec sous-titres.

Entrées :
  - video_path        : vidéo rendue avec sous-titres
  - audio_path        : audio doublé (dubbed_audio.wav)
  - reference_image   : portrait DEMI-CORPS (tête + épaules, vue de face)
  - pose_source       : "demo" | "custom" | "auto"
  - pose_reference_video : vidéo driving (pose_source=custom seulement)
  - original_video    : vidéo originale (pose_source=auto seulement)

Sortie :
  - workspace/output/<job_id>_<label>_echomimic_dubbed.mp4

EchoMimic V2 tourne dans .venv_echomimic pour éviter les conflits de
dépendances avec le venv principal (torch 2.5.1 vs 2.x main).
"""

from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.config import HF_HOME_DIR, TORCH_HOME_DIR

ECHOMIMIC_DIR = Path(__file__).resolve().parent / "EchoMimicV2"
ECHOMIMIC_VENV = ROOT / ".venv_echomimic"
MODELS_DIR = ECHOMIMIC_DIR / "pretrained_weights"

OUTPUT_DIR = ROOT / "workspace" / "output"
INTER_DIR = ROOT / "workspace" / "intermediate"


# ── Helpers ──────────────────────────────────────────────────────────────────


def _echomimic_python() -> str:
    """Retourne le Python du venv echomimic (ou système si absent)."""
    candidates = [
        ECHOMIMIC_VENV / "bin" / "python",
        ECHOMIMIC_VENV / "bin" / "python3",
    ]
    for p in candidates:
        if p.exists():
            return str(p)
    return sys.executable


def _check_echomimic_installed() -> bool:
    """Vérifie que EchoMimic V2 est installé et que les modèles principaux sont présents."""
    if not ECHOMIMIC_DIR.exists():
        return False
    required = [
        MODELS_DIR / "denoising_unet_acc.pth",
        MODELS_DIR / "reference_unet.pth",
        MODELS_DIR / "pose_encoder.pth",
        MODELS_DIR / "sd-image-variations-diffusers",
        MODELS_DIR / "sd-vae-ft-mse",
        MODELS_DIR / "audio_processor" / "tiny.pt",
    ]
    return all(p.exists() for p in required)


def _get_video_duration(path: str) -> float:
    """Durée d'une vidéo via ffprobe."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        return float(result.stdout.strip())
    except Exception:
        return 0.0


def _resolve_pose_path(
    pose_source: str,
    pose_reference_video: str,
    original_video: str,
    job_id: str,
    model_width: int = 768,
) -> Path:
    """
    Retourne le dossier contenant les fichiers .npy de poses.

    pose_source:
      "demo"   → poses d'exemple bundlées dans le repo
      "custom" → extraites de pose_reference_video (mis en cache)
      "auto"   → extraites de la vidéo originale (mise en cache par job)
    """
    if pose_source == "demo":
        demo_dir = ECHOMIMIC_DIR / "assets" / "halfbody_demo" / "pose" / "01"
        if not demo_dir.exists():
            raise RuntimeError(
                f"Poses démo introuvables : {demo_dir}\n"
                "Vérifiez que EchoMimic V2 est correctement cloné."
            )
        return demo_dir

    elif pose_source == "custom":
        if not pose_reference_video:
            raise ValueError("pose_source='custom' requiert pose_reference_video dans config.yaml")
        cache_dir = ROOT / "workspace" / "input" / "avatar" / "echomimic_poses"
        _extract_poses_if_needed(pose_reference_video, cache_dir, target_size=model_width)
        return cache_dir

    elif pose_source == "auto":
        if not original_video:
            raise ValueError("pose_source='auto' requiert original_video (vidéo source)")
        cache_dir = INTER_DIR / job_id / "echomimic_poses"
        _extract_poses_if_needed(original_video, cache_dir, target_size=model_width)
        return cache_dir

    else:
        raise ValueError(f"pose_source inconnu : {pose_source!r}. Valeurs : demo | custom | auto")


def _extract_poses_if_needed(video_path: str, cache_dir: Path, target_size: int = 768):
    """Extrait les poses depuis une vidéo vers cache_dir (si pas déjà fait)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    if list(cache_dir.glob("*.npy")):
        print(f"   [echomimic] Poses en cache : {cache_dir} ✓")
        return

    dwpose_det = str(MODELS_DIR / "DWPose" / "yolox_l.onnx")
    dwpose_pose = str(MODELS_DIR / "DWPose" / "dw-ll_ucoco_384.onnx")

    for p, name in [(dwpose_det, "yolox_l.onnx"), (dwpose_pose, "dw-ll_ucoco_384.onnx")]:
        if not Path(p).exists():
            raise RuntimeError(
                f"Modèle DWPose manquant : {p}\nLancez : python 09_echomimic/download_models.py"
            )

    python_bin = _echomimic_python()
    extractor = str(Path(__file__).resolve().parent / "extract_poses.py")

    print(f"   [echomimic] Extraction de poses depuis {Path(video_path).name}…")
    env = os.environ.copy()
    env["HF_HOME"] = str(HF_HOME_DIR)
    env["TORCH_HOME"] = str(TORCH_HOME_DIR)

    result = subprocess.run(
        [
            python_bin,
            extractor,
            "--video",
            str(video_path),
            "--output",
            str(cache_dir),
            "--dwpose-det",
            dwpose_det,
            "--dwpose-pose",
            dwpose_pose,
            "--target-size",
            str(target_size),
        ],
        env=env,
        capture_output=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"Extraction de poses échouée (code {result.returncode})")


def _composite_avatar(
    clean_video: str,
    avatar_video: str,
    output_path: str,
    x: int,
    y: int,
    scale_pct: float,
    model_size: int,
    background: bool,
    bg_color: str,
    bg_opacity: float,
    crf: int = 18,
    preset: str = "fast",
):
    """
    Incrustre la vidéo avatar sur la vidéo de base via ffmpeg.
    - scale_pct : fraction de model_size pour l'affichage (ex: 0.5 → 50%)
    - La vidéo avatar est loopée pour couvrir toute la durée de la vidéo de base.
    Identique à 08_avatar/avatar.py (dupliqué pour indépendance des briques).
    """
    # Taille d'affichage carrée (EchoMimic produit toujours du carré)
    display_px = int(model_size * scale_pct / 2) * 2  # must be even

    pad = 20
    hex_color = bg_color.lstrip("#")
    drawbox_color = f"#{hex_color}@{bg_opacity:.2f}"

    if background:
        filter_complex = (
            f"[0:v]drawbox="
            f"x={x - pad}:y={y - pad}:"
            f"w={display_px + 2 * pad}:h={display_px + 2 * pad}:"
            f"color={drawbox_color}:t=fill[bg];"
            f"[1:v]scale={display_px}:{display_px}[av];"
            f"[bg][av]overlay={x}:{y}[out]"
        )
    else:
        filter_complex = f"[1:v]scale={display_px}:{display_px}[av];[0:v][av]overlay={x}:{y}[out]"

    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        clean_video,
        "-stream_loop",
        "-1",
        "-i",
        avatar_video,  # boucle la vidéo avatar
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        "-map",
        "0:a",
        "-c:v",
        "libx264",
        "-crf",
        str(crf),
        "-preset",
        preset,
        "-c:a",
        "copy",
        "-shortest",  # s'arrête quand la vidéo de base se termine
        output_path,
    ]
    subprocess.run(cmd, check=True, capture_output=True)


# ── Entrée principale ─────────────────────────────────────────────────────────


def compose(
    video_path: str,
    audio_path: str,
    job_id: str,
    reference_image: str,
    pose_source: str = "demo",
    pose_reference_video: str = "",
    original_video: str = "",
    x_position: int = 740,
    y_position: int = 1580,
    scale_pct: float = 0.5,
    background: bool = True,
    bg_color: str = "#1a1a2e",
    bg_opacity: float = 0.80,
    cfg_scale: float = 2.5,
    fps: int = 25,
    infer_steps: int = 20,
    accelerated: bool = True,
    model_width: int = 768,
    model_height: int = 768,
    max_seconds: float = 0,
    crf: int = 18,
    preset: str = "fast",
    output_name: str = "",
) -> AvatarResult:
    """
    Génère l'avatar semi-corps et l'incrustre dans la vidéo.

    Parameters
    ----------
    video_path          : vidéo rendue avec sous-titres
    audio_path          : dubbed_audio.wav
    job_id              : identifiant du job
    reference_image     : portrait demi-corps JPG/PNG (tête + épaules, frontal)
    pose_source         : "demo" | "custom" | "auto"
    pose_reference_video: vidéo driving pour extraire les poses (custom seulement)
    original_video      : vidéo originale (auto seulement)
    cfg_scale           : force du conditionnement audio (0-10, défaut 2.5)
    accelerated         : True=infer_acc.py (rapide) | False=infer.py (qualité max)
    model_width/height  : résolution du modèle (multiple de 64)
    scale_pct           : fraction de model_width pour l'affichage (0.5 → 50%)
    max_seconds         : limite la génération à N secondes, boucle ensuite (0=complet)
    """
    from shared.models import AvatarResult

    if not _check_echomimic_installed():
        raise RuntimeError(
            "EchoMimic V2 n'est pas installé.\n"
            "Exécutez : bash 09_echomimic/install_echomimic.sh\n"
            f"Répertoire attendu : {ECHOMIMIC_DIR}\n"
            f"Modèles attendus dans : {MODELS_DIR}"
        )

    inter_dir = INTER_DIR / job_id
    inter_dir.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    # ── 1. Résoudre les poses ────────────────────────────────────
    pose_dir = _resolve_pose_path(
        pose_source, pose_reference_video, original_video, job_id, model_width=model_width
    )
    print(f"   [echomimic] Poses : {pose_dir} ({len(list(pose_dir.glob('*.npy')))} frames)")

    # ── 2. Créer la config YAML pour infer_acc.py ────────────────
    # Auto-detect image format if configured path doesn't exist
    if not Path(reference_image).exists():
        _stem = Path(reference_image).stem
        _img_exts = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
        _candidates = [
            c
            for c in Path(reference_image).parent.glob(f"{_stem}.*")
            if c.suffix.lower() in _img_exts
        ]
        if _candidates:
            reference_image = str(_candidates[0])
    # Les chemins dans test_cases doivent être absolus
    ref_image_abs = str(Path(reference_image).resolve())
    audio_path_abs = str(Path(audio_path).resolve())
    pose_dir_abs = str(pose_dir.resolve()) + "/"  # trailing slash requis

    inference_cfg = {
        "pretrained_base_model_path": str(MODELS_DIR / "sd-image-variations-diffusers"),
        "pretrained_vae_path": str(MODELS_DIR / "sd-vae-ft-mse"),
        "denoising_unet_path": str(MODELS_DIR / "denoising_unet_acc.pth"),
        "reference_unet_path": str(MODELS_DIR / "reference_unet.pth"),
        "pose_encoder_path": str(MODELS_DIR / "pose_encoder.pth"),
        "motion_module_path": str(MODELS_DIR / "motion_module_acc.pth"),
        "audio_mapper_path": str(MODELS_DIR / "audio_mapper-50000.pth"),
        "auido_guider_path": str(MODELS_DIR / "wav2vec2-base-960h"),
        "auto_flow_path": str(MODELS_DIR / "AutoFlow"),
        "audio_model_path": str(MODELS_DIR / "audio_processor" / "tiny.pt"),
        "inference_config": str(ECHOMIMIC_DIR / "configs" / "inference" / "inference_v2.yaml"),
        "weight_dtype": "fp16",
        "test_cases": {
            ref_image_abs: [audio_path_abs, pose_dir_abs],
        },
    }

    cfg_path = inter_dir / "echomimic_inference.yaml"
    with open(cfg_path, "w") as f:
        yaml.dump(inference_cfg, f, allow_unicode=True)

    # ── 3. Dossier de résultat EchoMimic ────────────────────────
    emi_result_dir = inter_dir / "echomimic_result"
    emi_result_dir.mkdir(exist_ok=True)

    # ── 4. Appel EchoMimic via subprocess ───────────────────────
    python_bin = _echomimic_python()
    script = "infer_acc.py" if accelerated else "infer.py"

    env = os.environ.copy()
    env["HF_HOME"] = str(HF_HOME_DIR)
    env["TORCH_HOME"] = str(TORCH_HOME_DIR)

    # Calculer le nombre de frames depuis l'audio (ou max_seconds si limité)
    try:
        import subprocess as _sp

        dur_result = _sp.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                audio_path,
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        audio_dur = float(dur_result.stdout.strip())
        n_frames = int(audio_dur * fps)
    except Exception:
        n_frames = 240  # fallback ~10s

    if max_seconds > 0:
        n_frames = min(n_frames, int(max_seconds * fps))
        print(
            f"   [echomimic] Génération limitée à {max_seconds}s ({n_frames} frames) — boucle activée"
        )

    cmd = [
        python_bin,
        script,
        "--config",
        str(cfg_path),
        "-W",
        str(model_width),
        "-H",
        str(model_height),
        "-L",
        str(n_frames),
        "--cfg",
        str(cfg_scale),
        "--steps",
        str(infer_steps),
        "--fps",
        str(fps),
    ]

    print(
        f"   [echomimic] Inférence EchoMimic V2 ({Path(reference_image).name}, {n_frames} frames)…"
    )
    result = subprocess.run(
        cmd,
        cwd=str(ECHOMIMIC_DIR),
        env=env,
        capture_output=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"EchoMimic V2 inference failed (code {result.returncode})")

    # ── 5. Trouver la vidéo générée ─────────────────────────────
    # Output : ECHOMIMIC_DIR/output/{date}/{time}--step_N-WxH--cfg_X/{ref_name}/*_sig.mp4
    output_glob = str(ECHOMIMIC_DIR / "output" / "**" / "*_sig.mp4")
    candidates = sorted(glob.glob(output_glob, recursive=True), key=os.path.getmtime)
    if not candidates:
        raise RuntimeError(
            f"EchoMimic V2 n'a produit aucun fichier *_sig.mp4 dans {ECHOMIMIC_DIR / 'output'}"
        )
    emi_video = candidates[-1]  # plus récent

    # Copier vers intermediate/ pour conservation
    dest_emi = inter_dir / "echomimic_result" / "echomimic_output.mp4"
    shutil.copy2(emi_video, dest_emi)
    print(f"   [echomimic] Vidéo avatar : {dest_emi}")

    # ── 6. Incrustrer l'avatar dans la vidéo ────────────────────
    filename = f"{output_name}.mp4" if output_name else f"{job_id}_echomimic_dubbed.mp4"
    output_path = str(OUTPUT_DIR / filename)

    print(f"   [echomimic] Composition sur {Path(video_path).name}…")
    _composite_avatar(
        clean_video=video_path,
        avatar_video=str(dest_emi),
        output_path=output_path,
        x=x_position,
        y=y_position,
        scale_pct=scale_pct,
        model_size=model_width,
        background=background,
        bg_color=bg_color,
        bg_opacity=bg_opacity,
        crf=crf,
        preset=preset,
    )

    duration = _get_video_duration(output_path)
    return AvatarResult(
        output_path=output_path,
        avatar_video_path=str(dest_emi),
        duration_seconds=duration,
    )


def apply_overlay(
    base_video: str,
    avatar_video: str,
    output_path: str,
    x: int,
    y: int,
    scale_pct: float,
    model_size: int,
    background: bool,
    bg_color: str,
    bg_opacity: float,
    crf: int = 18,
    preset: str = "fast",
) -> str:
    """
    Composite un avatar pré-généré sur une vidéo de base (sans ré-inférence).
    La vidéo avatar est loopée pour couvrir toute la durée de la vidéo de base.
    Identique à 08_avatar/avatar.py (backend-agnostique).
    """
    _composite_avatar(
        clean_video=base_video,
        avatar_video=avatar_video,
        output_path=output_path,
        x=x,
        y=y,
        scale_pct=scale_pct,
        model_size=model_size,
        background=background,
        bg_color=bg_color,
        bg_opacity=bg_opacity,
        crf=crf,
        preset=preset,
    )
    return output_path


# ── CLI ───────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Brique 09 — Avatar semi-corps EchoMimic V2")
    parser.add_argument("--video", required=True, help="Vidéo avec sous-titres")
    parser.add_argument("--audio", required=True, help="Audio doublé (dubbed_audio.wav)")
    parser.add_argument("--reference-image", required=True, help="Portrait demi-corps JPG/PNG")
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--pose-source", default="demo", choices=["demo", "custom", "auto"])
    parser.add_argument(
        "--pose-reference-video", default="", help="Vidéo driving (pose_source=custom)"
    )
    parser.add_argument("--original-video", default="", help="Vidéo originale (pose_source=auto)")
    parser.add_argument("--x-position", type=int, default=740)
    parser.add_argument("--y-position", type=int, default=1580)
    parser.add_argument(
        "--scale-pct",
        type=float,
        default=0.5,
        help="Fraction de model_width pour l'affichage (0.5=50%%)",
    )
    parser.add_argument("--no-background", action="store_true")
    parser.add_argument("--bg-color", default="#1a1a2e")
    parser.add_argument("--bg-opacity", type=float, default=0.80)
    parser.add_argument("--cfg-scale", type=float, default=2.5)
    parser.add_argument("--fps", type=int, default=25)
    parser.add_argument("--infer-steps", type=int, default=20)
    parser.add_argument("--no-accelerated", action="store_true")
    parser.add_argument("--model-width", type=int, default=768)
    parser.add_argument("--model-height", type=int, default=768)
    parser.add_argument(
        "--max-seconds",
        type=float,
        default=0,
        help="Limiter la génération à N secondes (0=complet, boucle activée)",
    )
    args = parser.parse_args()

    r = compose(
        video_path=args.video,
        audio_path=args.audio,
        job_id=args.job_id,
        reference_image=args.reference_image,
        pose_source=args.pose_source,
        pose_reference_video=args.pose_reference_video,
        original_video=args.original_video,
        x_position=args.x_position,
        y_position=args.y_position,
        scale_pct=args.scale_pct,
        background=not args.no_background,
        bg_color=args.bg_color,
        bg_opacity=args.bg_opacity,
        cfg_scale=args.cfg_scale,
        fps=args.fps,
        infer_steps=args.infer_steps,
        accelerated=not args.no_accelerated,
        model_width=args.model_width,
        model_height=args.model_height,
        max_seconds=args.max_seconds,
    )
    print(f"EchoMimic : {r.output_path}  ({r.duration_seconds:.1f}s)")


if __name__ == "__main__":
    main()

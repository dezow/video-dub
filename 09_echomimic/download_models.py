"""
09_echomimic/download_models.py — Téléchargement des modèles EchoMimic V2

Structure finale attendue dans 09_echomimic/EchoMimicV2/pretrained_weights/ :
  denoising_unet_acc.pth       (BadToBest/EchoMimicV2)
  motion_module_acc.pth        (BadToBest/EchoMimicV2)
  reference_unet.pth           (BadToBest/EchoMimicV2)
  pose_encoder.pth             (BadToBest/EchoMimicV2)
  sd-vae-ft-mse/               (stabilityai/sd-vae-ft-mse)
  sd-image-variations-diffusers/ (lambdalabs/sd-image-variations-diffusers)
  audio_processor/tiny.pt      (OpenAI Whisper CDN)
  DWPose/yolox_l.onnx          (yzd-v/DWPose — pour extraction de poses)
  DWPose/dw-ll_ucoco_384.onnx  (yzd-v/DWPose — pour extraction de poses)

Note: audio_mapper, wav2vec2, AutoFlow sont dans infer_acc.yaml mais NON chargés
par infer_acc.py (mode accéléré uniquement). Pas besoin de les télécharger.
"""
from __future__ import annotations

import sys
import os
from pathlib import Path

ROOT      = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from shared.config import HF_HOME_DIR

os.environ.setdefault("HF_HOME", str(HF_HOME_DIR))

from huggingface_hub import snapshot_download, hf_hub_download

EMI_DIR    = Path(__file__).resolve().parent / "EchoMimicV2"
MODELS_DIR = EMI_DIR / "pretrained_weights"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def _need(path: Path) -> bool:
    """Returns True if the file/dir is missing or empty."""
    if not path.exists():
        return True
    if path.is_dir() and not any(path.iterdir()):
        return True
    return False


def download_echomimic_weights():
    """Poids principaux EchoMimic V2 (denoising_unet_acc, motion_module_acc, etc.)."""
    required = [
        MODELS_DIR / "denoising_unet_acc.pth",
        MODELS_DIR / "motion_module_acc.pth",
        MODELS_DIR / "reference_unet.pth",
        MODELS_DIR / "pose_encoder.pth",
    ]
    if all(p.exists() for p in required):
        print("   Poids EchoMimic V2 déjà présents ✓")
        return

    print("   Téléchargement BadToBest/EchoMimicV2…")
    snapshot_download(
        "BadToBest/EchoMimicV2",
        local_dir=str(MODELS_DIR),
        ignore_patterns=["*.md", ".gitattributes"],
    )
    print("   BadToBest/EchoMimicV2 ✓")


def download_sd_vae():
    target = MODELS_DIR / "sd-vae-ft-mse"
    if not _need(target):
        print("   sd-vae-ft-mse déjà présent ✓")
        return
    print("   Téléchargement stabilityai/sd-vae-ft-mse…")
    snapshot_download(
        "stabilityai/sd-vae-ft-mse",
        local_dir=str(target),
        ignore_patterns=["*.md", ".gitattributes"],
    )
    print("   sd-vae-ft-mse ✓")


def download_sd_image_variations():
    target = MODELS_DIR / "sd-image-variations-diffusers"
    if not _need(target):
        print("   sd-image-variations-diffusers déjà présent ✓")
        return
    print("   Téléchargement lambdalabs/sd-image-variations-diffusers…")
    snapshot_download(
        "lambdalabs/sd-image-variations-diffusers",
        local_dir=str(target),
        ignore_patterns=["*.md", ".gitattributes", "*.ckpt", "*.safetensors", "*.jpg", "*.png"],
    )
    print("   sd-image-variations-diffusers ✓")


def download_whisper_tiny():
    audio_dir = MODELS_DIR / "audio_processor"
    audio_dir.mkdir(exist_ok=True)
    tiny_pt = audio_dir / "tiny.pt"
    if tiny_pt.exists():
        print("   Whisper tiny.pt déjà présent ✓")
        return
    print("   Téléchargement Whisper tiny.pt…")
    import urllib.request
    url = (
        "https://openaipublic.azureedge.net/main/whisper/models/"
        "65147644a518d12f04e32d6f3b26facc3f8dd46e5390956a9424a650c0ce22b9/tiny.pt"
    )
    urllib.request.urlretrieve(url, str(tiny_pt))
    print("   Whisper tiny.pt ✓")


def download_dwpose_onnx():
    """DWPose ONNX models pour l'extraction de poses (modes custom et auto)."""
    dwpose_dir = MODELS_DIR / "DWPose"
    dwpose_dir.mkdir(exist_ok=True)
    files_needed = [
        ("yzd-v/DWPose", "yolox_l.onnx",          dwpose_dir / "yolox_l.onnx"),
        ("yzd-v/DWPose", "dw-ll_ucoco_384.onnx",   dwpose_dir / "dw-ll_ucoco_384.onnx"),
    ]
    all_present = all(p.exists() for _, _, p in files_needed)
    if all_present:
        print("   Modèles DWPose ONNX déjà présents ✓")
        return
    print("   Téléchargement modèles DWPose ONNX (pour extraction de poses)…")
    for repo, filename, dest in files_needed:
        if not dest.exists():
            hf_hub_download(repo_id=repo, filename=filename, local_dir=str(dwpose_dir))
    print("   DWPose ONNX ✓")


if __name__ == "__main__":
    print("Téléchargement des modèles EchoMimic V2…")
    print(f"Destination : {MODELS_DIR}")
    print()

    download_echomimic_weights()
    download_sd_vae()
    download_sd_image_variations()
    download_whisper_tiny()
    download_dwpose_onnx()

    print()
    print("Tous les modèles sont prêts.")

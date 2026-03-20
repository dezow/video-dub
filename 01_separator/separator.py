"""
01_separator/separator.py
──────────────────────────
Brique 1 — Séparation audio via Demucs htdemucs_ft.

Entrée  : vidéo source (MP4, MKV, MOV…)
Sorties :
  workspace/intermediate/<job_id>/vocals.wav      – voix isolée
  workspace/intermediate/<job_id>/background.wav  – musique de fond / ambiance
  workspace/intermediate/<job_id>/raw_audio.wav   – audio brut extrait

Usage CLI :
  python separator.py --video workspace/input/video.mp4 --job-id test01
  python separator.py --video workspace/input/video.mp4  # job_id auto-généré

Dépendances :
  pip install -r requirements.txt
  + ffmpeg installé système (apt install ffmpeg)
"""
import argparse
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

# ── Cache → SSD (must be set before importing torch / demucs) ─────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from shared.config import TORCH_HOME_DIR, HF_HOME_DIR
os.environ.setdefault("TORCH_HOME", str(TORCH_HOME_DIR))
os.environ.setdefault("HF_HOME",    str(HF_HOME_DIR))

import soundfile as sf
import torch

# ── Constantes ────────────────────────────────────────────────────────────────
DEVICE    = "cuda" if torch.cuda.is_available() else "cpu"

from shared.models import SeparateResult


def separate(video_path: str, job_id: str, model: str = "htdemucs_ft") -> SeparateResult:
    """
    Extrait l'audio d'une vidéo, puis sépare voix et fond avec Demucs.

    Parameters
    ----------
    video_path : chemin absolu ou relatif vers le fichier vidéo
    job_id     : identifiant du job (dossier intermédiaire)
    model      : modèle Demucs — htdemucs_ft | htdemucs | mdx_extra

    Returns
    -------
    SeparateResult avec les chemins vocals/background/raw + durée
    """
    video_path = Path(video_path).resolve()
    if not video_path.exists():
        raise FileNotFoundError(f"Vidéo introuvable : {video_path}")

    job_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    # ── 1. Extraction WAV via FFmpeg ──────────────────────────────────────────
    # Nom fixe "raw_audio.wav" → Demucs créera toujours le stem "raw_audio"
    # → chemin de sortie prédictible : demucs_out/htdemucs_ft/raw_audio/
    raw_audio_path = job_dir / "raw_audio.wav"

    print(f"[separator] Extraction audio : {video_path.name} → {raw_audio_path.name}")
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-ac", "1",           # mono
        "-ar", "24000",       # 24 kHz (suffisant pour Demucs)
        "-sample_fmt", "s16",
        str(raw_audio_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg failed:\n{res.stderr[-2000:]}")
    if not raw_audio_path.exists():
        raise RuntimeError("FFmpeg s'est terminé sans créer raw_audio.wav")

    info     = sf.info(str(raw_audio_path))
    duration = info.duration
    print(f"[separator] Durée audio : {duration:.1f}s")

    # ── 2. Séparation Demucs ──────────────────────────────────────────────────
    demucs_out = job_dir / "demucs_out"
    demucs_out.mkdir(exist_ok=True)

    print(f"[separator] Demucs {model} sur {DEVICE}…")
    cmd = [
        sys.executable, "-m", "demucs",
        "--two-stems=vocals",
        "-n", model,
        "--device", DEVICE,
        "--out", str(demucs_out),
        str(raw_audio_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Demucs failed:\n{res.stderr[-2000:]}")

    # Demucs crée : demucs_out/<model>/raw_audio/{vocals,no_vocals}.wav
    stem_dir  = demucs_out / model / "raw_audio"
    vocals_src = stem_dir / "vocals.wav"
    bgm_src    = stem_dir / "no_vocals.wav"

    for p in [vocals_src, bgm_src]:
        if not p.exists():
            available = list(stem_dir.parent.rglob("*.wav")) if stem_dir.parent.exists() else []
            raise RuntimeError(
                f"Sortie Demucs manquante : {p}\n"
                f"Fichiers trouvés : {available}"
            )

    # Copie dans le dossier job (pas de symlink pour portabilité)
    vocals_path     = job_dir / "vocals.wav"
    background_path = job_dir / "background.wav"
    shutil.copy(vocals_src, vocals_path)
    shutil.copy(bgm_src,    background_path)

    print(f"[separator] ✅  vocals     → {vocals_path}")
    print(f"[separator] ✅  background → {background_path}")

    return SeparateResult(
        vocals_path=str(vocals_path),
        background_path=str(background_path),
        raw_audio_path=str(raw_audio_path),
        duration_seconds=duration,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Brique 1 — Séparation audio (Demucs)")
    parser.add_argument("--video",   required=True, help="Chemin vers la vidéo source")
    parser.add_argument("--job-id",  default=None,  help="ID de job (auto si absent)")
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[separator] Job ID : {job_id}")

    result = separate(args.video, job_id)

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  vocals     : {result.vocals_path}")
    print(f"  background : {result.background_path}")
    print(f"  durée      : {result.duration_seconds:.1f}s")
    print(f"  job_id     : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()

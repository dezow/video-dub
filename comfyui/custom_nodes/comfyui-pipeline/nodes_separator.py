"""
comfyui-pipeline/nodes_separator.py
────────────────────────────────────
Noeud ComfyUI : Pipeline Separator
Separe une video/audio en vocals + background via Demucs CLI + FFmpeg.
Demucs est appele via CLI car il gere sa propre memoire GPU (split, overlap).
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import soundfile as sf
import torch

ROOT = Path(__file__).resolve().parent.parent.parent.parent
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class PipelineSeparatorNode:
    """Separation vocale Demucs (CLI subprocess)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "video_path": ("STRING", {
                    "placeholder": "Chemin vers la video ou l'audio source",
                }),
            },
            "optional": {
                "model": (["htdemucs_ft", "htdemucs", "mdx_extra"], {
                    "default": "htdemucs_ft",
                    "tooltip": "Modele Demucs. htdemucs_ft = meilleure qualite.",
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO", "AUDIO", "FLOAT")
    RETURN_NAMES  = ("vocals", "background", "duration")
    FUNCTION      = "separate"
    CATEGORY      = "pipeline/audio"

    def separate(self, video_path: str, model: str = "htdemucs_ft"):
        if not Path(video_path).exists():
            raise FileNotFoundError(f"[Pipeline Separator] Fichier introuvable : {video_path}")

        tmpdir = tempfile.mkdtemp(prefix="separator_")
        raw_wav = Path(tmpdir) / "raw_audio.wav"

        try:
            # 1. Extract audio via FFmpeg
            print(f"[separator] Extraction audio : {Path(video_path).name}")
            res = subprocess.run(
                ["ffmpeg", "-y", "-i", video_path,
                 "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(raw_wav)],
                capture_output=True, text=True,
            )
            if res.returncode != 0:
                raise RuntimeError(f"FFmpeg failed:\n{res.stderr[-2000:]}")

            info = sf.info(str(raw_wav))
            duration = info.duration

            # 2. Demucs via CLI (manages its own GPU memory with split/overlap)
            demucs_out = Path(tmpdir) / "demucs_out"
            demucs_out.mkdir()
            print(f"[separator] Demucs {model} sur {DEVICE}...")

            # Env: disable torchcodec auto-load (libnvrtc.so.13 not available)
            env = os.environ.copy()
            env["TORCHAUDIO_USE_BACKEND_DISPATCHER"] = "0"

            res = subprocess.run(
                [sys.executable, "-m", "demucs",
                 "--two-stems=vocals", "-n", model,
                 "--device", DEVICE, "--out", str(demucs_out), str(raw_wav)],
                capture_output=True, text=True, env=env,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Demucs failed:\n{res.stderr[-2000:]}")

            # 3. Load results
            stem_dir = demucs_out / model / "raw_audio"
            vocals_src = stem_dir / "vocals.wav"
            bg_src = stem_dir / "no_vocals.wav"

            for p in [vocals_src, bg_src]:
                if not p.exists():
                    raise RuntimeError(f"Sortie Demucs manquante : {p}")

            def load_audio(path):
                data, sr = sf.read(str(path), dtype="float32", always_2d=True)
                waveform = torch.from_numpy(data.T).unsqueeze(0)
                return {"waveform": waveform, "sample_rate": sr}

            vocals = load_audio(vocals_src)
            bg = load_audio(bg_src)

            print(f"[separator] Separation terminee ({duration:.1f}s)")
            return (vocals, bg, duration)

        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)

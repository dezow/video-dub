"""
comfyui-pipeline/nodes_separator.py
────────────────────────────────────
Noeud ComfyUI : Pipeline Separator
Separe une video/audio en vocals + background via Demucs CLI + FFmpeg.
Demucs est appele via CLI car il gere sa propre memoire GPU (split, overlap).

Deux modes d'utilisation :
  1. Standalone : video_path (STRING) → FFmpeg extraction → Demucs
  2. Apres VideoLoad : audio (AUDIO) → Demucs directement (pas de double extraction)
  Si les deux sont fournis, audio est prioritaire.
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
    """Separation vocale Demucs (CLI subprocess).

    Accepte soit un chemin video (STRING) soit un AUDIO deja extrait.
    Si audio est branche (depuis VideoLoad), l'extraction FFmpeg est ignoree.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {},
            "optional": {
                "video_path": ("STRING", {
                    "default": "",
                    "placeholder": "Chemin vers la video ou l'audio source (mode standalone)",
                    "tooltip": "Mode standalone : chemin local vers une video ou un WAV. Inutile si audio est branche.",
                }),
                "audio": ("AUDIO", {
                    "tooltip": "Mode pipeline : brancher la sortie audio de Pipeline VideoLoad. Prioritaire sur video_path.",
                }),
                "model": (["htdemucs_ft", "htdemucs", "mdx_extra"], {
                    "default": "htdemucs_ft",
                    "tooltip": "Modele Demucs. htdemucs_ft = meilleure qualite vocals.",
                }),
                "device": (["auto", "cuda", "cpu"], {
                    "default": "auto",
                    "tooltip": "Device de calcul. auto = cuda si disponible.",
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO", "AUDIO", "FLOAT")
    RETURN_NAMES  = ("vocals", "background", "duration")
    FUNCTION      = "separate"
    CATEGORY      = "pipeline/audio"

    def separate(
        self,
        video_path: str = "",
        audio: dict = None,
        model: str = "htdemucs_ft",
        device: str = "auto",
    ):
        dev = DEVICE if device == "auto" else device

        if audio is None and not video_path.strip():
            raise ValueError(
                "[Pipeline Separator] Aucune source : brancher 'audio' (depuis VideoLoad) "
                "ou renseigner 'video_path'."
            )

        tmpdir = tempfile.mkdtemp(prefix="separator_")
        raw_wav = Path(tmpdir) / "raw_audio.wav"

        try:
            if audio is not None:
                # Mode pipeline : AUDIO dict → WAV temp
                print("[separator] Source : AUDIO entrant (depuis VideoLoad)")
                waveform = audio["waveform"]
                sr = audio["sample_rate"]
                if waveform.dim() == 3:
                    waveform = waveform.squeeze(0)
                wav_np = waveform.cpu().numpy().T
                sf.write(str(raw_wav), wav_np, sr, subtype="PCM_16")
            else:
                # Mode standalone : video/audio path → FFmpeg
                vp = video_path.strip()
                if not Path(vp).exists():
                    raise FileNotFoundError(f"[Pipeline Separator] Fichier introuvable : {vp}")
                print(f"[separator] Extraction audio : {Path(vp).name}")
                res = subprocess.run(
                    ["ffmpeg", "-y", "-i", vp,
                     "-ac", "1", "-ar", "24000", "-sample_fmt", "s16", str(raw_wav)],
                    capture_output=True, text=True,
                )
                if res.returncode != 0:
                    raise RuntimeError(f"FFmpeg failed:\n{res.stderr[-2000:]}")

            info = sf.info(str(raw_wav))
            duration = info.duration

            # Demucs via CLI (manages its own GPU memory with split/overlap)
            demucs_out = Path(tmpdir) / "demucs_out"
            demucs_out.mkdir()
            print(f"[separator] Demucs {model} sur {dev} ({duration:.1f}s)...")

            env = os.environ.copy()
            env["TORCHAUDIO_USE_BACKEND_DISPATCHER"] = "0"

            res = subprocess.run(
                [sys.executable, "-m", "demucs",
                 "--two-stems=vocals", "-n", model,
                 "--device", dev, "--out", str(demucs_out), str(raw_wav)],
                capture_output=True, text=True, env=env,
            )
            if res.returncode != 0:
                raise RuntimeError(f"Demucs failed:\n{res.stderr[-2000:]}")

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

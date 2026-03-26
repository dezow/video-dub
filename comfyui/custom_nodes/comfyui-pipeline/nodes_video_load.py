"""
comfyui-pipeline/nodes_video_load.py
─────────────────────────────────────
Noeud ComfyUI : Pipeline Video Load
Charge une video (locale ou URL) et extrait l'audio.
CPU-only (yt-dlp + ffmpeg), pas de modele ML.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf
import torch

ROOT = Path(__file__).resolve().parent.parent.parent.parent
DOWNLOAD_DIR = ROOT / "workspace" / "input" / "downloads"


class PipelineVideoLoadNode:
    """Charge une video locale ou URL (YouTube/TikTok) et extrait l'audio."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "source": ("STRING", {
                    "placeholder": "Chemin local ou URL YouTube/TikTok...",
                    "tooltip": "Chemin vers un fichier video local, ou URL YouTube/TikTok.",
                }),
            },
            "optional": {
                "extract_audio": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Extraire l'audio de la video.",
                }),
                "audio_sr": ("INT", {
                    "default": 24000, "min": 8000, "max": 48000, "step": 1000,
                    "tooltip": "Sample rate de l'audio extrait (Hz).",
                }),
            },
        }

    RETURN_TYPES = ("STRING", "AUDIO")
    RETURN_NAMES = ("video_path", "audio")
    FUNCTION = "load_video"
    CATEGORY = "pipeline/io"

    def load_video(self, source: str, extract_audio: bool = True, audio_sr: int = 24000):
        source = source.strip()
        if not source:
            raise ValueError("[Pipeline VideoLoad] Source vide.")

        # Determine if URL or local path
        if source.startswith(("http://", "https://", "www.")):
            video_path = self._download(source)
        else:
            video_path = source
            if not Path(video_path).exists():
                raise FileNotFoundError(f"[Pipeline VideoLoad] Fichier introuvable : {video_path}")

        # Extract audio if requested
        audio = {"waveform": torch.zeros(1, 1, 1), "sample_rate": audio_sr}
        if extract_audio:
            audio = self._extract_audio(video_path, audio_sr)

        return (video_path, audio)

    def _download(self, url: str) -> str:
        """Download video via yt-dlp."""
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

        # Use yt-dlp to download best video+audio
        tmp_template = str(DOWNLOAD_DIR / "%(id)s.%(ext)s")
        cmd = [
            "yt-dlp",
            "-f", "bv*+ba/b",          # best video+audio, fallback best
            "--merge-output-format", "mp4",
            "-o", tmp_template,
            "--no-playlist",            # single video only
            "--no-overwrites",
            url,
        ]

        print(f"[video-load] Telechargement : {url}")
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"[Pipeline VideoLoad] yt-dlp echoue:\n{res.stderr[-2000:]}")

        # Find downloaded file (parse yt-dlp output for filename)
        for line in res.stdout.splitlines():
            if "Destination:" in line or "has already been downloaded" in line:
                # Extract path after "Destination: " or "[download] X has already been downloaded"
                pass

        # Fallback: find most recent file in download dir
        files = sorted(DOWNLOAD_DIR.glob("*.*"), key=lambda f: f.stat().st_mtime, reverse=True)
        if not files:
            raise RuntimeError("[Pipeline VideoLoad] Aucun fichier telecharge.")

        video_path = str(files[0])
        print(f"[video-load] Video : {video_path}")
        return video_path

    def _extract_audio(self, video_path: str, sr: int) -> dict:
        """Extract audio from video via ffmpeg → AUDIO dict."""
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()

        try:
            res = subprocess.run(
                ["ffmpeg", "-y", "-i", video_path,
                 "-vn", "-ac", "1", "-ar", str(sr), "-sample_fmt", "s16", tmp.name],
                capture_output=True, text=True,
            )
            if res.returncode != 0:
                raise RuntimeError(f"[Pipeline VideoLoad] FFmpeg extraction echouee:\n{res.stderr[-2000:]}")

            data, file_sr = sf.read(tmp.name, dtype="float32", always_2d=True)
            waveform = torch.from_numpy(data.T).unsqueeze(0)

            duration = waveform.shape[-1] / file_sr
            print(f"[video-load] Audio extrait : {duration:.1f}s @ {file_sr}Hz")
            return {"waveform": waveform, "sample_rate": file_sr}

        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

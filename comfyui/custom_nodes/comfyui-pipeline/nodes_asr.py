"""
comfyui-pipeline/nodes_asr.py
──────────────────────────────
Noeud ComfyUI : Pipeline ASR (Speech-to-Text)
Transcrit un audio en texte via faster-whisper, in-process (singleton).
"""
import gc
import json
import os
import tempfile
from pathlib import Path

import soundfile as sf
import torch
import comfy.model_management

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WHISPER_CACHE = ROOT / "workspace" / ".cache" / "whisper"
os.environ.setdefault("HF_HOME", str(ROOT / "workspace" / ".cache" / "huggingface"))

# Estimations VRAM Whisper par modèle (float16)
_WHISPER_VRAM_ESTIMATE = {
    "large-v3": 3 * 1024**3,
    "large-v2": 3 * 1024**3,
    "medium":   1.5 * 1024**3,
    "small":    0.5 * 1024**3,
    "base":     0.2 * 1024**3,
    "tiny":     0.1 * 1024**3,
}

_model = None
_loaded_key = None  # (model_name, compute_type)


def _get_whisper(model_name: str = "large-v3", compute_type: str = "float16"):
    global _model, _loaded_key
    key = (model_name, compute_type)
    if _model is None or _loaded_key != key:
        from faster_whisper import WhisperModel
        device = comfy.model_management.get_torch_device()
        device_str = str(device).split(":")[0]  # CTranslate2 veut "cuda" pas "cuda:0"
        # Demander à ComfyUI de libérer la VRAM nécessaire
        mem = _WHISPER_VRAM_ESTIMATE.get(model_name, 3 * 1024**3)
        comfy.model_management.free_memory(mem, device)
        print(f"[asr] Chargement faster-whisper {model_name} ({compute_type}) sur {device_str}...")
        _model = WhisperModel(
            model_name,
            device=device_str,
            compute_type=compute_type,
            num_workers=4,
            download_root=str(WHISPER_CACHE),
        )
        _loaded_key = key
        print("[asr] Modele charge.")
    return _model


def _release_whisper():
    """Libère la VRAM Whisper via CTranslate2 unload_model() (~3 GiB récupérés)."""
    global _model, _loaded_key
    if _model is not None:
        # CTranslate2 a son propre allocateur CUDA — gc/del ne suffit pas
        if hasattr(_model, "model") and hasattr(_model.model, "unload_model"):
            _model.model.unload_model()
        del _model
        _model = None
        _loaded_key = None
        gc.collect()
        comfy.model_management.soft_empty_cache()
        print("[asr] Whisper déchargé du GPU (VRAM libérée).")


class PipelineASRNode:
    """Transcription vocale faster-whisper (in-process, singleton)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
            },
            "optional": {
                "language": ("STRING", {
                    "default": "fr",
                    "tooltip": "Langue ISO 639-1. Brancher Pipeline Lang Detect pour detection auto.",
                }),
                "model": (["large-v3", "large-v2", "medium", "small", "base", "tiny"], {
                    "default": "large-v3",
                    "tooltip": "Taille du modele Whisper. large-v3 = meilleure qualite.",
                }),
                "compute_type": (["float16", "int8_float16", "int8", "float32"], {
                    "default": "float16",
                    "tooltip": "float16 = GPU standard, int8_float16 = VRAM reduite, int8 = CPU/VRAM minimale.",
                }),
                "beam_size": ("INT", {
                    "default": 5, "min": 1, "max": 10, "step": 1,
                    "tooltip": "Largeur de faisceau. Plus = qualite, moins = vitesse.",
                }),
                "vad_filter": ("BOOLEAN", {
                    "default": True,
                    "tooltip": "Filtrage VAD (Voice Activity Detection) — supprime les silences.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING", "STRING", "STRING")
    RETURN_NAMES  = ("text", "segments_json", "detected_language")
    FUNCTION      = "transcribe"
    CATEGORY      = "pipeline/audio"

    def transcribe(
        self,
        audio: dict,
        language: str = "fr",
        model: str = "large-v3",
        compute_type: str = "float16",
        beam_size: int = 5,
        vad_filter: bool = True,
    ):
        whisper = _get_whisper(model, compute_type)

        # Save AUDIO to temp WAV for Whisper
        waveform = audio["waveform"]
        sample_rate = audio["sample_rate"]
        if waveform.dim() == 3:
            waveform = waveform.squeeze(0)
        wav_np = waveform.cpu().numpy().T

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        try:
            sf.write(tmp.name, wav_np, sample_rate)

            transcribe_kwargs = dict(
                language=language.strip(),
                word_timestamps=True,
                vad_filter=vad_filter,
                beam_size=beam_size,
                best_of=beam_size,
                temperature=0.0,
            )
            if vad_filter:
                transcribe_kwargs["vad_parameters"] = {
                    "min_silence_duration_ms": 500,
                    "speech_pad_ms": 400,
                }
            segs_gen, info = whisper.transcribe(tmp.name, **transcribe_kwargs)

            segments = []
            text_parts = []
            for seg in segs_gen:
                words = []
                if seg.words:
                    words = [{"word": w.word.strip(), "start": w.start, "end": w.end}
                             for w in seg.words]
                segments.append({
                    "text": seg.text.strip(),
                    "start": seg.start,
                    "end": seg.end,
                    "words": words,
                })
                text_parts.append(seg.text.strip())

            full_text = " ".join(text_parts)
            detected = info.language
            segments_json = json.dumps(segments, ensure_ascii=False)

            print(f"[asr] {len(segments)} segments, langue={detected}")

            # Libérer la VRAM Whisper pour les nœuds suivants (LTX, etc.)
            _release_whisper()

            return (full_text, segments_json, detected)

        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

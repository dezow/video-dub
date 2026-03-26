"""
comfyui-pipeline/nodes_asr.py
──────────────────────────────
Noeud ComfyUI : Pipeline ASR (Speech-to-Text)
Transcrit un audio en texte via faster-whisper, in-process (singleton).
"""
import json
import os
import tempfile
from pathlib import Path

import soundfile as sf
import torch

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WHISPER_CACHE = ROOT / "workspace" / ".cache" / "whisper"
os.environ.setdefault("HF_HOME", str(ROOT / "workspace" / ".cache" / "huggingface"))

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None
_loaded_key = None  # (model_name, compute_type)


def _get_whisper(model_name: str = "large-v3", compute_type: str = "float16"):
    global _model, _loaded_key
    key = (model_name, compute_type)
    if _model is None or _loaded_key != key:
        from faster_whisper import WhisperModel
        print(f"[asr] Chargement faster-whisper {model_name} ({compute_type}) sur {DEVICE}...")
        _model = WhisperModel(
            model_name,
            device=DEVICE,
            compute_type=compute_type,
            num_workers=4,
            download_root=str(WHISPER_CACHE),
        )
        _loaded_key = key
        print("[asr] Modele charge.")
    return _model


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
            return (full_text, segments_json, detected)

        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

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
_loaded_name = None


def _get_whisper(model_name: str = "large-v3"):
    global _model, _loaded_name
    if _model is None or _loaded_name != model_name:
        from faster_whisper import WhisperModel
        print(f"[asr] Chargement faster-whisper {model_name} sur {DEVICE}...")
        _model = WhisperModel(
            model_name,
            device=DEVICE,
            compute_type="float16",
            num_workers=4,
            download_root=str(WHISPER_CACHE),
        )
        _loaded_name = model_name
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
                "model": (["large-v3", "medium", "small", "base", "tiny"], {
                    "default": "large-v3",
                    "tooltip": "Taille du modele Whisper. large-v3 = meilleure qualite.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING", "STRING", "STRING")
    RETURN_NAMES  = ("text", "segments_json", "detected_language")
    FUNCTION      = "transcribe"
    CATEGORY      = "pipeline/audio"

    def transcribe(self, audio: dict, language: str = "fr", model: str = "large-v3"):
        whisper = _get_whisper(model)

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

            segs_gen, info = whisper.transcribe(
                tmp.name,
                language=language.strip(),
                word_timestamps=True,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 400},
                beam_size=5,
                best_of=5,
                temperature=0.0,
            )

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

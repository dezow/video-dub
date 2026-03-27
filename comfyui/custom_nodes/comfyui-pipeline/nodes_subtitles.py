"""
comfyui-pipeline/nodes_subtitles.py
────────────────────────────────────
Noeud ComfyUI : Pipeline Subtitles
Genere des sous-titres (ASS + SRT) via faster-whisper, in-process.
Partage le singleton Whisper avec le noeud ASR.
"""
import os
import tempfile
from pathlib import Path

import soundfile as sf
import torch

from .nodes_asr import _get_whisper, _release_whisper  # shared Whisper singleton

ROOT       = Path(__file__).resolve().parent.parent.parent.parent
OUTPUT_DIR = ROOT / "workspace" / "output"

ASS_STYLES = {
    "tiktok": (
        "Style: Default,Arial Black,22,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "0,0,0,0,100,100,0,0,1,3,1,2,10,10,20,1"
    ),
    "youtube": (
        "Style: Default,Arial,18,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "0,0,0,0,100,100,0,0,1,2,1,2,10,10,15,1"
    ),
    "minimal": (
        "Style: Default,Arial,16,&H00FFFFFF,&H000000FF,&H00000000,&HFF000000,"
        "0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1"
    ),
    "hormozi": (
        "Style: Default,Arial Black,36,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,"
        "1,0,0,0,100,100,0,0,1,4,1,2,30,30,300,1"
    ),
}


def _ts_ass(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    cs = int((s % 1) * 100)
    return f"{h}:{m:02d}:{sec:02d}.{cs:02d}"


def _ts_srt(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    ms = int((s % 1) * 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"


class PipelineSubtitlesNode:
    """Generation de sous-titres ASS/SRT (in-process, singleton Whisper partage)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "audio": ("AUDIO",),
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte pour l'alignement des sous-titres...",
                }),
            },
            "optional": {
                "language": ("STRING", {
                    "default": "en",
                    "tooltip": "Langue ISO 639-1 des sous-titres.",
                }),
                "style": (["tiktok", "youtube", "minimal", "hormozi"], {
                    "default": "tiktok",
                    "tooltip": "Style de sous-titres ASS.",
                }),
                "model": (["large-v3", "medium", "small", "base"], {
                    "default": "large-v3",
                    "tooltip": "Modele Whisper pour l'alignement force.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING", "STRING")
    RETURN_NAMES  = ("ass_path", "srt_path")
    FUNCTION      = "generate_subtitles"
    CATEGORY      = "pipeline/text"

    def generate_subtitles(self, audio: dict, text: str, language: str = "en",
                           style: str = "tiktok", model: str = "large-v3"):
        if not text.strip():
            raise ValueError("[Pipeline Subtitles] Le texte est vide.")

        whisper = _get_whisper(model)

        # Save AUDIO to temp WAV
        waveform = audio["waveform"]
        sample_rate = audio["sample_rate"]
        if waveform.dim() == 3:
            waveform = waveform.squeeze(0)
        wav_np = waveform.cpu().numpy().T

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()

        try:
            sf.write(tmp.name, wav_np, sample_rate)

            segs_gen, _ = whisper.transcribe(
                tmp.name,
                language=language.strip(),
                word_timestamps=True,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500, "speech_pad_ms": 400},
                beam_size=5, best_of=5, temperature=0.0,
            )

            segments = []
            for seg in segs_gen:
                segments.append({"text": seg.text.strip(), "start": seg.start, "end": seg.end})

            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            ass_path = str(OUTPUT_DIR / "subtitles.ass")
            srt_path = str(OUTPUT_DIR / "subtitles.srt")

            # Generate ASS
            style_line = ASS_STYLES.get(style, ASS_STYLES["tiktok"])
            ass = [
                "[Script Info]", "ScriptType: v4.00+",
                "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "",
                "[V4+ Styles]",
                "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
                "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
                "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                "Alignment, MarginL, MarginR, MarginV, Encoding",
                style_line, "",
                "[Events]",
                "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
            ]
            for seg in segments:
                ass.append(f"Dialogue: 0,{_ts_ass(seg['start'])},{_ts_ass(seg['end'])},Default,,0,0,0,,{seg['text']}")
            Path(ass_path).write_text("\n".join(ass), encoding="utf-8")

            # Generate SRT
            srt = []
            for i, seg in enumerate(segments, 1):
                srt.extend([str(i), f"{_ts_srt(seg['start'])} --> {_ts_srt(seg['end'])}", seg["text"], ""])
            Path(srt_path).write_text("\n".join(srt), encoding="utf-8")

            print(f"[subtitles] {len(segments)} segments -> {ass_path}")
            _release_whisper()
            return (ass_path, srt_path)

        finally:
            try:
                os.unlink(tmp.name)
            except OSError:
                pass

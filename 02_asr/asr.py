"""
02_asr/asr.py
──────────────
Brique 2 — Transcription ASR avec timestamps mot à mot.

Modèle par défaut : faster-whisper large-v3 (float16, CUDA)

Entrée  : fichier WAV (vocals isolés)
Sortie  : workspace/intermediate/<job_id>/source_transcript.json
            [{text, start, end, words: [{word, start, end}]}]

Usage CLI :
  python asr.py --audio workspace/intermediate/test01/vocals.wav --lang fr --job-id test01

Dépendances :
  pip install -r requirements.txt
"""
import argparse
import gc
import json
import os
import sys
import uuid
from pathlib import Path

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.config import ASR_MODEL, COMPUTE_TYPE, ASR_BATCH
from shared.models import Segment, TranscribeResult, WordTS

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# Cache du modèle (réutilisé si appelé plusieurs fois dans le même process)
_model = None


def get_model(model_name: str = ASR_MODEL):
    global _model
    if _model is None:
        from faster_whisper import WhisperModel
        print(f"[asr] Chargement modèle {model_name} sur {DEVICE} ({COMPUTE_TYPE})…")
        _model = WhisperModel(
            model_name,
            device=DEVICE,
            compute_type=COMPUTE_TYPE,
            num_workers=4,
            download_root=str(REPO_ROOT / "workspace" / ".cache" / "whisper"),
        )
        print(f"[asr] Modèle chargé.")
    return _model


def transcribe(
    audio_path: str,
    job_id: str,
    language: str = "fr",
    model_name: str = ASR_MODEL,
) -> TranscribeResult:
    """
    Transcrit un fichier audio en texte segmenté avec timestamps mot par mot.

    Parameters
    ----------
    audio_path  : chemin vers le WAV source
    job_id      : identifiant du job
    language    : code ISO 639-1 de la langue source (ex: "fr", "en", "zh")
    model_name  : identifiant Whisper (ex: "large-v3", "medium")

    Returns
    -------
    TranscribeResult avec chemin JSON + liste Segment + langue détectée
    """
    audio_path = Path(audio_path).resolve()
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio introuvable : {audio_path}")

    job_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    model = get_model(model_name)

    print(f"[asr] Transcription de {audio_path.name} (langue={language})…")
    segs_gen, info = model.transcribe(
        str(audio_path),
        language=language,
        word_timestamps=True,
        vad_filter=True,
        vad_parameters={
            "min_silence_duration_ms": 500,
            "speech_pad_ms": 400,
        },
        beam_size=5,
        best_of=5,
        temperature=0.0,
    )

    detected_lang = info.language
    segments_out: list[Segment] = []

    for seg in segs_gen:
        words = []
        if seg.words:
            words = [
                WordTS(word=w.word.strip(), start=w.start, end=w.end)
                for w in seg.words
            ]
        segments_out.append(Segment(
            text=seg.text.strip(),
            start=seg.start,
            end=seg.end,
            words=words,
        ))

    # Sérialisation JSON
    out_path = job_dir / "source_transcript.json"
    data = [
        {
            "text":  s.text,
            "start": s.start,
            "end":   s.end,
            "words": [{"word": w.word, "start": w.start, "end": w.end} for w in s.words],
        }
        for s in segments_out
    ]
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    print(f"[asr] ✅  {len(segments_out)} segments | langue détectée: {detected_lang}")
    print(f"[asr]    → {out_path}")

    gc.collect()
    torch.cuda.empty_cache()

    return TranscribeResult(
        transcript_path=str(out_path),
        segments=segments_out,
        detected_language=detected_lang,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Brique 2 — ASR (faster-whisper)")
    parser.add_argument("--audio",  required=True)
    parser.add_argument("--lang",   default="fr",       help="Langue source ISO 639-1")
    parser.add_argument("--model",  default=ASR_MODEL,  help="Modèle Whisper")
    parser.add_argument("--job-id", default=None)
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[asr] Job ID : {job_id}")

    result = transcribe(args.audio, job_id, args.lang, args.model)

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  transcript    : {result.transcript_path}")
    print(f"  segments      : {len(result.segments)}")
    print(f"  langue        : {result.detected_language}")
    print(f"  job_id        : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()

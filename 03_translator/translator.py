"""
03_translator/translator.py
────────────────────────────
Brique 3 — Traduction NLLB-200 (ou Ollama LLM).

Entrée  : workspace/intermediate/<job_id>/source_transcript.json
Sortie  : workspace/intermediate/<job_id>/translated_<tgt_lang>.json
            [{text, start, end, words:[]}]

Usage CLI :
  # Backend NLLB (défaut)
  python translator.py \
    --transcript workspace/intermediate/test01/source_transcript.json \
    --src-lang fr --tgt-lang en --job-id test01

  # Backend Ollama (llama3.1:8b local)
  TRANSLATOR_BACKEND=ollama python translator.py \
    --transcript workspace/intermediate/test01/source_transcript.json \
    --src-lang fr --tgt-lang en --job-id test01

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
from typing import List

import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.config import (
    TRANSLATOR_BACKEND, NLLB_MODEL, OLLAMA_HOST, OLLAMA_MODEL, NLLB_LANG_MAP, LANG_NAMES
)
from shared.models import TranslateResult

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_tokenizer = None
_model     = None


# ── NLLB ─────────────────────────────────────────────────────────────────────

def get_nllb():
    global _tokenizer, _model
    if _model is None:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        cache_dir = str(REPO_ROOT / "workspace" / ".cache" / "huggingface")
        print(f"[translator] Chargement NLLB : {NLLB_MODEL}…")
        _tokenizer = AutoTokenizer.from_pretrained(NLLB_MODEL, cache_dir=cache_dir)
        _model     = AutoModelForSeq2SeqLM.from_pretrained(
            NLLB_MODEL,
            torch_dtype=torch.float16,
            device_map="auto",
            cache_dir=cache_dir,
        )
        print(f"[translator] Modèle chargé.")
    return _tokenizer, _model


def _get_nllb_lang_token_id(tokenizer, lang_code: str) -> int:
    token_id = tokenizer.convert_tokens_to_ids(lang_code)
    if token_id == tokenizer.unk_token_id:
        raise ValueError(
            f"Langue NLLB '{lang_code}' inconnue. "
            f"Langues supportées : {list(NLLB_LANG_MAP.keys())}"
        )
    return token_id


def translate_nllb(texts: List[str], src_lang: str, tgt_lang: str) -> List[str]:
    src_code = NLLB_LANG_MAP.get(src_lang)
    tgt_code = NLLB_LANG_MAP.get(tgt_lang)
    if not src_code:
        raise ValueError(f"Langue source '{src_lang}' absente de NLLB_LANG_MAP")
    if not tgt_code:
        raise ValueError(f"Langue cible '{tgt_lang}' absente de NLLB_LANG_MAP")

    tokenizer, model = get_nllb()
    tokenizer.src_lang = src_code
    tgt_id = _get_nllb_lang_token_id(tokenizer, tgt_code)

    results = []
    batch_size = 8
    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        inputs = tokenizer(
            batch,
            return_tensors="pt",
            padding=True,
            truncation=True,
            max_length=512,
        ).to(DEVICE)
        with torch.no_grad():
            tokens = model.generate(
                **inputs,
                forced_bos_token_id=tgt_id,
                max_new_tokens=400,
                num_beams=4,
                early_stopping=True,
            )
        decoded = tokenizer.batch_decode(tokens, skip_special_tokens=True)
        results.extend(decoded)

    return results


# ── Ollama ────────────────────────────────────────────────────────────────────

def translate_ollama(texts: List[str], src_lang: str, tgt_lang: str) -> List[str]:
    import httpx
    src_name = LANG_NAMES.get(src_lang, src_lang)
    tgt_name = LANG_NAMES.get(tgt_lang, tgt_lang)

    results = []
    with httpx.Client(timeout=120.0) as client:
        for text in texts:
            payload = {
                "model": OLLAMA_MODEL,
                "prompt": (
                    f"Translate the following {src_name} text to {tgt_name}. "
                    f"Output ONLY the translated text, no explanation, no quotes, "
                    f"no extra text. Keep it natural and casual (social media style).\n\n"
                    f"Text: {text}"
                ),
                "stream": False,
                "options": {"temperature": 0.1},
            }
            resp = client.post(f"{OLLAMA_HOST}/api/generate", json=payload)
            resp.raise_for_status()
            results.append(resp.json()["response"].strip())
    return results


# ── Point d'entrée principal ──────────────────────────────────────────────────

def translate(
    transcript_path: str,
    job_id: str,
    src_lang: str,
    tgt_lang: str,
    backend: str | None = None,
) -> TranslateResult:
    """
    Traduit tous les segments d'un transcript JSON.

    Parameters
    ----------
    transcript_path : chemin vers source_transcript.json
    job_id          : identifiant du job
    src_lang        : code ISO 639-1 source
    tgt_lang        : code ISO 639-1 cible
    backend         : "nllb" | "ollama" (None → variable d'env TRANSLATOR_BACKEND)

    Returns
    -------
    TranslateResult avec chemin du JSON traduit + nb segments
    """
    backend = backend or TRANSLATOR_BACKEND
    transcript_path = Path(transcript_path).resolve()
    if not transcript_path.exists():
        raise FileNotFoundError(f"Transcript introuvable : {transcript_path}")

    with open(transcript_path, "r", encoding="utf-8") as f:
        segments = json.load(f)

    texts = [seg["text"] for seg in segments]
    print(f"[translator] Traduction {src_lang}→{tgt_lang} ({backend}) | {len(texts)} segments…")

    if backend == "ollama":
        translated_texts = translate_ollama(texts, src_lang, tgt_lang)
    else:
        translated_texts = translate_nllb(texts, src_lang, tgt_lang)

    # Recombine texte traduit + timestamps d'origine
    out_segments = [
        {
            "text":  tgt,
            "start": seg.get("start", 0.0),
            "end":   seg.get("end",   0.0),
            "words": [],
        }
        for seg, tgt in zip(segments, translated_texts)
    ]

    job_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    out_path = job_dir / f"translated_{tgt_lang}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out_segments, f, ensure_ascii=False, indent=2)

    print(f"[translator] ✅  {len(out_segments)} segments traduits → {out_path}")

    gc.collect()
    torch.cuda.empty_cache()

    return TranslateResult(translated_path=str(out_path), segment_count=len(out_segments))


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Brique 3 — Traduction (NLLB / Ollama)")
    parser.add_argument("--transcript", required=True)
    parser.add_argument("--src-lang",   default="fr")
    parser.add_argument("--tgt-lang",   default="en")
    parser.add_argument("--backend",    default=None, choices=["nllb", "ollama"])
    parser.add_argument("--job-id",     default=None)
    parser.add_argument(
        "--review",
        action="store_true",
        help="Pause pour relecture/édition manuelle avant de continuer",
    )
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[translator] Job ID : {job_id}")

    result = translate(args.transcript, job_id, args.src_lang, args.tgt_lang, args.backend)

    if args.review:
        print(f"\n⏸  PAUSE — Éditez la traduction si besoin :")
        print(f"   {result.translated_path}")
        input("   Appuyez sur ENTRÉE pour continuer…")

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  traduction : {result.translated_path}")
    print(f"  segments   : {result.segment_count}")
    print(f"  job_id     : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()

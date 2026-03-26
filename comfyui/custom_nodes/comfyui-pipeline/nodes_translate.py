"""
comfyui-pipeline/nodes_translate.py
────────────────────────────────────
Noeud ComfyUI : Pipeline Translate
Traduit un texte via M2M100-418M, in-process (singleton).
"""
import os
from pathlib import Path

import torch
from transformers import M2M100ForConditionalGeneration, M2M100Tokenizer

ROOT = Path(__file__).resolve().parent.parent.parent.parent
HF_CACHE = ROOT / "workspace" / ".cache" / "huggingface"
os.environ.setdefault("HF_HOME", str(HF_CACHE))

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None
_tokenizer = None
_loaded_name = None


def _get_model(model_name: str = "facebook/m2m100_418M"):
    global _model, _tokenizer, _loaded_name
    if _model is None or _loaded_name != model_name:
        print(f"[translate] Chargement {model_name} sur {DEVICE}...")
        _tokenizer = M2M100Tokenizer.from_pretrained(
            model_name, cache_dir=str(HF_CACHE)
        )
        _model = M2M100ForConditionalGeneration.from_pretrained(
            model_name, cache_dir=str(HF_CACHE)
        ).to(DEVICE)
        if DEVICE == "cuda":
            _model = _model.half()
        _loaded_name = model_name
        print(f"[translate] Modele charge.")
    return _model, _tokenizer


class PipelineTranslateNode:
    """Traduction multilingue via M2M100 (in-process, singleton)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte a traduire...",
                }),
            },
            "optional": {
                "src_lang": ("STRING", {
                    "default": "fr",
                    "tooltip": "Langue source ISO 639-1. Brancher Pipeline Lang Detect pour detection auto.",
                }),
                "tgt_lang": ("STRING", {
                    "default": "en",
                    "tooltip": "Langue cible ISO 639-1 (en, fr, de, es, it, nl, pt, zh, ja, ko, ru, ar...)",
                }),
                "model": (["facebook/m2m100_418M"], {
                    "default": "facebook/m2m100_418M",
                    "tooltip": "Modele de traduction HuggingFace.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING",)
    RETURN_NAMES  = ("translated_text",)
    FUNCTION      = "translate"
    CATEGORY      = "pipeline/text"

    def translate(self, text: str, src_lang: str = "fr", tgt_lang: str = "en",
                  model: str = "facebook/m2m100_418M"):
        if not text.strip():
            raise ValueError("[Pipeline Translate] Le texte est vide.")

        m, tok = _get_model(model)
        tok.src_lang = src_lang.strip()

        inputs = tok(text, return_tensors="pt", padding=True,
                     truncation=True, max_length=512).to(DEVICE)
        tgt_token = tok.get_lang_id(tgt_lang.strip())

        with torch.no_grad():
            generated = m.generate(
                **inputs,
                forced_bos_token_id=tgt_token,
                max_length=512,
                num_beams=4,
                early_stopping=True,
            )

        result = tok.batch_decode(generated, skip_special_tokens=True)[0]
        print(f"[translate] {src_lang}->{tgt_lang}: '{text[:50]}...' -> '{result[:50]}...'")
        return (result,)

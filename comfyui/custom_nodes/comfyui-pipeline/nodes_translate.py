"""
comfyui-pipeline/nodes_translate.py
────────────────────────────────────
Noeud ComfyUI : Pipeline Translate
Traduit un texte via M2M100-418M (in-process, singleton) ou Ollama (LLM local HTTP).

Backends :
  - m2m100 : facebook/m2m100_418M ou facebook/m2m100_1.2B — rapide, offline
  - ollama  : LLM local (llama3.1, qwen2.5, etc.) — plus flexible, necessite ollama serve
"""
import json
import os
from pathlib import Path

import torch
import comfy.model_management

ROOT = Path(__file__).resolve().parent.parent.parent.parent
HF_CACHE = ROOT / "workspace" / ".cache" / "huggingface"
os.environ.setdefault("HF_HOME", str(HF_CACHE))

OLLAMA_DEFAULT_HOST = "http://localhost:11434"

# Estimations VRAM M2M100 (float16)
_M2M_VRAM_ESTIMATE = {
    "facebook/m2m100_418M": int(0.8 * 1024**3),
    "facebook/m2m100_1.2B": int(2.4 * 1024**3),
}

_model = None
_tokenizer = None
_loaded_name = None


def _get_m2m(model_name: str = "facebook/m2m100_418M"):
    global _model, _tokenizer, _loaded_name
    device = comfy.model_management.get_torch_device()
    if _model is None or _loaded_name != model_name:
        from transformers import M2M100ForConditionalGeneration, M2M100Tokenizer
        # Demander à ComfyUI de libérer la VRAM nécessaire
        mem = _M2M_VRAM_ESTIMATE.get(model_name, int(1 * 1024**3))
        comfy.model_management.free_memory(mem, device)
        print(f"[translate] Chargement {model_name} sur {device}...")
        _tokenizer = M2M100Tokenizer.from_pretrained(
            model_name, cache_dir=str(HF_CACHE)
        )
        _model = M2M100ForConditionalGeneration.from_pretrained(
            model_name, cache_dir=str(HF_CACHE)
        ).to(device)
        _model = _model.half()
        _loaded_name = model_name
        print("[translate] Modele charge.")
    else:
        # Remettre sur GPU si précédemment offloadé vers CPU
        mem = _M2M_VRAM_ESTIMATE.get(model_name, int(1 * 1024**3))
        comfy.model_management.free_memory(mem, device)
        _model.to(device)
    return _model, _tokenizer


def _release_m2m():
    """Déplace M2M100 vers CPU pour libérer la VRAM après traduction."""
    global _model
    if _model is not None:
        _model.to("cpu")
        comfy.model_management.soft_empty_cache()
        print("[translate] M2M100 offloadé vers CPU (VRAM libérée).")


# ISO 639-1 → NLLB/M2M100 lang code (same as original pipeline NLLB_LANG_MAP)
_LANG_MAP = {
    "fr": "fr", "en": "en", "de": "de", "es": "es", "it": "it",
    "nl": "nl", "pt": "pt", "zh": "zh", "ja": "ja", "ko": "ko",
    "ru": "ru", "ar": "ar", "pl": "pl", "tr": "tr", "vi": "vi",
    "th": "th", "id": "id", "hi": "hi", "uk": "uk", "cs": "cs",
    "ro": "ro", "hu": "hu", "sv": "sv", "da": "da", "fi": "fi",
}


class PipelineTranslateNode:
    """Traduction multilingue via M2M100 (in-process) ou Ollama (LLM local)."""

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
                "backend": (["m2m100", "ollama"], {
                    "default": "m2m100",
                    "tooltip": "m2m100 = modele dedié offline, ollama = LLM local (plus flexible).",
                }),
                "src_lang": ("STRING", {
                    "default": "fr",
                    "tooltip": "Langue source ISO 639-1. Brancher Pipeline Lang Detect pour detection auto.",
                }),
                "tgt_lang": ("STRING", {
                    "default": "en",
                    "tooltip": "Langue cible ISO 639-1 (en, fr, de, es, it, nl, pt, zh, ja, ko, ru, ar...)",
                }),
                "m2m_model": (["facebook/m2m100_418M", "facebook/m2m100_1.2B"], {
                    "default": "facebook/m2m100_418M",
                    "tooltip": "M2M100 — variante. 418M = rapide, 1.2B = meilleure qualite.",
                }),
                "num_beams": ("INT", {
                    "default": 4, "min": 1, "max": 10, "step": 1,
                    "tooltip": "M2M100 — largeur de faisceau (beam search). Plus = qualite, moins = vitesse.",
                }),
                "max_length": ("INT", {
                    "default": 512, "min": 64, "max": 1024, "step": 64,
                    "tooltip": "M2M100 — longueur max de la traduction (tokens).",
                }),
                "ollama_model": ("STRING", {
                    "default": "llama3.1:8b",
                    "tooltip": "Ollama — nom du modele (doit etre telecharge : ollama pull llama3.1:8b).",
                }),
                "ollama_host": ("STRING", {
                    "default": OLLAMA_DEFAULT_HOST,
                    "tooltip": "Ollama — URL du serveur.",
                }),
                "ollama_instruction": ("STRING", {
                    "multiline": True,
                    "default": "Translate the following text to {tgt_lang}. Output only the translation, no explanation.",
                    "tooltip": "Ollama — instruction systeme. {tgt_lang} est remplace par la langue cible.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING",)
    RETURN_NAMES  = ("translated_text",)
    FUNCTION      = "translate"
    CATEGORY      = "pipeline/text"

    def translate(
        self,
        text: str,
        backend: str = "m2m100",
        src_lang: str = "fr",
        tgt_lang: str = "en",
        m2m_model: str = "facebook/m2m100_418M",
        num_beams: int = 4,
        max_length: int = 512,
        ollama_model: str = "llama3.1:8b",
        ollama_host: str = OLLAMA_DEFAULT_HOST,
        ollama_instruction: str = "Translate the following text to {tgt_lang}. Output only the translation, no explanation.",
    ):
        if not text.strip():
            raise ValueError("[Pipeline Translate] Le texte est vide.")

        if backend == "m2m100":
            return self._translate_m2m(text, src_lang, tgt_lang, m2m_model, num_beams, max_length)
        elif backend == "ollama":
            return self._translate_ollama(text, tgt_lang, ollama_model, ollama_host, ollama_instruction)
        else:
            raise ValueError(f"[Pipeline Translate] Backend inconnu : {backend}")

    def _translate_m2m(self, text, src_lang, tgt_lang, model_name, num_beams, max_length):
        device = comfy.model_management.get_torch_device()
        m, tok = _get_m2m(model_name)
        tok.src_lang = src_lang.strip()

        inputs = tok(text, return_tensors="pt", padding=True,
                     truncation=True, max_length=max_length).to(device)
        tgt_token = tok.get_lang_id(tgt_lang.strip())

        with torch.no_grad():
            generated = m.generate(
                **inputs,
                forced_bos_token_id=tgt_token,
                max_length=max_length,
                num_beams=num_beams,
                early_stopping=True,
            )

        result = tok.batch_decode(generated, skip_special_tokens=True)[0]
        print(f"[translate] M2M100 {src_lang}->{tgt_lang}: '{text[:50]}' -> '{result[:50]}'")
        _release_m2m()
        return (result,)

    def _translate_ollama(self, text, tgt_lang, ollama_model, ollama_host, instruction):
        import requests

        instruction = instruction.replace("{tgt_lang}", tgt_lang.strip())
        prompt = f"{instruction}\n\n{text}"
        url = f"{ollama_host.rstrip('/')}/api/generate"
        payload = {
            "model": ollama_model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.3},
        }

        try:
            resp = requests.post(url, json=payload, timeout=120)
            resp.raise_for_status()
        except Exception as e:
            raise RuntimeError(
                f"[Pipeline Translate] Ollama echoue ({ollama_host}): {e}\n"
                "Verifie que ollama est lance (ollama serve) et que le modele est disponible."
            )

        data = resp.json()
        result = data.get("response", "").strip()
        if not result:
            raise RuntimeError(
                f"[Pipeline Translate] Ollama reponse vide. Reponse: {json.dumps(data)[:500]}"
            )

        print(f"[translate] Ollama {ollama_model} -> {tgt_lang}: '{text[:50]}' -> '{result[:50]}'")
        return (result,)

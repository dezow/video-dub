"""
comfyui-pipeline/nodes_langdetect.py
──────────────────────────────────────
Nœud ComfyUI : Pipeline Language Detect
Détecte automatiquement la langue d'un texte et retourne un code ISO 639-1.
Fonctionne directement dans le process ComfyUI (pas de sous-processus).
"""
from langdetect import detect, LangDetectException

# Langues supportées par le nœud TTS en aval — on contraint la sortie
SUPPORTED = ["fr", "en", "de", "es", "it", "zh", "ja", "ko", "ru", "pt", "ar"]


class PipelineLangDetectNode:
    """Détecte la langue d'un texte et retourne son code ISO 639-1."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte dont la langue doit être détectée…",
                }),
            },
            "optional": {
                "fallback": (SUPPORTED, {"default": "en",
                    "tooltip": "Langue retournée si la détection échoue."}),
            },
        }

    RETURN_TYPES  = ("STRING",)
    RETURN_NAMES  = ("language",)
    FUNCTION      = "detect_language"
    CATEGORY      = "pipeline/tts"

    def detect_language(self, text: str, fallback: str = "en") -> tuple:
        if not text.strip():
            return (fallback,)
        try:
            code = detect(text.strip())
            # langdetect retourne parfois "zh-cn" / "zh-tw" → normalise en "zh"
            code = code.split("-")[0]
            if code not in SUPPORTED:
                print(f"[lang-detect] '{code}' non supporté → fallback '{fallback}'")
                code = fallback
        except LangDetectException as e:
            print(f"[lang-detect] Échec détection ({e}) → fallback '{fallback}'")
            code = fallback
        print(f"[lang-detect] Langue détectée : {code}")
        return (code,)

"""
comfyui-pipeline/nodes_reformulate.py
──────────────────────────────────────
Noeud ComfyUI : Pipeline Reformulate
Reformule / reecrit un texte via Ollama (LLM local HTTP).
Pas de sous-processus GPU — Ollama gere son propre GPU.
"""
import json
import requests

OLLAMA_DEFAULT_HOST = "http://localhost:11434"


class PipelineReformulateNode:
    """Reformulation de texte via Ollama (LLM local)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte a reformuler...",
                }),
            },
            "optional": {
                "instruction": ("STRING", {
                    "multiline": True,
                    "default": "Reformule ce texte pour le rendre plus naturel et engageant, adapte au format reseaux sociaux (TikTok/YouTube Shorts). Garde le meme sens et la meme langue. Reponds uniquement avec le texte reformule, sans commentaire.",
                    "tooltip": "Instruction systeme pour guider la reformulation.",
                }),
                "model": ("STRING", {
                    "default": "llama3.1:8b",
                    "tooltip": "Nom du modele Ollama (doit etre deja telecharge via 'ollama pull').",
                }),
                "temperature": ("FLOAT", {
                    "default": 0.7, "min": 0.0, "max": 1.5, "step": 0.1,
                    "tooltip": "Creativite (0.0=deterministe, 1.5=tres creatif).",
                }),
                "ollama_host": ("STRING", {
                    "default": OLLAMA_DEFAULT_HOST,
                    "tooltip": "URL du serveur Ollama.",
                }),
            },
        }

    RETURN_TYPES  = ("STRING",)
    RETURN_NAMES  = ("reformulated_text",)
    FUNCTION      = "reformulate"
    CATEGORY      = "pipeline/text"

    def reformulate(
        self,
        text: str,
        instruction: str = "",
        model: str = "llama3.1:8b",
        temperature: float = 0.7,
        ollama_host: str = OLLAMA_DEFAULT_HOST,
    ):
        if not text.strip():
            raise ValueError("[Pipeline Reformulate] Le texte est vide.")

        url = f"{ollama_host.rstrip('/')}/api/generate"

        prompt = f"{instruction}\n\n{text}" if instruction.strip() else text

        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
            },
        }

        try:
            resp = requests.post(url, json=payload, timeout=120)
            resp.raise_for_status()
        except requests.ConnectionError:
            raise RuntimeError(
                f"[Pipeline Reformulate] Impossible de se connecter a Ollama ({ollama_host}). "
                "Verifie que le serveur est lance (ollama serve)."
            )
        except requests.Timeout:
            raise RuntimeError(
                f"[Pipeline Reformulate] Timeout Ollama (120s). "
                "Le modele est peut-etre trop lent ou pas charge."
            )

        data = resp.json()
        result = data.get("response", "").strip()

        if not result:
            raise RuntimeError(
                f"[Pipeline Reformulate] Ollama a retourne une reponse vide.\n"
                f"Reponse brute : {json.dumps(data)[:500]}"
            )

        print(f"[reformulate] {len(text)} chars -> {len(result)} chars")
        return (result,)

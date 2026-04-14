"""
shared/config.py — Configuration centrale.
Chaque brique peut importer ce module ou utiliser les valeurs directement.
"""
import os
from pathlib import Path


def _safe_int(var: str, default: int) -> int:
    """Parse env var as int with fallback on invalid values."""
    raw = os.getenv(var)
    if raw is None:
        return default
    try:
        return int(raw)
    except (ValueError, TypeError):
        print(f"[config] WARNING: invalid int for {var}={raw!r}, using default {default}")
        return default


def _safe_float(var: str, default: float) -> float:
    """Parse env var as float with fallback on invalid values."""
    raw = os.getenv(var)
    if raw is None:
        return default
    try:
        return float(raw)
    except (ValueError, TypeError):
        print(f"[config] WARNING: invalid float for {var}={raw!r}, using default {default}")
        return default

# ── Répertoires ───────────────────────────────────────────────────────────────
ROOT_DIR   = Path(__file__).resolve().parent.parent   # racine du repo
WORKSPACE  = ROOT_DIR / "workspace"
INPUT_DIR  = WORKSPACE / "input"
INTER_DIR  = WORKSPACE / "intermediate"
OUTPUT_DIR = WORKSPACE / "output"

for _d in [INPUT_DIR, INTER_DIR, OUTPUT_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

# ── Caches → SSD uniquement ───────────────────────────────────────────────────
CACHE_DIR      = WORKSPACE / ".cache"
HF_HOME_DIR    = CACHE_DIR / "huggingface"
TORCH_HOME_DIR = CACHE_DIR / "torch"
for _d in [HF_HOME_DIR, TORCH_HOME_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

# ── ASR ───────────────────────────────────────────────────────────────────────
ASR_BACKEND  = os.getenv("ASR_BACKEND", "faster_whisper")
ASR_MODEL    = os.getenv("ASR_MODEL",   "large-v3")
COMPUTE_TYPE = "float16"   # float16 idéal sur RTX 3090 24 Go
ASR_BATCH    = _safe_int("ASR_BATCH", 16)

# ── Traduction ────────────────────────────────────────────────────────────────
TRANSLATOR_BACKEND = os.getenv("TRANSLATOR_BACKEND", "nllb")
NLLB_MODEL         = os.getenv("NLLB_MODEL",   "facebook/nllb-200-3.3B")
OLLAMA_HOST        = os.getenv("OLLAMA_HOST",   "http://localhost:11434")
OLLAMA_MODEL       = os.getenv("OLLAMA_MODEL",  "llama3.1:8b")

# ── TTS ───────────────────────────────────────────────────────────────────────
TTS_BACKEND = os.getenv("TTS_BACKEND", "chatterbox")

# Chatterbox : longueur max de texte par appel generate() avant découpage automatique.
# Au-delà de ~120 caractères (~11 s) la boucle autoregressive peut halluciner.
TTS_MAX_CHARS_PER_CHUNK    = _safe_int("TTS_MAX_CHARS_PER_CHUNK", 120)
# Durée max du prompt audio de référence (au-delà Chatterbox devient instable).
TTS_MAX_PROMPT_SECONDS     = _safe_int("TTS_MAX_PROMPT_SECONDS", 15)

# ── Rendu ─────────────────────────────────────────────────────────────────────
BGM_VOLUME     = _safe_float("BGM_VOLUME", 0.07)
VOICE_VOLUME   = _safe_float("VOICE_VOLUME", 1.15)
SUBTITLE_STYLE = os.getenv("SUBTITLE_STYLE", "tiktok")

# ── Mapping langues ───────────────────────────────────────────────────────────
# ISO 639-1 → BCP-47 NLLB-200
NLLB_LANG_MAP = {
    "fr": "fra_Latn", "en": "eng_Latn", "it": "ita_Latn",
    "zh": "zho_Hans", "es": "spa_Latn", "de": "deu_Latn",
    "ja": "jpn_Jpan", "ko": "kor_Hang", "ru": "rus_Cyrl",
    "ar": "arb_Arab", "pt": "por_Latn",
}

LANG_NAMES = {
    "fr": "French", "en": "English", "it": "Italian",
    "zh": "Chinese (Simplified)", "es": "Spanish",
    "de": "German", "ja": "Japanese", "ko": "Korean",
    "ru": "Russian", "ar": "Arabic", "pt": "Portuguese",
}

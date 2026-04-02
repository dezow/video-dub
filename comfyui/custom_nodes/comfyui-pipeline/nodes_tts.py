"""
comfyui-pipeline/nodes_tts.py
──────────────────────────────
5 noeuds TTS indépendants — un backend par noeud.

  PipelineTTS_XTTS2      : clonage zero-shot multilingue (fr/en/de/es/it…)
  PipelineTTS_F5         : clonage zero-shot anglais (F5-TTS)
  PipelineTTS_Chatterbox : clonage zero-shot anglais (subprocess .venv/)
  PipelineTTS_Qwen3      : voix sur mesure via description texte, 10 langues
  PipelineTTS_Kokoro     : voix prédéfinies ultra-rapides, 55 voix, 9 langues

Architecture d'isolation :
  - XTTS2, F5         : in-process (singletons, chargés une seule fois)
  - Chatterbox        : subprocess .venv/        (transformers < 5.0)
  - Qwen3             : subprocess .venv_qwen_tts/ (transformers == 4.57.3)
  - Kokoro            : subprocess .venv_kokoro/   (torch CPU, sans CUDA)
"""
import os
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf
import torch
import comfy.model_management

ROOT       = Path(__file__).resolve().parent.parent.parent.parent
HF_CACHE   = ROOT / "workspace" / ".cache" / "huggingface"
XTTS_CACHE = ROOT / "workspace" / ".cache" / "tts"
os.environ.setdefault("HF_HOME",         str(HF_CACHE))
os.environ.setdefault("TTS_HOME",        str(XTTS_CACHE))
os.environ.setdefault("COQUI_TOS_AGREED", "1")

DEFAULT_REF      = ROOT / "workspace" / "input" / "voices" / "ref_voice_ouf.wav"
VENV_PYTHON      = ROOT / ".venv"          / "bin" / "python"
VENV_QWEN        = ROOT / ".venv_qwen_tts" / "bin" / "python"
VENV_KOKORO      = ROOT / ".venv_kokoro"   / "bin" / "python"
VENV_VOXTRAL     = ROOT / ".venv_voxtral"  / "bin" / "python"
TTS_RAW          = ROOT / "04_tts" / "tts_raw.py"
TTS_QWEN_RAW     = ROOT / "04_tts" / "tts_qwen_raw.py"
TTS_KOKORO_RAW   = ROOT / "04_tts" / "tts_kokoro_raw.py"
TTS_VOXTRAL_RAW  = ROOT / "04_tts" / "tts_voxtral_raw.py"

# ── Singletons in-process ─────────────────────────────────────────────────────

_f5_model = None
_f5_loaded_name = None


def _get_f5(model_name: str = "F5TTS_v1_Base"):
    global _f5_model, _f5_loaded_name
    device = comfy.model_management.get_torch_device()
    if _f5_model is None or _f5_loaded_name != model_name:
        from f5_tts.api import F5TTS
        # Estimer la VRAM nécessaire (~1.5 GiB) et demander à ComfyUI de libérer
        comfy.model_management.free_memory(1.5 * 1024**3, device)
        print(f"[tts] Chargement F5-TTS ({model_name}) sur {device}...")
        _f5_model = F5TTS(model=model_name, device=str(device), hf_cache_dir=str(HF_CACHE))
        _f5_loaded_name = model_name
        print("[tts] F5-TTS chargé.")
    else:
        # Remettre sur GPU si précédemment offloadé vers CPU
        comfy.model_management.free_memory(1.5 * 1024**3, device)
        if hasattr(_f5_model, "ema_model"):
            _f5_model.ema_model.to(device)
        if hasattr(_f5_model, "vocoder") and _f5_model.vocoder is not None:
            _f5_model.vocoder.to(device)
    return _f5_model


def _release_f5():
    """Déplace F5 vers CPU pour libérer la VRAM après synthèse."""
    global _f5_model
    if _f5_model is not None:
        if hasattr(_f5_model, "ema_model"):
            _f5_model.ema_model.to("cpu")
        if hasattr(_f5_model, "vocoder") and _f5_model.vocoder is not None:
            _f5_model.vocoder.to("cpu")
        comfy.model_management.soft_empty_cache()
        print("[tts] F5-TTS offloadé vers CPU (VRAM libérée).")


_xtts_model = None


def _get_xtts():
    global _xtts_model
    device = comfy.model_management.get_torch_device()
    if _xtts_model is None:
        from TTS.api import TTS
        # Estimer la VRAM nécessaire (~2 GiB) et demander à ComfyUI de libérer
        comfy.model_management.free_memory(2 * 1024**3, device)
        print(f"[tts] Chargement XTTS2 sur {device}...")
        XTTS_CACHE.mkdir(parents=True, exist_ok=True)
        _xtts_model = TTS("tts_models/multilingual/multi-dataset/xtts_v2").to(device)
        print("[tts] XTTS2 chargé.")
    else:
        # Remettre sur GPU si précédemment offloadé vers CPU
        comfy.model_management.free_memory(2 * 1024**3, device)
        _xtts_model.to(device)
    return _xtts_model


def _release_xtts():
    """Déplace XTTS2 vers CPU pour libérer la VRAM après synthèse."""
    global _xtts_model
    if _xtts_model is not None:
        _xtts_model.to("cpu")
        comfy.model_management.soft_empty_cache()
        print("[tts] XTTS2 offloadé vers CPU (VRAM libérée).")


# ── Helpers partagés ──────────────────────────────────────────────────────────

def _split_text(text: str, max_chars: int = 200) -> list:
    """Découpe le texte en chunks aux limites de phrases (anti-hallucination)."""
    import re
    text = text.strip()
    if not text or len(text) <= max_chars:
        return [text] if text else []
    sentences = re.split(r'(?<=[.!?;])\s+', text)
    chunks, current = [], ""
    for sent in sentences:
        candidate = (current + " " + sent).strip() if current else sent
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            while len(sent) > max_chars:
                cut = sent.rfind(',', 0, max_chars)
                if cut > 0:
                    chunks.append(sent[:cut + 1].strip())
                    sent = sent[cut + 1:].strip()
                else:
                    chunks.append(sent[:max_chars])
                    sent = sent[max_chars:]
            current = sent
    if current:
        chunks.append(current)
    return [c for c in chunks if c.strip()]


def _trim_reference(wav_path: str, max_seconds: float = 15.0) -> str:
    info = sf.info(wav_path)
    if info.duration <= max_seconds:
        return wav_path
    data, sr = sf.read(wav_path)
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, data[:int(sr * max_seconds)], sr)
    print(f"[tts] Référence tronquée : {info.duration:.1f}s → {max_seconds}s")
    return tmp.name


def _subprocess_tts(cmd: list, tmp_wav: str, label: str) -> tuple:
    """Lance un subprocess TTS et retourne (dict AUDIO,)."""
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=600)
    if result.returncode != 0:
        raise RuntimeError(
            f"[{label}] subprocess échoué (code {result.returncode}):\n"
            f"{result.stderr[-2000:]}"
        )
    sr = 24000
    for line in result.stdout.splitlines():
        if line.startswith("SAMPLE_RATE="):
            try:
                sr = int(line.split("=", 1)[1].strip())
            except ValueError:
                pass
            break
    data, file_sr = sf.read(tmp_wav, dtype="float32", always_2d=True)
    waveform = torch.from_numpy(data.T).unsqueeze(0)
    print(f"[tts] {label}: {waveform.shape[-1] / file_sr:.1f}s @ {file_sr}Hz")
    return ({"waveform": waveform, "sample_rate": file_sr},)


# ══════════════════════════════════════════════════════════════════════════════
# 1. XTTS2 — clonage zero-shot multilingue
# ══════════════════════════════════════════════════════════════════════════════

class PipelineTTSXTTS2Node:
    """Clonage vocal zero-shot multilingue via XTTS2 (Coqui).

    Reproduit le timbre d'une voix de référence dans n'importe quelle langue.
    Idéal pour : fr→fr, fr→en, toute combinaison parmi 17 langues.
    In-process (modèle chargé une seule fois, réutilisé à chaque run).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
            },
            "optional": {
                "reference_voice": ("STRING", {
                    "default": str(DEFAULT_REF),
                    "placeholder": "Chemin vers le WAV de référence (3–15s recommandé)",
                    "tooltip": "Audio source dont le timbre sera cloné. WAV mono ou stéréo, 3–15s. Plus long = tronqué à 15s.",
                }),
                "language": ("STRING", {
                    "default": "fr",
                    "tooltip": "Langue ISO 639-1 du texte. Supporté : fr en de es it pt pl nl cs ru ar zh-cn ja ko hu hi.",
                }),
                "speed": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 2.0, "step": 0.1,
                    "tooltip": "Vitesse de parole (1.0=normale, 0.8=lent, 1.2=rapide).",
                }),
                "max_chars_per_chunk": ("INT", {
                    "default": 200, "min": 50, "max": 500, "step": 10,
                    "tooltip": "Taille max des chunks de texte. Réduire à 150 si artefacts ou répétitions.",
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, reference_voice: str = "",
                   language: str = "fr", speed: float = 1.0,
                   max_chars_per_chunk: int = 200):
        import numpy as np
        if not text.strip():
            raise ValueError("[XTTS2] Texte vide.")
        ref = (reference_voice.strip() or str(DEFAULT_REF))
        if not Path(ref).exists():
            raise FileNotFoundError(f"[XTTS2] Référence introuvable : {ref}")
        ref = _trim_reference(ref)

        tts = _get_xtts()
        chunks = _split_text(text, max_chars=max_chars_per_chunk)
        sr = tts.synthesizer.output_sample_rate if hasattr(tts, 'synthesizer') and tts.synthesizer else 22050
        print(f"[tts] XTTS2: {len(chunks)} chunk(s), lang={language}")

        parts = []
        for i, chunk in enumerate(chunks):
            try:
                wav_list = tts.tts(text=chunk, speaker_wav=ref, language=language,
                                   speed=speed, split_sentences=False)
                wav_np = np.array(wav_list, dtype=np.float32)
                wav_t  = torch.from_numpy(wav_np).unsqueeze(0).unsqueeze(0)
                if wav_t.shape[-1] >= int(sr * 0.05):
                    parts.append(wav_t)
                    print(f"[tts]   chunk {i+1}/{len(chunks)}: {wav_t.shape[-1]/sr:.1f}s")
            except Exception as e:
                print(f"[tts]   chunk {i+1}/{len(chunks)} failed: {e}")

        if not parts:
            raise RuntimeError("[XTTS2] Aucun audio généré.")
        combined = torch.cat(parts, dim=-1)
        print(f"[tts] XTTS2: {combined.shape[-1] / sr:.1f}s @ {sr}Hz")
        _release_xtts()
        return ({"waveform": combined, "sample_rate": sr},)


# ══════════════════════════════════════════════════════════════════════════════
# 2. F5-TTS — clonage zero-shot anglais
# ══════════════════════════════════════════════════════════════════════════════

class PipelineTTSF5Node:
    """Clonage vocal zero-shot anglais via F5-TTS.

    Reproduit le timbre d'une voix de référence. Anglais uniquement.
    In-process (modèle chargé une seule fois, réutilisé à chaque run).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Text to synthesize (English only)…",
                }),
            },
            "optional": {
                "reference_voice": ("STRING", {
                    "default": str(DEFAULT_REF),
                    "placeholder": "Path to reference WAV",
                    "tooltip": "Reference audio to clone. F5-TTS auto-transcribes it via internal Whisper.",
                }),
                "ref_text": ("STRING", {
                    "default": "",
                    "placeholder": "Leave empty = auto-transcription (recommended)",
                    "tooltip": "Manual transcript of the reference audio. Leave empty: F5-TTS auto-detects via Whisper. Fill only if auto-detection is wrong.",
                }),
                "model": (["F5TTS_v1_Base", "E2TTS_Base"], {
                    "default": "F5TTS_v1_Base",
                    "tooltip": "F5TTS_v1_Base = recommended. E2TTS_Base = experimental.",
                }),
                "nfe_steps": ("INT", {
                    "default": 32, "min": 8, "max": 64, "step": 4,
                    "tooltip": "Diffusion steps (32=balanced, 64=max quality, 8=fast).",
                }),
                "speed": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 2.0, "step": 0.1,
                    "tooltip": "Speaking speed (1.0=normal).",
                }),
                "max_chars_per_chunk": ("INT", {
                    "default": 200, "min": 50, "max": 500, "step": 10,
                    "tooltip": "Max chunk size. Reduce to 150 if artifacts or repetitions.",
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, reference_voice: str = "", ref_text: str = "",
                   model: str = "F5TTS_v1_Base", nfe_steps: int = 32,
                   speed: float = 1.0, max_chars_per_chunk: int = 200):
        if not text.strip():
            raise ValueError("[F5-TTS] Texte vide.")
        ref = (reference_voice.strip() or str(DEFAULT_REF))
        if not Path(ref).exists():
            raise FileNotFoundError(f"[F5-TTS] Référence introuvable : {ref}")
        ref = _trim_reference(ref)

        f5 = _get_f5(model)
        chunks = _split_text(text, max_chars=max_chars_per_chunk)
        print(f"[tts] F5-TTS: {len(chunks)} chunk(s)")

        parts, sr = [], 24000
        for i, chunk in enumerate(chunks):
            try:
                wav, out_sr, _ = f5.infer(ref_file=ref, ref_text=ref_text,
                                           gen_text=chunk, nfe_step=nfe_steps,
                                           speed=speed, show_info=lambda x: None)
                sr = out_sr
                if not isinstance(wav, torch.Tensor):
                    wav = torch.tensor(wav, dtype=torch.float32)
                if wav.dim() == 1:
                    wav = wav.unsqueeze(0)
                wav = wav.cpu()
                if wav.shape[-1] >= int(sr * 0.05):
                    parts.append(wav)
                    print(f"[tts]   chunk {i+1}/{len(chunks)}: {wav.shape[-1]/sr:.1f}s")
            except Exception as e:
                print(f"[tts]   chunk {i+1}/{len(chunks)} failed: {e}")

        if not parts:
            raise RuntimeError("[F5-TTS] Aucun audio généré.")
        combined = torch.cat(parts, dim=-1)
        if combined.dim() == 2:
            combined = combined.unsqueeze(0)
        print(f"[tts] F5-TTS: {combined.shape[-1] / sr:.1f}s @ {sr}Hz")
        _release_f5()
        return ({"waveform": combined, "sample_rate": sr},)


# ══════════════════════════════════════════════════════════════════════════════
# 3. Chatterbox — clonage zero-shot anglais (subprocess)
# ══════════════════════════════════════════════════════════════════════════════

class PipelineTTSChatterboxNode:
    """Clonage vocal zero-shot anglais via Chatterbox.

    Anglais uniquement. Subprocess isolé (.venv/) pour compatibilité
    transformers 4.x — ne touche pas à l'environnement ComfyUI.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Text to synthesize (English only)…",
                }),
            },
            "optional": {
                "reference_voice": ("STRING", {
                    "default": str(DEFAULT_REF),
                    "placeholder": "Path to reference WAV",
                    "tooltip": "Reference audio to clone (3–30s recommended).",
                }),
                "exaggeration": ("FLOAT", {
                    "default": 0.5, "min": 0.3, "max": 0.7, "step": 0.05,
                    "tooltip": "Emotional expressiveness (0.3=neutral/sober, 0.5=natural, 0.7=very expressive).",
                }),
                "cfg_weight": ("FLOAT", {
                    "default": 0.5, "min": 0.4, "max": 0.7, "step": 0.05,
                    "tooltip": "Classifier-free guidance (0.4=creative/varied, 0.7=strict/faithful to reference).",
                }),
                "max_chars_per_chunk": ("INT", {
                    "default": 200, "min": 50, "max": 500, "step": 10,
                    "tooltip": "Max chunk size (anti-hallucination). Reduce to 150 if artifacts.",
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, reference_voice: str = "",
                   exaggeration: float = 0.5, cfg_weight: float = 0.5,
                   max_chars_per_chunk: int = 200):
        if not text.strip():
            raise ValueError("[Chatterbox] Texte vide.")
        if not VENV_PYTHON.exists():
            raise FileNotFoundError(
                f"[Chatterbox] .venv introuvable : {VENV_PYTHON}\n"
                "Installer via install_chatterbox.sh"
            )
        ref = (reference_voice.strip() or str(DEFAULT_REF))
        if not Path(ref).exists():
            raise FileNotFoundError(f"[Chatterbox] Référence introuvable : {ref}")

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_PYTHON), str(TTS_RAW),
               "--text", text, "--reference", ref, "--output", tmp.name,
               "--backend", "chatterbox",
               "--exaggeration", str(exaggeration),
               "--cfg-weight", str(cfg_weight),
               "--max-chars", str(max_chars_per_chunk)]
        try:
            return _subprocess_tts(cmd, tmp.name, "Chatterbox")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 4. Qwen3 VoiceDesign — voix sur mesure via description texte
# ══════════════════════════════════════════════════════════════════════════════

# Meilleurs prompts issus des tests (reporter FR, 20 essais) :
# q01 temp=0.95 rep=1.05 → sobre, autoritaire
# q05 temp=1.00 rep=1.05 → BFM style, punchy
# q07 temp=1.00 rep=1.10 → dynamique, intonation variée
# q10 temp=1.05 rep=1.10 → sharp, confiant, impact maximal
_QWEN3_DEFAULT_INSTRUCT = (
    "A confident, dynamic French TV news journalist in his 30s. "
    "Clear and authoritative diction, BFM TV style — punchy, varied intonation, "
    "engaging rhythm. Fast without being rushed. Sounds like someone you trust "
    "to deliver important breaking news."
)

_QWEN3_PRESET_REPORTERS = {
    "reporter_sobre":    ("A confident, professional French TV news anchor in his mid-30s. Authoritative but engaging, clear diction, measured urgency. Sounds like someone you trust to deliver important news.", 0.95, 1.05),
    "reporter_bfm":      ("French male news journalist, BFM TV style. Fast-paced, punchy delivery. Every word counts. Sharp consonants, dynamic rhythm. Keeps the audience hooked.", 1.0, 1.05),
    "reporter_dynamique":("A dynamic French journalist in his 30s. Voice projects confidence and passion for journalism. Slightly accelerated pace, varied intonation, compelling delivery.", 1.0, 1.10),
    "reporter_sharp":    ("French journalist, sharp and confident. Voice has natural urgency. Speaks like someone who has all the facts and knows exactly how to present them for maximum impact.", 1.05, 1.10),
}


class PipelineTTSQwen3Node:
    """Génération de voix sur mesure via Qwen3 TTS 1.7B VoiceDesign.

    Crée une voix unique à partir d'une description textuelle libre (instruct).
    Pas besoin de voix de référence — le modèle synthétise la voix décrite.
    10 langues : fr, en, de, es, it, pt, ru, ja, ko, zh.
    Subprocess isolé (.venv_qwen_tts/) — transformers 4.57.3.

    ── Résultats des tests (20 essais reporter FR) ──────────────────────────
    Meilleurs : température 0.95–1.05, rep_penalty 1.05–1.10.
    Au-dessus de 1.15 : risque de son naïf/non-professionnel.
    """

    @classmethod
    def INPUT_TYPES(cls):
        presets = ["custom"] + list(_QWEN3_PRESET_REPORTERS.keys())
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
            },
            "optional": {
                "voice_preset": (presets, {
                    "default": "reporter_bfm",
                    "tooltip": (
                        "Voix prédéfinie (prompt + paramètres optimaux validés par tests). "
                        "Sélectionner un preset écrase instruct/temperature/repetition_penalty.\n"
                        "• reporter_sobre : sobre, autoritaire (temp=0.95, rep=1.05)\n"
                        "• reporter_bfm : style BFM TV, punchy (temp=1.0, rep=1.05)\n"
                        "• reporter_dynamique : intonation variée (temp=1.0, rep=1.10)\n"
                        "• reporter_sharp : confiant, impact maximal (temp=1.05, rep=1.10)\n"
                        "• custom : utilise instruct/temperature/repetition_penalty ci-dessous."
                    ),
                }),
                "instruct": ("STRING", {
                    "multiline": True,
                    "default": _QWEN3_DEFAULT_INSTRUCT,
                    "tooltip": (
                        "Description de la voix souhaitée, en anglais (utilisé uniquement si preset = custom). "
                        "Précisez : genre, âge, émotion, style, rythme, référence culturelle. "
                        "Plus le prompt est précis, plus le résultat est stable."
                    ),
                }),
                "language": ("STRING", {
                    "default": "French",
                    "tooltip": "Langue du texte, en anglais : French, English, Spanish, German, Italian, Portuguese, Russian, Japanese, Korean, Chinese.",
                }),
                "temperature": ("FLOAT", {
                    "default": 1.0, "min": 0.1, "max": 1.5, "step": 0.05,
                    "tooltip": (
                        "Créativité / variation (utilisé uniquement si preset = custom). "
                        "0.90–0.95 = sobre, stable, autoritaire. "
                        "1.00–1.05 = équilibré, dynamique (RECOMMANDÉ). "
                        "> 1.15 = déconseillé (son naïf ou artefacts)."
                    ),
                }),
                "repetition_penalty": ("FLOAT", {
                    "default": 1.05, "min": 0.9, "max": 1.3, "step": 0.05,
                    "tooltip": (
                        "Pénalité de répétition (utilisé uniquement si preset = custom). "
                        "1.05 = défaut équilibré. "
                        "1.10 = réduit les artefacts répétitifs."
                    ),
                }),
                "top_p": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 1.0, "step": 0.05,
                    "tooltip": "Nucleus sampling. 1.0=désactivé (défaut). 0.9=diversité modérée.",
                }),
                "max_tokens": ("INT", {
                    "default": 2048, "min": 512, "max": 4096, "step": 256,
                    "tooltip": "Tokens audio max. ~512 tokens ≈ ~5s. 2048 = ~20s (défaut). Augmenter pour textes longs.",
                }),
                "seed": ("INT", {
                    "default": -1, "min": -1, "max": 2147483647, "step": 1,
                    "tooltip": (
                        "Seed pour reproductibilité. Même seed + même prompt = même voix identique. "
                        "-1 = aléatoire (comportement par défaut). "
                        "Utile pour conserver la même voix d'une vidéo à l'autre."
                    ),
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, voice_preset: str = "reporter_bfm",
                   instruct: str = "", language: str = "French",
                   temperature: float = 1.0, repetition_penalty: float = 1.05,
                   top_p: float = 1.0, max_tokens: int = 2048,
                   seed: int = -1):
        if not text.strip():
            raise ValueError("[Qwen3] Texte vide.")

        # Appliquer le preset si sélectionné
        if voice_preset != "custom" and voice_preset in _QWEN3_PRESET_REPORTERS:
            instruct, temperature, repetition_penalty = _QWEN3_PRESET_REPORTERS[voice_preset]
            print(f"[Qwen3] Preset '{voice_preset}': temp={temperature}, rep={repetition_penalty}")
        elif not instruct.strip():
            raise ValueError("[Qwen3] instruct vide — sélectionnez un preset ou décrivez la voix souhaitée.")
        if not VENV_QWEN.exists():
            raise FileNotFoundError(
                f"[Qwen3] .venv_qwen_tts introuvable : {VENV_QWEN}\n"
                "Créer via : python3.10 -m venv .venv_qwen_tts && "
                "source .venv_qwen_tts/bin/activate && pip install numpy soundfile qwen-tts"
            )
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_QWEN), str(TTS_QWEN_RAW),
               "--text", text, "--instruct", instruct, "--language", language,
               "--output", tmp.name,
               "--temperature", str(temperature),
               "--top-p", str(top_p),
               "--repetition-penalty", str(repetition_penalty),
               "--max-tokens", str(max_tokens),
               "--seed", str(seed)]
        try:
            return _subprocess_tts(cmd, tmp.name, "Qwen3")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 4b. Qwen3 CustomVoice — clonage vocal state-of-the-art
# ══════════════════════════════════════════════════════════════════════════════

class PipelineTTSQwen3CloneNode:
    """Clonage vocal state-of-the-art via Qwen3 TTS 1.7B Base.

    Clone une voix à partir d'un audio de référence (3-30s recommandé).
    Qualité supérieure à XTTS2, surtout pour le français.
    10 langues : fr, en, de, es, it, pt, ru, ja, ko, zh.
    Subprocess isolé (.venv_qwen_tts/) — transformers 4.57.3.

    Deux modes :
    - X-vector (par défaut) : clonage rapide, pas besoin de transcription
    - ICL (in-context learning) : meilleure qualité, nécessite la transcription du WAV de référence
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
                "reference_voice": ("STRING", {
                    "default": "",
                    "placeholder": "Chemin vers le WAV de référence (3–30s)",
                    "tooltip": "Audio source dont le timbre sera cloné. WAV mono ou stéréo, 3–30s recommandé.",
                }),
            },
            "optional": {
                "clone_mode": (["x_vector", "icl"], {
                    "default": "x_vector",
                    "tooltip": (
                        "x_vector : clonage rapide, pas besoin de transcription.\n"
                        "icl : meilleure qualité, nécessite reference_text (transcription du WAV)."
                    ),
                }),
                "reference_text": ("STRING", {
                    "default": "",
                    "multiline": True,
                    "placeholder": "Transcription du WAV de référence (requis pour mode ICL)",
                    "tooltip": "Transcription exacte de ce qui est dit dans le WAV de référence. Requis si clone_mode=icl.",
                }),
                "language": ("STRING", {
                    "default": "French",
                    "tooltip": "Langue du texte : French, English, Spanish, German, etc.",
                }),
                "temperature": ("FLOAT", {
                    "default": 0.9, "min": 0.1, "max": 1.5, "step": 0.05,
                }),
                "repetition_penalty": ("FLOAT", {
                    "default": 1.05, "min": 0.9, "max": 1.3, "step": 0.05,
                }),
                "top_p": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 1.0, "step": 0.05,
                }),
                "max_tokens": ("INT", {
                    "default": 2048, "min": 512, "max": 4096, "step": 256,
                }),
                "seed": ("INT", {
                    "default": -1, "min": -1, "max": 2147483647, "step": 1,
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, reference_voice: str,
                   clone_mode: str = "x_vector",
                   reference_text: str = "", language: str = "French",
                   temperature: float = 0.9, repetition_penalty: float = 1.05,
                   top_p: float = 1.0, max_tokens: int = 2048,
                   seed: int = -1):
        if not text.strip():
            raise ValueError("[Qwen3Clone] Texte vide.")
        ref = Path(reference_voice.strip())
        if not ref.exists():
            raise FileNotFoundError(f"[Qwen3Clone] Référence introuvable : {ref}")
        if clone_mode == "icl" and not reference_text.strip():
            raise ValueError("[Qwen3Clone] Mode ICL requiert reference_text (transcription du WAV).")
        if not VENV_QWEN.exists():
            raise FileNotFoundError(f"[Qwen3Clone] .venv_qwen_tts introuvable : {VENV_QWEN}")

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_QWEN), str(ROOT / "04_tts" / "tts_qwen_clone.py"),
               "--text", text, "--ref-audio", str(ref),
               "--language", language, "--output", tmp.name,
               "--temperature", str(temperature),
               "--top-p", str(top_p),
               "--repetition-penalty", str(repetition_penalty),
               "--max-tokens", str(max_tokens),
               "--seed", str(seed)]
        if clone_mode == "icl" and reference_text.strip():
            cmd.extend(["--ref-text", reference_text])
        try:
            return _subprocess_tts(cmd, tmp.name, "Qwen3Clone")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 4c. Qwen3 CustomVoice — 9 speakers prédéfinis + instruct
# ══════════════════════════════════════════════════════════════════════════════

_QWEN3_CUSTOM_SPEAKERS = [
    "aiden", "dylan", "eric", "ono_anna", "ryan",
    "serena", "sohee", "uncle_fu", "vivian",
]

_QWEN3_CUSTOM_SPEAKER_TOOLTIP = (
    "Speaker prédéfini de haute qualité.\n"
    "• ryan : voix masculine dynamique, fort drive rythmique (EN natif)\n"
    "• aiden : voix masculine solaire américaine, midrange clair (EN natif)\n"
    "• vivian : voix féminine brillante, légèrement tranchante (ZH natif)\n"
    "• serena : voix féminine chaude, douce, jeune (ZH natif)\n"
    "• dylan : voix masculine jeune Beijing, claire naturelle (ZH Beijing)\n"
    "• eric : voix masculine Chengdu, légèrement rauque (ZH Sichuan)\n"
    "• uncle_fu : voix masculine mûre, timbre grave (ZH natif)\n"
    "• ono_anna : voix féminine japonaise, légère et vive (JP natif)\n"
    "• sohee : voix féminine coréenne, chaude et émotive (KR natif)\n\n"
    "Chaque speaker peut parler N'IMPORTE quelle langue (FR, EN, DE, ES…).\n"
    "L'instruct pilote le style, l'émotion, le rythme."
)


class PipelineTTSQwen3CustomNode:
    """Synthèse vocale via Qwen3 TTS 1.7B CustomVoice.

    9 speakers prédéfinis de haute qualité pilotables par instruction textuelle.
    Chaque speaker peut parler n'importe quelle langue supportée.
    L'instruct permet de contrôler l'émotion, le ton, le rythme et le style.
    10 langues : fr, en, de, es, it, pt, ru, ja, ko, zh.
    Subprocess isolé (.venv_qwen_tts/) — transformers 4.57.3.

    Exemples d'instruct :
    - "Speak French with a warm confident tone"
    - "Very happy and enthusiastic"
    - "Whisper softly, intimate"
    - "Angry and confrontational"
    - "" (vide = style par défaut du speaker)
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
                "speaker": (_QWEN3_CUSTOM_SPEAKERS, {
                    "default": "ryan",
                    "tooltip": _QWEN3_CUSTOM_SPEAKER_TOOLTIP,
                }),
            },
            "optional": {
                "instruct": ("STRING", {
                    "multiline": True,
                    "default": "",
                    "placeholder": "Instruction de style (émotion, ton, rythme). Laisser vide = style par défaut.",
                    "tooltip": (
                        "Instruction en langage naturel pour piloter le style vocal.\n"
                        "Exemples : 'Speak French warmly', 'Very excited', 'Whisper intimately'.\n"
                        "Laisser vide pour le style par défaut du speaker."
                    ),
                }),
                "language": ("STRING", {
                    "default": "French",
                    "tooltip": "Langue du texte : French, English, Chinese, Auto, etc.",
                }),
                "temperature": ("FLOAT", {
                    "default": 0.9, "min": 0.1, "max": 1.5, "step": 0.05,
                }),
                "repetition_penalty": ("FLOAT", {
                    "default": 1.05, "min": 0.9, "max": 1.3, "step": 0.05,
                }),
                "top_p": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 1.0, "step": 0.05,
                }),
                "max_tokens": ("INT", {
                    "default": 2048, "min": 512, "max": 4096, "step": 256,
                }),
                "seed": ("INT", {
                    "default": -1, "min": -1, "max": 2147483647, "step": 1,
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, speaker: str,
                   instruct: str = "", language: str = "French",
                   temperature: float = 0.9, repetition_penalty: float = 1.05,
                   top_p: float = 1.0, max_tokens: int = 2048,
                   seed: int = -1):
        if not text.strip():
            raise ValueError("[Qwen3Custom] Texte vide.")
        if not VENV_QWEN.exists():
            raise FileNotFoundError(f"[Qwen3Custom] .venv_qwen_tts introuvable : {VENV_QWEN}")

        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_QWEN), str(ROOT / "04_tts" / "tts_qwen_customvoice.py"),
               "--text", text, "--speaker", speaker,
               "--language", language, "--output", tmp.name,
               "--temperature", str(temperature),
               "--top-p", str(top_p),
               "--repetition-penalty", str(repetition_penalty),
               "--max-tokens", str(max_tokens),
               "--seed", str(seed)]
        if instruct.strip():
            cmd.extend(["--instruct", instruct])
        try:
            return _subprocess_tts(cmd, tmp.name, "Qwen3Custom")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 5. Kokoro — voix prédéfinies ultra-rapides
# ══════════════════════════════════════════════════════════════════════════════

_KOKORO_VOICE_TOOLTIP = (
    "ID de la voix Kokoro. Pas de clonage — voix prédéfinies.\n"
    "──────────────────────────────────────────\n"
    "FRANÇAIS  : ff_siwis (seule voix FR — féminine)\n"
    "  ↳ Conseil : speed=1.4 pour plus de dynamisme\n"
    "──────────────────────────────────────────\n"
    "EN-US ♀ : af_heart  af_sky  af_bella  af_nova  af_sarah\n"
    "           af_river  af_nicole  af_jessica  af_kore\n"
    "           af_alloy  af_aoede\n"
    "EN-US ♂ : am_liam  am_echo  am_michael  am_eric\n"
    "           am_fenrir  am_adam  am_onyx  am_puck\n"
    "EN-GB ♀ : bf_emma  bf_alice  bf_isabella  bf_lily\n"
    "EN-GB ♂ : bm_daniel  bm_lewis  bm_fable  bm_george\n"
    "──────────────────────────────────────────\n"
    "ES : ef_dora  em_alex     IT : if_sara  im_nicola\n"
    "HI : hf_alpha  hm_omega   JA : jf_alpha  jm_kumo\n"
    "ZH : zf_xiaoxiao  zm_yunxi  PT : pf_dora  pm_alex\n"
    "──────────────────────────────────────────\n"
    "Préfixe = langue+genre (a=EN-US, b=EN-GB, f=FR,\n"
    "e=ES, i=IT, h=HI, j=JA, z=ZH, p=PT)"
)


class PipelineTTSKokoroNode:
    """Synthèse vocale ultra-rapide via Kokoro-82M.

    55 voix prédéfinies, 9 langues. Pas de clonage — voix fixes.
    La vitesse (speed) est le principal levier de qualité : une vitesse
    légèrement augmentée rend la voix plus dynamique et moins robotique.
    Subprocess isolé (.venv_kokoro/) — torch CPU, sans conflit CUDA.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
                "voice": ("STRING", {
                    "default": "af_heart",
                    "tooltip": _KOKORO_VOICE_TOOLTIP,
                }),
            },
            "optional": {
                "speed": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 2.0, "step": 0.1,
                    "tooltip": (
                        "Vitesse de parole. "
                        "1.0 = normale. "
                        "1.2–1.4 = dynamique, réduit le côté robotique (recommandé pour ff_siwis FR). "
                        "1.5+ = très rapide, peut affecter l'intelligibilité."
                    ),
                }),
            },
        }

    RETURN_TYPES  = ("AUDIO",)
    RETURN_NAMES  = ("audio",)
    FUNCTION      = "synthesize"
    CATEGORY      = "pipeline/tts"

    def synthesize(self, text: str, voice: str = "af_heart", speed: float = 1.0):
        if not text.strip():
            raise ValueError("[Kokoro] Texte vide.")
        if not VENV_KOKORO.exists():
            raise FileNotFoundError(
                f"[Kokoro] .venv_kokoro introuvable : {VENV_KOKORO}\n"
                "Créer via : python3.10 -m venv .venv_kokoro && "
                "source .venv_kokoro/bin/activate && pip install numpy soundfile 'kokoro>=0.9.2'"
            )
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_KOKORO), str(TTS_KOKORO_RAW),
               "--text", text, "--voice", voice,
               "--speed", str(speed), "--output", tmp.name]
        try:
            return _subprocess_tts(cmd, tmp.name, "Kokoro")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 6. Voxtral TTS 4B — clonage/adaptation vocale multilingue (subprocess)
# ══════════════════════════════════════════════════════════════════════════════

_VOXTRAL_VOICES = (
    "Voix prédéfinies Voxtral (20) : casual_male, casual_female, "
    "professional_male, professional_female, etc.\n"
    "Ou chemin vers un WAV de référence (10s recommandé) pour adaptation vocale.\n"
    "9 langues : fr, en, es, de, it, pt, nl, ar, hi."
)


class PipelineTTSVoxtralNode:
    """Synthèse vocale via Voxtral TTS 4B (Mistral).

    Clonage/adaptation vocale multilingue (9 langues dont FR).
    Voix prédéfinies ou adaptation depuis un audio de référence.
    Subprocess isolé (.venv_voxtral/) — nécessite vllm.
    Licence CC BY-NC 4.0 (non-commercial uniquement).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte à synthétiser…",
                }),
            },
            "optional": {
                "voice": ("STRING", {
                    "default": "casual_male",
                    "tooltip": _VOXTRAL_VOICES,
                }),
                "language": ("STRING", {
                    "default": "fr",
                    "tooltip": "Code langue : fr, en, es, de, it, pt, nl, ar, hi.",
                }),
                "ref_audio": ("STRING", {
                    "default": "",
                    "placeholder": "Chemin WAV référence (optionnel, 10s recommandé)",
                    "tooltip": "Audio de référence pour adaptation vocale. Laissez vide pour utiliser la voix prédéfinie.",
                }),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "synthesize"
    CATEGORY = "pipeline/tts"

    def synthesize(self, text: str, voice: str = "casual_male",
                   language: str = "fr", ref_audio: str = ""):
        if not text.strip():
            raise ValueError("[Voxtral] Texte vide.")
        if not VENV_VOXTRAL.exists():
            raise FileNotFoundError(
                f"[Voxtral] .venv_voxtral introuvable : {VENV_VOXTRAL}\n"
                "Créer via : python3.10 -m venv .venv_voxtral && "
                "source .venv_voxtral/bin/activate && pip install vllm soundfile numpy"
            )
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        cmd = [str(VENV_VOXTRAL), str(TTS_VOXTRAL_RAW),
               "--text", text, "--voice", voice,
               "--language", language, "--output", tmp.name]
        if ref_audio and Path(ref_audio).exists():
            cmd += ["--ref-audio", ref_audio]
        try:
            return _subprocess_tts(cmd, tmp.name, "Voxtral")
        finally:
            try: os.unlink(tmp.name)
            except OSError: pass


# ══════════════════════════════════════════════════════════════════════════════
# 7. Dialogue multi-locuteurs — assemblage de voix
# ══════════════════════════════════════════════════════════════════════════════

_DIALOGUE_EXAMPLE = """{
  "speakers": {
    "A": {"name": "Journaliste", "backend": "qwen3", "preset": "reporter_sharp", "seed": 46},
    "B": {"name": "Expert", "backend": "qwen3", "preset": "reporter_sobre", "seed": 42}
  },
  "lines": [
    {"speaker": "A", "text": "Bonjour et bienvenue dans notre émission."},
    {"speaker": "B", "text": "Merci de m'accueillir."},
    {"speaker": "A", "text": "Que pensez-vous de cette nouvelle technologie ?"},
    {"speaker": "B", "text": "C'est fascinant, laissez-moi vous expliquer."}
  ]
}"""

_DIALOGUE_TOOLTIP = (
    "JSON du dialogue. Format :\n"
    "- speakers : dict de locuteurs avec backend TTS et config voix\n"
    "  Backends : qwen3 (preset+seed), voxtral (voice/ref_audio), xtts2 (reference_voice)\n"
    "- lines : liste de répliques [{speaker, text}]\n"
    "Générable par un LLM (ex: Ollama, GPT)."
)


class PipelineTTSDialogueNode:
    """Génère une conversation multi-locuteurs.

    Chaque personnage a sa propre voix (backend + config TTS).
    Les répliques sont générées séquentiellement puis assemblées
    avec des pauses naturelles entre chaque échange.

    Format JSON compatible LLM (générable par Ollama, GPT, etc.).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "dialogue_json": ("STRING", {
                    "multiline": True,
                    "default": _DIALOGUE_EXAMPLE,
                    "tooltip": _DIALOGUE_TOOLTIP,
                }),
            },
            "optional": {
                "pause_ms": ("INT", {
                    "default": 500, "min": 0, "max": 3000, "step": 50,
                    "tooltip": "Silence entre les répliques (millisecondes). 500ms = naturel.",
                }),
                "language": ("STRING", {
                    "default": "French",
                    "tooltip": "Langue par défaut (pour Qwen3). Écrasé si spécifié dans le speaker.",
                }),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "synthesize"
    CATEGORY = "pipeline/tts"

    def synthesize(self, dialogue_json: str, pause_ms: int = 500,
                   language: str = "French"):
        import json as _json
        import numpy as np

        try:
            dialogue = _json.loads(dialogue_json)
        except _json.JSONDecodeError as e:
            raise ValueError(f"[Dialogue] JSON invalide : {e}")

        speakers = dialogue.get("speakers", {})
        lines = dialogue.get("lines", [])
        if not lines:
            raise ValueError("[Dialogue] Aucune réplique dans le dialogue.")

        print(f"[dialogue] {len(speakers)} locuteurs, {len(lines)} répliques, pause={pause_ms}ms")

        # Generate each line with its speaker's voice
        audio_parts = []
        sr = 24000  # Will be updated from first TTS output

        for i, line in enumerate(lines):
            speaker_id = line.get("speaker", "A")
            text = line.get("text", "").strip()
            if not text:
                continue

            speaker = speakers.get(speaker_id, {})
            backend = speaker.get("backend", "qwen3")
            name = speaker.get("name", speaker_id)

            print(f"  [{i+1}/{len(lines)}] {name}: '{text[:50]}{'…' if len(text) > 50 else ''}'")

            # Build TTS command based on backend
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            tmp.close()

            try:
                if backend == "qwen3":
                    preset = speaker.get("preset", "reporter_sharp")
                    seed = speaker.get("seed", -1)
                    cmd = [str(VENV_QWEN), str(TTS_QWEN_RAW),
                           "--text", text, "--instruct", "",
                           "--language", speaker.get("language", language),
                           "--output", tmp.name,
                           "--seed", str(seed)]
                    # If preset is specified, the node handles instruct override
                    if preset != "custom":
                        # _QWEN3_PRESET_REPORTERS is defined in this same module
                        if preset in _QWEN3_PRESET_REPORTERS:
                            instruct, temp, rep = _QWEN3_PRESET_REPORTERS[preset]
                            cmd = [str(VENV_QWEN), str(TTS_QWEN_RAW),
                                   "--text", text, "--instruct", instruct,
                                   "--language", speaker.get("language", language),
                                   "--output", tmp.name,
                                   "--temperature", str(temp),
                                   "--repetition-penalty", str(rep),
                                   "--seed", str(seed)]

                elif backend == "voxtral":
                    voice = speaker.get("voice", "casual_male")
                    ref = speaker.get("voice_ref", speaker.get("ref_audio", ""))
                    cmd = [str(VENV_VOXTRAL), str(TTS_VOXTRAL_RAW),
                           "--text", text, "--voice", voice,
                           "--language", speaker.get("language", "fr"),
                           "--output", tmp.name]
                    if ref and Path(ref).exists():
                        cmd += ["--ref-audio", ref]

                elif backend == "xtts2":
                    ref = speaker.get("voice_ref", speaker.get("reference_voice", str(DEFAULT_REF)))
                    # XTTS2 is in-process, call directly
                    tts = _get_xtts()
                    ref_trimmed = _trim_reference(ref)
                    wav_list = tts.tts(text=text, speaker_wav=ref_trimmed,
                                       language=speaker.get("language", "fr"),
                                       split_sentences=False)
                    import numpy as _np
                    wav_np = _np.array(wav_list, dtype=_np.float32)
                    import soundfile as _sf
                    _sf.write(tmp.name, wav_np, 22050)
                    cmd = None  # Already generated

                elif backend == "kokoro":
                    voice = speaker.get("voice", "af_heart")
                    speed = speaker.get("speed", 1.0)
                    cmd = [str(VENV_KOKORO), str(TTS_KOKORO_RAW),
                           "--text", text, "--voice", voice,
                           "--speed", str(speed), "--output", tmp.name]

                else:
                    raise ValueError(f"[Dialogue] Backend inconnu : {backend}")

                # Run subprocess if needed
                if cmd is not None:
                    result = _subprocess_tts(cmd, tmp.name, f"Dialogue-{name}")
                    # Extract waveform from result
                    waveform = result[0]["waveform"]
                    sr = result[0]["sample_rate"]
                    wav_np = waveform.squeeze().numpy()
                else:
                    import soundfile as _sf
                    wav_np, sr = _sf.read(tmp.name, dtype="float32")

                audio_parts.append(wav_np)

                # Add pause between lines
                if pause_ms > 0 and i < len(lines) - 1:
                    silence = np.zeros(int(sr * pause_ms / 1000), dtype=np.float32)
                    audio_parts.append(silence)

            finally:
                try: os.unlink(tmp.name)
                except OSError: pass

        if not audio_parts:
            raise RuntimeError("[Dialogue] Aucun audio généré.")

        # Concatenate all parts
        combined = np.concatenate(audio_parts)
        waveform = torch.from_numpy(combined).unsqueeze(0).unsqueeze(0)
        duration = len(combined) / sr
        print(f"[dialogue] Assemblé : {duration:.1f}s, {len(lines)} répliques @ {sr}Hz")

        return ({"waveform": waveform, "sample_rate": sr},)

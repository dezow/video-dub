"""
comfyui-pipeline/nodes_tts.py
──────────────────────────────
Noeud ComfyUI : Pipeline TTS
Genere de l'audio depuis un texte libre + voix de reference.

F5-TTS : in-process (singleton, charge 1 seule fois).
Chatterbox : subprocess isolation (.venv/) — incompatible torch 2.11.
"""
import os
import subprocess
import tempfile
from pathlib import Path

import soundfile as sf
import torch

ROOT = Path(__file__).resolve().parent.parent.parent.parent
HF_CACHE = ROOT / "workspace" / ".cache" / "huggingface"
os.environ.setdefault("HF_HOME", str(HF_CACHE))

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
DEFAULT_REF = ROOT / "workspace" / "input" / "voices" / "ref_voice_ouf.wav"

# Chatterbox subprocess paths
VENV_PYTHON = ROOT / ".venv" / "bin" / "python"
TTS_RAW = ROOT / "04_tts" / "tts_raw.py"

# F5-TTS singleton
_f5_model = None
_f5_loaded_name = None


def _get_f5(model_name: str = "F5TTS_v1_Base"):
    global _f5_model, _f5_loaded_name
    if _f5_model is None or _f5_loaded_name != model_name:
        from f5_tts.api import F5TTS
        print(f"[tts] Chargement F5-TTS ({model_name}) sur {DEVICE}...")
        _f5_model = F5TTS(
            model=model_name,
            device=DEVICE,
            hf_cache_dir=str(HF_CACHE),
        )
        _f5_loaded_name = model_name
        print("[tts] F5-TTS charge.")
    return _f5_model


def _split_text(text: str, max_chars: int = 200) -> list:
    """Split text into chunks at sentence boundaries."""
    import re
    text = text.strip()
    if not text or len(text) <= max_chars:
        return [text] if text else []

    # Split at sentence boundaries
    sentences = re.split(r'(?<=[.!?;])\s+', text)
    chunks = []
    current = ""
    for sent in sentences:
        candidate = (current + " " + sent).strip() if current else sent
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current)
            # If single sentence is too long, split at commas
            while len(sent) > max_chars:
                comma_pos = sent.rfind(',', 0, max_chars)
                if comma_pos > 0:
                    chunks.append(sent[:comma_pos + 1].strip())
                    sent = sent[comma_pos + 1:].strip()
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
    data, sr_rate = sf.read(wav_path)
    trimmed = data[:int(sr_rate * max_seconds)]
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, trimmed, sr_rate)
    print(f"[tts] Reference tronquee : {info.duration:.1f}s -> {max_seconds}s")
    return tmp.name


class PipelineTTSNode:
    """Synthese vocale clonee via F5-TTS (in-process) ou Chatterbox (subprocess)."""

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Texte a synthetiser...",
                }),
                "backend": (["f5", "chatterbox"],),
            },
            "optional": {
                "reference_voice": ("STRING", {
                    "default": str(DEFAULT_REF),
                    "placeholder": "Chemin vers le WAV de reference",
                }),
                "exaggeration": ("FLOAT", {
                    "default": 0.5, "min": 0.3, "max": 0.7, "step": 0.05,
                    "tooltip": "Chatterbox — expressivite (0.3=neutre, 0.7=tres expressif)",
                }),
                "cfg_weight": ("FLOAT", {
                    "default": 0.5, "min": 0.4, "max": 0.7, "step": 0.05,
                    "tooltip": "Chatterbox — guidance (0.4=creatif, 0.7=strict)",
                }),
                "f5_steps": ("INT", {
                    "default": 32, "min": 8, "max": 64, "step": 4,
                    "tooltip": "F5-TTS — pas de diffusion (plus = qualite, moins = vitesse)",
                }),
                "f5_speed": ("FLOAT", {
                    "default": 1.0, "min": 0.5, "max": 2.0, "step": 0.1,
                    "tooltip": "F5-TTS — vitesse de parole (1.0 = normale)",
                }),
                "f5_ref_text": ("STRING", {
                    "default": "",
                    "placeholder": "Transcription du WAV de reference (vide = auto)",
                    "tooltip": "F5-TTS — transcription de la voix de reference. Vide = ASR automatique.",
                }),
                "language": ("STRING", {
                    "default": "fr",
                    "tooltip": "Langue ISO 639-1. Brancher Pipeline Lang Detect pour detection auto.",
                }),
                "f5_model": (["F5TTS_v1_Base", "E2TTS_Base"], {
                    "default": "F5TTS_v1_Base",
                    "tooltip": "F5-TTS — variante du modele.",
                }),
                "max_chars_per_chunk": ("INT", {
                    "default": 200, "min": 50, "max": 500, "step": 10,
                    "tooltip": "Anti-hallucination : longueur max par chunk (F5 et Chatterbox). Reduire si artefacts.",
                }),
            },
        }

    RETURN_TYPES = ("AUDIO",)
    RETURN_NAMES = ("audio",)
    FUNCTION = "synthesize"
    CATEGORY = "pipeline/tts"

    def synthesize(
        self,
        text: str,
        backend: str,
        reference_voice: str = "",
        exaggeration: float = 0.5,
        cfg_weight: float = 0.5,
        f5_steps: int = 32,
        f5_speed: float = 1.0,
        f5_ref_text: str = "",
        language: str = "fr",
        f5_model: str = "F5TTS_v1_Base",
        max_chars_per_chunk: int = 200,
    ):
        ref = reference_voice.strip() if reference_voice.strip() else str(DEFAULT_REF)

        if not Path(ref).exists():
            raise FileNotFoundError(f"[Pipeline TTS] Voix de reference introuvable : {ref}")
        if not text.strip():
            raise ValueError("[Pipeline TTS] Le texte est vide.")

        if backend == "f5":
            return self._synthesize_f5(text, ref, f5_model, f5_steps, f5_speed, f5_ref_text, max_chars_per_chunk)
        elif backend == "chatterbox":
            return self._synthesize_chatterbox(text, ref, exaggeration, cfg_weight, language, f5_model, max_chars_per_chunk)
        else:
            raise ValueError(f"[Pipeline TTS] Backend inconnu : {backend}")

    def _synthesize_f5(self, text, ref, model_name, nfe_step, speed, ref_text, max_chars=200):
        """F5-TTS in-process — modele charge comme singleton."""
        import re
        model = _get_f5(model_name)
        ref = _trim_reference(ref)

        # Split long text into sentences to avoid tensor size mismatch
        chunks = _split_text(text, max_chars=max_chars)
        print(f"[tts] F5-TTS in-process: {len(chunks)} chunk(s), '{text[:60]}...' " if len(text) > 60 else f"[tts] F5-TTS in-process: {len(chunks)} chunk(s), '{text}'")

        parts = []
        sr = 24000
        for i, chunk in enumerate(chunks):
            try:
                wav, out_sr, _ = model.infer(
                    ref_file=ref,
                    ref_text=ref_text,
                    gen_text=chunk,
                    nfe_step=nfe_step,
                    speed=speed,
                    show_info=lambda x: None,
                )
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
            raise RuntimeError("[Pipeline TTS] F5-TTS: aucun audio genere.")

        combined = torch.cat(parts, dim=-1)
        if combined.dim() == 2:
            combined = combined.unsqueeze(0)

        print(f"[tts] F5-TTS: {combined.shape[-1] / sr:.1f}s @ {sr}Hz")
        return ({"waveform": combined, "sample_rate": sr},)

    def _synthesize_chatterbox(self, text, ref, exaggeration, cfg_weight, language, f5_model, max_chars=200):
        """Chatterbox via subprocess (.venv/) — isolation torch 2.6."""
        if not VENV_PYTHON.exists():
            raise FileNotFoundError(
                f"[Pipeline TTS] .venv introuvable : {VENV_PYTHON}\n"
                "Chatterbox necessite .venv/ (torch 2.6). Installer via install_chatterbox.sh"
            )

        tmp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp_wav.close()

        cmd = [
            str(VENV_PYTHON), str(TTS_RAW),
            "--text", text,
            "--reference", ref,
            "--output", tmp_wav.name,
            "--backend", "chatterbox",
            "--exaggeration", str(exaggeration),
            "--cfg-weight", str(cfg_weight),
            "--language", language,
            "--max-chars", str(max_chars),
        ]

        try:
            result = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))

            if result.returncode != 0:
                raise RuntimeError(
                    f"[Pipeline TTS] Chatterbox subprocess echoue (code {result.returncode}):\n"
                    f"{result.stderr[-2000:]}"
                )

            sr = 24000
            for line in result.stdout.splitlines():
                if line.startswith("SAMPLE_RATE="):
                    sr = int(line.split("=", 1)[1])
                    break

            data, file_sr = sf.read(tmp_wav.name, dtype="float32", always_2d=True)
            waveform = torch.from_numpy(data.T).unsqueeze(0)

            print(f"[tts] Chatterbox subprocess: {waveform.shape[-1] / file_sr:.1f}s @ {file_sr}Hz")
            return ({"waveform": waveform, "sample_rate": file_sr},)

        finally:
            try:
                os.unlink(tmp_wav.name)
            except OSError:
                pass

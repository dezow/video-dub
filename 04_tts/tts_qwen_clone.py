"""
04_tts/tts_qwen_clone.py
─────────────────────────
Subprocess Qwen3 TTS CustomVoice : texte + audio de référence → WAV cloné.

Utilise le modèle Qwen3-TTS-12Hz-1.7B-CustomVoice (voice cloning).
Le modèle est chargé depuis .venv_qwen_tts/ (transformers==4.57.3 strict).

Usage :
  python 04_tts/tts_qwen_clone.py \
    --text "Bonsoir, voici les nouvelles." \
    --ref-audio /path/to/reference_voice.wav \
    --language French \
    --device cuda:1 \
    --output /tmp/out.wav

Sortie stdout :
  SAMPLE_RATE=<sr>
"""

import argparse
import os
import re
import sys
import warnings
from pathlib import Path

# Device pinning (depuis 2026-05-10) — accept "cpu" or "cuda:N" (0-9). The
# previous mechanism (CUDA_VISIBLE_DEVICES env var) was unreliable because
# the env didn't always propagate to the transformers grandchild process,
# silently mis-selecting GPU 0 even when GPU 1 was intended. An explicit
# CLI flag cannot be lost in transit.
_DEVICE_RE = re.compile(r"^(cpu|cuda:[0-9])$")


def _validate_device(value: str) -> str:
    """argparse type-checker for ``--device``. Accept ``cpu`` or ``cuda:N``."""
    v = value.strip().lower()
    if not _DEVICE_RE.match(v):
        raise argparse.ArgumentTypeError(
            f"invalid --device {value!r} : expected 'cpu' or 'cuda:N' "
            "(N in 0-9)"
        )
    return v

warnings.filterwarnings("ignore")
os.environ["TOKENIZERS_PARALLELISM"] = "false"

REPO_ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault(
    "HF_HOME",
    str(REPO_ROOT / "workspace" / ".cache" / "huggingface"),
)

import soundfile as sf
import torch


def main():
    """Clone a voice from a reference WAV and synthesize text using Qwen3 TTS.

    Two modes:
      - X-vector (default): uses voice embedding from ref audio, no transcription needed.
      - ICL (if --ref-text provided): uses in-context learning for better quality.

    Loads Qwen3-TTS-12Hz-1.7B-Base model. Output is WAV at 24kHz.
    Model runs in .venv_qwen_tts with bfloat16 on CUDA (4-6 GB VRAM).

    IMPORTANT: max_tokens must be >= audio_duration_seconds * 12 (codec rate).
    Default 4096 tokens ≈ 341s max audio. Insufficient tokens cause hallucination.
    """
    parser = argparse.ArgumentParser(
        description="Qwen3 TTS CustomVoice — voice cloning (subprocess)"
    )
    parser.add_argument("--text", required=True, help="Texte à synthétiser")
    parser.add_argument("--ref-audio", required=True, help="Chemin WAV de la voix de référence")
    parser.add_argument(
        "--ref-text",
        default="",
        help="Transcription du WAV de référence (optionnel, améliore la qualité)",
    )
    parser.add_argument("--language", default="French", help="Langue du texte (French, English, …)")
    parser.add_argument("--output", required=True, help="Chemin WAV de sortie")
    parser.add_argument("--temperature", type=float, default=0.9)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--repetition-penalty", type=float, default=1.05)
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=4096,
        help="Tokens max (12Hz: 4096 ≈ 341s audio. 2048 trop bas pour textes >2min)",
    )
    parser.add_argument("--seed", type=int, default=-1)
    parser.add_argument(
        "--device",
        type=_validate_device,
        default="cuda:0",
        help="PyTorch device for model load. 'cuda:N' (N in 0-9) or 'cpu'. "
             "Default cuda:0 = backward-compatible single-GPU. On dual-GPU "
             "setups, pass cuda:1 to pin Qwen3 TTS off the workhorse GPU "
             "(see shared.gpu_config.device_for('tts')).",
    )
    args = parser.parse_args()

    if not args.text.strip():
        print("[tts-qwen-clone] ERREUR : texte vide.", file=sys.stderr)
        sys.exit(1)

    ref_audio = Path(args.ref_audio)
    if not ref_audio.exists():
        print(f"[tts-qwen-clone] ERREUR : ref audio introuvable : {ref_audio}", file=sys.stderr)
        sys.exit(1)

    print(f"[tts-qwen-clone] lang={args.language}, text={len(args.text)} chars", flush=True)
    print(f"[tts-qwen-clone] ref: {ref_audio.name}", flush=True)

    # Resolve target device : honour --device unless CUDA is unavailable
    # (in which case fall back to CPU even if cuda:N was requested, with
    # a clear log line so the user knows their pin was ignored).
    if args.device.startswith("cuda:") and not torch.cuda.is_available():
        print(
            f"[tts-qwen-clone] WARN : --device {args.device} requested but "
            "CUDA unavailable, falling back to cpu",
            file=sys.stderr, flush=True,
        )
        device = "cpu"
    else:
        device = args.device
    print(f"[tts-qwen-clone] device: {device}", flush=True)

    from qwen_tts import Qwen3TTSModel

    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-Base",
        device_map=device,
        dtype=torch.bfloat16,
    )

    if args.seed >= 0:
        torch.manual_seed(args.seed)
        torch.cuda.manual_seed_all(args.seed)

    # x_vector_only_mode=True: simpler, no ref_text needed
    # x_vector_only_mode=False (ICL): better quality but needs ref_text transcription
    use_icl = bool(args.ref_text.strip())

    kwargs = dict(
        text=args.text,
        language=args.language,
        ref_audio=str(ref_audio),
        x_vector_only_mode=not use_icl,
        temperature=args.temperature,
        top_p=args.top_p,
        repetition_penalty=args.repetition_penalty,
        max_new_tokens=args.max_tokens,
    )
    if use_icl:
        kwargs["ref_text"] = args.ref_text
        print("[tts-qwen-clone] ICL mode (ref_text provided)", flush=True)
    else:
        print("[tts-qwen-clone] X-vector mode (no ref_text)", flush=True)

    wavs, sr = model.generate_voice_clone(**kwargs)

    if not wavs or len(wavs[0]) == 0:
        print("[tts-qwen-clone] ERREUR : aucun audio généré.", file=sys.stderr)
        sys.exit(1)

    sf.write(args.output, wavs[0], sr)
    dur = len(wavs[0]) / sr
    print(f"[tts-qwen-clone] ✅  {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
    print(f"SAMPLE_RATE={sr}", flush=True)

    import gc

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()

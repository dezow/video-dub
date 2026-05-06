"""
04_tts/tts_qwen_raw.py
───────────────────────
Subprocess Qwen3 TTS VoiceDesign : texte + description voix → WAV.

Utilisé par le nœud ComfyUI PipelineTTS (backend=qwen3).
Le modèle est chargé depuis .venv_qwen_tts/ (transformers==4.57.3 strict).

Usage :
  python 04_tts/tts_qwen_raw.py \
    --text "Bonsoir, voici les nouvelles." \
    --instruct "A professional male French news anchor, clear and authoritative." \
    --language French \
    --output /tmp/out.wav \
    [--temperature 0.9] [--top-p 1.0] [--repetition-penalty 1.05] [--max-tokens 2048]

Sortie stdout :
  SAMPLE_RATE=<sr>
"""

import argparse
import os
import sys
import warnings
from pathlib import Path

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
    """Generate speech from text using Qwen3 VoiceDesign (text description → voice).

    Loads Qwen3-TTS-12Hz-1.7B-VoiceDesign model, generates audio from text + voice
    description prompt. Supports deterministic output via seed. Output is WAV.
    Model runs in .venv_qwen_tts with bfloat16 on CUDA (4-6 GB VRAM).
    """
    parser = argparse.ArgumentParser(description="Qwen3 TTS VoiceDesign (subprocess)")
    parser.add_argument("--text", required=True, help="Texte à synthétiser")
    parser.add_argument("--instruct", required=True, help="Description de la voix en anglais")
    parser.add_argument(
        "--language", default="French", help="Langue du texte (French, English, Spanish…)"
    )
    parser.add_argument("--output", required=True, help="Chemin WAV de sortie")
    parser.add_argument(
        "--temperature", type=float, default=0.9, help="Créativité / variation (0.1–2.0)"
    )
    parser.add_argument("--top-p", type=float, default=1.0, help="Nucleus sampling (0.1–1.0)")
    parser.add_argument(
        "--repetition-penalty", type=float, default=1.05, help="Pénalité répétition (0.9–1.5)"
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=4096,
        help="Tokens max générés (12Hz: 4096 tokens ≈ 341s audio)",
    )
    parser.add_argument(
        "--seed", type=int, default=-1, help="Seed pour reproductibilité (-1=aléatoire)"
    )
    args = parser.parse_args()

    if not args.text.strip():
        print("[tts-qwen] ERREUR : texte vide.", file=sys.stderr)
        sys.exit(1)
    if not args.instruct.strip():
        print("[tts-qwen] ERREUR : instruct vide.", file=sys.stderr)
        sys.exit(1)

    print(
        f"[tts-qwen] lang={args.language}, temp={args.temperature}, text={len(args.text)} chars",
        flush=True,
    )
    print(
        f"[tts-qwen] instruct: {args.instruct[:80]}{'…' if len(args.instruct) > 80 else ''}",
        flush=True,
    )

    from qwen_tts import Qwen3TTSModel

    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign",
        device_map="cuda:0" if torch.cuda.is_available() else "cpu",
        dtype=torch.bfloat16,
    )

    # Seed pour reproductibilité (même seed + même prompt = même voix)
    if args.seed >= 0:
        torch.manual_seed(args.seed)
        torch.cuda.manual_seed_all(args.seed)
        print(f"[tts-qwen] seed={args.seed} (déterministe)", flush=True)

    wavs, sr = model.generate_voice_design(
        text=args.text,
        instruct=args.instruct,
        language=args.language,
        temperature=args.temperature,
        top_p=args.top_p,
        repetition_penalty=args.repetition_penalty,
        max_new_tokens=args.max_tokens,
    )

    if not wavs or len(wavs[0]) == 0:
        print("[tts-qwen] ERREUR : aucun audio généré.", file=sys.stderr)
        sys.exit(1)

    sf.write(args.output, wavs[0], sr)
    dur = len(wavs[0]) / sr
    print(f"[tts-qwen] ✅  {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
    print(f"SAMPLE_RATE={sr}", flush=True)

    import gc

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()

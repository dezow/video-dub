"""
04_tts/tts_qwen_customvoice.py
───────────────────────────────
Subprocess Qwen3 TTS CustomVoice : texte + speaker prédéfini + instruct → WAV.

Utilise le modèle Qwen3-TTS-12Hz-1.7B-CustomVoice.
9 speakers built-in pilotables par instruction textuelle.
Le modèle est chargé depuis .venv_qwen_tts/ (transformers==4.57.3 strict).

Speakers disponibles :
  - vivian   : Bright, slightly edgy young female (Chinese native)
  - serena   : Warm, gentle young female (Chinese native)
  - uncle_fu : Seasoned male, low mellow timbre (Chinese native)
  - dylan    : Youthful Beijing male, clear natural (Chinese/Beijing)
  - eric     : Lively Chengdu male, slightly husky (Chinese/Sichuan)
  - ryan     : Dynamic male, strong rhythmic drive (English native)
  - aiden    : Sunny American male, clear midrange (English native)
  - ono_anna : Playful Japanese female, light nimble (Japanese native)
  - sohee    : Warm Korean female, rich emotion (Korean native)

Chaque speaker peut parler N'IMPORTE quelle langue supportée (FR, EN, DE, ES, etc.).
L'instruct pilote le style, l'émotion, le rythme.

Usage :
  python 04_tts/tts_qwen_customvoice.py \\
    --text "Bonsoir, voici les nouvelles." \\
    --speaker ryan \\
    --instruct "Speak French with a warm confident tone, like a news anchor." \\
    --language French \\
    --output /tmp/out.wav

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

VALID_SPEAKERS = [
    "aiden",
    "dylan",
    "eric",
    "ono_anna",
    "ryan",
    "serena",
    "sohee",
    "uncle_fu",
    "vivian",
]


def main():
    parser = argparse.ArgumentParser(
        description="Qwen3 TTS CustomVoice — 9 speakers prédéfinis + instruct (subprocess)"
    )
    parser.add_argument("--text", required=True, help="Texte à synthétiser")
    parser.add_argument(
        "--speaker",
        required=True,
        choices=VALID_SPEAKERS,
        help="Speaker prédéfini (voir --help pour la liste)",
    )
    parser.add_argument(
        "--instruct", default="", help="Instruction de style (émotion, ton, rythme). Optionnel."
    )
    parser.add_argument(
        "--language",
        default="French",
        help="Langue du texte (French, English, Chinese, Auto, etc.)",
    )
    parser.add_argument("--output", required=True, help="Chemin WAV de sortie")
    parser.add_argument("--temperature", type=float, default=0.9)
    parser.add_argument("--top-p", type=float, default=1.0)
    parser.add_argument("--repetition-penalty", type=float, default=1.05)
    parser.add_argument("--max-tokens", type=int, default=2048)
    parser.add_argument("--seed", type=int, default=-1)
    args = parser.parse_args()

    if not args.text.strip():
        print("[tts-qwen-custom] ERREUR : texte vide.", file=sys.stderr)
        sys.exit(1)

    print(
        f"[tts-qwen-custom] speaker={args.speaker}, lang={args.language}, "
        f"text={len(args.text)} chars",
        flush=True,
    )
    if args.instruct:
        print(f"[tts-qwen-custom] instruct: {args.instruct[:80]}", flush=True)

    from qwen_tts import Qwen3TTSModel

    model = Qwen3TTSModel.from_pretrained(
        "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice",
        device_map="cuda:0" if torch.cuda.is_available() else "cpu",
        dtype=torch.bfloat16,
    )

    if args.seed >= 0:
        torch.manual_seed(args.seed)
        torch.cuda.manual_seed_all(args.seed)
        print(f"[tts-qwen-custom] seed={args.seed}", flush=True)

    kwargs = dict(
        text=args.text,
        speaker=args.speaker,
        language=args.language,
        temperature=args.temperature,
        top_p=args.top_p,
        repetition_penalty=args.repetition_penalty,
        max_new_tokens=args.max_tokens,
    )
    if args.instruct.strip():
        kwargs["instruct"] = args.instruct

    wavs, sr = model.generate_custom_voice(**kwargs)

    if not wavs or len(wavs[0]) == 0:
        print("[tts-qwen-custom] ERREUR : aucun audio généré.", file=sys.stderr)
        sys.exit(1)

    sf.write(args.output, wavs[0], sr)
    dur = len(wavs[0]) / sr
    print(f"[tts-qwen-custom] ✅  {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
    print(f"SAMPLE_RATE={sr}", flush=True)

    import gc

    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()

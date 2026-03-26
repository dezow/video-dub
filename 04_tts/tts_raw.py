"""
04_tts/tts_raw.py
──────────────────
Synthèse TTS brute : texte → WAV, sans alignement temporel.

Utilisé comme sous-processus par les nœuds ComfyUI de la pipeline.
Contrairement à synthesize() (qui aligne l'audio sur des segments horodatés),
ce script prend un texte libre et retourne directement l'audio généré.

Usage :
  python 04_tts/tts_raw.py \\
    --text "Bonjour, je suis un test." \\
    --reference workspace/input/voices/ref_voice_ouf.wav \\
    --output /tmp/out.wav \\
    --backend f5 \\
    [--exaggeration 0.5] [--cfg-weight 0.5] \\
    [--f5-steps 32] [--f5-speed 1.0] [--f5-ref-text ""]

Sortie stdout :
  SAMPLE_RATE=<sr>   (lu par le processus parent pour construire le dict AUDIO)
"""
import argparse
import os
import sys
from pathlib import Path

# ── Chemins cache → SSD (avant tout import torch/HF) ─────────────────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.config import HF_HOME_DIR, TORCH_HOME_DIR
os.environ.setdefault("HF_HOME", str(HF_HOME_DIR))
os.environ.setdefault("TORCH_HOME", str(TORCH_HOME_DIR))

import torch
import torchaudio


def synthesize_f5(text: str, reference: str, output: str,
                  nfe_step: int, speed: float, ref_text: str,
                  f5_model: str = "F5TTS_v1_Base") -> int:
    from tts_f5 import _get_model, _trim_reference

    model = _get_model(f5_model)
    ref = _trim_reference(str(Path(reference).resolve()))

    wav, sr, _ = model.infer(
        ref_file=ref,
        ref_text=ref_text,
        gen_text=text,
        nfe_step=nfe_step,
        speed=speed,
        show_info=lambda x: None,
    )

    if not isinstance(wav, torch.Tensor):
        wav = torch.tensor(wav, dtype=torch.float32)
    if wav.dim() == 1:
        wav = wav.unsqueeze(0)
    wav = wav.cpu()

    torchaudio.save(output, wav, sr)
    return sr


def synthesize_chatterbox(text: str, reference: str, output: str,
                           exaggeration: float, cfg_weight: float,
                           max_chars: int = None) -> int:
    # Import from sibling module in same directory
    sys.path.insert(0, str(Path(__file__).parent))
    from tts import get_model, _split_text, _trim_reference, TTS_MAX_CHARS_PER_CHUNK

    model = get_model()
    ref = _trim_reference(str(Path(reference).resolve()))

    chunk_size = max_chars if max_chars is not None else TTS_MAX_CHARS_PER_CHUNK
    chunks = _split_text(text, chunk_size)
    parts = []
    for i, chunk in enumerate(chunks):
        print(f"[tts-raw] Chatterbox chunk {i+1}/{len(chunks)}: '{chunk[:60]}…'" if len(chunk) > 60 else f"[tts-raw] Chatterbox chunk {i+1}/{len(chunks)}: '{chunk}'")
        wav = model.generate(
            text=chunk,
            audio_prompt_path=ref,
            exaggeration=exaggeration,
            cfg_weight=cfg_weight,
        )
        if not isinstance(wav, torch.Tensor):
            wav = torch.tensor(wav, dtype=torch.float32)
        if wav.dim() == 1:
            wav = wav.unsqueeze(0)
        wav = wav.cpu()
        min_samples = int(model.sr * 0.05)
        if wav.shape[-1] >= min_samples:
            parts.append(wav)

    if not parts:
        raise RuntimeError("[tts-raw] Chatterbox: aucun audio généré.")

    combined = torch.cat(parts, dim=-1)
    torchaudio.save(output, combined, model.sr)
    return model.sr


def main():
    parser = argparse.ArgumentParser(description="TTS brut (sans alignement temporel)")
    parser.add_argument("--text",        required=True,  help="Texte à synthétiser")
    parser.add_argument("--reference",   required=True,  help="Chemin WAV de référence")
    parser.add_argument("--output",      required=True,  help="Chemin WAV de sortie")
    parser.add_argument("--backend",     default="f5",   choices=["f5", "chatterbox"])
    parser.add_argument("--exaggeration", type=float, default=0.5)
    parser.add_argument("--cfg-weight",   type=float, default=0.5)
    parser.add_argument("--f5-steps",     type=int,   default=32)
    parser.add_argument("--f5-speed",     type=float, default=1.0)
    parser.add_argument("--f5-ref-text",  type=str,   default="")
    parser.add_argument("--language",     type=str,   default="en",
                        help="Code ISO 639-1 de la langue (informatif)")
    parser.add_argument("--f5-model",     type=str,   default="F5TTS_v1_Base",
                        help="Variante du modèle F5-TTS")
    parser.add_argument("--max-chars",    type=int,   default=None,
                        help="Longueur max par chunk (anti-hallucination). Défaut = config TTS_MAX_CHARS_PER_CHUNK")
    args = parser.parse_args()

    if not Path(args.reference).exists():
        print(f"[tts-raw] ERREUR : fichier de référence introuvable : {args.reference}", file=sys.stderr)
        sys.exit(1)

    print(f"[tts-raw] Backend={args.backend}, lang={args.language}, texte={len(args.text)} chars")

    if args.backend == "f5":
        sr = synthesize_f5(
            text=args.text,
            reference=args.reference,
            output=args.output,
            nfe_step=args.f5_steps,
            speed=args.f5_speed,
            ref_text=args.f5_ref_text,
            f5_model=args.f5_model,
        )
    else:
        sr = synthesize_chatterbox(
            text=args.text,
            reference=args.reference,
            output=args.output,
            exaggeration=args.exaggeration,
            cfg_weight=args.cfg_weight,
            max_chars=args.max_chars,
        )

    print(f"[tts-raw] ✅  {args.output}")
    print(f"SAMPLE_RATE={sr}")

    import gc
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()

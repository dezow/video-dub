"""
04_tts/tts_kokoro_raw.py
─────────────────────────
Subprocess Kokoro-82M TTS : texte + voix prédéfinie → WAV.

Utilisé par le nœud ComfyUI PipelineTTS (backend=kokoro).

Voix disponibles par langue (préfixe = langue+genre) :
  FR     : ff_siwis
  EN-US♀ : af_heart  af_sky  af_bella  af_nova  af_sarah  af_river
            af_nicole af_jessica af_kore  af_alloy  af_aoede
  EN-US♂ : am_liam   am_echo  am_michael am_eric  am_fenrir
            am_adam   am_onyx  am_puck
  EN-GB♀ : bf_emma   bf_alice  bf_isabella  bf_lily
  EN-GB♂ : bm_daniel bm_lewis  bm_fable    bm_george
  ES     : ef_dora  em_alex  em_santa
  IT     : if_sara  im_nicola
  HI     : hf_alpha hf_beta  hm_omega  hm_psi
  JA     : jf_alpha jf_gongitsune jf_nezumi jf_tebukuro  jm_kumo
  ZH     : zf_xiaobei zf_xiaoni zf_xiaoxiao zf_xiaoyi
           zm_yunjian zm_yunxi zm_yunxia zm_yunyang
  PT     : pf_dora  pm_alex  pm_santa

Usage :
  python 04_tts/tts_kokoro_raw.py \
    --text "Hello, this is a test." \
    --voice am_liam \
    --speed 1.0 \
    --output /tmp/out.wav

Sortie stdout :
  SAMPLE_RATE=24000
"""

import argparse
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault(
    "HF_HOME",
    str(REPO_ROOT / "workspace" / ".cache" / "huggingface"),
)

import numpy as np
import soundfile as sf

# Mapping préfixe voix → lang_code KPipeline
_LANG_CODE = {
    "a": "a",  # American English
    "b": "b",  # British English
    "f": "f",  # French
    "e": "e",  # Spanish
    "i": "i",  # Italian
    "h": "h",  # Hindi
    "j": "j",  # Japanese
    "z": "z",  # Mandarin
    "p": "p",  # Portuguese
}


def voice_to_lang_code(voice_id: str) -> str:
    prefix = voice_id[0].lower() if voice_id else "a"
    return _LANG_CODE.get(prefix, "a")


def main():
    parser = argparse.ArgumentParser(description="Kokoro TTS (subprocess)")
    parser.add_argument("--text", required=True, help="Texte à synthétiser")
    parser.add_argument(
        "--voice", default="af_heart", help="ID voix Kokoro (ex: am_liam, ff_siwis)"
    )
    parser.add_argument("--speed", type=float, default=1.0, help="Vitesse de parole (0.5–2.0)")
    parser.add_argument("--output", required=True, help="Chemin WAV de sortie")
    args = parser.parse_args()

    if not args.text.strip():
        print("[tts-kokoro] ERREUR : texte vide.", file=sys.stderr)
        sys.exit(1)

    lang_code = voice_to_lang_code(args.voice)
    print(
        f"[tts-kokoro] voice={args.voice}, lang={lang_code}, speed={args.speed}, text={len(args.text)} chars",
        flush=True,
    )

    from kokoro import KPipeline

    pipeline = KPipeline(lang_code=lang_code)

    parts = []
    for gs, ps, audio in pipeline(args.text, voice=args.voice, speed=args.speed):
        if audio is not None and len(audio) > 0:
            parts.append(audio)

    if not parts:
        print("[tts-kokoro] ERREUR : aucun audio généré.", file=sys.stderr)
        sys.exit(1)

    combined = np.concatenate(parts)
    sr = 24000
    sf.write(args.output, combined, sr)
    dur = len(combined) / sr
    print(f"[tts-kokoro] ✅  {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
    print(f"SAMPLE_RATE={sr}", flush=True)


if __name__ == "__main__":
    main()

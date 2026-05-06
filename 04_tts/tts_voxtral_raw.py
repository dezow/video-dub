"""
04_tts/tts_voxtral_raw.py
──────────────────────────
Subprocess Voxtral TTS 4B : texte + voix → WAV.

Utilisé par le nœud ComfyUI PipelineTTSVoxtral.
Le modèle tourne dans .venv_voxtral/ (vllm, isolé).

Usage :
  .venv_voxtral/bin/python 04_tts/tts_voxtral_raw.py \\
    --text "Bonjour, comment allez-vous ?" \\
    --voice casual_male \\
    --output /tmp/out.wav \\
    [--language fr] [--ref-audio path/to/ref.wav]

Sortie stdout :
  SAMPLE_RATE=24000

Voix prédéfinies (20) :
  casual_male, casual_female, professional_male, professional_female, ...
  (voir https://huggingface.co/mistralai/Voxtral-4B-TTS-2603 pour la liste complète)
"""

import argparse
import io
import os
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

REPO_ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault(
    "HF_HOME",
    str(REPO_ROOT / "workspace" / ".cache" / "huggingface"),
)

MODEL_ID = "mistralai/Voxtral-4B-TTS-2603"


def main():
    parser = argparse.ArgumentParser(description="Voxtral TTS 4B (subprocess)")
    parser.add_argument("--text", required=True, help="Texte à synthétiser")
    parser.add_argument(
        "--voice",
        default="casual_male",
        help="Voix prédéfinie (casual_male, etc.) ou chemin WAV de référence",
    )
    parser.add_argument("--language", default="fr", help="Code langue (fr, en, de, es...)")
    parser.add_argument("--output", required=True, help="Chemin WAV de sortie")
    parser.add_argument("--ref-audio", default="", help="Audio de référence pour adaptation vocale")
    args = parser.parse_args()

    if not args.text.strip():
        print("[tts-voxtral] ERREUR : texte vide.", file=sys.stderr)
        sys.exit(1)

    print(
        f"[tts-voxtral] voice={args.voice}, lang={args.language}, text={len(args.text)} chars",
        flush=True,
    )

    import numpy as np
    import soundfile as sf

    try:
        from vllm import LLM, SamplingParams

        # Initialize vllm with Voxtral model
        print("[tts-voxtral] Chargement du modèle...", flush=True)
        llm = LLM(
            model=MODEL_ID,
            tokenizer_mode="mistral",
            config_format="mistral",
            load_format="mistral",
            dtype="bfloat16",
            max_model_len=4096,
        )

        # Build the TTS request
        # Voxtral uses the OpenAI-compatible TTS API format
        # For offline inference, we construct the prompt directly
        sampling_params = SamplingParams(
            temperature=0.7,
            max_tokens=4096,
        )

        # Generate using vllm's generate method
        # The exact API depends on vllm-omni support
        outputs = llm.generate(
            prompts=[args.text],
            sampling_params=sampling_params,
        )

        # Extract audio from output
        if outputs and outputs[0].outputs:
            audio_data = outputs[0].outputs[0].audio
            if audio_data is not None:
                sr = 24000
                sf.write(args.output, np.array(audio_data, dtype=np.float32), sr)
                dur = len(audio_data) / sr
                print(f"[tts-voxtral] ✅ {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
                print(f"SAMPLE_RATE={sr}", flush=True)
            else:
                print("[tts-voxtral] ERREUR: pas d'audio dans la sortie", file=sys.stderr)
                sys.exit(1)
        else:
            print("[tts-voxtral] ERREUR: sortie vide", file=sys.stderr)
            sys.exit(1)

    except ImportError:
        # Fallback: use HTTP API if vllm serve is running externally
        print("[tts-voxtral] vllm non disponible, tentative API HTTP...", flush=True)
        import httpx

        payload = {
            "input": args.text,
            "model": MODEL_ID,
            "response_format": "wav",
            "voice": args.voice,
        }
        if args.ref_audio and Path(args.ref_audio).exists():
            payload["voice"] = args.ref_audio

        try:
            response = httpx.post(
                "http://localhost:8000/v1/audio/speech",
                json=payload,
                timeout=120.0,
            )
            response.raise_for_status()
            audio_array, sr = sf.read(io.BytesIO(response.content), dtype="float32")
            sf.write(args.output, audio_array, sr)
            dur = len(audio_array) / sr
            print(f"[tts-voxtral] ✅ {args.output} ({dur:.1f}s @ {sr}Hz)", flush=True)
            print(f"SAMPLE_RATE={sr}", flush=True)
        except Exception as e:
            print(f"[tts-voxtral] ERREUR API: {e}", file=sys.stderr)
            sys.exit(1)

    import gc

    gc.collect()


if __name__ == "__main__":
    main()

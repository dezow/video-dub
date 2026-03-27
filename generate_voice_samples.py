#!/usr/bin/env python3
"""
generate_voice_samples.py
─────────────────────────
Génère des échantillons de voix Qwen3 avec différentes seeds et les enregistre
dans le registre workspace/voices/registry.json.

Usage :
  source .venv_comfyui/bin/activate

  # 10 seeds pour le preset reporter_sharp
  python generate_voice_samples.py --preset reporter_sharp --seeds 42-51

  # Seeds spécifiques avec preset custom
  python generate_voice_samples.py --seeds 100,200,300 --preset custom \
    --instruct "A deep, warm French news anchor..."

  # Tester plusieurs presets
  python generate_voice_samples.py --preset reporter_sharp --seeds 42-46
  python generate_voice_samples.py --preset reporter_bfm --seeds 42-46

Pré-requis : ComfyUI lancé (bash launch_comfyui.sh)
"""
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent
VOICES_DIR = ROOT / "workspace" / "voices"
SAMPLES_DIR = VOICES_DIR / "samples"
REGISTRY_PATH = VOICES_DIR / "registry.json"
COMFYUI_API = "http://127.0.0.1:8188"

DEFAULT_TEXT = (
    "Bonjour et bienvenue dans notre édition spéciale. "
    "Les dernières avancées en intelligence artificielle "
    "bouleversent le paysage technologique mondial."
)


def _load_registry() -> list:
    if REGISTRY_PATH.exists():
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return []


def _save_registry(entries: list):
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(
        json.dumps(entries, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def register_voice(seed: int, preset: str, instruct: str, temperature: float,
                    repetition_penalty: float, language: str,
                    sample_path: str, duration: float, notes: str = "") -> dict:
    """Ajoute une voix au registre et retourne l'entrée."""
    entries = _load_registry()
    voice_id = f"{preset}_s{seed}"

    # Update if exists, else append
    entry = {
        "id": voice_id,
        "seed": seed,
        "preset": preset,
        "instruct": instruct,
        "temperature": temperature,
        "repetition_penalty": repetition_penalty,
        "language": language,
        "created": datetime.now().isoformat(timespec="seconds"),
        "sample_path": sample_path,
        "duration": round(duration, 1),
        "notes": notes,
    }

    existing = next((i for i, e in enumerate(entries) if e["id"] == voice_id), None)
    if existing is not None:
        entries[existing] = entry
    else:
        entries.append(entry)

    _save_registry(entries)
    return entry


def generate_sample(text: str, preset: str, seed: int, instruct: str = "",
                    temperature: float = 1.0, repetition_penalty: float = 1.05,
                    language: str = "French") -> Path:
    """Génère un sample via ComfyUI Qwen3 et retourne le chemin du WAV."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    voice_id = f"{preset}_s{seed}"

    prompt = {
        "1": {
            "class_type": "PipelineTTSQwen3",
            "inputs": {
                "text": text,
                "voice_preset": preset,
                "language": language,
                "seed": seed,
            },
        },
        "2": {
            "class_type": "SaveAudio",
            "inputs": {"audio": ["1", 0], "filename_prefix": f"voice_{voice_id}"},
        },
    }
    # If custom preset, add instruct and params
    if preset == "custom" and instruct:
        prompt["1"]["inputs"]["instruct"] = instruct
        prompt["1"]["inputs"]["temperature"] = temperature
        prompt["1"]["inputs"]["repetition_penalty"] = repetition_penalty

    # Submit to ComfyUI
    resp = requests.post(f"{COMFYUI_API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"ComfyUI rejected: {json.dumps(data)[:500]}")

    prompt_id = data["prompt_id"]

    # Wait for completion
    for _ in range(60):
        time.sleep(2)
        hist = requests.get(f"{COMFYUI_API}/history/{prompt_id}").json()
        if prompt_id in hist:
            entry = hist[prompt_id]
            if entry.get("status", {}).get("completed"):
                break
            if entry.get("status", {}).get("status_str") == "error":
                raise RuntimeError("ComfyUI execution error")
    else:
        raise TimeoutError("Timeout waiting for ComfyUI")

    # Find output file
    out_dir = ROOT / "comfyui" / "output"
    candidates = sorted(out_dir.glob(f"voice_{voice_id}*"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
    if not candidates:
        raise FileNotFoundError(f"No output for voice_{voice_id}")

    # Convert to WAV and save in samples dir
    src = candidates[0]
    wav_path = SAMPLES_DIR / f"{voice_id}.wav"
    data_audio, sr = sf.read(str(src), dtype="float32")
    sf.write(str(wav_path), data_audio, sr)

    return wav_path


def parse_seeds(seeds_str: str) -> list[int]:
    """Parse '42-51' or '42,43,44' into list of ints."""
    seeds = []
    for part in seeds_str.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            seeds.extend(range(int(start), int(end) + 1))
        else:
            seeds.append(int(part))
    return seeds


# Preset instruct/params mapping (same as nodes_tts.py)
_PRESETS = {
    "reporter_sobre": ("A confident, professional French TV news anchor in his mid-30s. Authoritative but engaging, clear diction, measured urgency.", 0.95, 1.05),
    "reporter_bfm": ("French male news journalist, BFM TV style. Fast-paced, punchy delivery. Every word counts. Sharp consonants, dynamic rhythm.", 1.0, 1.05),
    "reporter_dynamique": ("A dynamic French journalist in his 30s. Voice projects confidence and passion for journalism. Slightly accelerated pace, varied intonation.", 1.0, 1.10),
    "reporter_sharp": ("French journalist, sharp and confident. Voice has natural urgency. Speaks like someone who has all the facts and knows exactly how to present them for maximum impact.", 1.05, 1.10),
}


def main():
    parser = argparse.ArgumentParser(description="Génération batch de voix Qwen3")
    parser.add_argument("--preset", default="reporter_sharp",
                        choices=list(_PRESETS.keys()) + ["custom"])
    parser.add_argument("--seeds", default="42-51", help="Seeds (ex: 42-51, ou 42,43,44)")
    parser.add_argument("--text", default=DEFAULT_TEXT)
    parser.add_argument("--instruct", default="", help="Instruct (pour preset=custom)")
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--repetition-penalty", type=float, default=1.05)
    parser.add_argument("--language", default="French")
    args = parser.parse_args()

    seeds = parse_seeds(args.seeds)
    instruct, temp, rep = _PRESETS.get(args.preset, (args.instruct, args.temperature, args.repetition_penalty))
    if args.preset == "custom":
        instruct = args.instruct
        temp = args.temperature
        rep = args.repetition_penalty

    print(f"Preset: {args.preset}")
    print(f"Seeds: {seeds}")
    print(f"Instruct: {instruct[:80]}...")
    print(f"Temp={temp}, Rep={rep}")
    print(f"{'='*60}")

    results = []
    for seed in seeds:
        voice_id = f"{args.preset}_s{seed}"
        print(f"\n[{voice_id}] Generating...", end=" ", flush=True)
        try:
            wav_path = generate_sample(
                text=args.text, preset=args.preset, seed=seed,
                instruct=instruct, temperature=temp,
                repetition_penalty=rep, language=args.language,
            )
            info = sf.info(str(wav_path))
            entry = register_voice(
                seed=seed, preset=args.preset, instruct=instruct,
                temperature=temp, repetition_penalty=rep,
                language=args.language, sample_path=str(wav_path),
                duration=info.duration,
            )
            print(f"OK ({info.duration:.1f}s) → {wav_path.name}")
            results.append(entry)
        except Exception as e:
            print(f"FAILED: {e}")

    print(f"\n{'='*60}")
    print(f"Générés: {len(results)}/{len(seeds)}")
    print(f"Registre: {REGISTRY_PATH}")
    print(f"Samples: {SAMPLES_DIR}")
    for r in results:
        print(f"  {r['id']:>25s}  {r['duration']:>5.1f}s  seed={r['seed']}")


if __name__ == "__main__":
    main()

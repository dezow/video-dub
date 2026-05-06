#!/usr/bin/env python3
"""
generate_voice_samples.py — Génère des échantillons de voix Qwen3 avec différentes seeds.

Usage :
  source .venv_comfyui/bin/activate
  python generate_voice_samples.py --preset reporter_sharp --seeds 42-51
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_registry import AssetRegistry
from shared.comfyui_client import ComfyUIClient

VOICES_DIR = ROOT / "workspace" / "voices"
SAMPLES_DIR = VOICES_DIR / "samples"
REGISTRY_PATH = VOICES_DIR / "registry.json"

asset_registry = None  # initialized in main()


def _rel(path: Path) -> str:
    """Return path relative to project dir (or ROOT fallback) for registry entries."""
    project_dir = ROOT / "projects" / "voice_samples"
    try:
        return str(path.relative_to(project_dir))
    except ValueError:
        return str(path.relative_to(ROOT))


DEFAULT_TEXT = (
    "Bonjour et bienvenue dans notre édition spéciale. "
    "Les dernières avancées en intelligence artificielle "
    "bouleversent le paysage technologique mondial."
)

_PRESETS = {
    "reporter_sobre": (
        "A confident, professional French TV news anchor in his mid-30s. Authoritative but engaging, clear diction, measured urgency.",
        0.95,
        1.05,
    ),
    "reporter_bfm": (
        "French male news journalist, BFM TV style. Fast-paced, punchy delivery. Every word counts. Sharp consonants, dynamic rhythm.",
        1.0,
        1.05,
    ),
    "reporter_dynamique": (
        "A dynamic French journalist in his 30s. Voice projects confidence and passion for journalism. Slightly accelerated pace, varied intonation.",
        1.0,
        1.10,
    ),
    "reporter_sharp": (
        "French journalist, sharp and confident. Voice has natural urgency. Speaks like someone who has all the facts and knows exactly how to present them for maximum impact.",
        1.05,
        1.10,
    ),
}


def _load_registry() -> list:
    if REGISTRY_PATH.exists():
        return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    return []


def _save_registry(entries: list):
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    REGISTRY_PATH.write_text(json.dumps(entries, indent=2, ensure_ascii=False), encoding="utf-8")


def register_voice(
    seed: int,
    preset: str,
    instruct: str,
    temperature: float,
    repetition_penalty: float,
    language: str,
    sample_path: str,
    duration: float,
) -> dict:
    entries = _load_registry()
    voice_id = f"{preset}_s{seed}"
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
    }
    existing = next((i for i, e in enumerate(entries) if e["id"] == voice_id), None)
    if existing is not None:
        entries[existing] = entry
    else:
        entries.append(entry)
    _save_registry(entries)
    return entry


def generate_sample(
    client: ComfyUIClient, text: str, preset: str, seed: int, language: str = "French"
) -> Path:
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
            "inputs": {
                "audio": ["1", 0],
                "filename_prefix": f"voice_{voice_id}",
            },
        },
    }
    result = client.queue(prompt, timeout=120)

    wav_path = SAMPLES_DIR / f"{voice_id}.wav"
    try:
        client.extract_audio(result, "2", wav_path, filename_prefix=f"voice_{voice_id}")
    except FileNotFoundError:
        # Cached result — find latest matching file
        from shared.comfyui_client import COMFYUI_OUTPUT

        candidates = sorted(
            COMFYUI_OUTPUT.glob(f"voice_{voice_id}*"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        if candidates:
            data, sr = sf.read(str(candidates[0]), dtype="float32")
            sf.write(str(wav_path), data, sr)
        else:
            raise

    return wav_path


def parse_seeds(seeds_str: str) -> list[int]:
    seeds = []
    for part in seeds_str.split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            seeds.extend(range(int(start), int(end) + 1))
        else:
            seeds.append(int(part))
    return seeds


def main():
    parser = argparse.ArgumentParser(description="Génération batch de voix Qwen3")
    parser.add_argument(
        "--preset", default="reporter_sharp", choices=list(_PRESETS.keys()) + ["custom"]
    )
    parser.add_argument("--seeds", default="42-51")
    parser.add_argument("--text", default=DEFAULT_TEXT)
    parser.add_argument("--instruct", default="")
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--repetition-penalty", type=float, default=1.05)
    parser.add_argument("--language", default="French")
    args = parser.parse_args()

    global asset_registry

    seeds = parse_seeds(args.seeds)
    instruct, temp, rep = _PRESETS.get(
        args.preset, (args.instruct, args.temperature, args.repetition_penalty)
    )

    print(f"Preset: {args.preset}, Seeds: {seeds}")
    print(f"{'=' * 60}")

    (ROOT / "projects" / "voice_samples").mkdir(parents=True, exist_ok=True)
    asset_registry = AssetRegistry("voice_samples")
    client = ComfyUIClient()
    results = []

    for seed in seeds:
        voice_id = f"{args.preset}_s{seed}"
        print(f"\n[{voice_id}] Generating...", end=" ", flush=True)
        try:
            wav_path = generate_sample(client, args.text, args.preset, seed, args.language)
            info = sf.info(str(wav_path))
            entry = register_voice(
                seed, args.preset, instruct, temp, rep, args.language, str(wav_path), info.duration
            )
            asset_registry.register_asset(
                file_path=_rel(wav_path),
                asset_type="voice_ref",
                model="qwen3_voicedesign",
                prompt=args.text,
                seed=seed,
                params={
                    "preset": args.preset,
                    "instruct": instruct,
                    "temperature": temp,
                    "repetition_penalty": rep,
                    "language": args.language,
                    "duration": info.duration,
                },
            )
            print(f"OK ({info.duration:.1f}s)")
            results.append(entry)
        except Exception as e:
            print(f"FAILED: {e}")

    print(f"\n{'=' * 60}")
    print(f"Générés: {len(results)}/{len(seeds)}")
    for r in results:
        print(f"  {r['id']:>25s}  {r['duration']:>5.1f}s  seed={r['seed']}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
compare_qwen3_params.py — Compare Qwen3 TTS temperature/top_p settings.

Generates 4 audio variants from the same text to evaluate parameter impact.
Does NOT modify production parameters or files.

Usage:
  python tests/tts_param_comparison/compare_qwen3_params.py --dry-run
  python tests/tts_param_comparison/compare_qwen3_params.py
"""

import argparse
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
VENV_QWEN = ROOT / ".venv_qwen_tts" / "bin" / "python"
TTS_SCRIPT = ROOT / "04_tts" / "tts_qwen_clone.py"
SCRIPT_PATH = ROOT / "projects" / "microlearning_youtube" / "scripts" / "script_v03_anxiete.json"
VOICE_REF = (
    ROOT
    / "projects"
    / "microlearning_youtube"
    / "segments"
    / "voice_samples"
    / "ref_deep600_14s.wav"
)
OUTPUT_DIR = Path(__file__).resolve().parent

VARIANTS = [
    {"name": "A", "label": "production_baseline", "temperature": 0.9, "top_p": 1.0},
    {"name": "B", "label": "recommended", "temperature": 0.6, "top_p": 0.90},
    {"name": "C", "label": "isolate_temperature", "temperature": 0.6, "top_p": 1.0},
    {"name": "D", "label": "isolate_top_p", "temperature": 0.9, "top_p": 0.90},
]

FIXED_PARAMS = {"seed": 42, "repetition_penalty": 1.05, "max_tokens": 2048}


def get_sample_text():
    """Extract first 5 shots' text from v03_anxiete script."""
    script = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    shots = script.get("shots", [])[:5]
    return " ".join(s["text"] for s in shots)


def generate_variant(text, variant, dry_run=False):
    """Generate one TTS variant."""
    t = variant["temperature"]
    tp = variant["top_p"]
    suffix = f"t{str(t).replace('.', '')}_tp{str(tp).replace('.', '')}"
    out_path = OUTPUT_DIR / f"sample_{variant['name']}_{suffix}.wav"

    cmd = [
        str(VENV_QWEN),
        str(TTS_SCRIPT),
        "--text",
        text,
        "--ref-audio",
        str(VOICE_REF),
        "--language",
        "French",
        "--output",
        str(out_path),
        "--temperature",
        str(t),
        "--top-p",
        str(tp),
        "--repetition-penalty",
        str(FIXED_PARAMS["repetition_penalty"]),
        "--max-tokens",
        str(FIXED_PARAMS["max_tokens"]),
        "--seed",
        str(FIXED_PARAMS["seed"]),
    ]

    if dry_run:
        print(f"  [DRY RUN] Would generate: {out_path.name}")
        print(f"            temp={t}, top_p={tp}")
        return {
            "name": variant["name"],
            "label": variant["label"],
            "file": out_path.name,
            "status": "dry_run",
            "temperature": t,
            "top_p": tp,
        }

    print(f"  Generating variant {variant['name']} ({variant['label']})...")
    print(f"    temp={t}, top_p={tp}")

    try:
        t0 = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=str(ROOT))
        elapsed = time.time() - t0

        if result.returncode != 0:
            err = result.stderr[-300:] if result.stderr else "unknown"
            print(f"    FAILED ({elapsed:.0f}s): {err}")
            return {
                "name": variant["name"],
                "label": variant["label"],
                "file": out_path.name,
                "status": "failed",
                "error": err,
            }

        import soundfile as sf

        info = sf.info(str(out_path))
        size_kb = out_path.stat().st_size // 1024
        print(f"    -> {out_path.name} ({info.duration:.1f}s, {size_kb}K, {elapsed:.0f}s)")

        return {
            "name": variant["name"],
            "label": variant["label"],
            "file": out_path.name,
            "status": "ok",
            "duration_s": round(info.duration, 2),
            "size_kb": size_kb,
            "generation_time_s": round(elapsed, 1),
            "temperature": t,
            "top_p": tp,
            **FIXED_PARAMS,
        }

    except Exception as e:
        print(f"    ERROR: {e}")
        return {
            "name": variant["name"],
            "label": variant["label"],
            "file": out_path.name,
            "status": "error",
            "error": str(e),
        }


def main():
    parser = argparse.ArgumentParser(description="Compare Qwen3 TTS parameters")
    parser.add_argument("--dry-run", action="store_true", help="Show plan without generating")
    args = parser.parse_args()

    print("=" * 60)
    print("  Qwen3 TTS Parameter Comparison")
    print("  Production params are NOT modified")
    print("=" * 60)

    text = get_sample_text()
    print(f"\nSample text ({len(text)} chars):")
    print(f"  {text[:100]}...")

    print(f"\nVoice ref: {VOICE_REF.name}")
    print(f"Output dir: {OUTPUT_DIR}\n")

    results = []
    for v in VARIANTS:
        r = generate_variant(text, v, dry_run=args.dry_run)
        results.append(r)

    report = {
        "generated_at": datetime.now().isoformat(),
        "sample_text": text,
        "voice_ref": str(VOICE_REF.name),
        "fixed_params": FIXED_PARAMS,
        "variants": results,
    }

    report_path = OUTPUT_DIR / "comparison_report.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"\nReport saved: {report_path.name}")

    if not args.dry_run and any(r["status"] == "ok" for r in results):
        print("\nListen to the WAVs and compare quality:")
        for r in results:
            if r["status"] == "ok":
                print(f"  {r['name']}: {r['file']} ({r['duration_s']}s) — {r['label']}")


if __name__ == "__main__":
    main()

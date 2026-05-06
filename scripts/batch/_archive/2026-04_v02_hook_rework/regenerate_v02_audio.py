#!/usr/bin/env python3
"""Regenerate V02 Dopamine TTS audio with proper lineage and versioning.

ContinueSplit pipeline:
1. Concatenate all shot texts → one full text
2. Clone reference voice → one full_voice WAV per voice
3. Whisper segment → per-shot clips with timestamps
4. Write manifest + timings

Lineage rules:
- Existing audio files are VERSIONED (_v1), never deleted
- New files are the "current" version (no suffix)
- Manifests include full_text_chars matching the CURRENT script
- Voice reference WAVs are LOCKED — never modified

Requires: .venv_qwen_tts (separate from main venv)
GPU: ~4-6 GB VRAM (cannot run alongside ComfyUI Flux)
"""
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

SCRIPT_PATH = ROOT / "projects/microlearning_youtube/scripts/script_v02_dopamine.json"
OUT_DIR = ROOT / "projects/microlearning_youtube/segments/v02_dopamine"
VENV_QWEN = str(ROOT / ".venv_qwen_tts/bin/python")
CLONE_SCRIPT = str(ROOT / "04_tts/tts_qwen_clone.py")

VOICES = {
    "podcast100": ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_podcast_s100.wav",
    "podcast200": ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_podcast_s200.wav",
    "docu150": ROOT / "projects/microlearning_youtube/segments/voice_samples/v3_design_docu_s150.wav",
}


def log(msg):
    ts = datetime.now().strftime("%H:%M:%S")
    print(f"[{ts}] {msg}", flush=True)


def version_existing_file(path: Path) -> Path | None:
    """Rename existing file to _v1 (or _v2, etc.) to preserve lineage."""
    if not path.exists():
        return None
    # Find next available version
    for v in range(1, 100):
        versioned = path.parent / f"{path.stem}_v{v}{path.suffix}"
        if not versioned.exists():
            shutil.move(str(path), str(versioned))
            log(f"  Versioned: {path.name} → {versioned.name}")
            return versioned
    return None


def main():
    log("═══ V02 DOPAMINE TTS REGENERATION ═══")

    # Load current script
    script = json.loads(SCRIPT_PATH.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    n_chars = len(full_text)
    log(f"Script: {len(shots)} shots, {n_chars} chars")

    for voice_name, voice_ref in VOICES.items():
        log(f"\n{'─' * 40}")
        log(f"Voice: {voice_name} (ref: {voice_ref.name})")

        if not voice_ref.exists():
            log(f"  ERROR: Reference WAV not found: {voice_ref}")
            continue

        full_wav = OUT_DIR / f"full_voice_{voice_name}.wav"
        manifest_path = OUT_DIR / f"voice_manifest_{voice_name}.json"
        timings_path = OUT_DIR / f"voice_timings_{voice_name}.json"

        # ── Step 0: Version existing files ──
        log("  Versioning existing files...")
        version_existing_file(full_wav)
        version_existing_file(manifest_path)
        version_existing_file(timings_path)
        # Version per-shot clips
        for shot in shots:
            sid = shot["id"]
            clip = OUT_DIR / f"shot_{sid:02d}_voice_{voice_name}.wav"
            version_existing_file(clip)

        # ── Step 1: Generate full TTS ──
        log(f"  Generating full TTS ({n_chars} chars)...")
        t0 = time.time()
        result = subprocess.run(
            [VENV_QWEN, CLONE_SCRIPT,
             "--text", full_text,
             "--ref-audio", str(voice_ref),
             "--language", "French",
             "--output", str(full_wav)],
            capture_output=True, text=True, cwd=str(ROOT), timeout=900,
        )
        if result.returncode != 0:
            log(f"  TTS FAILED: {result.stderr[-300:]}")
            continue
        elapsed = time.time() - t0

        # Get audio info
        import soundfile as sf
        info = sf.info(str(full_wav))
        log(f"  OK: {full_wav.name} ({info.duration:.1f}s, {full_wav.stat().st_size // 1024}K) in {elapsed:.0f}s")

        # ── Step 2: Write manifest ──
        manifest = {
            "source_ref": f"voice_samples/{voice_ref.name}",
            "method": "qwen3_clone",
            "episode": "v02_dopamine",
            "voice_name": voice_name,
            "n_shots": len(shots),
            "full_text_chars": n_chars,
            "output": full_wav.name,
            "total_duration": round(info.duration, 2),
            "sample_rate": info.samplerate,
            "generated_at": datetime.now().isoformat(),
            "script_path": str(SCRIPT_PATH.relative_to(ROOT)),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
        log(f"  Manifest: {manifest_path.name}")

        # ── Step 3: Segment into per-shot clips ──
        log(f"  Segmenting into {len(shots)} clips...")
        from shared.audio_segmenter import segment_narration
        shot_dicts = [{"id": s["id"], "text": s["text"]} for s in shots]
        timings = segment_narration(
            str(full_wav), shot_dicts, str(OUT_DIR), voice_name, "fr",
        )

        # ── Step 4: Write timings ──
        timings_data = {
            "source": full_wav.name,
            "voice_name": voice_name,
            "language": "fr",
            "n_transcript_words": sum(t.n_words_matched for t in timings),
            "shots": [
                {
                    "id": t.id,
                    "start": round(t.start, 3),
                    "end": round(t.end, 3),
                    "text": t.text,
                    "n_words_matched": t.n_words_matched,
                    "output_file": t.output_file,
                }
                for t in timings
            ],
        }
        timings_path.write_text(json.dumps(timings_data, indent=2, ensure_ascii=False))
        log(f"  Timings: {timings_path.name} ({len(timings)} shots)")

        # ── Step 5: Verify ──
        ok = 0
        bad = 0
        for shot in shots:
            clip = OUT_DIR / f"shot_{shot['id']:02d}_voice_{voice_name}.wav"
            if clip.exists() and clip.stat().st_size > 1000:
                ok += 1
            else:
                bad += 1
                log(f"  WARNING: {clip.name} missing or tiny ({clip.stat().st_size if clip.exists() else 0} bytes)")
        log(f"  Verification: {ok}/{len(shots)} OK, {bad} bad")

    log(f"\n{'═' * 40}")
    log("DONE — All 3 voices regenerated")
    log(f"Script chars: {n_chars} (must match manifests)")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Regenerate V02 Dopamine voices with max_tokens=4096 (fix hallucination).

Steps per voice:
1. Restore VoiceDesign ref from _v1 (same seed = same voice, no need to regenerate)
2. Clone full audio with max_tokens=4096
3. Segment via Whisper → 24 per-shot clips
4. Write manifest + timings
5. Verify all clips > 1KB

After all voices done: resume V03 B/C image generation.
"""
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

SCRIPT_PATH = ROOT / "projects/microlearning_youtube/scripts/script_v02_dopamine.json"
SEG_DIR = ROOT / "projects/microlearning_youtube/segments/v02_dopamine"
SAMPLES_DIR = ROOT / "projects/microlearning_youtube/segments/voice_samples"
VENV_QWEN = str(ROOT / ".venv_qwen_tts/bin/python")
CLONE_SCRIPT = str(ROOT / "04_tts/tts_qwen_clone.py")

VOICES = {
    "deep800": "v5_design_deep_s800.wav",
    "deep600": "v5_design_deep_s600.wav",
    "youtube500": "v4_design_youtube_s500.wav",
    "youtube300": "v4_design_youtube_s300.wav",
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def restore_ref(ref_name: str) -> Path:
    """Restore VoiceDesign reference WAV from _v1 backup if original is missing.

    VoiceDesign is deterministic (same seed + prompt = same voice), so the _v1
    backup is identical to what would be regenerated. We copy rather than rename
    to preserve the backup.

    Args:
        ref_name: Filename of the reference WAV (e.g. 'v5_design_deep_s800.wav')

    Returns:
        Path to the restored (or already existing) reference file.

    Raises:
        FileNotFoundError: If neither the original nor the _v1 backup exists.
    """
    ref_path = SAMPLES_DIR / ref_name
    v1_path = SAMPLES_DIR / ref_name.replace(".wav", "_v1.wav")

    if ref_path.exists():
        return ref_path

    if v1_path.exists():
        shutil.copy2(str(v1_path), str(ref_path))
        log(f"  Restored {ref_name} from {v1_path.name}")
        return ref_path

    raise FileNotFoundError(f"Neither {ref_path} nor {v1_path} exists!")


def main():
    log("═══ V02 VOICES REGEN (max_tokens=4096) ═══")

    script = json.loads(SCRIPT_PATH.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    log(f"Script: {len(shots)} shots, {len(full_text)} chars\n")

    for voice_name, ref_filename in VOICES.items():
        log(f"{'─' * 50}")
        log(f"Voice: {voice_name}")

        # 1. Restore ref
        ref_path = restore_ref(ref_filename)
        log(f"  Ref: {ref_path.name}")

        # 2. Clone with max_tokens=4096
        full_wav = SEG_DIR / f"full_voice_{voice_name}.wav"
        log(f"  Cloning (max_tokens=4096)...")
        t0 = time.time()
        result = subprocess.run(
            [VENV_QWEN, CLONE_SCRIPT,
             "--text", full_text,
             "--ref-audio", str(ref_path),
             "--language", "French",
             "--max-tokens", "4096",
             "--output", str(full_wav)],
            capture_output=True, text=True,
            cwd=str(ROOT), timeout=900,
        )
        if result.returncode != 0:
            log(f"  CLONE FAILED: {result.stderr[-300:]}")
            continue

        import soundfile as sf
        info = sf.info(str(full_wav))
        elapsed = time.time() - t0
        log(f"  Clone OK: {info.duration:.1f}s in {elapsed:.0f}s")

        # 3. Segment
        log(f"  Segmenting...")
        from shared.audio_segmenter import segment_narration
        shot_dicts = [{"id": s["id"], "text": s["text"]} for s in shots]
        timings = segment_narration(
            str(full_wav), shot_dicts, str(SEG_DIR), voice_name, "fr",
        )

        # 4. Manifest
        manifest = {
            "source_ref": f"voice_samples/{ref_filename}",
            "method": "qwen3_clone",
            "episode": "v02_dopamine",
            "voice_name": voice_name,
            "n_shots": len(shots),
            "full_text_chars": len(full_text),
            "output": full_wav.name,
            "total_duration": round(info.duration, 2),
            "sample_rate": info.samplerate,
            "max_tokens": 4096,
            "generated_at": datetime.now().isoformat(),
        }
        manifest_path = SEG_DIR / f"voice_manifest_{voice_name}.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

        # Rename generic timings file
        generic_timings = SEG_DIR / "voice_timings.json"
        named_timings = SEG_DIR / f"voice_timings_{voice_name}.json"
        if generic_timings.exists():
            shutil.move(str(generic_timings), str(named_timings))

        # 5. Verify
        ok = sum(1 for s in shots
                 if (SEG_DIR / f"shot_{s['id']:02d}_voice_{voice_name}.wav").exists()
                 and (SEG_DIR / f"shot_{s['id']:02d}_voice_{voice_name}.wav").stat().st_size > 1000)
        log(f"  Clips: {ok}/24 OK | Manifest: ✅ | Timings: ✅")
        log("")

    log("═══ ALL DONE ═══")

    # Resume V03 B/C
    log("Resuming V03 B/C image generation...")
    v03_script = Path("/tmp/gen_v03_bc.py")
    if v03_script.exists():
        subprocess.Popen(
            [str(ROOT / ".venv/bin/python"), str(v03_script)],
            cwd=str(ROOT),
            stdout=open("/tmp/gen_v03_bc.log", "w"),
            stderr=subprocess.STDOUT,
        )
        log("V03 B/C launched in background")


if __name__ == "__main__":
    main()

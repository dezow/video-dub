#!/usr/bin/env python3
"""Regenerate V02 voices using VoiceDesign in 2 passes (fix hallucination on long text).

The Qwen3 TTS model degrades on text >~1500 chars. Solution:
  1. Split the full script text into 2 halves (at a shot boundary)
  2. Generate each half with VoiceDesign (same seed + instruct = same voice)
  3. Concatenate the 2 WAVs → full_voice.wav
  4. Segment via Whisper → 24 per-shot clips

NOT using Clone — VoiceDesign directly with the same seed guarantees
identical voice characteristics across the 2 halves.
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
SEG_DIR = ROOT / "projects/microlearning_youtube/segments/v02_dopamine"
SAMPLES_DIR = ROOT / "projects/microlearning_youtube/segments/voice_samples"
VENV_QWEN = str(ROOT / ".venv_qwen_tts/bin/python")
RAW_SCRIPT = str(ROOT / "04_tts/tts_qwen_raw.py")

VOICES = {
    "deep800": {
        "seed": 800,
        "instruct": "Very deep-voiced French male, late 30s. Extremely grave and low baritone, almost bass register. Calm, slow, and profoundly reassuring — like a trusted mentor speaking late at night. Rich warm timbre that inspires deep confidence. Perfect diction, unhurried deliberate pace. Gravitas without being monotone.",
    },
    "deep600": {
        "seed": 600,
        "instruct": "Very deep-voiced French male, late 30s. Extremely grave and low baritone, almost bass register. Calm, slow, and profoundly reassuring — like a trusted mentor speaking late at night. Rich warm timbre that inspires deep confidence. Perfect diction, unhurried deliberate pace. Gravitas without being monotone.",
    },
    "youtube500": {
        "seed": 500,
        "instruct": "Deep-voiced French male in his early 30s. Grave, calm and confident baritone, but speaks with dynamic engaging rhythm like a popular YouTube podcast host. Crystal clear diction, warm resonant timbre. Slightly faster pace than conversational, with natural emphasis on key words.",
    },
    "youtube300": {
        "seed": 300,
        "instruct": "Deep-voiced French male in his early 30s. Grave, calm and confident baritone, but speaks with dynamic engaging rhythm like a popular YouTube podcast host. Crystal clear diction, warm resonant timbre. Slightly faster pace than conversational, with natural emphasis on key words.",
    },
}


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def split_text_at_shot_boundary(shots, target_split=0.5):
    """Split shots into 2 groups at a natural boundary near the midpoint.

    Returns (text_part1, text_part2, split_shot_id) where split_shot_id
    is the first shot of part 2.
    """
    texts = [s["text"] for s in shots]
    full_text = " ".join(texts)
    total_chars = len(full_text)
    target_chars = int(total_chars * target_split)

    cumulative = 0
    split_idx = len(shots) // 2  # fallback
    for i, t in enumerate(texts):
        cumulative += len(t) + 1  # +1 for space
        if cumulative >= target_chars:
            split_idx = i + 1
            break

    part1_shots = shots[:split_idx]
    part2_shots = shots[split_idx:]
    text1 = " ".join(s["text"] for s in part1_shots)
    text2 = " ".join(s["text"] for s in part2_shots)

    return text1, text2, part1_shots[-1]["id"] + 1


def generate_voicedesign(text, instruct, seed, output, max_tokens=2048):
    """Run VoiceDesign TTS via subprocess."""
    result = subprocess.run(
        [VENV_QWEN, RAW_SCRIPT,
         "--text", text,
         "--instruct", instruct,
         "--language", "French",
         "--seed", str(seed),
         "--max-tokens", str(max_tokens),
         "--output", str(output)],
        capture_output=True, text=True,
        cwd=str(ROOT), timeout=600,
    )
    if result.returncode != 0:
        raise RuntimeError(f"VoiceDesign failed: {result.stderr[-300:]}")
    return output


def concat_wav(part1, part2, output):
    """Concatenate 2 WAV files using ffmpeg."""
    # Create a concat list
    list_file = output.parent / "_concat_list.txt"
    list_file.write_text(f"file '{part1.resolve()}'\nfile '{part2.resolve()}'")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0",
         "-i", str(list_file), "-c", "copy", str(output)],
        capture_output=True, text=True, check=True,
    )
    list_file.unlink()
    return output


def main():
    log("═══ V02 VOICES — 2-PASS VOICEDESIGN (fix hallucination) ═══")

    script = json.loads(SCRIPT_PATH.read_text())
    shots = script["shots"]
    full_text = " ".join(s["text"] for s in shots)
    text1, text2, split_at = split_text_at_shot_boundary(shots)
    log(f"Script: {len(shots)} shots, {len(full_text)} chars")
    log(f"Split at shot {split_at}: part1={len(text1)} chars, part2={len(text2)} chars\n")

    for voice_name, voice_cfg in VOICES.items():
        log(f"{'─' * 50}")
        log(f"Voice: {voice_name} (seed={voice_cfg['seed']})")

        seed = voice_cfg["seed"]
        instruct = voice_cfg["instruct"]
        full_wav = SEG_DIR / f"full_voice_{voice_name}.wav"
        tmp_p1 = SEG_DIR / f"_tmp_part1_{voice_name}.wav"
        tmp_p2 = SEG_DIR / f"_tmp_part2_{voice_name}.wav"

        # Version existing
        if full_wav.exists():
            for v in range(1, 100):
                vpath = SEG_DIR / f"full_voice_{voice_name}_v{v}.wav"
                if not vpath.exists():
                    shutil.move(str(full_wav), str(vpath))
                    log(f"  Versioned: {full_wav.name} → {vpath.name}")
                    break

        # Part 1
        log(f"  Part 1: {len(text1)} chars (shots 1-{split_at - 1})...")
        t0 = time.time()
        generate_voicedesign(text1, instruct, seed, tmp_p1)
        import soundfile as sf
        info1 = sf.info(str(tmp_p1))
        log(f"  Part 1 OK: {info1.duration:.1f}s in {time.time() - t0:.0f}s")

        # Part 2
        log(f"  Part 2: {len(text2)} chars (shots {split_at}-{shots[-1]['id']})...")
        t0 = time.time()
        generate_voicedesign(text2, instruct, seed, tmp_p2)
        info2 = sf.info(str(tmp_p2))
        log(f"  Part 2 OK: {info2.duration:.1f}s in {time.time() - t0:.0f}s")

        # Concatenate
        log(f"  Concatenating: {info1.duration:.1f}s + {info2.duration:.1f}s...")
        concat_wav(tmp_p1, tmp_p2, full_wav)
        info_full = sf.info(str(full_wav))
        log(f"  Full: {info_full.duration:.1f}s ({full_wav.stat().st_size // 1024}K)")

        # Cleanup temp files
        tmp_p1.unlink(missing_ok=True)
        tmp_p2.unlink(missing_ok=True)

        # Segment
        log(f"  Segmenting...")
        # Version old clips
        for clip in SEG_DIR.glob(f"shot_*_voice_{voice_name}.wav"):
            if "_v" not in clip.stem.split("voice_")[1]:
                for v in range(1, 100):
                    vc = clip.parent / f"{clip.stem}_v{v}{clip.suffix}"
                    if not vc.exists():
                        shutil.move(str(clip), str(vc))
                        break

        from shared.audio_segmenter import segment_narration
        shot_dicts = [{"id": s["id"], "text": s["text"]} for s in shots]
        timings = segment_narration(
            str(full_wav), shot_dicts, str(SEG_DIR), voice_name, "fr",
        )

        # Manifest
        manifest = {
            "source_method": "voicedesign_2pass",
            "instruct": instruct,
            "seed": seed,
            "episode": "v02_dopamine",
            "voice_name": voice_name,
            "n_shots": len(shots),
            "full_text_chars": len(full_text),
            "split_at_shot": split_at,
            "part1_chars": len(text1),
            "part2_chars": len(text2),
            "part1_duration": round(info1.duration, 2),
            "part2_duration": round(info2.duration, 2),
            "total_duration": round(info_full.duration, 2),
            "sample_rate": info_full.samplerate,
            "max_tokens_per_pass": 2048,
            "generated_at": datetime.now().isoformat(),
        }
        manifest_path = SEG_DIR / f"voice_manifest_{voice_name}.json"
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

        # Rename generic timings
        generic = SEG_DIR / "voice_timings.json"
        named = SEG_DIR / f"voice_timings_{voice_name}.json"
        if generic.exists():
            shutil.move(str(generic), str(named))

        # Verify
        ok = sum(1 for s in shots
                 if (SEG_DIR / f"shot_{s['id']:02d}_voice_{voice_name}.wav").exists()
                 and (SEG_DIR / f"shot_{s['id']:02d}_voice_{voice_name}.wav").stat().st_size > 1000)
        log(f"  ✅ {ok}/24 clips | {info_full.duration:.1f}s total\n")

    log("═══ ALL DONE ═══")


if __name__ == "__main__":
    main()

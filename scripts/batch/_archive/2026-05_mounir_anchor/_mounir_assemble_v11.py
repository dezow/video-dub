#!/usr/bin/env python3
"""Mounir v11 — adaptive trim per segment based on LTX truncation.

Replaces v8/v9's fixed pad_end=0.3 trim. The fixed approach broke seg 0
because LTX truncated 0.206s on its own, leaving only 0.094s of fade —
trimming 0.3s ate 0.206s of speech.

Adaptive logic:
  speech_end_t = pad_start + clean_speech_dur
  is_last = (i == N-1)
  cut_t = speech_end_t                               (internal: cut all fade)
        | min(ltx_dur - 0.05, speech_end_t + 0.15)   (last: keep 0.15s close, cut wraparound)
  end_trim = ltx_dur - cut_t
  audio_pad_end = video_post_depad_dur - clean_speech_dur  (exact match)

Configurable via SEG_OVERRIDES. Default: use B1 regen (clean lastframe init)
for seg 2.
"""
import json, sys, subprocess
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import soundfile as sf
import numpy as np
from shared.ffmpeg_utils import depad_video, replace_audio_per_segment

PROJ = ROOT / 'projects/linkedin_talking_selfie'
CUT_DIR = PROJ / 'segments/mounir_laggoune/cut_segments'
LAB = CUT_DIR / '_b1_b2'
OUT = PROJ / 'output'
PAD_START = 0.5
LAST_KEEP_CLOSE = 0.15  # seconds of fade kept at end of last seg
LAST_CUT_TAIL = 0.05    # cut last 0.05s to remove wraparound glitch

# Variant: which seg 2 to use? B1 (clean lastframe regen) by default
VARIANTS = {
    'v11': {
        'segments': [
            {'ltx': CUT_DIR / 'ltx_000.mp4', 'audio': CUT_DIR / 'tts_000.wav'},
            {'ltx': CUT_DIR / 'ltx_001.mp4', 'audio': CUT_DIR / 'tts_001.wav'},
            {'ltx': LAB / 'ltx_002_L1_b1.mp4', 'audio': CUT_DIR / 'tts_002_L1.wav'},
        ],
        'desc': 'adaptive trim per seg + B1 clean-lastframe regen for seg 2',
    },
    'v12': {
        'segments': [
            {'ltx': CUT_DIR / 'ltx_000.mp4', 'audio': CUT_DIR / 'tts_000.wav'},
            {'ltx': LAB / 'ltx_001_002.mp4', 'audio': LAB / 'tts_001_002.wav'},
        ],
        'desc': 'B2 1-pass seg 1+2 (single LTX run with clean seg0 lastframe init, only 1 internal cut left)',
    },
    'v13': {
        'segments': [
            {'ltx': CUT_DIR / 'ltx_000.mp4', 'audio': CUT_DIR / 'tts_000.wav'},
            {'ltx': LAB / 'ltx_001_b3.mp4', 'audio': CUT_DIR / 'tts_001.wav'},
            {'ltx': LAB / 'ltx_002_L1_b3.mp4', 'audio': CUT_DIR / 'tts_002_L1.wav'},
        ],
        'desc': 'B3 anchor-frame: seg 1 + seg 2 both regenerated from a clean inter-phrase frame of seg 0 (kills cumulative relay-chain drift)',
    },
}

def ffprobe_dur(p: Path) -> float:
    return float(subprocess.run(
        ['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0', str(p)],
        capture_output=True, text=True).stdout.strip())


def assemble(variant_name, variant):
    work = LAB / f'_v11_{variant_name}'
    work.mkdir(exist_ok=True)
    segments = variant['segments']
    N = len(segments)
    depadded_paths = []
    audio_paths = []
    print(f'\n══ {variant_name} — {variant["desc"]} ══')
    for i, s in enumerate(segments):
        ltx = s['ltx']
        audio_clean = s['audio']
        ltx_dur = ffprobe_dur(ltx)
        clean_dur = ffprobe_dur(audio_clean)
        speech_end_t = PAD_START + clean_dur
        is_last = (i == N - 1)
        if is_last:
            cut_t = min(ltx_dur - LAST_CUT_TAIL, speech_end_t + LAST_KEEP_CLOSE)
        else:
            cut_t = speech_end_t
        cut_t = min(cut_t, ltx_dur)  # safety
        end_trim = ltx_dur - cut_t

        # Depad video
        depadded_path = work / f'depadded_{i:03d}.mp4'
        depad_video(ltx, depadded_path, pad_start=PAD_START, pad_end=end_trim)
        depadded_dur = ffprobe_dur(depadded_path)

        # Compute audio_end_pad to exactly match video duration
        audio_end_pad = max(0, depadded_dur - clean_dur)
        if audio_end_pad > 0.001:
            data, sr = sf.read(str(audio_clean))
            silence = np.zeros(int(audio_end_pad * sr), dtype=data.dtype)
            data2 = np.concatenate([data, silence])
            audio_padded = work / f'audio_{i:03d}.wav'
            sf.write(str(audio_padded), data2, sr)
        else:
            audio_padded = audio_clean

        print(f'  seg {i}{" (last)" if is_last else ""}: ltx={ltx_dur:.3f}s clean_speech={clean_dur:.3f}s')
        print(f'    speech_end_t={speech_end_t:.3f}s cut_t={cut_t:.3f}s end_trim={end_trim:.3f}s')
        print(f'    depadded={depadded_dur:.3f}s audio_pad_end={audio_end_pad:.3f}s')

        depadded_paths.append(depadded_path)
        audio_paths.append(audio_padded)

    final = OUT / f'mounir_laggoune_cut_{variant_name}.mp4'
    replace_audio_per_segment(depadded_paths, audio_paths, final, audio_end_pad=0.0)
    final_dur = ffprobe_dur(final)
    print(f'  ✅ {final.name} | {final_dur:.3f}s | {final.stat().st_size/1e6:.1f} MB')
    return final, final_dur


# ─── Run all variants ────────────────────────────────────────────────
results = []
for name, var in VARIANTS.items():
    if all(s['ltx'].exists() for s in var['segments']):
        results.append((name, *assemble(name, var)))
    else:
        missing = [str(s['ltx']) for s in var['segments'] if not s['ltx'].exists()]
        print(f'\n[{name}] SKIP — missing: {missing}')

# ─── Update output_manifest ──────────────────────────────────────────
manifest_path = PROJ / 'output' / 'output_manifest.json'
m = json.loads(manifest_path.read_text())
ts = datetime.now().isoformat(timespec='seconds')
for name, final, dur in results:
    m['outputs'][final.name] = {
        'speaker': 'mounir_laggoune', 'generated_at': ts, 'selected': False,
        'variant': f'cut {name} (adaptive trim per seg + LAST keep_close=0.15s + cut wraparound 0.05s)',
        'duration_s': round(dur, 3),
        'resolution': '768x1024',
        'n_segments': 3,
        'addresses': 'issues 1+2+3+4: dark fade, brutal cut, speech truncation, wraparound glitch',
    }
manifest_path.write_text(json.dumps(m, indent=2, ensure_ascii=False))
print(f'\n✓ output_manifest.json updated')

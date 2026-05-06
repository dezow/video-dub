#!/usr/bin/env python3
"""Assemble Mounir v9 (B1) + v10 (B2) once B1+B2 LTX is complete.

v9: B1 — clean lastframe + regen seg 2 L1
    seg 0 (existing) + seg 1 trimmed (no dark tail) + seg 2 from clean-init regen
v10: B2 — 1-pass seg 1+2
    seg 0 (existing) + 1-pass video for seg 1+2 audio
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
PAD_START, PAD_END = 0.5, 0.3

def assemble(label, depadded_paths, audio_paths, audio_end_pads, output):
    """Custom assembly with per-segment audio_end_pad."""
    print(f'\n[{label}] Assembling {output.name}...')
    # Pre-pad each audio with its specific end-pad
    padded_audios = []
    for i, (a, p) in enumerate(zip(audio_paths, audio_end_pads)):
        if p > 0:
            data, sr = sf.read(str(a))
            silence = np.zeros(int(p * sr), dtype=data.dtype)
            data2 = np.concatenate([data, silence])
            tmp = LAB / f'_seg{i}_audio_pad{p:.1f}.wav'
            sf.write(str(tmp), data2, sr)
            padded_audios.append(tmp)
        else:
            padded_audios.append(a)
    # Use replace_audio_per_segment with audio_end_pad=0 (we already padded individually)
    replace_audio_per_segment(depadded_paths, padded_audios, output, audio_end_pad=0.0)
    probe = subprocess.run(['ffprobe','-v','error','-show_entries','format=duration:stream=width,height',
                            '-of','default=nw=1', str(output)], capture_output=True, text=True)
    print(f'  ✓ {output.name}')
    print(f'  {probe.stdout.strip()}')
    print(f'  size: {output.stat().st_size/1024/1024:.1f} MB')

# ─── v9: B1 (clean lastframe + regen seg 2 L1) ────────────────────────
ltx_002_b1 = LAB / 'ltx_002_L1_b1.mp4'
if ltx_002_b1.exists():
    # Per-segment depad logic:
    # - seg 0 (depadded_000.mp4 existing, pad_end_trim=0 → still has fade): need to re-depad
    # - seg 1 (depadded_001 existing trimmed via v8): already trimmed by 0.3 (= depadded_001_notail.mp4 from v8)
    # - seg 2 (B1 regen): needs depad pad_end=0 (last seg, keep fade for natural end)

    # For seg 0: re-depad ltx_000.mp4 with pad_end_trim=0.3 (= cut its fade)
    seg0_clean = LAB / 'depadded_000_notail.mp4'
    if not seg0_clean.exists():
        depad_video(CUT_DIR / 'ltx_000.mp4', seg0_clean, pad_start=PAD_START, pad_end=PAD_END)
        print(f'  re-depadded seg 0 (pad_end_trim={PAD_END}) → {seg0_clean.name}')

    # For seg 1: existing depadded_001_notail.mp4 already trimmed by 0.3
    seg1_clean = CUT_DIR / 'depadded_001_notail.mp4'
    if not seg1_clean.exists():
        # Fallback: trim if not present
        depad_video(CUT_DIR / 'ltx_001.mp4', seg1_clean, pad_start=PAD_START, pad_end=PAD_END)

    # For seg 2 (last, B1 regen): depad pad_end=0 (keep its 0.3s fade as natural ending)
    seg2_b1_depadded = LAB / 'depadded_002_L1_b1.mp4'
    depad_video(ltx_002_b1, seg2_b1_depadded, pad_start=PAD_START, pad_end=0.0)
    print(f'  depadded seg 2 (B1, pad_end=0 keep close) → {seg2_b1_depadded.name}')

    assemble(
        'v9 B1',
        [seg0_clean, seg1_clean, seg2_b1_depadded],
        [CUT_DIR/'tts_000.wav', CUT_DIR/'tts_001.wav', CUT_DIR/'tts_002_L1.wav'],
        [0.0, 0.0, 0.3],  # internal=0, last=0.3
        OUT / 'mounir_laggoune_cut_v9.mp4',
    )
else:
    print(f'\n[v9 B1] ltx_002_L1_b1.mp4 not yet generated, skipping v9')

# ─── v10: B2 (1-pass seg 1+2) ─────────────────────────────────────────
ltx_b2 = LAB / 'ltx_001_002.mp4'
if ltx_b2.exists():
    # seg 0 (re-depadded): trim its fade
    seg0_clean = LAB / 'depadded_000_notail.mp4'
    if not seg0_clean.exists():
        depad_video(CUT_DIR / 'ltx_000.mp4', seg0_clean, pad_start=PAD_START, pad_end=PAD_END)

    # seg 1+2 (last in this layout, B2 regen): depad pad_end=0
    seg12_depadded = LAB / 'depadded_001_002.mp4'
    depad_video(ltx_b2, seg12_depadded, pad_start=PAD_START, pad_end=0.0)
    print(f'  depadded seg 1+2 (B2, pad_end=0) → {seg12_depadded.name}')

    # Combined audio: tts_001 + tts_002_L1 (= what went into LTX)
    combined_audio = LAB / 'tts_001_002.wav'  # already produced by _mounir_b1_b2.py

    assemble(
        'v10 B2',
        [seg0_clean, seg12_depadded],
        [CUT_DIR/'tts_000.wav', combined_audio],
        [0.0, 0.3],  # internal=0, last=0.3
        OUT / 'mounir_laggoune_cut_v10.mp4',
    )
else:
    print(f'\n[v10 B2] ltx_001_002.mp4 not yet generated, skipping v10')

# ─── Update output_manifest ────────────────────────────────────────────
manifest_path = PROJ / 'output' / 'output_manifest.json'
m = json.loads(manifest_path.read_text())
ts = datetime.now().isoformat(timespec='seconds')
v9_path = OUT / 'mounir_laggoune_cut_v9.mp4'
v10_path = OUT / 'mounir_laggoune_cut_v10.mp4'
if v9_path.exists():
    m['outputs']['mounir_laggoune_cut_v9.mp4'] = {
        'speaker': 'mounir_laggoune', 'generated_at': ts, 'selected': False,
        'variant': 'cut v9 (B1: clean lastframe at duration-0.4s + regen seg 2 L1 with non-dark init + per-segment depad/end-pad)',
        'duration_s': v9_path.stat().st_size and float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(v9_path)],capture_output=True,text=True).stdout.strip()),
        'resolution': '768x1024', 'n_segments': 3,
        'addresses': 'issues 1+2: dark tail removed seg 0+1, seg 2 starts from non-dark frame',
    }
if v10_path.exists():
    m['outputs']['mounir_laggoune_cut_v10.mp4'] = {
        'speaker': 'mounir_laggoune', 'generated_at': ts, 'selected': False,
        'variant': 'cut v10 (B2: 1-pass seg 1+2 — single LTX run on concatenated audio, only 1 cut left between seg 0 and seg 1+2)',
        'duration_s': v10_path.stat().st_size and float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(v10_path)],capture_output=True,text=True).stdout.strip()),
        'resolution': '768x1024', 'n_segments': 2,
        'addresses': 'issues 1+2 effaced by single LTX run on seg 1+2 (no internal cut between them)',
    }
manifest_path.write_text(json.dumps(m, indent=2, ensure_ascii=False))
print(f'\n  ✓ output_manifest.json updated with v9/v10 entries')
print('\n=== ASSEMBLY DONE ===')

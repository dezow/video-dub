#!/usr/bin/env python3
"""Mounir LinkedIn — B1 (clean lastframe + regen seg 2) + B2 (1-pass seg 1+2).

Sequential GPU runs:
  B1: extract clean frame from ltx_001 @ duration-1.5s (BEFORE the dark fade) →
      regen ltx_002_L1 with this clean init → no dark reset at start of seg 2
  B2: concat tts_001 + tts_002_L1 → pad → 1 LTX run on ~45s audio with
      ltx_000_lastframe init → eliminates the cut between seg 1 and seg 2

Both produce assets under cut_segments/_b1_b2/ to keep canonical files intact.
"""
import json, sys, subprocess, time
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import soundfile as sf
import numpy as np
from shared.comfyui_client import ComfyUIClient, ensure_comfyui
from shared.workflow_builder import LTXWorkflowBuilder
from shared.ffmpeg_utils import pad_audio, depad_video, replace_audio_per_segment, extract_last_frame

PROJ = ROOT / 'projects/linkedin_talking_selfie'
SEG_DIR = PROJ / 'segments/mounir_laggoune'
CUT_DIR = SEG_DIR / 'cut_segments'
OUT_DIR = PROJ / 'output'
LAB = CUT_DIR / '_b1_b2'
LAB.mkdir(exist_ok=True)

# Mounir's LTX prompt (from script_mounir_laggoune.json)
script = json.loads((PROJ / 'script_mounir_laggoune.json').read_text())
LTX_PROMPT = script.get('ltx_prompt') or (
    "The man is talking, giving a speech to camera. His mouth opens wide and closes "
    "rhythmically as he pronounces words, jaw moving up and down, lips forming syllables. "
    "His facial expression shifts between serious and warm. Slight head nods when "
    "emphasizing points. Minimal body movement, focused on face and mouth. "
    "Static camera, no movement, no zoom, no lateral motion."
)
W, H = 768, 1024
PAD_START, PAD_END = 0.5, 0.3
print(f'[init] LTX prompt: {LTX_PROMPT[:80]}...')
print(f'[init] Dimensions {W}x{H}, pad start={PAD_START} end={PAD_END}')

ensure_comfyui()
client = ComfyUIClient()

# ─── B1 ──────────────────────────────────────────────────────────────
print('\n' + '═' * 60)
print('B1: clean lastframe + regen seg 2 L1')
print('═' * 60)
t0 = time.time()

ltx_001 = CUT_DIR / 'ltx_001.mp4'
ltx_001_dur = float(subprocess.run(
    ['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0', str(ltx_001)],
    capture_output=True, text=True).stdout.strip())
clean_t = max(0.5, ltx_001_dur - PAD_END - 0.4)  # well before the fade
clean_frame = LAB / 'ltx_001_lastframe_clean.png'
subprocess.run([
    'ffmpeg','-y','-ss', f'{clean_t:.3f}','-i', str(ltx_001),
    '-vframes','1','-q:v','2', str(clean_frame),
], capture_output=True, check=True)
print(f'  ✓ clean lastframe extracted at t={clean_t:.2f}s of ltx_001 ({ltx_001_dur:.2f}s) → {clean_frame.name}')

# Use existing tts_002_L1_padded.wav (already produced in earlier session)
tts_002_L1_padded = CUT_DIR / 'tts_002_L1_padded.wav'
audio_info = sf.info(str(tts_002_L1_padded))

ltx_002_b1 = LAB / 'ltx_002_L1_b1.mp4'
print(f'  → LTX seg 2 L1 with clean init ({audio_info.duration:.1f}s padded audio)...')
client.free_memory()
img_name = client.copy_to_input(clean_frame, 'mounir_b1_init.png')
aud_name = client.copy_to_input(tts_002_L1_padded, 'mounir_b1_audio.wav')
builder = LTXWorkflowBuilder()
prompt = (builder.set_image(img_name).set_audio(aud_name)
          .set_dimensions(W, H).set_duration(audio_info.duration)
          .set_prompt(LTX_PROMPT).set_fps(30).build())
client.queue(prompt, timeout=1800)
client.extract_latest_video(ltx_002_b1)
print(f'    ✓ {ltx_002_b1.name} ({ltx_002_b1.stat().st_size/1e6:.1f} MB) in {time.time()-t0:.0f}s')

# ─── B2 ──────────────────────────────────────────────────────────────
print('\n' + '═' * 60)
print('B2: 1-pass seg 1+2 (concat audio, single LTX run)')
print('═' * 60)
t0 = time.time()

# Concat tts_001.wav + tts_002_L1.wav
tts_001 = CUT_DIR / 'tts_001.wav'
tts_002_L1 = CUT_DIR / 'tts_002_L1.wav'
d1, sr1 = sf.read(str(tts_001))
d2, sr2 = sf.read(str(tts_002_L1))
assert sr1 == sr2, f'sample rate mismatch: {sr1} vs {sr2}'
combined = np.concatenate([d1, d2])
tts_combined = LAB / 'tts_001_002.wav'
sf.write(str(tts_combined), combined, sr1)
print(f'  ✓ concat: tts_001 ({len(d1)/sr1:.2f}s) + tts_002_L1 ({len(d2)/sr1:.2f}s) = {len(combined)/sr1:.2f}s')

# Pad start+end for LTX warmup/closing
tts_combined_padded = LAB / 'tts_001_002_padded.wav'
pad_audio(tts_combined, tts_combined_padded, pad_start=PAD_START, pad_end=PAD_END)
audio_info = sf.info(str(tts_combined_padded))
print(f'  ✓ padded: {audio_info.duration:.2f}s ({PAD_START}s start + {PAD_END}s end)')

# Init = ltx_000_lastframe.png (relay from seg 0, same as current pipeline does for seg 1)
init_b2 = CUT_DIR / 'ltx_000_lastframe.png'
ltx_b2 = LAB / 'ltx_001_002.mp4'
print(f'  → LTX 1-pass on {audio_info.duration:.1f}s with init={init_b2.name}...')
client.free_memory()
img_name = client.copy_to_input(init_b2, 'mounir_b2_init.png')
aud_name = client.copy_to_input(tts_combined_padded, 'mounir_b2_audio.wav')
builder = LTXWorkflowBuilder()
prompt = (builder.set_image(img_name).set_audio(aud_name)
          .set_dimensions(W, H).set_duration(audio_info.duration)
          .set_prompt(LTX_PROMPT).set_fps(30).build())
client.queue(prompt, timeout=1800)
client.extract_latest_video(ltx_b2)
print(f'    ✓ {ltx_b2.name} ({ltx_b2.stat().st_size/1e6:.1f} MB) in {time.time()-t0:.0f}s')

print('\n' + '═' * 60)
print('B1 + B2 LTX runs COMPLETE — outputs in cut_segments/_b1_b2/')
print('═' * 60)
print('  B1: ltx_002_L1_b1.mp4 (replaces ltx_002_L1.mp4 with clean-init regen)')
print('  B2: ltx_001_002.mp4 (1-pass seg 1+2, sidesteps internal cut entirely)')
print('Next: run assembly script to produce v9 (B1) + v10 (B2)')

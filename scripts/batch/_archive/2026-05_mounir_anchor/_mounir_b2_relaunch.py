#!/usr/bin/env python3
"""B2 relaunch — 1-pass seg 1+2 LTX with fixes applied:

1. timeout=3600 (1h) instead of 1800 (30min) — first attempt timed out
2. Clean lastframe init for seg 0 (extracted at t = ltx_000_dur - pad_end - 0.05
   = before fade) instead of the dark `ltx_000_lastframe.png`

Inputs already on disk (no regen):
- _b1_b2/tts_001_002_padded.wav (45.52s)
- ltx_000.mp4 → extract new clean frame
"""
import json, sys, subprocess, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import soundfile as sf
import numpy as np
from shared.comfyui_client import ComfyUIClient, ensure_comfyui
from shared.workflow_builder import LTXWorkflowBuilder

PROJ = ROOT / 'projects/linkedin_talking_selfie'
CUT_DIR = PROJ / 'segments/mounir_laggoune/cut_segments'
LAB = CUT_DIR / '_b1_b2'
PAD_START, PAD_END = 0.5, 0.3
W, H = 768, 1024

script = json.loads((PROJ / 'script_mounir_laggoune.json').read_text())
LTX_PROMPT = script.get('ltx_prompt') or "The man is talking..."

# ─── Step 1: extract clean lastframe of seg 0 (BEFORE fade) ───────────
ltx_000 = CUT_DIR / 'ltx_000.mp4'
ltx_000_dur = float(subprocess.run(
    ['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0', str(ltx_000)],
    capture_output=True, text=True).stdout.strip())
clean_t = ltx_000_dur - PAD_END - 0.05  # before fade zone
clean_init = LAB / 'ltx_000_lastframe_clean.png'
subprocess.run([
    'ffmpeg','-y','-ss', f'{clean_t:.3f}','-i', str(ltx_000),
    '-vframes','1','-q:v','2', str(clean_init),
], capture_output=True, check=True)

from PIL import Image
luma = float(np.array(Image.open(clean_init).convert('L')).mean())
print(f'[init] clean lastframe seg 0 at t={clean_t:.3f}s of ltx_000 ({ltx_000_dur:.3f}s)')
print(f'       → {clean_init.name} (luma={luma:.1f}, expected steady-state ~115-120)')

# ─── Step 2: launch ComfyUI + LTX 1-pass ──────────────────────────────
ensure_comfyui()
client = ComfyUIClient()

tts_combined_padded = LAB / 'tts_001_002_padded.wav'
audio_info = sf.info(str(tts_combined_padded))
ltx_b2 = LAB / 'ltx_001_002.mp4'

print(f'\n[B2] LTX 1-pass on {audio_info.duration:.2f}s with clean init={clean_init.name}')
print(f'     timeout=3600s (1h), output={ltx_b2.name}')
t0 = time.time()
client.free_memory()
img_n = client.copy_to_input(clean_init, 'mounir_b2_init_clean.png')
aud_n = client.copy_to_input(tts_combined_padded, 'mounir_b2_audio.wav')
builder = LTXWorkflowBuilder()
prompt = (builder.set_image(img_n).set_audio(aud_n)
          .set_dimensions(W, H).set_duration(audio_info.duration)
          .set_prompt(LTX_PROMPT).set_fps(30).build())
client.queue(prompt, timeout=3600)
client.extract_latest_video(ltx_b2)
elapsed = time.time() - t0
print(f'\n[B2] ✓ {ltx_b2.name} ({ltx_b2.stat().st_size/1e6:.1f} MB) in {elapsed:.0f}s ({elapsed/60:.1f} min)')

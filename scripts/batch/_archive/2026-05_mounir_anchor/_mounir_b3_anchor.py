#!/usr/bin/env python3
"""B3 — anchor-frame strategy for Mounir.

Idea: extract a single clean frame from seg 0 (mid-segment, between phrases,
NOT in the dark fade), and use this SAME frame as init for ALL subsequent
LTX segments. Eliminates cumulative relay-chain drift + sidesteps the
LTX dark-tail bug entirely.

Pipeline:
  1. Audio analysis on tts_000.wav: find inter-phrase silences (RMS < threshold,
     gap ≥ 0.2s), filter out gaps in the fade zone (t > duration - pad_end - 0.1).
  2. Pick the LAST acceptable silence midpoint = anchor_t (audio time).
  3. Frame in ltx_000 at anchor_t + pad_start (LTX video has 0.5s start offset).
  4. Regen ltx_001 (with tts_001 audio) and ltx_002_L1 (with tts_002_L1 audio)
     both starting from the anchor frame.
  5. Caller assembly script will then concat seg 0 + new ltx_001 + new ltx_002_L1.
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
SEG_DIR = PROJ / 'segments/mounir_laggoune'
CUT_DIR = SEG_DIR / 'cut_segments'
LAB = CUT_DIR / '_b1_b2'  # share dir (already exists)
LAB.mkdir(exist_ok=True)
PAD_START, PAD_END = 0.5, 0.3
W, H = 768, 1024

script = json.loads((PROJ / 'script_mounir_laggoune.json').read_text())
LTX_PROMPT = script.get('ltx_prompt') or "The man is talking..."

def find_anchor_audio_time(audio_path: Path, pad_end: float = 0.3,
                           min_silence_dur: float = 0.2,
                           silence_thresh_db: float = -40.0) -> float:
    """Find the midpoint of the last inter-phrase silence before the fade zone.

    Returns audio time (seconds, in clean TTS frame, before any LTX padding).
    Returns -1 if no acceptable silence found (caller should fall back).
    """
    data, sr = sf.read(str(audio_path))
    if data.ndim > 1:
        data = data.mean(axis=1)
    duration = len(data) / sr

    # RMS over 50ms windows
    win_size = int(0.05 * sr)
    n_wins = len(data) // win_size
    rms = np.array([np.sqrt(np.mean(data[i*win_size:(i+1)*win_size]**2) + 1e-12)
                    for i in range(n_wins)])
    rms_db = 20 * np.log10(rms / (np.max(rms) + 1e-12))

    # Find continuous silence regions
    silent = rms_db < silence_thresh_db
    regions = []
    in_silence = False
    start_w = 0
    for i, s in enumerate(silent):
        if s and not in_silence:
            start_w = i
            in_silence = True
        elif not s and in_silence:
            regions.append((start_w * 0.05, i * 0.05))
            in_silence = False
    if in_silence:
        regions.append((start_w * 0.05, n_wins * 0.05))

    # Filter: dur >= min_silence_dur AND end < (duration - pad_end - 0.1)
    cutoff = duration - pad_end - 0.1
    candidates = [(s, e) for s, e in regions
                  if (e - s) >= min_silence_dur and e < cutoff and s > 0.5]

    print(f'  audio {audio_path.name}: {duration:.2f}s, {len(regions)} silence regions, {len(candidates)} acceptable')
    for i, (s, e) in enumerate(candidates):
        print(f'    [{i}] {s:.2f}-{e:.2f}s ({e-s:.2f}s)')

    if not candidates:
        return -1.0
    s, e = candidates[-1]  # last acceptable
    mid = (s + e) / 2
    print(f'  → anchor at audio_t={mid:.2f}s (mid of last gap [{s:.2f}-{e:.2f}])')
    return mid


def main():
    # Step 1: find anchor audio time
    audio_t = find_anchor_audio_time(CUT_DIR / 'tts_000.wav', pad_end=PAD_END)
    if audio_t < 0:
        print('No acceptable inter-phrase silence found; falling back to t = duration - pad_end - 0.5')
        ltx_000_dur = float(subprocess.run(
            ['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',
             str(CUT_DIR/'ltx_000.mp4')], capture_output=True, text=True).stdout.strip())
        audio_t = ltx_000_dur - PAD_START - PAD_END - 0.5

    # Step 2: extract anchor from ltx_000.mp4 (which has +pad_start offset vs audio)
    ltx_t = audio_t + PAD_START
    anchor = LAB / '_anchor_seg0.png'
    subprocess.run([
        'ffmpeg','-y','-ss', f'{ltx_t:.3f}','-i', str(CUT_DIR/'ltx_000.mp4'),
        '-vframes','1','-q:v','2', str(anchor),
    ], capture_output=True, check=True)
    # Check brightness
    from PIL import Image
    img = np.array(Image.open(anchor).convert('L'))
    print(f'  ✓ anchor extracted at ltx_t={ltx_t:.2f}s → {anchor.name} (luma={img.mean():.1f})')

    # Step 3: regen ltx_001 from anchor + ltx_002_L1 from anchor
    ensure_comfyui()
    client = ComfyUIClient()
    runs = [
        ('seg 1', 'tts_001_padded.wav', 'ltx_001_b3.mp4'),
        ('seg 2 L1', 'tts_002_L1_padded.wav', 'ltx_002_L1_b3.mp4'),
    ]
    for label, padded_audio_name, out_name in runs:
        padded_audio = CUT_DIR / padded_audio_name
        out_path = LAB / out_name
        if not padded_audio.exists():
            print(f'  SKIP {label}: {padded_audio.name} missing')
            continue
        info = sf.info(str(padded_audio))
        print(f'\n  → LTX {label} ({info.duration:.1f}s) from anchor...')
        t0 = time.time()
        client.free_memory()
        img_n = client.copy_to_input(anchor, f'mounir_b3_{label.replace(" ","_")}_init.png')
        aud_n = client.copy_to_input(padded_audio, f'mounir_b3_{label.replace(" ","_")}_aud.wav')
        builder = LTXWorkflowBuilder()
        prompt = (builder.set_image(img_n).set_audio(aud_n)
                  .set_dimensions(W, H).set_duration(info.duration)
                  .set_prompt(LTX_PROMPT).set_fps(30).build())
        client.queue(prompt, timeout=2400)
        client.extract_latest_video(out_path)
        print(f'    ✓ {out_name} ({out_path.stat().st_size/1e6:.1f} MB) in {time.time()-t0:.0f}s')

    print('\n=== B3 DONE — assets in _b1_b2/_anchor_seg0.png + ltx_001_b3.mp4 + ltx_002_L1_b3.mp4 ===')


if __name__ == '__main__':
    main()

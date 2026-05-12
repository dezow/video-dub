#!/usr/bin/env python3
"""
Jeremy 2-pass LTX driver — same selfie (no relay drift), smart split at chunk_02/03 boundary.
Pivot after chunk_02 ("process sans filet") = emotional hook/story → factual stat/pitch.
Resolution kept 800×1000 per user directive.
"""

import sys
from pathlib import Path

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
sys.path.insert(0, str(ROOT))

import soundfile as sf
from PIL import Image as PILImage

from shared.comfyui_client import ComfyUIClient, ensure_comfyui
from shared.ffmpeg_utils import (
    concat_segments,
    depad_video,
    pad_audio,
    pad_audio_end,
    replace_audio,
)
from shared.workflow_builder import LTXWorkflowBuilder

DIR = ROOT / "projects" / "linkedin_talking_selfie" / "segments" / "jeremy_attuil"
OUT = ROOT / "projects" / "linkedin_talking_selfie" / "output"
SELFIE = DIR / "selfie_ltx.png"
LTX_PROMPT = (
    "Vertical portrait shot of a man in his early 40s with dark wavy messy hair and a dark beard "
    "with grey patches, wearing a burgundy red t-shirt under a black jacket, seated in a black mesh "
    "office chair, with an orange-yellow neon LIBEO sign glowing on the wall behind him. He speaks "
    "directly to camera with serious vulnerable intensity that gradually becomes resolute. Lips "
    "clearly articulate each syllable, jaw visibly moving with every word, subtle brow furrow on "
    "painful recollection, mouth softening when he shifts to product pitch. Occasional slow measured "
    "head nods on emphasized words. Eyes locked on camera throughout. Upper body stable, shoulders "
    "relaxed, hands out of frame. Static camera, no pan, no zoom, no lateral motion, no rotation."
)

PAD_START = 0.5
PAD_END = 0.3

with PILImage.open(SELFIE) as img:
    w, h = img.size
w = (w // 8) * 8
h = (h // 8) * 8
print(f"Selfie dims: {w}x{h}")

passes = [
    {"name": "pass1", "tts": DIR / "tts_pass1.wav"},
    {"name": "pass2", "tts": DIR / "tts_pass2.wav"},
]

ensure_comfyui()
client = ComfyUIClient()

final_segments = []
for p in passes:
    name = p["name"]
    tts_path = p["tts"]
    padded = DIR / f"tts_{name}_padded.wav"
    raw_ltx = DIR / f"ltx_{name}_raw.mp4"
    depadded = DIR / f"ltx_{name}_depadded.mp4"
    clean_audio = DIR / f"tts_{name}_endpad.wav"
    seg_out = DIR / f"ltx_{name}_final.mp4"

    tts_info = sf.info(str(tts_path))
    print(f"\n── {name} ── TTS {tts_info.duration:.2f}s")

    if not padded.exists():
        pad_audio(tts_path, padded, pad_start=PAD_START, pad_end=PAD_END)
    pad_info = sf.info(str(padded))
    print(f"  padded: {pad_info.duration:.2f}s")

    if not raw_ltx.exists():
        client.free_memory()
        img_name = client.copy_to_input(SELFIE, f"jeremy_{name}_img.png")
        aud_name = client.copy_to_input(padded, f"jeremy_{name}_aud.wav")
        builder = LTXWorkflowBuilder()
        prompt = (
            builder.set_image(img_name)
            .set_audio(aud_name)
            .set_dimensions(w, h)
            .set_duration(pad_info.duration)
            .set_prompt(LTX_PROMPT)
            .set_fps(30)
            .build()
        )
        print(f"  queuing LTX {name} ({w}x{h}, {pad_info.duration:.1f}s)")
        result = client.queue(prompt, timeout=2400)
        client.extract_latest_video(raw_ltx)
        print(f"  → {raw_ltx.name} ({raw_ltx.stat().st_size / 1e6:.1f} MB)")
    else:
        print(f"  skip LTX (cached {raw_ltx.name})")

    # Depad start only (keep 0.3s tail)
    if not depadded.exists():
        depad_video(raw_ltx, depadded, pad_start=PAD_START, pad_end=0.0)
    # Clean audio = TTS + 0.3s silence tail
    if not clean_audio.exists():
        pad_audio_end(tts_path, clean_audio, pad_end=PAD_END)
    if not seg_out.exists():
        replace_audio(depadded, clean_audio, seg_out)
    print(f"  → {seg_out.name}")
    final_segments.append(seg_out)

# Concat
out_final = OUT / "jeremy_attuil_onepass.mp4"
print(f"\nConcat {len(final_segments)} → {out_final.name}")
concat_segments(final_segments, out_final)
print(f"DONE: {out_final}")

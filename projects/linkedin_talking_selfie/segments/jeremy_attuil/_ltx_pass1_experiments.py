#!/usr/bin/env python3
"""
Jeremy pass 1 LTX experiments — 3 variants to improve 'plate monotone' output.
Pass 2 validated excellent, only pass 1 needs redo.
Keep existing pass 1 intact (ltx_pass1_raw.mp4 etc.) — version outputs as v2a/v2b/v2c.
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
TTS_PASS1 = DIR / "tts_pass1.wav"
TTS_PASS2 = DIR / "tts_pass2.wav"
PASS2_FINAL = DIR / "ltx_pass2_final.mp4"

PAD_START = 0.5
PAD_END = 0.3

# Enhanced emotional prompt for pass 1 (painful story beats)
PROMPT_EMOTIONAL = (
    "Vertical portrait shot of a man in his early 40s with dark wavy messy hair and a dark beard "
    "with grey patches, wearing a burgundy red t-shirt under a black jacket, seated in a black mesh "
    "office chair, with an orange-yellow neon LIBEO sign glowing on the wall behind him. He speaks "
    "with VULNERABLE EMOTIONAL INTENSITY, reliving a painful memory of financial betrayal. His brow "
    "subtly furrows on painful recollections, eyes narrowing with bitter memory, jaw tightening on "
    "moments of injustice. Small involuntary head shakes of disbelief punctuate the story. Lips "
    "clearly articulate each syllable, jaw visibly moving with every word, mouth opens wider on "
    "emphasized beats. Eyes occasionally break contact briefly (looking down or away) when "
    "remembering painful details, then return to camera. Reactive micro-expressions flow naturally "
    "— eyebrows raising on shocking details, mouth tightening on bitter ones. Upper body stable, "
    "shoulders tense with suppressed emotion, hands out of frame. Static camera, no pan, no zoom, "
    "no lateral motion, no rotation."
)

# Max-expressive variant
PROMPT_ANIMATED = (
    "Vertical portrait shot of a man in his early 40s with dark wavy messy hair and a dark beard "
    "with grey patches, wearing a burgundy red t-shirt under a black jacket, seated in a black mesh "
    "office chair, with an orange-yellow neon LIBEO sign glowing on the wall behind him. He speaks "
    "with highly animated expressive delivery — VERY ALIVE FACE with continuously reactive "
    "micro-expressions. Eyebrows move reactively, raising on surprising details, furrowing on "
    "painful ones. Eyes WIDEN slightly on shocking reveals, NARROW on bitter moments. Mouth "
    "clearly articulates each syllable with strong lip movement, jaw visibly dropping on "
    "emphasized words. Subtle head nods and shakes punctuate emotional beats. Expression visibly "
    "shifts between emotions as he talks. Eyes locked on camera with intensity throughout. "
    "Upper body stable, shoulders relaxed, hands out of frame. Static camera, no pan, no zoom, "
    "no lateral motion, no rotation."
)

VARIANTS = [
    {"name": "v2a", "prompt": PROMPT_EMOTIONAL, "seed": 42},
    {"name": "v2b", "prompt": PROMPT_EMOTIONAL, "seed": 777},
    {"name": "v2c", "prompt": PROMPT_ANIMATED, "seed": 42},
]

with PILImage.open(SELFIE) as img:
    w, h = img.size
w = (w // 8) * 8
h = (h // 8) * 8
print(f"Selfie dims: {w}x{h}")

ensure_comfyui()
client = ComfyUIClient()

# Pre-pad pass1 audio once (reuse)
padded_p1 = DIR / "tts_pass1_padded.wav"
if not padded_p1.exists():
    pad_audio(TTS_PASS1, padded_p1, pad_start=PAD_START, pad_end=PAD_END)
pad_info = sf.info(str(padded_p1))
print(f"pass1 padded: {pad_info.duration:.2f}s")

# Pre-pad pass1 end-only audio (for replace_audio after depad)
clean_p1 = DIR / "tts_pass1_endpad.wav"
if not clean_p1.exists():
    pad_audio_end(TTS_PASS1, clean_p1, pad_end=PAD_END)

for v in VARIANTS:
    name = v["name"]
    raw = DIR / f"ltx_pass1_{name}_raw.mp4"
    depadded = DIR / f"ltx_pass1_{name}_depadded.mp4"
    seg_final = DIR / f"ltx_pass1_{name}_final.mp4"
    output_full = OUT / f"jeremy_attuil_onepass_{name}.mp4"

    print(f"\n── variant {name} (seed={v['seed']}, prompt len={len(v['prompt'])}) ──")

    if not raw.exists():
        client.free_memory()
        img_name = client.copy_to_input(SELFIE, f"jeremy_p1_{name}_img.png")
        aud_name = client.copy_to_input(padded_p1, f"jeremy_p1_{name}_aud.wav")
        builder = LTXWorkflowBuilder()
        prompt = (
            builder.set_image(img_name)
            .set_audio(aud_name)
            .set_dimensions(w, h)
            .set_duration(pad_info.duration)
            .set_prompt(v["prompt"])
            .set_fps(30)
            .build()
        )

        # Override both RandomNoise nodes with variant's seed
        for nid, node in prompt.items():
            if node.get("class_type") == "RandomNoise":
                node["inputs"]["noise_seed"] = v["seed"]

        print(f"  queuing LTX pass1_{name}")
        result = client.queue(prompt, timeout=2400)
        client.extract_latest_video(raw)
        print(f"  → {raw.name} ({raw.stat().st_size / 1e6:.1f} MB)")
    else:
        print(f"  skip (cached {raw.name})")

    if not depadded.exists():
        depad_video(raw, depadded, pad_start=PAD_START, pad_end=0.0)
    if not seg_final.exists():
        replace_audio(depadded, clean_p1, seg_final)
    print(f"  → {seg_final.name}")

    # Concat this variant's pass1 with original pass2
    print(f"  concat with pass2 → {output_full.name}")
    concat_segments([seg_final, PASS2_FINAL], output_full)
    print(f"  DONE: {output_full} ({output_full.stat().st_size / 1e6:.1f} MB)")

print("\nALL 3 VARIANTS DONE")

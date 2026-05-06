# Requirements per venv

The project uses **4 isolated venvs** because their ML stacks (torch, transformers
versions) conflict. Don't try to merge them.

## Setup from scratch

```bash
cd /media/adam/ssd1to/ClaudeCode_video-dub

# Main venv (viewer, generators, ffmpeg, Whisper) — most active dev
python3.10 -m venv .venv
.venv/bin/pip install -r requirements/main.txt
.venv/bin/pip install -e .[dev]    # editable + pytest/ruff/black

# Qwen3 TTS — strict transformers==4.57.3
python3.10 -m venv .venv_qwen_tts
.venv_qwen_tts/bin/pip install -r requirements/qwen_tts.txt

# ComfyUI server
python3.10 -m venv .venv_comfyui
.venv_comfyui/bin/pip install -r requirements/comfyui.txt

# Avatar (MuseTalk) — rare, optional
python3.10 -m venv .venv_avatar
# .venv_avatar/bin/pip install -r requirements/avatar.txt   # not yet captured
```

## Snapshots

| File | Captured | Venv | Purpose |
|---|---|---|---|
| `main.txt` | 2026-05-06 | `.venv/` | Viewer + generators + Whisper + ffmpeg |
| `qwen_tts.txt` | 2026-05-06 | `.venv_qwen_tts/` | Qwen3-TTS-12Hz-1.7B-CustomVoice |
| `comfyui.txt` | 2026-05-06 | `.venv_comfyui/` | ComfyUI server (Klein + LTX + Flux2) |
| `avatar.txt` | — (TBD) | `.venv_avatar/` | MuseTalk (lip-sync), rarely used |

## Refresh after dependency changes

```bash
.venv/bin/pip freeze --exclude-editable > requirements/main.txt
.venv_qwen_tts/bin/pip freeze > requirements/qwen_tts.txt
.venv_comfyui/bin/pip freeze > requirements/comfyui.txt
git add requirements/*.txt
git commit -m "Refresh pinned deps after <reason>"
```

## Why pinned (not range)

ML stacks regress silently on minor version bumps. Qwen3 TTS in particular
demands `transformers==4.57.3` exactly — the next minor breaks the cloning
mode. Pinning is what reproducibility costs us.

## Critical pins (DO NOT bump without testing)

| Package | Pin | Why |
|---|---|---|
| `transformers` | 4.57.3 | Qwen3 TTS regression on later versions |
| `torch` | 2.6.0+cu124 (qwen_tts), 2.4+ (main/comfyui) | CUDA 12.4 only, RTX 3090 |
| `faster-whisper` | latest stable | Whisper word-timestamps API stable |
| `soundfile` | 0.12+ / 0.13+ | librosa-free WAV I/O |

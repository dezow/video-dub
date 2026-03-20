# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Local video dubbing pipeline (TikTok/YouTube Shorts) — no Docker. Six independent Python bricks, each testable standalone, coordinated by `orchestrator.py`.

**Target hardware:** RTX 3090 24 GB, CUDA 12.4, Ubuntu 22.04, 64 GB RAM.

## Installation

**Always use the install script for TTS** — it pins torch/transformers in the correct order to avoid dependency conflicts:

```bash
python3 -m venv .venv && source .venv/bin/activate
bash 04_tts/install_chatterbox.sh   # installs PyTorch → Chatterbox → bricks 01-03 → repins transformers
pip install -r 05_aligner/requirements.txt
pip install -r 06_renderer/requirements.txt
```

System deps: `ffmpeg sox libsox-dev`

## Running the Pipeline

```bash
# Full pipeline (fr → en)
python orchestrator.py \
  --input workspace/input/video.mp4 \
  --voice workspace/input/reference_voice.wav \
  --src-lang fr --tgt-lang en

# Resume from step N using an existing job_id (avoids reprocessing heavy models)
python orchestrator.py \
  --input workspace/input/video.mp4 \
  --voice workspace/input/reference_voice.wav \
  --job-id <id> --start-from 4
```

Key orchestrator options: `--subtitle-style tiktok|youtube|minimal`, `--bgm-volume`, `--voice-volume`, `--exaggeration` (Chatterbox 0.3-0.7), `--cfg-weight` (Chatterbox 0.4-0.7), `--no-pause`.

## Testing Individual Bricks

Each brick exposes a `main()` CLI and a callable function. Run standalone:

```bash
python 01_separator/separator.py --video workspace/input/video.mp4 --job-id test01
python 02_asr/asr.py --audio workspace/intermediate/test01/vocals.wav --lang fr --job-id test01
python 03_translator/translator.py --transcript workspace/intermediate/test01/source_transcript.json --src-lang fr --tgt-lang en --job-id test01
python 04_tts/tts.py --translated workspace/intermediate/test01/translated_en.json --reference workspace/input/reference_voice.wav --tgt-lang en --job-id test01
python 05_aligner/aligner.py --audio workspace/intermediate/test01/dubbed_audio.wav --text workspace/intermediate/test01/translated_en.json --lang en --job-id test01
python 06_renderer/renderer.py --video workspace/input/video.mp4 --dubbed workspace/intermediate/test01/dubbed_audio.wav --background workspace/intermediate/test01/background.wav --subs workspace/intermediate/test01/subtitles.ass --job-id test01
```

## Architecture

### Data Flow

```
video.mp4 → [01] → vocals.wav + background.wav
vocals.wav → [02] → source_transcript.json   [{text, start, end, words:[{word, start, end}]}]
source_transcript.json → [03] → translated_<lang>.json   (same schema, words:[])
translated_<lang>.json + reference_voice.wav → [04] → dubbed_audio.wav
dubbed_audio.wav + translated_<lang>.json → [05] → subtitles.ass + subtitles.srt
video.mp4 + dubbed_audio.wav + background.wav + subtitles.ass → [06] → <job_id>_dubbed.mp4
```

All intermediate files live under `workspace/intermediate/<job_id>/`. Output goes to `workspace/output/`.

### Brick → Orchestrator Contract

Each brick exposes a public function with a consistent signature:

| File | Function | Returns |
|------|----------|---------|
| `01_separator/separator.py` | `separate(video_path, job_id)` | `SeparateResult` |
| `02_asr/asr.py` | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| `03_translator/translator.py` | `translate(transcript_path, job_id, src_lang, tgt_lang)` | `TranslateResult` |
| `04_tts/tts.py` | `synthesize(translated_path, job_id, reference_voice_path, tgt_lang, ...)` | `SynthesizeResult` |
| `05_aligner/aligner.py` | `align(audio_path, text_path, job_id, language, subtitle_style)` | `AlignResult` |
| `06_renderer/renderer.py` | `render(video_path, dubbed_audio_path, background_audio_path, subtitles_ass_path, job_id, ...)` | `RenderResult` |

Return types are dataclasses defined in `shared/models.py`.

### Orchestrator State Persistence

`orchestrator.py` loads modules dynamically via `importlib.util` (the `XX_name/` directory naming prevents direct imports). After each step, it writes `workspace/intermediate/<job_id>/state.json` containing paths from completed steps. `--start-from N` skips steps 1..N-1 and reads state from that JSON.

### Model Caching

Each brick caches its model as a module-level `_model` singleton (e.g., `_model = None` / `get_model()`). Whisper/NLLB download to `workspace/.cache/`. CUDA memory is explicitly freed with `gc.collect()` + `torch.cuda.empty_cache()` after each brick completes.

### Configuration

`shared/config.py` is the single source of truth. All values can be overridden with environment variables:

| Env var | Default | Effect |
|---------|---------|--------|
| `ASR_MODEL` | `large-v3` | Whisper model size |
| `TRANSLATOR_BACKEND` | `nllb` | `nllb` or `ollama` |
| `NLLB_MODEL` | `facebook/nllb-200-3.3B` | HuggingFace model ID |
| `OLLAMA_MODEL` | `llama3.1:8b` | Ollama model name |
| `TTS_MAX_CHARS_PER_CHUNK` | `220` | Chatterbox anti-hallucination chunk size |
| `BGM_VOLUME` | `0.07` | Background music gain |
| `VOICE_VOLUME` | `1.15` | Dubbed voice gain |

Language codes are ISO 639-1 (`fr`, `en`, `zh`, etc.). `NLLB_LANG_MAP` in `shared/config.py` maps them to BCP-47 NLLB tokens.

### TTS Anti-Hallucination Strategy (Chatterbox)

Chatterbox degrades above ~220 characters. `04_tts/tts.py` applies: segment-by-segment synthesis, text chunking at sentence/clause boundaries (`_split_text()`), proportional silence gaps between segments, and post-filtering of audio chunks < 50 ms.

### Renderer

FFmpeg burns in subtitles (hardcoded ASS, compatible with TikTok/Reels upload). Audio is mixed as `amix` of voiced dub + background music, truncated to dubbed audio length (`duration=first`).

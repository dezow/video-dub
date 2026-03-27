# Video Dubbing & Short Production Pipeline

Local pipeline for dubbing, subtitling, and producing TikTok/YouTube Shorts — no Docker, no paid APIs. Combines ComfyUI (ML inference) with Python post-production (FFmpeg, Remotion).

**Hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## Architecture

The system has three execution modes that share the same models and caches:

```
                    ┌─────────────────────────────────┐
                    │   orchestrate_short.py           │
                    │   (unified orchestrator)         │
                    └──────────┬──────────────────────┘
                               │
              ┌────────────────┼────────────────┐
              ▼                ▼                ▼
     ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
     │  ComfyUI API │ │ Legacy bricks│ │ CLI legacy   │
     │  (ML nodes)  │ │ (direct call)│ │ orchestrator │
     └──────────────┘ └──────────────┘ └──────────────┘
              │                │                │
              └────────────────┼────────────────┘
                               ▼
                      workspace/.cache/
                    (shared model weights)
```

### Unified orchestrator (`orchestrate_short.py`)

Produces a complete short from a YouTube URL:

```
1. Download (yt-dlp)                    → video.mp4
2. Separate vocals/background           → vocals.wav + background.wav
3. ASR transcription                    → source_transcript.json (14+ segments)
4. Reformulation (optional, Ollama)     → reformulated text
5. TTS voice cloning (XTTS2)           → dubbed_audio.wav (atempo-aligned)
6. Forced alignment + subtitles         → subtitles.ass + emojis.json
7. Presenter video (optional, LTX-2.3) → presenter.mp4
8. Final render (FFmpeg)                → short with blur, subs, presenter overlay
```

```bash
source .venv_comfyui/bin/activate

# Full pipeline (global audio stretch, ASS subtitles)
python orchestrate_short.py \
  --url "https://www.youtube.com/shorts/VIDEO_ID" \
  --voice workspace/input/voices/qwen3_presets/reporter_q01_sobre_095_00001_.flac

# With Remotion subtitles
python orchestrate_short.py \
  --url "https://www.youtube.com/shorts/VIDEO_ID" \
  --voice workspace/input/voices/qwen3_presets/reporter_q01_sobre_095_00001_.flac \
  --subtitle-mode videowizard --subtitle-template hormozi

# Resume from step 5
python orchestrate_short.py --job-id abc123 --start-from 5
```

**Key parameters:**

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--stretch-mode` | `global`, `per-segment`, `none` | `global` | Audio duration alignment |
| `--subtitle-mode` | `ass`, `videowizard` | `ass` | Subtitle rendering engine |
| `--subtitle-template` | `hormozi`, `hormoziemoji`, `mrbeast`, `viral`, `tiktok`... | `hormozi` | Subtitle style |
| `--skip-presenter` | flag | off | Skip LTX presenter generation |
| `--skip-reformulate` | flag | off | Use raw ASR text without reformulation |
| `--start-from` | 1-7 | 1 | Resume from step N |
| `--duration` | seconds | 12.0 | Presenter video duration |

---

## Environments

| Env | Torch | Purpose |
|-----|-------|---------|
| `.venv_comfyui/` | 2.11+cu128 | **Primary** — ComfyUI + all models + legacy bricks |
| `.venv/` | 2.6+cu124 | Chatterbox TTS only (transformers conflict) |
| `.venv_qwen_tts/` | 2.6+cu124 | Qwen3 VoiceDesign subprocess |
| `.venv_kokoro/` | CPU | Kokoro-82M subprocess |
| `.venv_avatar/` | 2.5+cu124 | MuseTalk lip-sync |

**Design principle:** `.venv_comfyui` is the main environment. Additional venvs exist only when dependency conflicts make merging impossible. Subprocess isolation is used for conflicting packages. All venvs share model caches via `workspace/.cache/`.

---

## ComfyUI nodes

12 custom nodes in `comfyui/custom_nodes/comfyui-pipeline/`:

### Audio/Video

| Node | Description |
|------|-------------|
| **Pipeline Video Load** | Download YouTube/TikTok + extract audio |
| **Pipeline Separator** | Demucs vocal/background separation |
| **Pipeline ASR** | Whisper transcription with word timestamps |
| **Pipeline Subtitles** | Forced alignment + ASS/SRT generation |

### Text

| Node | Description |
|------|-------------|
| **Pipeline Lang Detect** | Auto-detect language (langdetect) |
| **Pipeline Translate** | M2M100 or Ollama translation |
| **Pipeline Reformulate** | Ollama text reformulation |

### TTS (one node per backend)

| Node | Model | Languages | Voice source |
|------|-------|-----------|-------------|
| **Pipeline TTS — XTTS2** | Coqui XTTS2 | 17 languages | Reference WAV (clone) |
| **Pipeline TTS — F5** | F5-TTS v1 | English | Reference WAV (clone) |
| **Pipeline TTS — Chatterbox** | Chatterbox | English | Reference WAV (subprocess) |
| **Pipeline TTS — Qwen3** | Qwen3 VoiceDesign | 10 languages | Text description (no ref needed) |
| **Pipeline TTS — Kokoro** | Kokoro-82M | 9 languages | 55 predefined voices |

**Voice design workflow:** Use Qwen3 to generate a voice you like (stochastic, one-shot). Save the WAV. Use XTTS2 to clone that voice consistently across all runs.

**Qwen3 presets:** `reporter_sobre`, `reporter_bfm`, `reporter_dynamique`, `reporter_sharp` — validated French reporter voices in `workspace/input/voices/qwen3_presets/`.

### VRAM management

All in-process nodes integrate `comfy.model_management`:
- `free_memory()` before loading models (signals VRAM needs to ComfyUI)
- `soft_empty_cache()` after inference (cleanup for next node)
- XTTS2/F5: offload to CPU after use (`model.to("cpu")`)
- Whisper: `unload_model()` (CTranslate2 custom allocator)
- M2M100: `.to("cpu")` after translation

This prevents OOM when chaining TTS → LTX-2.3 (23.8 GB staged).

### Programmatic execution

```bash
# Queue a saved workflow via API
python comfyui/run_workflow.py comfyui/user/default/workflows/my_workflow.json

# Dry-run (print API format without submitting)
python comfyui/run_workflow.py my_workflow.json --dry-run
```

`run_workflow.py` handles ComfyUI components (packed subgraphs), V3 dynamic combos, and Reroute bypass.

---

## Legacy CLI pipeline

The original CLI interface. Still functional, useful for testing individual bricks.

```bash
source .venv/bin/activate

# Full pipeline
python orchestrator.py --no-pause

# Resume from step 4
python orchestrator.py --job-id <id> --start-from 4

# Individual bricks
python 01_separator/separator.py --video input.mp4 --job-id test
python 02_asr/asr.py --audio vocals.wav --lang fr --job-id test
python 03_translator/translator.py --transcript transcript.json --src-lang fr --tgt-lang en --job-id test
python 04_tts/tts.py --translated translated_en.json --reference ref_voice.wav --tgt-lang en --job-id test
python 05_aligner/aligner.py --audio dubbed.wav --text translated_en.json --lang en --job-id test
python 06_renderer/renderer.py --video input.mp4 --dubbed dubbed.wav --background bg.wav --subs subs.ass --job-id test
python 07_videowizard/videowizard.py --clean-video clean.mp4 --segments segments.json --job-id test --template hormozi
```

### Brick contract

| Brick | Function | Returns |
|-------|----------|---------|
| `01_separator` | `separate(video_path, job_id)` | `SeparateResult` |
| `02_asr` | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| `03_translator` | `translate(transcript_path, job_id, src, tgt)` | `TranslateResult` |
| `04_tts` | `synthesize(translated_path, job_id, ref, lang)` | `SynthesizeResult` |
| `05_aligner` | `align(audio_path, text_path, job_id, lang, style)` | `AlignResult` |
| `06_renderer` | `render(video, dubbed, bg, subs, job_id, ...)` | `RenderResult` |
| `07_videowizard` | `render_with_subtitles(clean_video, segments, job_id, template)` | `VideoWizardResult` |

Types in `shared/models.py`. Config in `shared/config.py` (env var overrides).

---

## Subtitle engines

### ASS (FFmpeg burn-in)

Built-in, no external dependency. Styles: `hormozi` (word-level pop animation + color cycling), `tiktok`, `youtube`, `minimal`.

### VideoWizard (Remotion/React)

Animated templates rendered server-side via Remotion. Templates: `hormozi`, `hormoziemoji`, `mrbeast`, `mrbeastemoji`, `viral`, `hyperdynamic`, `minimal`, `modern`, `highlight`, `colorshift`.

Requires Node.js + Remotion server (`video_wizard_test/`).

---

## Video layout (9:16, 1080x1920)

```
y=0    ┌──────────────────────┐
       │   BLUR ZONE (656px)  │ ← Presenter overlay or blur
       │                      │
y=656  ├──────────────────────┤
       │  CENTER ZONE (608px) │ ← Original content (preserved)
       │                      │
y=1264 ├──────────────────────┤
       │   BLUR ZONE (656px)  │ ← Subtitles + emojis
       │                      │
y=1920 └──────────────────────┘
```

The renderer crops the center zone from the source video, creates a blurred full-frame background, overlays the center, then burns subtitles in the lower zone. Optional presenter video is scaled and centered in the upper zone.

---

## Installation

### ComfyUI environment (primary)

```bash
python3 -m venv .venv_comfyui && source .venv_comfyui/bin/activate

# Core
pip install torch==2.11.0+cu128 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install -r comfyui/requirements.txt

# Pipeline deps
pip install faster-whisper demucs f5-tts TTS transformers sentencepiece \
            langdetect soundfile yt-dlp accelerate
```

### Legacy CLI environment

```bash
python3 -m venv .venv && source .venv/bin/activate
bash 04_tts/install_chatterbox.sh
pip install -r 05_aligner/requirements.txt
```

### System deps

```bash
sudo apt install ffmpeg sox libsox-dev
```

### Launch ComfyUI

```bash
bash launch_comfyui.sh   # → http://localhost:8188
```

---

## Workspace structure

```
workspace/
├── .cache/                          # Shared model weights (~25 GB)
│   ├── huggingface/                 # HF_HOME (Whisper, NLLB, transformers)
│   ├── torch/                       # TORCH_HOME (Demucs)
│   ├── tts/                         # Coqui XTTS2
│   ├── whisper/                     # faster-whisper models
│   ├── comfyui/                     # ComfyUI checkpoints, LoRAs, VAE
│   └── twemoji/                     # Twemoji SVGs (on-demand)
├── input/
│   ├── voices/qwen3_presets/        # Validated voice references
│   ├── downloads/                   # yt-dlp cache
│   └── avatar/                      # Face references (MuseTalk, EchoMimic)
├── intermediate/<job_id>/
│   ├── state.json                   # Resume state
│   ├── vocals.wav, background.wav   # Step 1
│   ├── source_transcript.json       # Step 2
│   ├── dubbed_audio.wav             # Step 4
│   ├── subtitles.ass, .srt          # Step 5
│   ├── emojis.json                  # Step 5
│   ├── videowizard_segments.json    # Step 5
│   └── clean_dubbed.mp4             # Step 6 (for videowizard)
└── output/
    ├── <job_id>_dubbed.mp4          # ASS render
    └── <job_id>_hormozi_dubbed.mp4  # VideoWizard render
```

---

## Configuration

### `config.yaml` (CLI orchestrator)

Full reference for the legacy CLI pipeline. Key sections: `input`, `models`, `tts`, `subtitles`, `emojis`, `audio`, `video_layout`, `output`, `avatar`, `echomimic`.

### `shared/config.py`

Single source of truth for defaults. All values overridable via environment variables:

```bash
ASR_MODEL=large-v3
TRANSLATOR_BACKEND=nllb          # nllb | ollama
NLLB_MODEL=facebook/nllb-200-3.3B
OLLAMA_MODEL=llama3.1:8b
TTS_MAX_CHARS_PER_CHUNK=120
BGM_VOLUME=0.07
VOICE_VOLUME=1.15
```

### VRAM budget (RTX 3090 24 GB)

| Model | VRAM | Offloaded after use |
|-------|------|-------------------|
| Demucs htdemucs_ft | ~1 GB | Subprocess (auto) |
| Whisper large-v3 | ~3 GB | `unload_model()` |
| M2M100-418M | ~0.8 GB | `.to("cpu")` |
| XTTS2 | ~2 GB | `.to("cpu")` |
| F5-TTS | ~1.5 GB | `.to("cpu")` |
| LTX-2.3 (video gen) | ~23.8 GB | ComfyUI managed |

Sequential pipeline: each model loads, runs, offloads. Peak VRAM = single largest model.

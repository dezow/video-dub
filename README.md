# Video Dubbing & Content Production Pipeline

Full-stack local AI pipeline for video dubbing, voice cloning, image/video generation, and producing YouTube/TikTok content. No Docker, no paid APIs.

**Hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## What it does

Four production workflows across four project types:

| Project | Type | Pipeline |
|---------|------|----------|
| **bebe_animaux** | Episode (scenes+lines) | Script → TTS → Flux2 images → LTX video → Assembly |
| **fraise_vs_avocat** | Episode (scenes+lines) | Script → TTS → Flux2 images → LTX video → Assembly |
| **linkedin_talking_selfie** | LinkedIn (segments) | Selfie → TTS → LTX animation → Cut/Concat |
| **microlearning_youtube** | Micro-learning (shots) | Script → SDXL Turbo images → TTS → Preview |

---

## Quick Start

```bash
# Install
python3 -m venv .venv && source .venv/bin/activate
bash 04_tts/install_chatterbox.sh
pip install -r 05_aligner/requirements.txt
pip install -r 06_renderer/requirements.txt

# Start services
bash launch_comfyui.sh                    # → http://localhost:8188
python storyboard_viewer.py --port 8765   # → http://localhost:8765

# View all projects
open http://localhost:8765
```

---

## Project Structure

```
├── orchestrator.py              # Main dubbing pipeline (6 bricks)
├── storyboard_viewer.py         # Unified web viewer (all projects)
│
├── 01_separator/                # Demucs vocal separation
├── 02_asr/                      # Faster-Whisper ASR
├── 03_translator/               # NLLB/Ollama translation
├── 04_tts/                      # TTS engines
│   ├── tts_qwen_raw.py          # VoiceDesign (voice from text description)
│   ├── tts_qwen_clone.py        # Voice cloning (from reference WAV)
│   └── tts_qwen_customvoice.py  # 9 built-in speakers + instruct control
├── 05_aligner/                  # Subtitle alignment
├── 06_renderer/                 # FFmpeg video renderer
│
├── shared/                      # Shared modules
│   ├── asset_discovery.py       # Unified asset discovery (all project types)
│   ├── script_schema.py         # Script format normalizer (4 formats → Shot)
│   ├── tracking.py              # Verdict tracking (approved/passable/rejected)
│   ├── asset_registry.py        # Asset lineage registry
│   ├── comfyui_client.py        # ComfyUI API client
│   ├── workflow_builder.py      # LTX + Flux2 + SDXL Turbo builders
│   ├── ffmpeg_utils.py          # Audio/video utilities
│   ├── config.py                # Global config
│   └── guidelines.py            # Production rules
│
├── scripts/
│   ├── generators/              # Content generation scripts
│   │   ├── generate_project.py  # Dialogue video generation
│   │   ├── generate_linkedin.py # LinkedIn talking selfie
│   │   └── ...
│   └── batch/                   # Batch processing / overnight
│       ├── run_overnight_batch.py
│       └── ...
│
├── projects/                    # All project data
│   ├── bebe_animaux/            # Episode: baby animals series
│   ├── fraise_vs_avocat/        # Episode: fruit drama series
│   ├── linkedin_talking_selfie/ # LinkedIn posts animated
│   └── microlearning_youtube/   # YouTube micro-learning channel
│
├── comfyui/                     # ComfyUI installation
└── workspace/                   # Model cache + intermediates
    └── .cache/comfyui/          # Checkpoints, LoRAs, VAEs
```

---

## Storyboard Viewer

The viewer (`storyboard_viewer.py`) provides a unified interface for ALL project types:

- **Unified renderer** — one `generate_page_html()` handles episodes, LinkedIn, and micro-learning
- **AssetDiscovery** — auto-discovers images, videos, audio by scanning directories (no hardcoded paths)
- **Script normalization** — 4 formats (`scenes[]`, `shots[]`, `segments[]`, `lines[]`) normalized to `Shot` list
- **Verdict system** — approve/passable/reject per variant with persistence
- **Voice refs bar** — voice references displayed at top of every page
- **Per-shot audio** — click image plays the narration for that specific shot
- **A-F variants** — multiple image proposals per shot with visual comparison

---

## AI Models

### Image Generation
| Model | Usage | Location |
|-------|-------|----------|
| Flux 2 Dev FP8 | Episode scene images (9:16 vertical) | `workspace/.cache/comfyui/diffusion_models/` |
| SDXL Turbo FP16 | Micro-learning illustrations (fast, 4 steps) | `workspace/.cache/comfyui/checkpoints/` |
| DoodleRedmond LoRA | Hand-drawn notebook doodle style | `workspace/.cache/comfyui/loras/` |

### Video Generation
| Model | Usage |
|-------|-------|
| LTX 2.3 | Image-to-video with audio-conditioned lip sync |

### TTS
| Engine | Usage |
|--------|-------|
| Qwen3 VoiceDesign | Create unique voices from text description |
| Qwen3 Clone | Clone a reference voice onto new text |
| Qwen3 CustomVoice | 9 built-in speakers with instruct control |
| XTTS2, Chatterbox, F5, Kokoro | Alternative engines |

---

## Virtual Environments

| Venv | Purpose |
|------|---------|
| `.venv/` | Main pipeline, viewer, generators |
| `.venv_comfyui/` | ComfyUI server |
| `.venv_qwen_tts/` | Qwen3 TTS (strict transformers==4.57.3) |
| `.venv_avatar/` | MuseTalk face lip-sync |

---

## Documentation

- **`ARCHITECTURE.md`** — detailed technical architecture, script formats, naming conventions
- **`CLAUDE.md`** — instructions for Claude Code AI assistant
- **`projects/*/DIRECTION_ARTISTIQUE.md`** — per-project visual style guides
- **`projects/*/GUIDE_PRODUCTION.md`** — per-project production guides

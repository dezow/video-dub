# Video Dubbing & Content Production Pipeline

Full-stack local AI pipeline for video dubbing, voice cloning, image/video generation, and producing YouTube/TikTok content. No Docker, no paid APIs.

**Hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## What it does

Four production workflows across four project types:

| Project | Type | Pipeline |
|---------|------|----------|
| **microlearning_youtube** | Micro-learning (shots) | Script → Qwen3 Clone ICL → Klein 4B/Flux images → Review → Assembly |
| **bebe_animaux** | Episode dialogue (scenes+lines) | Script → Qwen3 TTS → Flux2 images → LTX video → Assembly |
| **fraise_vs_avocat** | Episode dialogue (scenes+lines) | Script → Qwen3 TTS → Flux2 images → LTX video → Assembly |
| **linkedin_talking_selfie** | LinkedIn (segments) | Selfie → Qwen3 Clone → LTX animation → Cut/Concat |

---

## Current Production Status

### Micro-Learning YouTube (active)
| Episode | Shots | Images F | Images E | Audio (3 voix) | Status |
|---------|-------|----------|----------|----------------|--------|
| ep02 dopamine | 104 | — | — | 3/3 | Script rewrite, images pending |
| ep03 anxiété | 146 | 146/146 | 35 | 3/3 | **Reference** — do not modify |
| ep04 confiance | 115 | 115/115 | 11 | 3/3 | F complete, E fallback done |
| ep05 procrastination | 122 | 122/122 | — | 3/3 | F complete |
| ep06 sommeil | 130 | 130/130 | — | 3/3 | F complete |
| ep07 mémoire | 130 | 130/130 | — | 3/3 | F complete |

### Other Projects (paused)
- **Pawfect Drama** (bebe_animaux): s01e01 "Le Secret de Kiwi" — 16 lines, 15/16 video approved, v8 final
- **Les Fruits de l'Amour** (fraise_vs_avocat): s01e01 "Le Confessionnal" — 10 lines, in progress
- **LinkedIn Talking Selfie**: Mounir Laggoune (v3 final), Julien Song, Thomas Pesquet

---

## Quick Start

```bash
# Install
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Start services
bash launch_comfyui.sh                    # → http://localhost:8188
python storyboard_viewer.py --port 8765   # → http://localhost:8765

# Microlearning audio (kill ComfyUI first — GPU conflict)
python scripts/batch/clone_icl_all.py --episode v03_anxiete

# Microlearning assembly
python scripts/generators/assemble_microlearning.py --project microlearning_youtube --episode v03_anxiete --voice deep600
```

---

## Project Structure

```
├── orchestrator.py              # Main dubbing pipeline (6 bricks)
├── storyboard_viewer.py         # Unified web viewer (all projects)
│
├── 00_downloader/               # TikTok/YouTube batch downloader
├── 01_separator/                # Demucs vocal separation
├── 02_asr/                      # Faster-Whisper ASR
├── 03_translator/               # NLLB/Ollama translation
├── 04_tts/                      # TTS engines
│   ├── tts_qwen_raw.py          # VoiceDesign (voice from text description)
│   ├── tts_qwen_clone.py        # Voice cloning — Clone ICL (from ref WAV + transcription)
│   └── tts_qwen_customvoice.py  # 9 built-in speakers + instruct control
├── 05_aligner/                  # Subtitle alignment
├── 06_renderer/                 # FFmpeg video renderer
├── 07_videowizard/              # Remotion video templates
├── 08_avatar/                   # MuseTalk face lip-sync
├── 09_echomimic/                # EchoMimic V2 semi-body avatar (draft)
│
├── shared/                      # 23 shared modules
│   ├── asset_discovery.py       # Unified asset finding — ALWAYS use this
│   ├── script_schema.py         # Script normalizer (4 formats → Shot dataclass)
│   ├── tracking.py              # Verdict tracking (approved/passable/rejected)
│   ├── asset_registry.py        # Asset lineage registry
│   ├── comfyui_client.py        # ComfyUI API client
│   ├── workflow_builder.py      # Flux2 + Klein 4B + SDXL Turbo + LTX workflow builders
│   ├── audio_segmenter.py       # Whisper-based narration segmentation
│   ├── project_state.py         # Global project state aggregation
│   ├── naming.py                # Single source of truth for file naming
│   ├── ffmpeg_utils.py          # Audio/video utilities
│   ├── config.py                # Global config + env var overrides
│   ├── guidelines.py            # Production rules with validators
│   └── ... (11 more modules)
│
├── scripts/
│   ├── generators/              # Content generation
│   │   ├── assemble_microlearning.py  # Full voice + images → YouTube MP4
│   │   ├── generate_project.py        # Dialogue video generation
│   │   ├── generate_linkedin.py       # LinkedIn talking selfie
│   │   └── generate_voice_samples.py  # Voice design exploration
│   └── batch/                   # Batch / overnight processing
│       ├── clone_icl_all.py           # Audio: 3 voices × N episodes (ICL chunked)
│       ├── generate_v05_v07_images.py # Image: Flux/Klein batch generation
│       └── run_overnight_microlearning.py  # Full overnight pipeline
│
├── projects/                    # All project data
│   ├── microlearning_youtube/   # YouTube micro-learning channel (ACTIVE)
│   │   ├── DIRECTION_ARTISTIQUE.md  # Complete style guide
│   │   ├── CHECKLIST_PRODUCTION.md  # Step-by-step production checklist
│   │   ├── scripts/                 # Episode scripts (JSON)
│   │   ├── segments/                # Per-episode assets (images, audio, manifests)
│   │   └── tracking.json            # Verdicts and selections
│   ├── bebe_animaux/            # Pawfect Drama (PAUSED)
│   ├── fraise_vs_avocat/        # Les Fruits de l'Amour (PAUSED)
│   └── linkedin_talking_selfie/ # LinkedIn posts animated (PAUSED)
│
├── comfyui/                     # ComfyUI installation + 35 blueprints
└── workspace/.cache/            # Model cache (checkpoints, LoRAs, VAEs, diffusion models)
```

---

## Storyboard Viewer

The viewer (`storyboard_viewer.py`) provides a unified interface for ALL project types:

- **Index page** — tabular dashboard with per-episode asset counts, channel pills (approved/generated), voice progress bars, video progress
- **Unified renderer** — one `generate_page_html()` handles episodes, LinkedIn, and micro-learning
- **AssetDiscovery** — auto-discovers images, videos, audio by scanning directories (no hardcoded paths)
- **Script normalization** — 4 formats (`scenes[]`, `shots[]`, `segments[]`, `lines[]`) normalized to `Shot` list
- **Verdict system** — approve (green) / passable (orange) / reject (red) per variant with JSON persistence
- **Channel filters** — checkbox toggles A/B/C/D/E/F with localStorage persistence
- **Voice selector** — full continuous audio playback per voice (deep600, deep800, youtube500)
- **E/F prompt toggle** — view Klein (F) and Flux (E) prompts inline per shot
- **Cache-buster** — `?t={mtime}` on all assets prevents stale browser cache

---

## AI Models

### Image Generation
| Model | Channel | Speed | Usage |
|-------|---------|-------|-------|
| **Klein 4B** | F (default) | ~6s/img | Micro-learning production (4 steps, CFG 1.0, geometric prompts) |
| Flux 2 Dev FP8 | E (fallback) | ~80s/img | Micro-learning fallback + dialogue scenes (10 steps, CFG 3.5) |
| SDXL Turbo FP16 | A-D (legacy) | ~4s/img | Exploration only (DoodleRedmond LoRA) |

### Video Generation
| Model | Usage |
|-------|-------|
| LTX 2.3 FP8 | Image-to-video with audio-conditioned lip sync (720×1280 vertical) |

### TTS (Voice)
| Engine | Mode | Usage |
|--------|------|-------|
| **Qwen3 Clone ICL** | ref WAV + transcription | **Production default** — all microlearning + LinkedIn voice cloning |
| Qwen3 VoiceDesign | text description → voice | Voice exploration only (NOT reproducible between sessions) |
| Qwen3 CustomVoice | built-in speakers | Alternative voices |

**Audio pipeline:** Split text into ~700 char chunks → Clone ICL each chunk (max_tokens=2048) → Trim 0.4s from start of each chunk → Concatenate → `full_voice_{voice}.wav`

---

## Lineage & Manifests

Every project has traceable asset provenance:

| Manifest | Location | Tracks |
|----------|----------|--------|
| `voice_manifest_{voice}.json` | `segments/{episode}/` | TTS model, params, ref audio, duration, chars |
| `_channel_F_manifest.json` | `segments/{episode}/` | Klein 4B generation params (steps, CFG, seed) |
| `_channel_E_manifest.json` | `segments/{episode}/` | Flux Dev generation params |
| `ltx_manifest.json` | `segments/{speaker}/` | LTX iterations, relay frames, depadded versions |
| `output_manifest.json` | `output/` | All final videos with dates and selection |
| `tracking.json` | project root | Verdicts (approved/rejected/passable) per line per channel |

---

## Virtual Environments

| Venv | Purpose | Key constraint |
|------|---------|----------------|
| `.venv/` | Main pipeline, viewer, generators | Default |
| `.venv_comfyui/` | ComfyUI server | Separate torch build |
| `.venv_qwen_tts/` | Qwen3 TTS | STRICT transformers==4.57.3, ~8 GB VRAM |
| `.venv_avatar/` | MuseTalk face lip-sync | Separate deps |

**Critical:** ComfyUI and TTS cannot run simultaneously (GPU conflict). Kill one before starting the other.

---

## Documentation

- **`CLAUDE.md`** — instructions for Claude Code AI assistant
- **`projects/microlearning_youtube/DIRECTION_ARTISTIQUE.md`** — complete micro-learning style guide
- **`projects/microlearning_youtube/CHECKLIST_PRODUCTION.md`** — step-by-step episode production checklist
- **`projects/*/PRODUCTION_NOTES.md`** — per-project production notes and learnings

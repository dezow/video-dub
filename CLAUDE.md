# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Multi-project content production pipeline. Four project types: episode-based dialogue videos (bebe_animaux, fraise_vs_avocat), LinkedIn talking selfies, and YouTube micro-learning. Unified viewer for all project types.

**Target hardware:** RTX 3090 24 GB, CUDA 12.4, Ubuntu 22.04, 64 GB RAM.

## Key Architecture Principles

1. **AssetDiscovery** (`shared/asset_discovery.py`) — ALWAYS use this for finding assets. Never hardcode file paths or glob patterns in viewer/generator code.
2. **Script normalization** (`shared/script_schema.py`) — All 4 script formats (scenes, shots, segments, lines) are normalized to `Shot` dataclass. Use `normalize_script()`.
3. **Unified viewer** (`storyboard_viewer.py`) — ONE `generate_page_html()` function handles ALL project types. Never add project-type-specific generators.
4. **Lineage tracking** — Every validated asset MUST have its generation parameters documented (seed, prompt, model, CLI command). See `DIRECTION_ARTISTIQUE.md` in each project.
5. **Voice refs are LOCKED** — Validated voice references must NEVER be overwritten. Version instead.

## Project Structure

```
├── orchestrator.py              # Main dubbing pipeline
├── storyboard_viewer.py         # Unified web viewer
├── 00_downloader/               # TikTok/YouTube batch downloader
├── 01_separator/ → 06_renderer/ # Core dubbing bricks (standalone)
├── 04_tts/                      # TTS engines (VoiceDesign, Clone, CustomVoice)
├── 07_videowizard/              # Remotion video templates
├── 08_avatar/                   # MuseTalk face lip-sync
├── 09_echomimic/                # EchoMimic V2 semi-body avatar (draft)
├── shared/                      # 22 shared modules (see below)
├── scripts/generators/          # Content generation scripts
├── scripts/batch/               # Batch/overnight processing
├── projects/                    # All project data + configs + scripts + segments
├── comfyui/                     # ComfyUI installation
└── workspace/.cache/            # Model cache (checkpoints, loras, vae)
```

### Shared Modules (`shared/*.py`)

| Module | Purpose |
|--------|---------|
| `asset_discovery` | Asset finding (images, audio, video) — ALWAYS use this |
| `asset_registry` | Complete asset tracking registry |
| `audio_segmenter` | Segment narration audio into per-shot clips (Whisper) |
| `blur_detect` | Automatic blur zone detection in vertical video |
| `comfyui_client` | Unified ComfyUI API client |
| `config` | Central configuration, env var overrides, cache paths |
| `ffmpeg_utils` | extract_last_frame, concat_segments, etc. |
| `frame_extractor` | Frame extraction (time/dialogue modes) |
| `guidelines` | Production rules with validators (raises on violation) |
| `intro_outro` | Intro/outro generation for episodes |
| `models` | Lightweight dataclasses for inter-brick exchange |
| `music_mixer` | Music selection and mixing |
| `naming` | Single source of truth for asset file naming |
| `post_effects` | Transitions, zoom, color grading |
| `project_state` | Global project state aggregation |
| `script_schema` | Script normalization (4 formats → Shot dataclass) |
| `sfx_mixer` | Sound effect placement and mixing |
| `take_scorer` | Automatic quality scoring for video take variants |
| `text_splitter` | Text → timed segments for cut video generation |
| `tracking` | Generation tracking / lineage metadata |
| `vision_describer` | Ollama vision for frame descriptions |
| `workflow_builder` | LTX + Flux2 workflow builders |

## Running

```bash
# Viewer (all projects)
python storyboard_viewer.py --port 8765

# ComfyUI
bash launch_comfyui.sh

# Dubbing pipeline
python orchestrator.py --input video.mp4 --voice ref.wav --src-lang fr --tgt-lang en

# Generators (now in scripts/)
python scripts/generators/generate_project.py --project bebe_animaux
python scripts/generators/generate_linkedin.py --project julien_song
```

## Virtual Environments

| Venv | Purpose | Key constraint |
|------|---------|----------------|
| `.venv/` | Main (viewer, generators, bricks) | Default |
| `.venv_comfyui/` | ComfyUI server | Separate torch build |
| `.venv_qwen_tts/` | Qwen3 TTS | STRICT transformers==4.57.3 |
| `.venv_avatar/` | MuseTalk lip-sync | Separate deps |

**Critical:** Never mix venvs. TTS scripts MUST run under `.venv_qwen_tts/`. ComfyUI MUST run under `.venv_comfyui/`.

**Critical:** ALL file writes MUST go to `/media/adam/ssd1to/` (the project SSD). NEVER write to the OS disk (`/tmp`, `/home`, or anywhere outside the SSD). Temp files, logs, test outputs — everything stays on `ssd1to`.

## Script Formats (4 types, all JSON)

```python
from shared.script_schema import normalize_script
shots = normalize_script(script_dict)  # → list[Shot] regardless of format
```

| Format | Key | Projects | Example |
|--------|-----|----------|---------|
| `scenes[].lines[]` | Episode dialogue | bebe_animaux, fraise_vs_avocat | scenes with image_prompt + lines with speaker+text |
| `shots[]` | Micro-learning | microlearning_youtube | flat shots with section, image_prompt, duration_est |
| `segments[]` | LinkedIn | linkedin_talking_selfie | text blocks with emotion |
| `lines[]` | Legacy flat | — | simple speaker+text list |

## Asset Discovery

```python
from shared.asset_discovery import AssetDiscovery
disco = AssetDiscovery("bebe_animaux", "s01e01")
shots = disco.get_shots()           # Normalized Shot list
images = disco.get_images(1)        # {A: [...], B: [...], ...}
videos = disco.get_videos(1)        # {A: [...]}
voices = disco.get_voices()         # Available voice options
voice_refs = disco.get_voice_refs() # Character voice references
```

## Naming Conventions

| Project type | Images | Audio | Video |
|-------------|--------|-------|-------|
| Episode | `scene_{NN}_v{N}.png` | `{NNN}_{speaker}.wav` | `{NNN}_{speaker}_ltx_v{N}.mp4` |
| Microlearning | `shot_{NN}_{style}_s{seed}.png` | `shot_{NN}_voice_{name}.wav` | — |
| LinkedIn | `selfie.jpeg` / `selfie_ltx.png` | `tts_{backend}_full.wav` | `seg_{NNN}_ltx.mp4` |

## Model Cache

ALL models in `workspace/.cache/`:
- `comfyui/checkpoints/` — Flux 2 Dev, SDXL Turbo
- `comfyui/loras/` — DoodleRedmond, SketchStyle
- `comfyui/diffusion_models/` — LTX video
- `huggingface/` — Whisper, NLLB, Qwen3

**Never download models to other locations.**

## Critical Rules

- **INTERDICTION ABSOLUE de supprimer des assets** — jamais de rm, unlink, ou suppression de PNG, WAV, ou tout fichier généré sans permission EXPLICITE de l'utilisateur. Les images ne sont JAMAIS corrompues — si le viewer montre la mauvaise image, c'est un problème de mapping, pas du fichier. Toujours copier, jamais déplacer ou supprimer.
- **Never delete validated outputs** — version instead (v1, v2, v3...)
- **Validated voice refs are LOCKED** — never regenerate, never overwrite
- **All model caches under `workspace/.cache/`** — respect disk constraints
- **Test before commit** — verify viewer pages render correctly for ALL project types
- **Viewer must auto-discover** — no manual path patching. If a new file exists, the viewer finds it.

## LINEAGE (CRITICAL — read this every time)

**Every asset must have traceable lineage AT ALL TIMES.** This is non-negotiable.

### What lineage means:
- For every generated file (image, audio, video), you MUST be able to answer:
  - What prompt/text was used?
  - What model/script generated it?
  - What seed/parameters?
  - What source files were inputs?
  - When was it generated?
  - Does it match the CURRENT version of the script?

### How to maintain lineage:
1. **Manifests** : `voice_manifest_{voice}.json` for every full TTS audio
2. **Timings** : `voice_timings_{voice}.json` for every segmentation
3. **Script match** : manifest `full_text_chars` MUST equal current script chars. If not, regenerate.
4. **Prompts in scripts** : `flux_prompt`, `flux_prompt_B`, `flux_prompt_C` stored per-shot — the EXACT prompt sent to the model
5. **Seeds in filenames** : `shot_01_flux_A.png` = seed 42, `_B` = seed 500, `_C` = seed 700
6. **Style in scripts** : `flux_style_prefix/suffix`, `image_style_prefix/suffix` stored at script level
7. **Pen description** : `pen_description` stored at script level

### Before EVERY generation:
- Verify manifest matches current script
- If mismatch → regenerate the full TTS first, then segment
- Check the DIRECTION_ARTISTIQUE.md for current guidelines
- Never generate with stale prompts/parameters

### After EVERY generation:
- Save/update the manifest
- Verify the output exists and has reasonable size
- Log what was generated in the batch log

## Brick → Orchestrator Contract

10 bricks total (00-09). Core dubbing bricks (01-06) expose public functions:

| Brick | Function | Returns |
|-------|----------|---------|
| `00_downloader` | `download(url, registry_path)` | Downloaded video path |
| `01_separator` | `separate(video_path, job_id)` | `SeparateResult` |
| `02_asr` | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| `03_translator` | `translate(transcript_path, job_id, src, tgt)` | `TranslateResult` |
| `04_tts` | `synthesize(translated_path, job_id, ref, tgt, ...)` | `SynthesizeResult` |
| `05_aligner` | `align(audio_path, text_path, job_id, lang, style)` | `AlignResult` |
| `06_renderer` | `render(video, dubbed, bg, subs, job_id, ...)` | `RenderResult` |
| `07_videowizard` | Remotion video templates | — |
| `08_avatar` | MuseTalk face lip-sync (`.venv_avatar`) | — |
| `09_echomimic` | EchoMimic V2 semi-body avatar (draft) | — |

## Configuration

`shared/config.py` — env var overrides:

| Var | Default | Purpose |
|-----|---------|---------|
| `ASR_MODEL` | `large-v3` | Whisper model |
| `TRANSLATOR_BACKEND` | `nllb` | nllb or ollama |
| `TTS_MAX_CHARS_PER_CHUNK` | `120` | Chatterbox chunk size |
| `BGM_VOLUME` | `0.07` | Background music gain |

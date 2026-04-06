# Architecture -- Video-Dub Pipeline

## Project Structure

```
ClaudeCode_video-dub/
├── orchestrator.py              # Main dubbing pipeline (chains bricks 01-06)
├── storyboard_viewer.py         # Unified web viewer for all project types
├── deep_video_analysis.py       # Video -> storyboard (ASR + frames + vision)
├── run_all_variants.py          # Batch variant runner
├── test_all_models.py           # Model testing utility
├── launch_comfyui.sh            # ComfyUI launch script
│
├── 00_downloader/               # TikTok/YouTube batch downloader
├── 01_separator/                # Audio/video separation (Demucs htdemucs_ft)
├── 02_asr/                      # Speech recognition (faster-whisper large-v3)
├── 03_translator/               # Translation (NLLB-200-3.3B or Ollama)
├── 04_tts/                      # TTS engines (see below)
├── 05_aligner/                  # Audio alignment, exports videowizard_segments.json
├── 06_renderer/                 # Final video rendering (clean + native)
├── 07_videowizard/              # Remotion-based subtitle templates
├── 08_avatar/                   # MuseTalk face-only lip-sync
├── 09_echomimic/                # EchoMimic V2 semi-body avatar (draft quality)
│
├── scripts/
│   ├── generators/              # Content generation scripts
│   └── batch/                   # Batch/overnight processing scripts
│
├── shared/                      # Shared modules
├── projects/                    # All project data + configs + scripts
├── comfyui/                     # ComfyUI installation (standalone)
└── workspace/                   # Working data + model cache
```

## Bricks (10)

| Brick | Directory | Purpose | Engine |
|-------|-----------|---------|--------|
| 00 | `00_downloader/` | TikTok/YouTube batch downloader | yt-dlp |
| 01 | `01_separator/` | Audio/video separation | Demucs htdemucs_ft |
| 02 | `02_asr/` | Speech recognition | faster-whisper large-v3 |
| 03 | `03_translator/` | Translation | NLLB-200-3.3B or Ollama |
| 04 | `04_tts/` | Text-to-speech | Qwen3 VoiceDesign + Clone, XTTS2, Chatterbox, F5-TTS |
| 05 | `05_aligner/` | Subtitle alignment | Exports videowizard_segments.json |
| 06 | `06_renderer/` | Final video rendering | FFmpeg (clean + native modes) |
| 07 | `07_videowizard/` | Subtitle templates | Remotion |
| 08 | `08_avatar/` | Face-only lip-sync | MuseTalk |
| 09 | `09_echomimic/` | Semi-body avatar | EchoMimic V2 (draft quality) |

### Brick Contract

Each brick exposes a public function called by `orchestrator.py`:

| Brick | Function | Returns |
|-------|----------|---------|
| 01 | `separate(video_path, job_id)` | `SeparateResult` |
| 02 | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| 03 | `translate(transcript_path, job_id, src, tgt)` | `TranslateResult` |
| 04 | `synthesize(translated_path, job_id, ref, tgt, ...)` | `SynthesizeResult` |
| 05 | `align(audio_path, text_path, job_id, lang, style)` | `AlignResult` |
| 06 | `render(video, dubbed, bg, subs, job_id, ...)` | `RenderResult` |

### TTS Engines (04_tts/)

| File | Engine | Notes |
|------|--------|-------|
| `tts.py` | Chatterbox | Main entry point |
| `tts_raw.py` | XTTS2 | Voice cloning |
| `tts_qwen_raw.py` | Qwen3 VoiceDesign | Voice from text description |
| `tts_qwen_clone.py` | Qwen3 Clone | Clone from reference (default FR) |
| `tts_qwen_customvoice.py` | Qwen3 CustomVoice | 9 built-in speakers + instruct |
| `tts_f5.py` | F5-TTS | Alternative engine |
| `tts_kokoro_raw.py` | Kokoro | Experimental |
| `tts_voxtral_raw.py` | Voxtral | Experimental |

## Scripts

### Generators (`scripts/generators/`)

| Script | Purpose |
|--------|---------|
| `generate_project.py` | Dialogue video generation (close-up + split-screen) |
| `generate_linkedin.py` | LinkedIn talking selfie (full mode) |
| `generate_linkedin_cut.py` | LinkedIn talking selfie (cut mode) |
| `generate_concepts.py` | Concept video generation |
| `generate_voice_samples.py` | Batch voice reference generation |
| `generate_storyboard.py` | Storyboard generation |
| `generate_flux2_tests.py` | Flux2 model testing |
| `assemble_microlearning.py` | Microlearning final assembly |

### Batch (`scripts/batch/`)

| Script | Purpose |
|--------|---------|
| `run_overnight_batch.py` | Overnight batch production |
| `run_overnight_microlearning.py` | Overnight microlearning batch |
| `orchestrate_short.py` | Short video orchestration |
| `generate_v02_bc.py` | V02 B/C variant generation |
| `regenerate_v02_audio.py` | V02 audio regeneration |
| `regen_v02_voices.py` | V02 voice regeneration |

## Shared Modules (`shared/`)

| Module | Purpose |
|--------|---------|
| `asset_discovery.py` | Unified asset discovery for all project types |
| `asset_registry.py` | Asset lineage registry (model, prompt, seed, params) |
| `audio_segmenter.py` | Audio segmentation utilities |
| `blur_detect.py` | Blur detection for video frames |
| `comfyui_client.py` | ComfyUI API client |
| `config.py` | Global config (env vars, cache paths) |
| `ffmpeg_utils.py` | Audio/video FFmpeg utilities |
| `frame_extractor.py` | Frame extraction from video |
| `guidelines.py` | Production rules (LTX padding, etc.) |
| `intro_outro.py` | Intro/outro generation |
| `models.py` | Return type dataclasses |
| `music_mixer.py` | Background music mixing |
| `naming.py` | File naming conventions |
| `post_effects.py` | Post-processing effects |
| `project_state.py` | Global project status aggregator |
| `script_schema.py` | Script format normalizer (Shot dataclass) |
| `sfx_mixer.py` | Sound effects mixing |
| `take_scorer.py` | Take quality scoring |
| `text_splitter.py` | Text splitting utilities |
| `tracking.py` | Verdict tracking (tracking.json) |
| `vision_describer.py` | Ollama vision for frame descriptions |
| `workflow_builder.py` | LTX + Flux2 + SDXL Turbo workflow builders |

## Projects

| Project | Type | Script format | Path |
|---------|------|---------------|------|
| `bebe_animaux` | Episode dialogue | `scenes[].lines[]` | `projects/bebe_animaux/` |
| `fraise_vs_avocat` | Episode dialogue | `scenes[].lines[]` | `projects/fraise_vs_avocat/` |
| `microlearning_youtube` | Micro-learning | `shots[]` | `projects/microlearning_youtube/` |
| `linkedin_talking_selfie` | LinkedIn selfie | `segments[]` | `projects/linkedin_talking_selfie/` |
| `scenes_antiques` | Concept | -- | `projects/scenes_antiques/` |
| `tentafruits_analysis` | Analysis | -- | `projects/tentafruits_analysis/` |
| `tentafruits_analysis_1min` | Analysis | -- | `projects/tentafruits_analysis_1min/` |

## Script Formats

All scripts are JSON. Four formats exist, unified by `shared/script_schema.normalize_script()` into a flat `list[Shot]`.

### 1. Scene-based (`scenes[].lines[]`) -- bebe_animaux, fraise_vs_avocat

```json
{
  "episode": "s01e01",
  "scenes": [
    {
      "scene_id": 1,
      "image_prompt": "...",
      "lines": [
        {"speaker": "kiwi", "text": "Salut, c'est moi Kiwi."}
      ]
    }
  ]
}
```

### 2. Shots (`shots[]`) -- microlearning_youtube

```json
{
  "episode": "v02",
  "format": "shots",
  "shots": [
    {
      "id": 1,
      "section": "hook",
      "text": "Tu te reveilles, t'as pas envie.",
      "image_prompt": "...",
      "duration_est": 4
    }
  ]
}
```

### 3. Segments (`segments[]`) -- linkedin_talking_selfie

```json
{
  "post_id": "mounir_laggoune_priorite",
  "segments": [
    {"text": "Ma priorite ce trimestre...", "emotion": "professional"}
  ]
}
```

### 4. Flat lines (`lines[]`) -- legacy

```json
{
  "lines": [
    {"speaker": "narrator", "text": "..."}
  ]
}
```

## Virtual Environments

| Venv | Purpose | Key constraint |
|------|---------|----------------|
| `.venv/` | Main (viewer, generators, bricks 00-09) | Default |
| `.venv_comfyui/` | ComfyUI server | Separate torch build |
| `.venv_qwen_tts/` | Qwen3 TTS (VoiceDesign, Clone, CustomVoice) | `transformers==4.57.3` strictly |
| `.venv_avatar/` | MuseTalk face-only lip-sync | Separate deps |

Additional venvs exist on disk but are not actively used:

| Venv | Status |
|------|--------|
| `.venv_echomimic/` | EchoMimic V2 (draft, poor quality) |
| `.venv_kokoro/` | Kokoro TTS (unused) |
| `.venv_voxtral/` | Voxtral TTS (unused) |

**Rule:** Never mix venvs. TTS scripts MUST run under `.venv_qwen_tts/`. ComfyUI MUST run under `.venv_comfyui/`.

## Key Architecture Principles

1. **AssetDiscovery** (`shared/asset_discovery.py`) -- All asset lookups go through this. Never hardcode paths or glob patterns in viewer/generator code.
2. **Script normalization** (`shared/script_schema.py`) -- All 4 script formats normalize to `list[Shot]` via `normalize_script()`.
3. **Unified viewer** (`storyboard_viewer.py`) -- One `generate_page_html()` function handles all project types. No project-type-specific generators.
4. **Lineage tracking** -- Every validated asset must have its generation parameters documented (seed, prompt, model, CLI command).
5. **Voice refs are LOCKED** -- Validated voice references must never be overwritten. Version instead.
6. **ComfyUI is the target** -- CLI image/video generation is legacy. ComfyUI workflows via `shared/comfyui_client.py` are the standard.
7. **Never delete validated outputs** -- Version instead (v1, v2, v3...).

## Asset Discovery

`shared/asset_discovery.AssetDiscovery` provides unified asset discovery:

```python
from shared.asset_discovery import AssetDiscovery
disco = AssetDiscovery("bebe_animaux", "s01e01")
shots = disco.get_shots()           # Normalized Shot list
images = disco.get_images(1)        # {A: [...], B: [...], ...}
videos = disco.get_videos(1)        # {A: [...]}
voices = disco.get_voices()         # Available voice options
voice_refs = disco.get_voice_refs() # Character voice references
```

- Reads `config.json` to detect project type
- Reads script and normalizes to `Shot` list via `script_schema`
- Scans directories with glob patterns (never hardcoded filenames)
- Auto-detects highest version (`_v9` > `_v8` > ... > `_v1`)

## Naming Conventions

### Episode projects (bebe_animaux, fraise_vs_avocat)

```
scene_{NN}_v{N}.png              # Scene image (versioned)
{NNN}_{speaker}.wav              # TTS audio
{NNN}_{speaker}_padded_v{N}.wav  # Padded for LTX
{NNN}_{speaker}_ltx_v{N}.mp4    # LTX video
voice_ref_{speaker}.wav          # Voice reference (LOCKED)
```

### Microlearning (shots)

```
shot_{NN}_{style}_s{seed}.png    # Shot image variant
shot_{NN}_voice_{name}.wav       # Per-shot TTS
```

### LinkedIn

```
selfie.jpeg / selfie_ltx.png    # Source image
tts_{backend}_full.wav           # Full TTS
cut_segments/tts_{NNN}.wav       # Per-segment TTS
cut_segments/ltx_{NNN}.mp4       # Per-segment LTX video
```

## Tracking and Registry

- `tracking.json` -- Per-line verdicts (approved / passable / rejected) with version info
- `asset_registry.json` -- Full asset lineage (model, prompt, seed, params, sources)
- Both are per-project, stored in `projects/{project_id}/`

## Model Cache

All models stored under `workspace/.cache/`:

| Directory | Contents |
|-----------|----------|
| `comfyui/checkpoints/` | Flux 2 Dev, SDXL Turbo |
| `comfyui/loras/` | DoodleRedmond, SketchStyle |
| `comfyui/diffusion_models/` | LTX video model |
| `comfyui/clip/` | CLIP models |
| `comfyui/clip_vision/` | CLIP vision models |
| `comfyui/controlnet/` | ControlNet models |
| `comfyui/text_encoders/` | Text encoders |
| `comfyui/upscale_models/` | Upscale models |
| `comfyui/vae/` | VAE models |
| `huggingface/` | Whisper, NLLB, Qwen3 TTS |
| `torch/` | PyTorch hub cache |
| `whisper/` | Whisper model cache |
| `tts/` | TTS model cache |

**Rule:** Never download models to other locations. All caches under `workspace/.cache/`.

## Configuration

`shared/config.py` exports env var overrides:

| Var | Default | Purpose |
|-----|---------|---------|
| `ASR_MODEL` | `large-v3` | Whisper model size |
| `TRANSLATOR_BACKEND` | `nllb` | nllb or ollama |
| `TTS_MAX_CHARS_PER_CHUNK` | `220` | Chatterbox chunk size |
| `BGM_VOLUME` | `0.07` | Background music gain |

## Hardware Target

- GPU: RTX 3090 24 GB
- CUDA: 12.4
- OS: Ubuntu 22.04
- RAM: 64 GB

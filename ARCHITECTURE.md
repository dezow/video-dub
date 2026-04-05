# Architecture — Video-Dub Pipeline

## Project Structure

```
ClaudeCode_video-dub/
├── orchestrator.py              # Main dubbing pipeline (6 bricks)
├── storyboard_viewer.py         # Web viewer for all projects
├── generate_project.py          # Dialogue video generation
├── generate_linkedin.py         # LinkedIn talking selfie (full mode)
├── generate_linkedin_cut.py     # LinkedIn talking selfie (cut mode)
├── generate_concepts.py         # Concept video generation
├── generate_voice_samples.py    # Batch voice reference generation
├── run_overnight_batch.py       # Overnight batch production
│
├── 01_separator/                # Demucs vocal separation
├── 02_asr/                      # Faster-Whisper ASR
├── 03_translator/               # NLLB/Ollama translation
├── 04_tts/                      # TTS engines (Qwen3, XTTS2, Chatterbox, F5)
│   ├── tts_qwen_raw.py          # VoiceDesign (voice from description)
│   ├── tts_qwen_clone.py        # Voice cloning (clone from reference)
│   └── tts_qwen_customvoice.py  # 9 built-in speakers + instruct
├── 05_aligner/                  # Subtitle alignment
├── 06_renderer/                 # FFmpeg video renderer
│
├── shared/                      # Shared utilities
│   ├── asset_discovery.py       # Unified asset discovery (all project types)
│   ├── script_schema.py         # Script format normalizer (Shot dataclass)
│   ├── tracking.py              # Verdict tracking (tracking.json)
│   ├── asset_registry.py        # Asset lineage registry
│   ├── comfyui_client.py        # ComfyUI API client
│   ├── workflow_builder.py      # LTX + Flux2 + SDXL Turbo workflow builders
│   ├── ffmpeg_utils.py          # Audio/video utilities
│   ├── naming.py                # File naming conventions
│   ├── config.py                # Global config (env vars)
│   ├── guidelines.py            # Production rules (LTX padding, etc.)
│   ├── project_state.py         # Global project status aggregator
│   ├── frame_extractor.py       # Frame extraction from video
│   ├── vision_describer.py      # Ollama vision for frame descriptions
│   └── models.py                # Return type dataclasses
│
├── projects/                    # All project data
│   ├── bebe_animaux/            # Episode-based (scenes+lines)
│   ├── fraise_vs_avocat/        # Episode-based (scenes+lines)
│   ├── linkedin_talking_selfie/ # LinkedIn (segments)
│   └── microlearning_youtube/   # Micro-learning (shots)
│
├── comfyui/                     # ComfyUI installation
└── workspace/                   # Working data
    ├── .cache/comfyui/          # Model cache (checkpoints, loras, vae)
    ├── intermediate/            # Dubbing pipeline intermediates
    └── output/                  # Dubbing pipeline outputs
```

## Script Formats

All scripts are JSON. Four formats exist, unified by `shared/script_schema.normalize_script()`:

### 1. Scene-based (bebe_animaux, fraise_vs_avocat)
```json
{
  "episode": "s01e01",
  "title": "Le Secret de Kiwi",
  "scenes": [
    {
      "scene_id": 1,
      "description": "CONFESSIONNAL — Kiwi seul",
      "image_prompt": "...",
      "ltx_prompt": "...",
      "lines": [
        {"speaker": "kiwi", "text": "Salut, c'est moi Kiwi."}
      ]
    }
  ]
}
```

### 2. Shots (microlearning_youtube)
```json
{
  "episode": "v02",
  "title": "Pourquoi t'as plus envie de rien",
  "format": "shots",
  "shots": [
    {
      "id": 1,
      "section": "hook",
      "text": "Tu te réveilles, t'as pas envie.",
      "image_prompt": "A tired stick figure...",
      "duration_est": 4
    }
  ]
}
```

### 3. Segments (linkedin_talking_selfie)
```json
{
  "post_id": "mounir_laggoune_priorite",
  "author": "Mounir Laggoune",
  "segments": [
    {"text": "Ma priorité ce trimestre...", "emotion": "professional"}
  ],
  "ltx_prompt": "The man is talking..."
}
```

### 4. Flat lines (legacy)
```json
{
  "lines": [
    {"speaker": "narrator", "text": "..."}
  ]
}
```

## Naming Conventions

### Episode projects (bebe_animaux, fraise_vs_avocat)
```
{NNN}_{speaker}.wav              # TTS audio
{NNN}_{speaker}_padded_v{N}.wav  # Padded for LTX
{NNN}_{speaker}_ltx_v{N}.mp4    # LTX video
{NNN}_{speaker}_ltx_v{N}_clean.mp4  # Cleaned version
scene_{NN}.png                   # Scene image
scene_{NN}_v{N}.png              # Scene image version
voice_ref_{speaker}.wav          # Voice reference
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
cut_segments/ltx_{NNN}.mp4       # Per-segment LTX
cut_segments/depadded_{NNN}_v2_clean.mp4  # Final segments
```

## Virtual Environments

| Venv | Purpose | Key packages |
|------|---------|-------------|
| `.venv/` | Main pipeline (bricks 01-06, viewer, generators) | torch, faster-whisper, soundfile |
| `.venv_comfyui/` | ComfyUI server | torch, xformers, comfyui |
| `.venv_qwen_tts/` | Qwen3 TTS (VoiceDesign, Clone, CustomVoice) | transformers==4.57.3 |
| `.venv_avatar/` | MuseTalk face lip-sync | torch, musetalk |
| `.venv_echomimic/` | EchoMimic V2 (draft) | torch, echomimic |
| `.venv_kokoro/` | Kokoro TTS (unused) | kokoro |
| `.venv_voxtral/` | Voxtral TTS (unused) | voxtral |

## Asset Discovery

`shared/asset_discovery.AssetDiscovery` provides unified asset discovery:
- Reads `config.json` → detects project type
- Reads script → normalizes to `Shot` list via `script_schema`
- Scans directories with glob patterns (not hardcoded filenames)
- Auto-detects highest version (`_v9` > `_v8` > ... > `_v1`)
- Returns normalized dataclasses (`ImageAsset`, `VideoAsset`, etc.)

## Tracking & Registry

- `tracking.json` — per-line verdicts (approved/passable/rejected) with version info
- `asset_registry.json` — full asset lineage (model, prompt, seed, params, sources)
- Both per-project, in `projects/{project_id}/`

## Model Cache

All models stored under `workspace/.cache/`:
- `comfyui/checkpoints/` — Flux 2 Dev, SDXL Turbo
- `comfyui/loras/` — DoodleRedmond, SketchStyle
- `comfyui/diffusion_models/` — LTX video model
- `huggingface/` — Whisper, NLLB, Qwen3 TTS

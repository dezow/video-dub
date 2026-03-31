# Video Dubbing & Short Production Pipeline

Full-stack local AI pipeline for dubbing, subtitling, image/video generation, and producing TikTok/YouTube Shorts. 18 ComfyUI nodes, 7 TTS engines, 3 generation models. No Docker, no paid APIs.

**Hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## What it does

```
Text/URL → Download → Separate → Transcribe → Translate → Voice Clone →
           Subtitle → Generate Image → Generate Video → Render → Short
```

Five production workflows:

| Workflow | Command | Output |
|----------|---------|--------|
| **Dub a YouTube Short** | `python orchestrate_short.py --url <URL>` | Dubbed short with subtitles + presenter |
| **Generate a dialogue video** | `python generate_project.py --project fraise_vs_avocat` | Multi-speaker animated dialogue (relay-frame) |
| **LinkedIn talking selfie** | `python generate_linkedin.py --project julien_song` | Voice-cloned animated selfie video |
| **Deep video analysis** | `python deep_video_analysis.py --url <URL> --output analysis/` | Storyboard JSON + frames + ASR |
| **Generate voice samples** | `python generate_voice_samples.py --preset reporter_sharp --seeds 42-51` | 10 voice WAVs + registry |

---

## ComfyUI Nodes (18)

All available in ComfyUI at http://localhost:8188 — search "Pipeline" in the node browser.

### Image Generation

| Node | Model | Description |
|------|-------|-------------|
| **Pipeline Flux 2 — Image** | Flux 2 Dev FP8 (32B) | Ultra-realistic image generation. 1024×1024 default. |

### Video Generation

| Node | Model | Description |
|------|-------|-------------|
| **Pipeline Wan 2.2 — Text to Video** | Wan 2.2 14B MoE FP8 | Text → video. Dual-expert (high/low noise). Lightning LoRA 4-step option. |
| **Pipeline Wan 2.2 — Image to Video** | Wan 2.2 14B MoE FP8 | Image + text → animated video. Uses CLIP Vision. |

### TTS (7 engines)

| Node | Model | Languages | Voice source | Quality |
|------|-------|-----------|-------------|---------|
| **Pipeline TTS — Qwen3** | Qwen3 VoiceDesign 1.7B | 10 langs | Text prompt (voice design) | Best FR |
| **Pipeline TTS — Voxtral** | Voxtral 4B (Mistral) | 9 langs | 20 presets + ref audio | NC license |
| **Pipeline TTS — XTTS2** | Coqui XTTS2 | 17 langs | Reference WAV (clone) | Average |
| **Pipeline TTS — F5** | F5-TTS v1 | English | Reference WAV | Good EN |
| **Pipeline TTS — Chatterbox** | Chatterbox | English | Reference WAV | Good EN |
| **Pipeline TTS — Kokoro** | Kokoro-82M | 9 langs | 55 predefined voices | Fast |
| **Pipeline TTS — Dialogue** | Multi-backend | All | JSON dialogue script | Multi-speaker |

### Audio & Text

| Node | Description |
|------|-------------|
| **Pipeline Video Load** | Download YouTube/TikTok + extract audio |
| **Pipeline Separator** | Demucs vocal/background separation |
| **Pipeline ASR** | Whisper large-v3 transcription with word timestamps |
| **Pipeline Lang Detect** | Auto-detect language |
| **Pipeline Translate** | M2M100 or Ollama translation |
| **Pipeline Reformulate** | Ollama text reformulation |
| **Pipeline Subtitles** | Forced alignment + ASS/SRT generation (hormozi style) |

---

## LinkedIn Talking Selfie

Animate a real selfie photo with voice-cloned audio — the person "speaks" their LinkedIn post.

```bash
# Full pipeline: XTTS2 voice cloning → LTX lip-sync animation
python generate_linkedin.py --project julien_song

# Skip TTS if already generated, re-run LTX only
python generate_linkedin.py --project julien_song --skip-tts

# Resume from segment 3
python generate_linkedin.py --project julien_song --start-from 3
```

### Project structure

```
projects/linkedin_talking_selfie/
├── script_julien_song.json     # Post text segmented + LTX prompt + TTS config
├── segments/julien_song/
│   ├── selfie_vertical.png     # 720×1280 cropped selfie (face-centered)
│   ├── voice_reference.wav     # Extracted voice (Demucs from YouTube short)
│   ├── tts_000.wav ... 005.wav # XTTS2 cloned voice segments
│   └── seg_000.mp4 ... 005.mp4 # LTX animated segments
└── output/
    └── julien_song_final.mp4   # Concatenated final video
```

---

## Deep Video Analysis

Extract a storyboard from any video — frames, ASR transcript, and AI scene descriptions.

```bash
python deep_video_analysis.py \
  --url "https://youtube.com/watch?v=VIDEO_ID" \
  --output projects/my_analysis \
  --frame-mode dialogue \
  --vision-model gemma3:12b

# View as HTML BD (comic-book preview)
python storyboard_viewer.py --storyboard projects/my_analysis/storyboard.json
```

---

## Browser Media Toolkit

Self-contained HTML tool for quick image/audio/video operations — no server required.

```bash
# Open in browser
xdg-open tools/media_toolkit.html
```

Tools: format converter, crop & resize (presets 720×1280, 1080×1920...), audio trimmer with waveform, video thumbnail export, media info display.

---

## Dialogue System (Relay-Frame Technique)

Produces multi-speaker animated conversations for TikTok/Shorts:

```
Scene Image → [Speaker A voice] → LTX video A →
              Extract last frame →
              [Speaker B voice] → LTX video B →
              Extract last frame →
              [Speaker A voice] → LTX video C →
              ... → FFmpeg concat → Final dialogue
```

Each speaker has a distinct AI voice. The last frame of each segment becomes the first frame of the next, ensuring visual continuity.

### Two dialogue modes

| Mode | Config | Description |
|------|--------|-------------|
| **Close-up** (default) | `"dialogue_mode": "close-up"` | Full-frame close-up per speaker. Speaker change = new image. |
| **Split-screen** | `"dialogue_mode": "split"` | Both characters visible (top/bottom). Only the speaking half is animated, other half is static. |

Split-screen config:
```json
{
  "dialogue_mode": "split",
  "split_config": {
    "speaker_zones": {
      "fraise": "top",
      "avocat": "bottom"
    }
  }
}
```

Pipeline: Flux 2 generates each speaker at half-height (720×640) → composited into master (720×1280) → per line: crop speaker half → LTX at 720×640 → FFmpeg vstack with static other half → relay-frame from composite.

### Project Structure

```
projects/
├── fraise_vs_avocat/          # "Les Fruits de l'Amour"
│   ├── config.json            # Speakers, image prompt, LTX config
│   ├── script_s01e01.json     # Dialogue script (12 lines, ~31s)
│   ├── segments/s01e01/       # Individual video segments
│   └── output/                # Final concatenated video
│
└── bebe_animaux/              # "Pawfect Drama"
    ├── config.json            # 4 speakers (Kiwi, Pepper, Luna, Mango)
    ├── script_s01e01.json     # Dialogue script (14 lines, ~40s)
    └── ...
```

### Running a project

```bash
source .venv_comfyui/bin/activate

# Generate episode (image + all TTS + all LTX segments + concat)
python generate_project.py --project fraise_vs_avocat --episode s01e01

# Resume from line 5 if interrupted
python generate_project.py --project fraise_vs_avocat --episode s01e01 --start-from 5

# Skip image generation (reuse existing scene.png)
python generate_project.py --project bebe_animaux --episode s01e01 --skip-image
```

---

## Short Dubbing Pipeline

Dubs a YouTube Short with new voice, subtitles, and optional AI presenter:

```bash
python orchestrate_short.py \
  --url "https://www.youtube.com/shorts/VIDEO_ID" \
  --tts-backend qwen3 --qwen3-preset reporter_sharp --qwen3-seed 46 \
  --audio-speed 1.05 \
  --subtitle-mode ass --subtitle-template hormozi \
  --duration-mode presenter --duration 12 \
  --presenter-fit-blur
```

| Flag | Values | Default | Description |
|------|--------|---------|-------------|
| `--tts-backend` | `qwen3`, `xtts2` | `qwen3` | TTS engine |
| `--qwen3-preset` | `reporter_sharp/bfm/dynamique/sobre` | `reporter_sharp` | Voice preset |
| `--qwen3-seed` | int | `42` | Voice seed (deterministic within session) |
| `--audio-speed` | float | `1.0` | Post-TTS tempo (1.05 = 5% faster) |
| `--stretch-mode` | `global`, `per-segment`, `none` | `global` | Audio duration alignment |
| `--subtitle-mode` | `ass`, `videowizard` | `ass` | Subtitle engine |
| `--subtitle-template` | `hormozi/mrbeast/viral/...` | `hormozi` | Subtitle style |
| `--duration-mode` | `full`, `presenter` | `full` | Output duration control |
| `--presenter-fit-blur` | flag | off | Adapt presenter to blur zone |
| `--skip-presenter` | flag | off | No AI presenter |
| `--skip-reformulate` | flag | off | Use raw transcription |

---

## Models Installed

### Image

| Model | Size | VRAM | Description |
|-------|------|------|-------------|
| Flux 2 Dev FP8 | 35.5 GB | 12-14 GB (lowvram) | State-of-the-art image generation |
| Flux 2 text encoder (Mistral 3) | 18 GB | offloaded | Text → image conditioning |
| Flux 2 VAE | 336 MB | | Image decode |

### Video

| Model | Size | VRAM | Description |
|-------|------|------|-------------|
| Wan 2.2 T2V 14B FP8 (high + low noise) | 2× 14.3 GB | ~14 GB each | Text-to-video MoE |
| Wan 2.2 I2V 14B FP8 (high + low noise) | 2× 14.3 GB | ~14 GB each | Image-to-video MoE |
| Wan Lightning LoRAs (T2V + I2V) | 4× 1.2 GB | | 4-step fast generation |
| LTX-2.3 FP8 | ~12 GB | ~23 GB staged | Audio-conditioned video (lip-sync) |

### Audio

| Model | Size | VRAM | Description |
|-------|------|------|-------------|
| Whisper large-v3 | ~3 GB | ~3 GB | Speech recognition |
| Demucs htdemucs_ft | ~1 GB | ~1 GB | Vocal separation |
| Qwen3 TTS 1.7B VoiceDesign | ~4 GB | ~8 GB | Voice design from text prompt |
| UMT5-XXL FP8 | 6.7 GB | | Wan text encoder |
| CLIP Vision H | 1.3 GB | | Wan I2V conditioning |

---

## Voice System

### Voice Design (Qwen3)

Generate voices from text descriptions. 4 validated French reporter presets:

| Preset | Temp | Style |
|--------|------|-------|
| `reporter_sobre` | 0.95 | Calm, authoritative |
| `reporter_bfm` | 1.0 | BFM TV style, punchy |
| `reporter_dynamique` | 1.0 | Varied intonation |
| `reporter_sharp` | 1.05 | Sharp, confident, urgent |

### Voice Registry

All generated voices are logged in `workspace/voices/registry.json` with seed, preset, and sample WAV path.

```bash
# Generate 10 voice samples
python generate_voice_samples.py --preset reporter_sharp --seeds 42-51

# Samples in workspace/voices/samples/
# Registry in workspace/voices/registry.json
```

### Seed Determinism

- **Same session** (model loaded once): seed IS deterministic (byte-identical)
- **Between sessions** (model reloaded): seed gives similar but NOT identical voice
- For cross-session consistency: save the WAV and use voice cloning (XTTS2 or future Voxtral)

### TTS par langue — Quel modèle utiliser ?

Le choix du modèle TTS dépend du use-case (voix designée vs clonage) ET de la langue cible.

| Langue | Voice Design (sans ref) | Voice Cloning (avec ref WAV) | Recommandation |
|--------|------------------------|------------------------------|----------------|
| **Français** | **Qwen3** (meilleur FR) | **XTTS2** (seul cloner FR opérationnel) | Qwen3 pour narration, XTTS2 pour clonage |
| **Anglais** | Qwen3, Kokoro | XTTS2, F5-TTS, Chatterbox | F5 ou Chatterbox pour clonage EN |
| **Espagnol** | Qwen3 | XTTS2 | |
| **Allemand** | Qwen3 | XTTS2 | |
| **Italien** | Qwen3 | XTTS2 | |
| **Portugais** | Qwen3 | XTTS2 | |
| **Chinois** | Qwen3 | XTTS2 | |
| **Japonais** | Qwen3 | XTTS2 | |
| **Arabe** | Qwen3 | XTTS2 | |
| **Autres** | Kokoro (9 langues) | XTTS2 (17 langues) | |

**Use-cases courants :**

- **Narration YouTube/TikTok (FR)** → `Qwen3` avec preset `reporter_sharp` (seed 46 validé)
- **Cloner une voix réelle (FR)** → `XTTS2` avec 10-30s de référence WAV propre
- **Dialogue multi-personnages (FR)** → `Qwen3` avec instruct différent par personnage
- **LinkedIn talking selfie** → `XTTS2` : télécharger un short YouTube du créateur, séparer la voix avec Demucs, utiliser comme référence

**Pipeline clonage vocal :**
```bash
# 1. Télécharger un short YouTube du créateur
yt-dlp -o source.mp4 "https://youtube.com/shorts/VIDEO_ID"

# 2. Séparer voix / fond (Demucs via ComfyUI ou brique 01)
python 01_separator/separator.py --video source.mp4 --job-id voice_extract

# 3. Utiliser vocals.wav comme référence XTTS2
# → Dans ComfyUI : PipelineTTSXTTS2 avec reference_voice = vocals.wav
# → Ou via generate_linkedin.py pour un pipeline complet
```

---

## Blur Zone Detection

Automatically detects blur zones in YouTube Shorts (top/bottom blur bands):

```bash
python shared/blur_detect.py workspace/input/downloads/VIDEO.mp4
# Output: top_y=549, bottom_y=1371, center_h=822
```

Used by `orchestrate_short.py` to adapt:
- Crop dimensions (no content loss)
- Presenter video resolution (`--presenter-fit-blur`)
- Subtitle positioning

---

## Environments

| Env | Size | Purpose |
|-----|------|---------|
| `.venv_comfyui/` | 11 GB | **Primary** — ComfyUI + all in-process models |
| `.venv/` | 7.1 GB | Legacy CLI + Chatterbox TTS |
| `.venv_qwen_tts/` | 5.9 GB | Qwen3 VoiceDesign (transformers 4.57.3) |
| `.venv_kokoro/` | 5.1 GB | Kokoro-82M (torch CPU) |
| `.venv_voxtral/` | 9.6 GB | Voxtral TTS 4B (vllm, WIP) |
| `.venv_avatar/` | 6.0 GB | MuseTalk lip-sync |
| `.venv_echomimic/` | 7.7 GB | EchoMimic V2 semi-body |

All model caches are on SSD at `workspace/.cache/` (~123 GB). Environment variables in `~/.bashrc`:
```bash
HF_HOME=/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/huggingface
TORCH_HOME=/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/torch
PIP_CACHE_DIR=/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/pip
```

---

## VRAM Management

All in-process nodes integrate `comfy.model_management`:
- `free_memory()` before loading (signals VRAM needs to ComfyUI)
- `soft_empty_cache()` after inference
- XTTS2/F5/M2M100: `.to("cpu")` after use
- Whisper: `unload_model()` (CTranslate2)

Wan 2.2 MoE: high/low noise experts load **sequentially** (~14 GB each), not simultaneously.

---

## Subtitle Engines

| Engine | Method | Templates |
|--------|--------|-----------|
| **ASS** (FFmpeg) | Hardcoded burn-in | hormozi, tiktok, youtube, minimal |
| **VideoWizard** (Remotion) | React animated | hormozi, hormoziemoji, mrbeast, viral, hyperdynamic, minimal, modern |

---

## Quick Start

```bash
# 1. Launch ComfyUI
bash launch_comfyui.sh  # → http://localhost:8188

# 2. Dub a YouTube Short
source .venv_comfyui/bin/activate
python orchestrate_short.py --url "https://youtube.com/shorts/VIDEO_ID" --skip-presenter

# 3. Generate an animated dialogue
python generate_project.py --project fraise_vs_avocat --episode s01e01

# 4. Generate voice samples
python generate_voice_samples.py --preset reporter_sharp --seeds 42-51

# 5. Test image generation (Flux 2)
python generate_flux2_tests.py

# 6. Programmatic ComfyUI workflow
python comfyui/run_workflow.py comfyui/user/default/workflows/my_workflow.json
```

---

## Tests

```bash
source .venv_comfyui/bin/activate
python -m pytest tests/test_shared.py -v
```

---

## Legacy CLI Pipeline

The original CLI interface (bricks 01-09). Still functional for standalone testing.

```bash
source .venv/bin/activate
python 01_separator/separator.py --video input.mp4 --job-id test
python 02_asr/asr.py --audio vocals.wav --lang fr --job-id test
python 05_aligner/aligner.py --audio dubbed.wav --text translated.json --lang fr --job-id test
python 06_renderer/renderer.py --video input.mp4 --dubbed dubbed.wav --background bg.wav --subs subs.ass --job-id test
python 07_videowizard/videowizard.py --clean-video clean.mp4 --segments segments.json --job-id test --template hormozi
```

# Video Dubbing & Short Production Pipeline

Full-stack local AI pipeline for dubbing, subtitling, image/video generation, and producing TikTok/YouTube Shorts. 19 ComfyUI nodes, 8 TTS engines, 3 generation models. No Docker, no paid APIs.

**Hardware:** RTX 3090 24 GB · CUDA 12.8 · Ubuntu 22.04 · 64 GB RAM

---

## What it does

```
Text/URL → Download → Separate → Transcribe → Translate → Voice Clone →
           Subtitle → Generate Image → Generate Video → Render → Short
```

Six production workflows:

| Workflow | Command | Output |
|----------|---------|--------|
| **Dub a YouTube Short** | `python orchestrate_short.py --url <URL>` | Dubbed short with subtitles + presenter |
| **Storyboard preview** | `python generate_storyboard.py --project fraise_vs_avocat` | Voice refs + TTS + scene images (no video) |
| **Generate a dialogue video** | `python generate_project.py --project fraise_vs_avocat` | Multi-speaker animated dialogue (relay-frame) |
| **LinkedIn talking selfie** | `python generate_linkedin.py --project julien_song` | Voice-cloned animated selfie video |
| **Deep video analysis** | `python deep_video_analysis.py --url <URL> --output analysis/` | Storyboard JSON + frames + ASR |
| **Generate voice samples** | `python generate_voice_samples.py --preset reporter_sharp --seeds 42-51` | 10 voice WAVs + registry |

---

## Architecture

Two complementary layers:

| Layer | Purpose | Entry point |
|-------|---------|-------------|
| **ComfyUI nodes** (19) | ML inference, image/video/audio gen | http://localhost:8188 (UI) or Python API |
| **Standalone bricks** (01-09) | CLI tools, FFmpeg ops, Remotion subs | `python XX_name/name.py --help` |

ComfyUI is the primary production platform. Standalone bricks remain available for CLI testing, custom pipelines, and non-ComfyUI projects.

---

## ComfyUI Nodes (19)

All available at http://localhost:8188 — search "Pipeline" in the node browser.

### Image Generation

| Node | Model | Description |
|------|-------|-------------|
| **Pipeline Flux 2 — Image** | Flux 2 Dev FP8 (32B) | Ultra-realistic image generation. 1024×1024 default. |

### Video Generation

| Node | Model | Description |
|------|-------|-------------|
| **Pipeline Wan 2.2 — Text to Video** | Wan 2.2 14B MoE FP8 | Text → video. Dual-expert (high/low noise). Lightning LoRA 4-step option. |
| **Pipeline Wan 2.2 — Image to Video** | Wan 2.2 14B MoE FP8 | Image + text → animated video. Uses CLIP Vision. |

### TTS (8 engines)

| Node | Model | Languages | Voice source | Quality | Recommended for |
|------|-------|-----------|-------------|---------|-----------------|
| **Pipeline TTS — Qwen3 Clone** | Qwen3 Base 1.7B | 10 langs | Reference WAV (clone) | **Best FR clone** | **Default voice cloning** |
| **Pipeline TTS — Qwen3** | Qwen3 VoiceDesign 1.7B | 10 langs | Text prompt (voice design) | Best FR design | Voice creation from description |
| **Pipeline TTS — XTTS2** | Coqui XTTS2 | 17 langs | Reference WAV (clone) | Average FR | Legacy fallback |
| **Pipeline TTS — F5** | F5-TTS v1 | English | Reference WAV | Good EN | English cloning |
| **Pipeline TTS — Chatterbox** | Chatterbox | English | Reference WAV | Good EN | English cloning |
| **Pipeline TTS — Kokoro** | Kokoro-82M | 9 langs | 55 predefined voices | Fast | Quick previews |
| **Pipeline TTS — Voxtral** | Voxtral 4B (Mistral) | 9 langs | 20 presets + ref audio | WIP | Not operational |
| **Pipeline TTS — Dialogue** | Multi-backend | All | JSON dialogue script | Multi-speaker | Animated dialogues |

### Audio & Text

| Node | Description |
|------|-------------|
| **Pipeline Video Load** | Download YouTube/TikTok + extract audio |
| **Pipeline Separator** | Demucs vocal/background separation |
| **Pipeline ASR** | Whisper large-v3 transcription with word timestamps |
| **Pipeline Lang Detect** | Auto-detect language |
| **Pipeline Translate** | M2M100 or Ollama translation |
| **Pipeline Reformulate** | Ollama text reformulation |
| **Pipeline Subtitles** | Forced alignment + ASS/SRT generation |

---

## Production Process

**Rule: scenes first, pipeline second.**

1. **Write dialogue** with emotions
2. **Design scenes** — what's visible, where, what framing, what moves
3. **Create character cards** — fixed physical descriptions reused verbatim in every prompt
4. **Write image prompts** per scene (Flux 2) — include character cards
5. **Write LTX prompts** per scene — lip-sync + specific actions
6. **Preview** with `generate_storyboard.py` + `storyboard_viewer.py`
7. **Validate** visuals and audio before GPU-expensive LTX
8. **Generate video** with `generate_project.py`

### Storyboard preview (validate before GPU)

```bash
# Generate voice refs + TTS + scene images (NO video)
python generate_storyboard.py --project fraise_vs_avocat --episode s01e01

# View in browser — skeleton mode (prompts) or preview mode (images + audio)
python storyboard_viewer.py --project fraise_vs_avocat --episode s01e01
# → http://localhost:8765
```

### Scene-based script format

```json
{
  "scenes": [
    {
      "scene_id": 1,
      "description": "Confrontation in the loft",
      "image_prompt": "Vertical 9:16 full scene... [character cards] ...",
      "ltx_prompt": "The strawberry woman shouts... lip movements...",
      "image_seed": 601,
      "lines": [
        {"speaker": "fraise", "text": "La banane m'a tout raconté !"},
        {"speaker": "avocat", "text": "Quoi ? Mais de quoi tu parles ?"}
      ]
    }
  ]
}
```

### Character cards

Each speaker has a `character_card` in config.json — a fixed physical description reused verbatim in every scene's image_prompt. This ensures visual consistency across Flux 2 generations.

---

## LinkedIn Talking Selfie

Animate a real selfie photo with voice-cloned audio — the person "speaks" their post.

**Validated pipeline (Julien Song, 2026-03-31):**

```bash
# Default: Qwen3 Clone (x-vector) → 1s pad → LTX 1-pass → optional subtitles
python generate_linkedin.py --project julien_song

# With subtitles
python generate_linkedin.py --project julien_song --subtitles --subtitle-style hormozi

# Skip TTS (reuse cached audio), re-run LTX only
python generate_linkedin.py --project julien_song --skip-tts

# Legacy XTTS2 backend
python generate_linkedin.py --project julien_song --tts-backend xtts2 --speed 1.15
```

**Validated LTX prompt for real-person lip-sync:**
```
The man is talking, giving a speech to camera. His mouth opens wide and
closes rhythmically as he pronounces words, jaw moving up and down, lips
forming syllables. His facial expression shifts between serious and warm.
Slight head nods when emphasizing points. Minimal body movement, focused
on face and mouth. Static camera, no movement, no zoom, no lateral motion.
```

**Key rules:**
- 1s audio pad at start (LTX warm-up)
- Focus prompt on mouth/jaw movement, NOT background or body
- Body language instructions cause zoom nausea on real people
- Use original image aspect ratio (landscape OK), not forced vertical
- 1-pass generation preferred over multi-segment concat

---

## Voice Cloning

### Qwen3 Clone (default, best FR quality)

```bash
# Via CLI
python 04_tts/tts_qwen_clone.py \
  --text "Texte à synthétiser" \
  --ref-audio voice_reference.wav \
  --language French \
  --output output.wav

# Via ComfyUI node: Pipeline TTS — Qwen3 Clone
```

Two modes:
- **x_vector** (default): fast, no transcription needed
- **icl**: better quality but requires exact transcription of ref audio (ref_text)

Model: `Qwen/Qwen3-TTS-12Hz-1.7B-Base` (~3.5 GB, runs in `.venv_qwen_tts`)

**VRAM note:** Qwen3 subprocess needs ~8 GB. ComfyUI must be stopped before Qwen3, then restarted. Scripts handle this automatically.

### Voice Design (Qwen3 VoiceDesign)

Create voices from text descriptions (no reference audio needed):

| Preset | Temp | Style |
|--------|------|-------|
| `reporter_sobre` | 0.95 | Calm, authoritative |
| `reporter_bfm` | 1.0 | BFM TV style, punchy |
| `reporter_dynamique` | 1.0 | Varied intonation |
| `reporter_sharp` | 1.05 | Sharp, confident, urgent |

### Voice ref guidelines

- Reference WAV must be **13-14 seconds** for optimal clone quality
- Below 10s: robotic/broken clones
- Above 15s: truncated, may introduce noise
- For Qwen3 voice-designed refs: concatenate multiple speaker lines to reach ~200-250 chars
- For real voice refs: use 10-30s of Demucs-separated vocals from YouTube

### TTS per language

| Langue | Voice Design | Voice Cloning | Default |
|--------|-------------|---------------|---------|
| **Français** | Qwen3 VoiceDesign | **Qwen3 Clone** | Qwen3 Clone |
| **Anglais** | Qwen3, Kokoro | Qwen3 Clone, XTTS2, F5, Chatterbox | Qwen3 Clone |
| **Autres** | Qwen3, Kokoro | Qwen3 Clone, XTTS2 | Qwen3 Clone |

---

## Deep Video Analysis

Extract a storyboard from any video:

```bash
python deep_video_analysis.py \
  --url "https://youtube.com/watch?v=VIDEO_ID" \
  --output projects/my_analysis \
  --frame-mode dialogue \
  --max-duration 60 \
  --vision-model gemma3:12b

# View as HTML BD
python storyboard_viewer.py --project my_analysis --episode s01e01
```

---

## Browser Media Toolkit

Self-contained HTML tool — no server required:

```bash
xdg-open tools/media_toolkit.html
```

Tools: format converter (PNG/JPEG/WebP), crop & resize (presets 720×1280, 1080×1920...), audio trimmer with waveform, video thumbnail export, media info display.

---

## Dialogue System

### Scene-based production

Each episode is a sequence of **scenes** (not lines). Each scene has its own image prompt, LTX prompt, and 1-3 lines of dialogue. Relay-frame technique connects scenes: last frame of video A → first frame of video B.

**Rules:**
- Max 2-3 relay-frames per scene before changing visual
- Vary framing: close-up / medium / wide / two-shot
- Each scene must be visually distinct
- Character cards (physical description) reused verbatim in every prompt
- Background MUST be described and animated in LTX prompt

### Dialogue modes

| Mode | Description |
|------|-------------|
| **Scene-based** (default) | 1 Flux 2 image per scene, multiple lines per scene |
| **Close-up** | 1 image per speaker, speaker change = new image |
| **Split-screen** | Both characters visible (top/bottom), only speaker animated |

---

## Short Dubbing Pipeline

```bash
python orchestrate_short.py \
  --url "https://www.youtube.com/shorts/VIDEO_ID" \
  --tts-backend qwen3 --qwen3-preset reporter_sharp --qwen3-seed 46 \
  --audio-speed 1.05 \
  --subtitle-mode ass --subtitle-template hormozi \
  --duration-mode presenter --duration 12 \
  --presenter-fit-blur
```

---

## Models Installed

### Image
| Model | Size | VRAM |
|-------|------|------|
| Flux 2 Dev FP8 | 35.5 GB | 12-14 GB (lowvram) |
| Flux 2 text encoder | 18 GB | offloaded |

### Video
| Model | Size | VRAM |
|-------|------|------|
| Wan 2.2 T2V/I2V 14B FP8 | 2× 14.3 GB | ~14 GB each |
| LTX-2.3 FP8 | ~12 GB | ~23 GB staged |

### Audio / TTS
| Model | Size | VRAM |
|-------|------|------|
| Whisper large-v3 | ~3 GB | ~3 GB |
| Demucs htdemucs_ft | ~1 GB | ~1 GB |
| Qwen3 TTS Base 1.7B | ~3.5 GB | ~8 GB |
| Qwen3 TTS VoiceDesign 1.7B | ~3.5 GB | ~8 GB |
| XTTS2 (Coqui) | ~1.8 GB | ~2 GB |

---

## Environments

| Env | Purpose |
|-----|---------|
| `.venv_comfyui/` | **Primary** — ComfyUI + in-process models (XTTS2, F5, Whisper) |
| `.venv_qwen_tts/` | Qwen3 VoiceDesign + Clone (transformers 4.57.3) |
| `.venv/` | Legacy CLI + Chatterbox TTS |
| `.venv_kokoro/` | Kokoro-82M (torch CPU) |
| `.venv_avatar/` | MuseTalk lip-sync |
| `.venv_echomimic/` | EchoMimic V2 semi-body |

All model caches at `workspace/.cache/` (~130 GB).

---

## VRAM Management

- ComfyUI manages VRAM for in-process models (Flux 2, LTX, Wan, XTTS2, F5, Whisper)
- Qwen3 TTS runs as subprocess in `.venv_qwen_tts` — **conflicts with ComfyUI** (~8 GB each)
- Scripts auto-stop ComfyUI before Qwen3, then restart for LTX/Flux 2
- `free_memory()` + `soft_empty_cache()` after each inference
- Wan 2.2 MoE: high/low noise experts load sequentially (~14 GB each)

---

## Standalone Bricks (01-09)

Legacy CLI tools, still functional for standalone use:

```bash
source .venv/bin/activate
python 01_separator/separator.py --video input.mp4 --job-id test
python 02_asr/asr.py --audio vocals.wav --lang fr --job-id test
python 03_translator/translator.py --transcript source.json --src-lang fr --tgt-lang en --job-id test
python 04_tts/tts.py --translated translated_en.json --reference ref.wav --job-id test
python 04_tts/tts_qwen_clone.py --text "Texte" --ref-audio ref.wav --language French --output out.wav
python 05_aligner/aligner.py --audio dubbed.wav --text translated.json --lang en --job-id test
python 06_renderer/renderer.py --video input.mp4 --dubbed dubbed.wav --background bg.wav --subs subs.ass --job-id test
python 07_videowizard/videowizard.py --clean-video clean.mp4 --segments segments.json --job-id test --template hormozi
```

---

## Tests

```bash
source .venv_comfyui/bin/activate
python -m pytest tests/test_shared.py -v
```

---

## Projects

| Project | Status | Description |
|---------|--------|-------------|
| `fraise_vs_avocat` | Scene storyboard done, 6/7 images generated | "Les Fruits de l'Amour" — reality TV fruit dialogue |
| `linkedin_talking_selfie/julien_song` | **Video validated** | LinkedIn post animated with Qwen3 voice clone |
| `bebe_animaux` | Config ready | "Pawfect Drama" — 4-speaker animal dialogue |
| `tentafruits_analysis` | ASR done, 10/984 frames described | Deep analysis of source video for recreation |

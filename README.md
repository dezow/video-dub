# Video Dubbing Pipeline

Local video dubbing pipeline (TikTok / YouTube Shorts) — no Docker, no paid APIs.
Two interfaces: **CLI orchestrator** (`orchestrator.py`) and **ComfyUI node graph**.

**Target hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## Architecture overview

```
video.mp4 ──[01 Separator]──► vocals.wav + background.wav
vocals.wav ──[02 ASR]────────► source_transcript.json
source_transcript.json ──[03 Translator]──► translated_<lang>.json
translated_<lang>.json + ref_voice.wav ──[04 TTS]──► dubbed_audio.wav
dubbed_audio.wav + translated_<lang>.json ──[05 Aligner]──► subtitles.ass + segments.json
video + dubbed + background + subtitles ──[06 Renderer]──► <job>_native_dubbed.mp4
clean_video + segments ──[07 VideoWizard]──► <job>_{template}_dubbed.mp4
```

### Two venvs, two interfaces

| Env | Torch | Used by |
|-----|-------|---------|
| `.venv/` | 2.6+cu124 | CLI orchestrator + Chatterbox TTS |
| `.venv_comfyui/` | 2.11+cu128 | ComfyUI + all other models |

**Why two?** Chatterbox-TTS pins torch 2.6. All other models (F5-TTS, Demucs, Whisper, M2M100) run fine under torch 2.11. The ComfyUI `PipelineTTS` node uses F5-TTS in-process and spawns `.venv/` only when `backend=chatterbox`.

---

## CLI quick start

### Installation

```bash
python3 -m venv .venv && source .venv/bin/activate

# TTS first — pins torch/transformers in the correct order
bash 04_tts/install_chatterbox.sh

# Other bricks
pip install -r 05_aligner/requirements.txt
pip install -r 06_renderer/requirements.txt

# System deps
sudo apt install ffmpeg sox libsox-dev
```

### Running

```bash
source .venv/bin/activate

# Full pipeline (reads config.yaml)
python orchestrator.py --no-pause

# Resume from step 4 (e.g. after editing translation)
python orchestrator.py --job-id <id> --start-from 4

# Quick 15-second demo
python orchestrator.py --demo-seconds 15 --no-pause
```

**CLI options:**

| Option | Description |
|--------|-------------|
| `--config PATH` | Alternate config file |
| `--start-from N` | Resume from step N (1–7) |
| `--end-at N` | Stop after step N |
| `--job-id ID` | Reuse an existing job |
| `--no-pause` | Skip manual translation review |
| `--demo-seconds N` | Trim to N seconds |

---

## ComfyUI quick start

### Installation

```bash
# Clone ComfyUI (external dependency, not in this repo)
git clone https://github.com/comfyanonymous/ComfyUI comfyui
cd comfyui && pip install -r requirements.txt && cd ..

# Create ComfyUI venv
python3 -m venv .venv_comfyui && source .venv_comfyui/bin/activate

# Install ComfyUI + pipeline deps
pip install torch==2.11.0+cu128 torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
pip install torchcodec==0.11.0+cu128 --index-url https://download.pytorch.org/whl/cu128
pip install -r comfyui/requirements.txt
pip install faster-whisper demucs f5-tts transformers sentencepiece langdetect soundfile yt-dlp
```

### Launch

```bash
bash launch_comfyui.sh
# → http://localhost:8188
```

### The 8 pipeline nodes

All nodes are in the **pipeline/** category in the ComfyUI node browser (double-click canvas → search "pipeline").

| Node | Category | Key inputs | Outputs |
|------|----------|-----------|---------|
| **Pipeline Video Load** | pipeline/io | `source` (path or URL), `audio_sr` | `video_path` (STRING), `audio` (AUDIO) |
| **Pipeline Separator** | pipeline/audio | `video_path` (STRING), `model` | `vocals` (AUDIO), `background` (AUDIO), `duration` (FLOAT) |
| **Pipeline ASR** | pipeline/audio | `audio` (AUDIO), `language`, `model` | `text` (STRING), `segments_json` (STRING), `detected_language` (STRING) |
| **Pipeline Lang Detect** | pipeline/text | `text` (STRING), `fallback` | `language` (STRING), `confidence` (FLOAT) |
| **Pipeline Translate** | pipeline/text | `text` (STRING), `src_lang`, `tgt_lang`, `model` | `translated_text` (STRING) |
| **Pipeline Reformulate** | pipeline/text | `text` (STRING), `instruction`, `model` (Ollama) | `reformulated_text` (STRING) |
| **Pipeline TTS** | pipeline/tts | `text` (STRING), `backend` (f5/chatterbox), `reference_voice` | `audio` (AUDIO) |
| **Pipeline Subtitles** | pipeline/text | `audio` (AUDIO), `text` (STRING), `language`, `style` | `ass_path` (STRING), `srt_path` (STRING) |

### Example workflow

```
[Pipeline Video Load] ──video_path──► [Pipeline Separator] ──vocals──► [Pipeline ASR]
                                                                              │
                                                                         text ▼
                                                              [Pipeline Lang Detect]
                                                                              │
                                                                        language ▼
                   text ◄── [Pipeline ASR] ──text──► [Pipeline Translate] ──► [Pipeline TTS]
                                                                                      │
                                                                                audio ▼
                                                                          [SaveAudio]
```

**Connect nodes:** drag from an output port to the matching input port (types must match: AUDIO → AUDIO, STRING → STRING).

### Output locations

| Node | Where files go | Visible in browser |
|------|---------------|-------------------|
| `SaveAudio` | `comfyui/output/audio/` | **Gallery / Output tab** |
| `PreviewAudio` | `comfyui/temp/` (temporary) | Queue history panel (click completed run) |
| `Pipeline Subtitles` | `workspace/output/` | Filesystem only |

> **Use `SaveAudio` instead of `PreviewAudio`** if you want files to persist and appear in the browser gallery. The **Resources tab** in ComfyUI is the model browser (checkpoints, VAE, LoRAs) — it is NOT related to generated outputs.

---

## Detailed pipeline (CLI)

```mermaid
flowchart LR
    VID([video.mp4]):::input --> S01 --> S02 --> S03 --> S04 --> S05

    subgraph S01["01 Separator"]
        D01["Demucs"]
    end
    subgraph S02["02 ASR"]
        D02["faster-whisper"]
    end
    subgraph S03["03 Translator"]
        D03["NLLB / Ollama"]
    end
    subgraph S04["04 TTS"]
        D04["Chatterbox / F5-TTS"]
    end
    subgraph S05["05 Aligner"]
        D05["faster-whisper"]
    end

    REF([voice_ref.wav]):::input -.-> S04
    S05 --> S06N["06 native FFmpeg/ASS"]
    S05 --> S06C["06 clean FFmpeg"]
    S06C --> S07["07 VideoWizard\nRemotion/React"]
    S06N --> OUT_N([job_native_dubbed.mp4]):::output
    S07  --> OUT_V([job_{template}_dubbed.mp4]):::output

    classDef input  fill:#dbeafe,stroke:#3b82f6,color:#000
    classDef output fill:#dcfce7,stroke:#16a34a,color:#000
```

### Brick 01 — Separator

**Model:** Demucs `htdemucs_ft` (default) · `htdemucs` · `mdx_extra`
**Input:** `video.mp4`
**Output:** `vocals.wav` + `background.wav`

### Brick 02 — ASR

**Model:** faster-whisper `large-v3` (default)
**Input:** `vocals.wav`
**Output:** `source_transcript.json` — `[{text, start, end, words:[{word,start,end}]}]`

### Brick 03 — Translator

**Backends:**
- `nllb` — `facebook/nllb-200-3.3B` (local, fast, ~7 GB VRAM)
- `ollama` — `qwen2.5:7b` (best quality, requires Ollama running)

**Input:** `source_transcript.json`
**Output:** `translated_<lang>.json` (same schema, `words:[]`)

### Brick 04 — TTS

**Backends:**

| Backend | Model | VRAM | Quality | Notes |
|---------|-------|------|---------|-------|
| `chatterbox` | Chatterbox-TTS | ~4 GB | ★★★★☆ | Autoregressive, torch 2.6 |
| `f5` | F5-TTS v1 Base | ~6 GB | ★★★★★ | Flow-matching, no hallucinations |

**Anti-hallucination strategy (Chatterbox):** segment-by-segment synthesis, 220-char chunk limit, proportional silence gaps, artifacts < 50 ms filtered.

**Input:** `translated_<lang>.json` + `reference_voice.wav` (5–30s, clean)
**Output:** `dubbed_audio.wav`

### Brick 05 — Aligner

**Model:** faster-whisper forced alignment
**Input:** `dubbed_audio.wav` + `translated_<lang>.json`
**Output:** `subtitles.ass`, `subtitles.srt`, `emojis.json`, `videowizard_segments.json`

### Brick 06 — Renderer

FFmpeg assembles: original video + dubbed audio + background music + burned subtitles + Twemoji SVG overlays.

Two render passes:
- `6a`: no burned subtitles → `intermediate/clean_dubbed.mp4` (for VideoWizard)
- `6b`: burned subtitles → `output/<job>_native_dubbed.mp4`

### Brick 07 — VideoWizard

Remotion/React animated subtitle templates. One output MP4 per template.

**Templates:** `hormozi` · `hormoziemoji` · `mrbeast` · `mrbeastemoji` · `viral` · `minimal` · `modern` · `highlight` · `colorshift`

If Remotion crashes:
```bash
lsof -ti:3001 | xargs kill -9
python orchestrator.py --job-id <id> --start-from 7
```

### Brick 08 — Avatar (MuseTalk)

MuseTalk v1.5 lip-sync overlay. Composited bottom-right. Requires `.venv_avatar/`.

### Brick 09 — EchoMimic (experimental)

EchoMimic V2 semi-body avatar. Draft quality. Requires `.venv_echomimic/`.

---

## Configuration — `config.yaml`

### Translation backend

| Backend | Model | Quality | VRAM |
|---------|-------|---------|------|
| `nllb` | `facebook/nllb-200-3.3B` | ★★★☆☆ | ~7 GB |
| `nllb` | `facebook/nllb-200-1.3B` | ★★☆☆☆ | ~3 GB |
| `ollama` | `qwen2.5:7b` | ★★★★★ | ~5 GB |
| `ollama` | `aya-expanse:8b` | ★★★★☆ | ~6 GB |

### Subtitle engines

```yaml
subtitles:
  engines:
    - "native"        # FFmpeg/ASS (no Remotion)
    - "hormozi"       # Remotion word-by-word
    - "hormoziemoji"  # Hormozi + animated emojis
    - "mrbeast"
    - "viral"
```

### Full config reference

| Section | Key | Default | Description |
|---------|-----|---------|-------------|
| `input` | `video_path` | — | MP4 file or folder |
| `input` | `voice_reference` | — | WAV path or `"auto"` (clones source speaker) |
| `input` | `src_lang` / `tgt_lang` | `fr` / `en` | ISO 639-1 |
| `models` | `separator_model` | `htdemucs_ft` | Demucs model |
| `models` | `asr_model` | `large-v3` | Whisper model size |
| `models` | `translator_backend` | `nllb` | `nllb` or `ollama` |
| `models` | `nllb_model` | `nllb-200-3.3B` | HuggingFace model ID |
| `models` | `ollama_model` | `qwen2.5:7b` | Ollama model name |
| `tts` | `exaggeration` | `0.5` | Chatterbox prosody (0.3 neutral ↔ 0.7 expressive) |
| `tts` | `cfg_weight` | `0.5` | Clone guidance (0.4 creative ↔ 0.7 tight) |
| `tts` | `max_chars_per_chunk` | `220` | Anti-hallucination chunk size |
| `tts` | `max_prompt_seconds` | `15` | Reference WAV trim |
| `subtitles` | `style` | `hormozi` | Native ASS style |
| `subtitles` | `font` / `font_size` | `Arial Black` / `70` | Font (PlayResY=1920) |
| `subtitles` | `margin_v` | `430` | Bottom margin (coupled with `blur_zone_height`) |
| `subtitles` | `words_per_chunk` | `2` | Words displayed simultaneously |
| `subtitles` | `colors` | cyan/yellow/… | Cycling highlight colors |
| `subtitles` | `engines` | `["native"]` | Subtitle engines to render |
| `emojis` | `enabled` | `true` | Emoji overlays |
| `emojis` | `size` / `y_position` | `100` / `1600` | Size (px) and Y position |
| `emojis` | `max_count` | `8` | Max emojis per video |
| `audio` | `bgm_volume` | `0.07` | Background music gain |
| `audio` | `voice_volume` | `1.15` | Dubbed voice gain |
| `video_layout` | `blur_zone_height` | `572` | Top+bottom blur bands (px) |
| `output` | `crf` | `18` | H.264 quality (0=lossless, 18=high, 23=default) |
| `output` | `preset` | `fast` | Encoding speed |

---

## Testing individual bricks (CLI)

```bash
source .venv/bin/activate

python 01_separator/separator.py   --video workspace/input/video.mp4 --job-id test01
python 02_asr/asr.py               --audio workspace/intermediate/test01/vocals.wav --lang fr --job-id test01
python 03_translator/translator.py --transcript workspace/intermediate/test01/source_transcript.json --src-lang fr --tgt-lang en --job-id test01
python 04_tts/tts.py               --translated workspace/intermediate/test01/translated_en.json --reference workspace/input/voices/ref_voice.wav --tgt-lang en --job-id test01
python 05_aligner/aligner.py       --audio workspace/intermediate/test01/dubbed_audio.wav --text workspace/intermediate/test01/translated_en.json --lang en --job-id test01
python 06_renderer/renderer.py     --video workspace/input/video.mp4 --dubbed workspace/intermediate/test01/dubbed_audio.wav --background workspace/intermediate/test01/background.wav --subs workspace/intermediate/test01/subtitles.ass --job-id test01
python 07_videowizard/videowizard.py --clean-video workspace/intermediate/test01/clean_dubbed.mp4 --segments workspace/intermediate/test01/videowizard_segments.json --job-id test01 --template hormozi
```

---

## Brick contract

| Brick | Function | Returns |
|-------|----------|---------|
| `01_separator/separator.py` | `separate(video_path, job_id, model)` | `SeparateResult` |
| `02_asr/asr.py` | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| `03_translator/translator.py` | `translate(transcript_path, job_id, src_lang, tgt_lang)` | `TranslateResult` |
| `04_tts/tts.py` | `synthesize(translated_path, job_id, ref_voice, tgt_lang, ...)` | `SynthesizeResult` |
| `05_aligner/aligner.py` | `align(audio_path, text_path, job_id, language, subtitle_style, ...)` | `AlignResult` |
| `06_renderer/renderer.py` | `render(video, dubbed, background, subs, job_id, ...)` | `RenderResult` |
| `07_videowizard/videowizard.py` | `render(clean_video, segments_json, job_id, template, ...)` | `VideoWizardResult` |

Types defined in `shared/models.py`.

---

## Workspace structure

```
workspace/
├── .cache/
│   ├── huggingface/          # HF_HOME — Whisper, NLLB, M2M100, F5-TTS
│   ├── torch/                # TORCH_HOME
│   └── comfyui/              # ComfyUI model checkpoints
├── input/
│   ├── video.mp4
│   ├── voices/ref_voice.wav
│   └── downloads/            # yt-dlp downloads (VideoLoad node)
├── intermediate/<job_id>/
│   ├── state.json            # Resume state
│   ├── vocals.wav
│   ├── background.wav
│   ├── source_transcript.json
│   ├── translated_<lang>.json
│   ├── dubbed_audio.wav
│   ├── subtitles.ass / .srt
│   ├── emojis.json
│   ├── videowizard_segments.json
│   └── clean_dubbed.mp4
└── output/
    ├── <job_id>_native_dubbed.mp4
    ├── <job_id>_hormozi_dubbed.mp4
    └── <job_id>_mrbeast_dubbed.mp4  …
```

---

## VRAM usage (RTX 3090 24 GB)

| Brick | Model | VRAM |
|-------|-------|------|
| Separator | Demucs htdemucs_ft | ~4 GB |
| ASR | Whisper large-v3 float16 | ~10 GB |
| Translator (NLLB) | nllb-200-3.3B | ~8 GB |
| Translator (Ollama) | qwen2.5:7b | ~5 GB |
| TTS (Chatterbox) | — | ~4 GB |
| TTS (F5-TTS) | F5TTS_v1_Base | ~6 GB |
| ComfyUI Translate | M2M100-418M | ~2 GB |
| Renderer / VideoWizard | FFmpeg + Chrome | CPU |

Models are freed between steps (`gc.collect()` + `torch.cuda.empty_cache()`).

---

## Downloading source videos

```bash
# Single Short
yt-dlp -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" \
  -o "workspace/input/%(title)s.%(ext)s" \
  "https://youtube.com/shorts/VIDEO_ID"

# All Shorts from a channel (limit 20)
yt-dlp -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" \
  -o "workspace/input/%(uploader)s/%(upload_date)s - %(title)s.%(ext)s" \
  --playlist-items 1-20 --sleep-requests 1 \
  "https://www.youtube.com/@ChannelName/shorts"
```

Or use the **Pipeline Video Load** ComfyUI node with a YouTube URL directly.

---

## Env vars (override defaults)

```bash
ASR_MODEL=large-v3              # Whisper model size
TRANSLATOR_BACKEND=nllb         # nllb | ollama
NLLB_MODEL=facebook/nllb-200-3.3B
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_HOST=http://localhost:11434
TTS_MAX_CHARS_PER_CHUNK=220
BGM_VOLUME=0.07
VOICE_VOLUME=1.15
```

Source of truth: `shared/config.py`. Cache paths: `HF_HOME_DIR`, `TORCH_HOME_DIR` (all under `workspace/.cache/` to stay on SSD).

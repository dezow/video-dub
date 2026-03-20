# Video Dubbing Pipeline

Local video dubbing pipeline (TikTok / YouTube Shorts) — no Docker, no paid APIs.

**Target hardware:** RTX 3090 24 GB · CUDA 12.4 · Ubuntu 22.04 · 64 GB RAM

---

## Quick overview

```mermaid
flowchart LR
    VID([🎬 video.mp4]):::input --> S01 --> S02 --> S03 --> S04 --> S05

    subgraph S01["01 Separator"]
        direction TB
        D01["Demucs"]
    end
    subgraph S02["02 ASR"]
        direction TB
        D02["faster-whisper"]
    end
    subgraph S03["03 Translator"]
        direction TB
        D03["NLLB / Ollama"]
    end
    subgraph S04["04 TTS"]
        direction TB
        D04["Chatterbox"]
    end
    subgraph S05["05 Aligner"]
        direction TB
        D05["faster-whisper"]
    end

    REF([🎙 voice_reference\nor 'auto']):::input -.-> S04
    S05 --> S06N["06 native\nFFmpeg/ASS"]
    S05 --> S06C["06 clean\nFFmpeg"]
    S06C --> S07["07 VideoWizard\nRemotion/React"]
    S06N --> OUT_N([✅ *_native_dubbed.mp4]):::output
    S07  --> OUT_V([✅ *_{template}_dubbed.mp4]):::output

    classDef input  fill:#dbeafe,stroke:#3b82f6,color:#000
    classDef output fill:#dcfce7,stroke:#16a34a,color:#000
```

---

## Detailed architecture

Each brick shows its **inputs → outputs** and every **config key** that controls it.

```mermaid
flowchart TD
    classDef input  fill:#dbeafe,stroke:#3b82f6,color:#000,font-weight:bold
    classDef output fill:#dcfce7,stroke:#16a34a,color:#000,font-weight:bold
    classDef file   fill:#fef9c3,stroke:#ca8a04,color:#1c1917
    classDef cfg    fill:#f1f5f9,stroke:#94a3b8,color:#1e293b
    classDef brick  fill:#fff7ed,stroke:#ea580c,color:#000,font-weight:bold

    VID([🎬 video.mp4\nor folder/ → loops over *.mp4]):::input
    REF([🎙 voice_reference.wav\n'auto' = vocals.wav from step 1\n⚠ 'auto' preserves speaker accent]):::input

    %% ── BRICK 01 ──────────────────────────────────────────────────────────
    subgraph B01["01 — SEPARATOR"]
        PROC01["Demucs — source separation"]:::brick
        CFG01["⚙ models.separator_model\n  htdemucs_ft   max quality  ★ default\n  htdemucs      balanced speed/quality\n  mdx_extra     music-focused"]:::cfg
        CFG01 -.- PROC01
    end

    VID --> B01
    B01 --> VA[/"🎵 vocals.wav"/]:::file
    B01 --> BG[/"🎵 background.wav"/]:::file
    B01 -.->|"if voice_reference: auto"| REF

    %% ── BRICK 02 ──────────────────────────────────────────────────────────
    subgraph B02["02 — ASR"]
        PROC02["faster-whisper — transcription\n+ word-level timestamps"]:::brick
        CFG02["⚙ models.asr_model\n  tiny · base · small · medium · large-v2 · large-v3 ★\n⚙ models.asr_compute_type\n  float16  GPU  ★   int8_float16  save VRAM   int8  CPU-only"]:::cfg
        CFG02 -.- PROC02
    end

    VA --> B02
    B02 --> TR[/"📄 source_transcript.json\n[ { text, start, end,\n    words: [{word, start, end}] } ]"/]:::file

    %% ── BRICK 03 ──────────────────────────────────────────────────────────
    subgraph B03["03 — TRANSLATOR"]
        PROC03["NLLB-200 or Ollama LLM\n— segment-by-segment translation"]:::brick
        CFG03["⚙ models.translator_backend\n  nllb    local · fast · 3.3B params · decent quality\n  ollama  LLM · best contextual quality  ★\n⚙ models.nllb_model\n  facebook/nllb-200-3.3B  ★    facebook/nllb-200-1.3B  lighter\n⚙ models.ollama_model\n  qwen2.5:7b ★  aya-expanse:8b  mistral:7b  llama3.1:8b\n⚙ models.ollama_host     http://localhost:11434\n⚙ input.src_lang / tgt_lang   ISO 639-1  (fr · en · de · es · ja …)"]:::cfg
        CFG03 -.- PROC03
    end

    TR --> B03
    B03 --> TL[/"📄 translated_&lt;lang&gt;.json\n[ { text, start, end, words: [] } ]"/]:::file

    %% ── BRICK 04 ──────────────────────────────────────────────────────────
    subgraph B04["04 — TTS"]
        PROC04["Chatterbox — voice cloning\n+ neural speech synthesis"]:::brick
        CFG04["⚙ tts.exaggeration         0.3 neutral/stable → 0.7 very expressive\n⚙ tts.cfg_weight           0.4 creative → 0.7 tight clone of reference\n⚙ tts.max_chars_per_chunk  120  splits text to prevent hallucination\n⚙ tts.max_prompt_seconds   15   trims reference WAV before each call\n⚙ input.voice_reference\n  'auto'       = vocals.wav extracted by step 1\n                 preserves original speaker timbre + accent\n  path/to.wav  = clean 5-30s WAV, no music\n                 professional voice or accent-free target"]:::cfg
        CFG04 -.- PROC04
    end

    TL --> B04
    REF -.->|"reference voice\n(defines timbre + accent)"| B04
    B04 --> DA[/"🔊 dubbed_audio.wav"/]:::file

    %% ── BRICK 05 ──────────────────────────────────────────────────────────
    subgraph B05["05 — ALIGNER"]
        PROC05["faster-whisper — forced alignment\non dubbed audio → word timestamps\n→ ASS/SRT subtitles  → emojis.json\n→ videowizard_segments.json"]:::brick
        CFG05["⚙ subtitles.style\n  hormozi  word-by-word Hormozi/CapCut pop  ★\n  tiktok   segment blocks, bold white\n  youtube  compact, semi-transparent background\n  minimal  clean, no background box\n⚙ subtitles.font / font_size\n⚙ subtitles.margin_v / margin_lr     vertical + horizontal margins\n⚙ subtitles.words_per_chunk          2 fast · 3 standard · 4 dense\n⚙ subtitles.pop_scale_pct            zoom % on word appear (100 = none)\n⚙ subtitles.fade_in_ms               chunk fade-in duration\n⚙ subtitles.colors[]                 cycling highlight colors (ASS hex)\n⚙ emojis.enabled                     true / false\n⚙ emojis.max_count                   cap total emojis (anti-spam)\n⚙ emojis.min_gap_seconds             minimum spacing between emojis"]:::cfg
        CFG05 -.- PROC05
    end

    DA --> B05
    TL -.->|"original translated text\n(prevents Whisper hallucinations\non re-transcription)"| B05
    B05 --> SA[/"📄 subtitles.ass + subtitles.srt"/]:::file
    B05 --> EJ[/"📄 emojis.json\n[ { emoji, start, end } ]"/]:::file
    B05 --> WS[/"📄 videowizard_segments.json\n[ { id, start, end, text,\n    words: [{word, start, end}] } ]"/]:::file

    %% ── BRICK 06 ──────────────────────────────────────────────────────────
    subgraph B06["06 — RENDERER"]
        PROC06["FFmpeg — final video assembly\nblur zones · audio mix · subtitles\n+ Twemoji SVG overlays"]:::brick
        CFG06["⚙ audio.bgm_volume          0.07  background music gain (0=mute)\n⚙ audio.voice_volume         1.15  dubbed voice boost\n⚙ video_layout.width/height  1080×1920  (9:16 TikTok/Reels)\n⚙ video_layout.blur_zone_height  572px  top+bottom blur bands\n    ⚠ coupled with subtitles.margin_v\n⚙ video_layout.blur_sigma        25   gaussian blur intensity\n⚙ emojis.size / y_position       100px / 1600\n⚙ output.video_codec    libx264 ★  libx265 (smaller, slower)\n⚙ output.crf            0=lossless · 18=high ★ · 23=default · 28=low\n⚙ output.preset         ultrafast → fast ★ → slow → veryslow\n⚙ output.audio_bitrate  192k\n── branching by subtitles.engines ──────────────────\n  6a  always if VW templates exist\n      burn_subtitles=False → intermediate/clean_dubbed.mp4\n  6b  if 'native' in engines\n      burn_subtitles=True  → output/{job}_native_dubbed.mp4"]:::cfg
        CFG06 -.- PROC06
    end

    VID --> B06
    BG  --> B06
    DA  --> B06
    SA  --> B06
    EJ  -.->|"if native + emojis.enabled"| B06
    B06 --> CL[/"🎬 clean_dubbed.mp4  (intermediate)\nno burned subtitles → input for VideoWizard"/]:::file
    B06 --> OUT_N([/"✅ &lt;job&gt;_native_dubbed.mp4\nFFmpeg/ASS burned subtitles\n+ Twemoji overlays"/]):::output

    %% ── BRICK 07 ──────────────────────────────────────────────────────────
    subgraph B07["07 — VIDEOWIZARD"]
        PROC07["Remotion/React — animated subtitles\nChrome Headless Shell frame rendering\nExpress server (singleton — survives across templates)"]:::brick
        CFG07["⚙ subtitles.engines  (one output per template)\n  'native'        → step 6b only  (no Remotion)\n  'hormozi'       word-by-word Hormozi  ★\n  'hormoziemoji'  Hormozi + animated emojis\n  'mrbeast'       MrBeast style\n  'mrbeastemoji'  MrBeast + emojis\n  'viral'         viral TikTok style\n  'minimal' · 'modern' · 'highlight' · 'colorshift'\n⚙ videowizard.server_dir        path/to/remotion-server/\n⚙ videowizard.server_port       3001   Express/Remotion port\n⚙ videowizard.http_port         8766   serves video to Remotion\n⚙ videowizard.aspect_ratio      9:16 · 16:9 · 1:1 · 4:5\n⚙ videowizard.startup_timeout   300s   webpack bundle wait\n⚙ input.tgt_lang                passed as 'language' to Remotion\n   ⚠ If Remotion crashes: lsof -ti:3001 | xargs kill -9\n      then: python orchestrator.py --job-id ID --start-from 7"]:::cfg
        CFG07 -.- PROC07
    end

    CL  --> B07
    WS  --> B07
    B07 --> OV1([/"✅ &lt;job&gt;_hormozi_dubbed.mp4"/]):::output
    B07 --> OV2([/"✅ &lt;job&gt;_hormoziemoji_dubbed.mp4"/]):::output
    B07 --> OV3([/"✅ &lt;job&gt;_{template}_dubbed.mp4  …"/]):::output
```

---

## Data flow (text summary)

```
video.mp4 ──[01]──► vocals.wav  +  background.wav
vocals.wav ──[02]──► source_transcript.json   [{text, start, end, words:[{word,start,end}]}]
source_transcript.json ──[03]──► translated_<lang>.json   (same schema, words:[])
translated_<lang>.json + ref_voice.wav ──[04]──► dubbed_audio.wav
dubbed_audio.wav + translated_<lang>.json ──[05]──► subtitles.ass · subtitles.srt
                                                    emojis.json
                                                    videowizard_segments.json
video.mp4 + dubbed_audio.wav + background.wav ──[06a]──► intermediate/clean_dubbed.mp4
video.mp4 + dubbed_audio.wav + background.wav + subtitles.ass + emojis.json
                                              ──[06b]──► output/<job>_native_dubbed.mp4
clean_dubbed.mp4 + videowizard_segments.json ──[07]──► output/<job>_{template}_dubbed.mp4
```

Intermediates: `workspace/intermediate/<job_id>/`  ·  Outputs: `workspace/output/`

---

## Installation

```bash
python3 -m venv .venv && source .venv/bin/activate

# TTS first — pins torch/transformers in the correct order
bash 04_tts/install_chatterbox.sh

# Other bricks
pip install -r 05_aligner/requirements.txt
pip install -r 06_renderer/requirements.txt

# System deps
sudo apt install ffmpeg sox libsox-dev

# Video download (optional)
pip install yt-dlp
```

---

## Downloading source videos (yt-dlp)

```bash
# All Shorts from a channel
yt-dlp \
  -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" \
  -o "workspace/input/%(uploader)s/%(upload_date)s - %(title)s.%(ext)s" \
  --sleep-requests 1 \
  "https://www.youtube.com/@ChannelName/shorts"

# Limit to N videos (e.g. first 5)
yt-dlp ... --playlist-items 1-5 "URL"

# Single video
yt-dlp \
  -f "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best" \
  -o "workspace/input/my_video.%(ext)s" \
  "https://youtube.com/shorts/VIDEO_ID"
```

| Option | Effect |
|--------|--------|
| `--playlist-items 1-5` | First N items only |
| `--match-filter "duration<120"` | Filter videos < 2 min |
| `--sleep-requests 1` | Anti-ban pause between requests |
| `-f "bestvideo+bestaudio"` | Best quality, merge to MP4 |
| `--write-thumbnail` | Save thumbnail |

Then point `input.video_path` in `config.yaml` to the file or folder.

---

## Running the pipeline

```bash
source .venv/bin/activate

# Full pipeline
python orchestrator.py --no-pause

# Resume from step 4
python orchestrator.py --job-id <id> --start-from 4

# Quick test on 15 seconds
python orchestrator.py --demo-seconds 15 --no-pause

# Re-render Remotion templates only (step 7)
python orchestrator.py --job-id <id> --start-from 7
```

**CLI options:**

| Option | Description |
|--------|-------------|
| `--config PATH` | Alternate config file |
| `--start-from N` | Resume from step N (1–7) |
| `--end-at N` | Stop after step N (1–7, default: 7) |
| `--job-id ID` | Reuse an existing job |
| `--no-pause` | Skip manual translation review |
| `--demo-seconds N` | Trim to N seconds (fast iteration) |

### If Remotion crashes

```bash
lsof -ti:3001 | xargs kill -9
python orchestrator.py --job-id <id> --start-from 7
```

---

## Configuration — `config.yaml`

All parameters live in `config.yaml`. Only session-control options remain as CLI flags.

### Voice reference and accent

| Setting | Effect |
|---------|--------|
| `voice_reference: "auto"` | Clones the original speaker's voice (timbre + **accent preserved**). If source is French, dubbed English will have a French accent. Ideal for preserving speaker identity. |
| `voice_reference: "path/to/ref.wav"` | Uses a clean 5–30s WAV (no music). Ideal for accent-free target or a specific professional voice. |

### Translation backend

| Backend | Model | Quality | VRAM |
|---------|-------|---------|------|
| `nllb` | `facebook/nllb-200-3.3B` | ★★★☆☆ | ~7 GB |
| `nllb` | `facebook/nllb-200-1.3B` | ★★☆☆☆ | ~3 GB |
| `ollama` | `qwen2.5:7b` ⭐ | ★★★★★ | ~5 GB |
| `ollama` | `aya-expanse:8b` | ★★★★☆ | ~6 GB |
| `ollama` | `mistral:7b` | ★★★★☆ | ~5 GB |

> **Recommended for fr→de/en/es:** `translator_backend: "ollama"` + `ollama_model: "qwen2.5:7b"`
> Install: `ollama pull qwen2.5:7b`

### Subtitle engines

```yaml
subtitles:
  engines:
    - "native"        # FFmpeg/ASS Hormozi built-in (no Remotion dependency)
    - "hormozi"       # Remotion — classic Hormozi word-by-word
    - "hormoziemoji"  # Remotion — Hormozi + animated emojis  ← custom
    - "mrbeast"       # Remotion — MrBeast style
    - "mrbeastemoji"  # Remotion — MrBeast + emojis
    - "viral"         # Remotion — viral TikTok style
```

One output per engine: `<job_id>_<engine>_dubbed.mp4`. With a single `"native"` engine: backward-compatible `<job_id>_dubbed.mp4`.

### Full config reference

| Section | Key | Default | Description |
|---------|-----|---------|-------------|
| `input` | `video_path` | — | MP4 file or folder (loops all `.mp4`) |
| `input` | `voice_reference` | — | WAV path or `"auto"` |
| `input` | `src_lang` / `tgt_lang` | `fr` / `en` | ISO 639-1 language codes |
| `models` | `separator_model` | `htdemucs_ft` | Demucs model |
| `models` | `asr_model` | `large-v3` | Whisper model size |
| `models` | `asr_compute_type` | `float16` | `float16` GPU / `int8` CPU |
| `models` | `translator_backend` | `nllb` | `nllb` or `ollama` |
| `models` | `nllb_model` | `nllb-200-3.3B` | HuggingFace model ID |
| `models` | `ollama_model` | `qwen2.5:7b` | Ollama model name |
| `tts` | `exaggeration` | `0.5` | Prosody (0.3 = neutral, 0.7 = very expressive) |
| `tts` | `cfg_weight` | `0.5` | Clone guidance (0.4 creative ↔ 0.7 tight) |
| `tts` | `max_chars_per_chunk` | `120` | Anti-hallucination chunk size |
| `tts` | `max_prompt_seconds` | `15` | Reference WAV trim length |
| `subtitles` | `style` | `hormozi` | Native ASS style: `hormozi` · `tiktok` · `youtube` · `minimal` |
| `subtitles` | `font` / `font_size` | `Arial Black` / `70` | Font (PlayResY=1920) |
| `subtitles` | `margin_v` | `430` | Bottom margin — **coupled with `blur_zone_height`** |
| `subtitles` | `words_per_chunk` | `2` | Simultaneous words displayed |
| `subtitles` | `pop_scale_pct` | `132` | Word appear zoom % |
| `subtitles` | `colors` | cyan/yellow/green/magenta | Cycling highlight colors (ASS hex) |
| `subtitles` | `engines` | `["native"]` | Ordered list of subtitle engines |
| `emojis` | `enabled` | `true` | Enable/disable emoji overlays |
| `emojis` | `size` | `100` | Emoji size in pixels |
| `emojis` | `y_position` | `1600` | Top edge Y coordinate |
| `emojis` | `max_count` | `8` | Max emojis per video (anti-spam) |
| `emojis` | `min_gap_seconds` | `5.0` | Minimum spacing between emojis |
| `audio` | `bgm_volume` | `0.07` | Background music gain |
| `audio` | `voice_volume` | `1.15` | Dubbed voice gain |
| `video_layout` | `blur_zone_height` | `572` | Top+bottom blur band height (px) |
| `video_layout` | `blur_sigma` | `25` | Gaussian blur intensity |
| `output` | `crf` | `18` | H.264 quality (0=lossless, 18=high, 23=default) |
| `output` | `preset` | `fast` | Encoding speed preset |
| `videowizard` | `server_port` | `3001` | Remotion Express server port |
| `videowizard` | `http_port` | `8766` | HTTP server port (serves video to Remotion) |
| `videowizard` | `startup_timeout` | `300` | Webpack bundle wait (seconds) |

---

## Testing a single brick

```bash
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
| `06_renderer/renderer.py` | `render(video, dubbed, background, subs, job_id, burn_subtitles, ...)` | `RenderResult` |
| `07_videowizard/videowizard.py` | `render(clean_video, segments_json, job_id, template, ...)` | `VideoWizardResult` |

Types defined in `shared/models.py`.

---

## Workspace structure

```
workspace/
├── input/
│   ├── video.mp4                      # Source video (or folder)
│   └── voices/ref_voice.wav           # Manual voice ref (optional if voice_reference: auto)
├── intermediate/<job_id>/
│   ├── state.json                     # Resume state (--start-from)
│   ├── vocals.wav                     # Isolated voice (also ref if auto)
│   ├── background.wav
│   ├── source_transcript.json
│   ├── translated_<lang>.json
│   ├── dubbed_audio.wav
│   ├── subtitles.ass / .srt
│   ├── emojis.json
│   ├── videowizard_segments.json      # Segments for Remotion
│   └── clean_dubbed.mp4               # Video without burned subtitles
└── output/
    ├── <job_id>_native_dubbed.mp4
    ├── <job_id>_hormozi_dubbed.mp4
    ├── <job_id>_hormoziemoji_dubbed.mp4
    └── <job_id>_mrbeast_dubbed.mp4   …
```

---

## VRAM usage (RTX 3090 24 GB)

| Brick | Model | VRAM |
|-------|-------|------|
| Demucs | htdemucs_ft | ~4 GB |
| Whisper ASR | large-v3 float16 | ~10 GB |
| NLLB | nllb-200-3.3B | ~8 GB |
| Ollama | qwen2.5:7b | ~5 GB |
| Chatterbox TTS | — | ~4 GB |
| FFmpeg / Remotion | — | CPU |

Models are freed between steps (`gc.collect()` + `torch.cuda.empty_cache()`).

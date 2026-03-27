#!/usr/bin/env python3
"""
orchestrate_short.py — Orchestrateur unifié ComfyUI + legacy pipeline.

Produit un short complet à partir d'une URL YouTube :
  1. Télécharge le short (yt-dlp)
  2. Sépare vocals / background (ComfyUI: Separator)
  3. Transcrit l'audio source (ComfyUI: ASR)
  4. Reformule le texte (ComfyUI: Reformulate via Ollama)
  5. Synthétise la voix reporter (ComfyUI: XTTS2 avec ref Qwen3)
  6. Aligne audio TTS + génère sous-titres (Legacy: 05_aligner)
  7. Génère la vidéo du présentateur (ComfyUI: LTX-2.3)
  8. Rendu final : blur + présentateur + sous-titres + audio (Legacy: 06_renderer)

Usage :
  source .venv_comfyui/bin/activate
  python orchestrate_short.py \\
    --url "https://www.youtube.com/shorts/IviHHRw8884" \\
    --voice workspace/input/voices/qwen3_presets/reporter_q01_sobre_095_00001_.flac \\
    --presenter-image workspace/input/avatar/moisentateur2.jpg \\
    --duration 12

Pré-requis :
  - ComfyUI lancé (bash launch_comfyui.sh)
  - Ollama lancé (ollama serve) si reformulation activée
  - .venv_comfyui activé
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import requests
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.config import (
    INTER_DIR, OUTPUT_DIR, HF_HOME_DIR, TORCH_HOME_DIR,
    BGM_VOLUME, VOICE_VOLUME,
)

COMFYUI_API = "http://127.0.0.1:8188"
DEFAULT_VOICE_REF = ROOT / "workspace" / "input" / "voices" / "qwen3_presets" / "reporter_q01_sobre_095_00001_.flac"
DEFAULT_PRESENTER_IMAGE = "moisentateur2.jpg"  # Must exist in comfyui/input/


# ── Helpers ──────────────────────────────────────────────────────────────────

def _comfyui_queue(prompt: dict, timeout: int = 900) -> dict:
    """Submit prompt to ComfyUI and wait for completion."""
    resp = requests.post(f"{COMFYUI_API}/prompt", json={"prompt": prompt})
    data = resp.json()
    if "prompt_id" not in data:
        raise RuntimeError(f"ComfyUI rejected prompt: {json.dumps(data, indent=2)[:1000]}")

    prompt_id = data["prompt_id"]
    print(f"  ComfyUI prompt_id: {prompt_id}")

    # Poll for completion
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(2)
        hist = requests.get(f"{COMFYUI_API}/history/{prompt_id}").json()
        if prompt_id in hist:
            entry = hist[prompt_id]
            if entry.get("status", {}).get("completed", False):
                return entry
            if entry.get("status", {}).get("status_str") == "error":
                raise RuntimeError(f"ComfyUI execution error: {json.dumps(entry.get('status'), indent=2)[:1000]}")
    raise TimeoutError(f"ComfyUI prompt {prompt_id} timed out after {timeout}s")


def _save_comfyui_audio(result: dict, node_id: str, output_path: Path,
                        filename_prefix: str = "") -> Path:
    """Extract audio output from ComfyUI result and save to file."""
    outputs = result.get("outputs", {}).get(node_id, {})
    audios = outputs.get("audio", [])

    src = None
    if audios:
        audio_info = audios[0]
        filename = audio_info.get("filename", "")
        subfolder = audio_info.get("subfolder", "")
        src = ROOT / "comfyui" / "output" / subfolder / filename
        if not src.exists():
            src = ROOT / "comfyui" / "temp" / subfolder / filename

    # Fallback for cached results: find latest matching file
    if (src is None or not src.exists()) and filename_prefix:
        out_dir = ROOT / "comfyui" / "output"
        candidates = sorted(out_dir.glob(f"{filename_prefix}*"), key=lambda p: p.stat().st_mtime, reverse=True)
        if candidates:
            src = candidates[0]

    if src is None or not src.exists():
        raise FileNotFoundError(f"ComfyUI audio not found for node {node_id} (prefix={filename_prefix})")

    # Convert to WAV if needed (ComfyUI saves as FLAC)
    if src.suffix != ".wav":
        data, sr = sf.read(str(src), dtype="float32")
        sf.write(str(output_path), data, sr)
    else:
        import shutil
        shutil.copy2(str(src), str(output_path))
    print(f"  Audio saved: {output_path.name} (from {src.name})")
    return output_path


def _save_comfyui_text(result: dict, node_id: str, output_idx: int = 0) -> str:
    """Extract text output from ComfyUI result."""
    outputs = result.get("outputs", {}).get(node_id, {})
    # For STRING outputs, ComfyUI stores them in the 'text' key
    texts = outputs.get("text", [])
    if texts:
        return texts[output_idx] if output_idx < len(texts) else texts[0]
    raise RuntimeError(f"No text output from node {node_id}")


# ── Pipeline Steps ───────────────────────────────────────────────────────────

def step_1_download_and_separate(url: str, job_dir: Path) -> dict:
    """Download + Separate via legacy bricks (direct calls)"""
    print("\n[1/8] Download + Separation...")

    # Download via yt-dlp
    dl_dir = ROOT / "workspace" / "input" / "downloads"
    dl_dir.mkdir(parents=True, exist_ok=True)

    video_id = url.rstrip("/").split("/")[-1].split("?")[0]
    expected = dl_dir / f"{video_id}.mp4"

    if expected.exists():
        video_path = str(expected)
        print(f"  Déjà téléchargé: {expected.name}")
    else:
        print(f"  Téléchargement: {url}")
        cmd = [
            "yt-dlp", "-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
            "--merge-output-format", "mp4",
            "-o", str(dl_dir / "%(id)s.%(ext)s"),
            url,
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"yt-dlp échoué:\n{res.stderr[-1000:]}")
        # Find downloaded file
        candidates = sorted(dl_dir.glob(f"{video_id}*"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not candidates:
            raise RuntimeError("Aucun fichier téléchargé trouvé")
        video_path = str(candidates[0])
        print(f"  Téléchargé: {Path(video_path).name}")

    # Extract audio via ffmpeg
    raw_audio = job_dir / "raw_audio.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-i", video_path, "-vn", "-ac", "1", "-ar", "24000",
         "-sample_fmt", "s16", str(raw_audio)],
        capture_output=True, text=True,
    )

    # Separate via legacy brick 01
    sys.path.insert(0, str(ROOT / "01_separator"))
    from separator import separate
    sep_result = separate(video_path=video_path, job_id=job_dir.name)

    return {
        "vocals": sep_result.vocals_path,
        "background": sep_result.background_path,
        "video": video_path,
    }


def step_2_asr(vocals_path: str, language: str, job_dir: Path, job_id: str) -> dict:
    """ASR direct (legacy brick 02) → text + segments_json"""
    print("\n[2/8] ASR (transcription directe)...")

    sys.path.insert(0, str(ROOT / "02_asr"))
    from asr import transcribe

    result = transcribe(
        audio_path=vocals_path,
        job_id=job_id,
        language=language,
    )

    # Read the segments JSON
    segments_json = Path(result.transcript_path).read_text(encoding="utf-8")
    segments = json.loads(segments_json)
    full_text = " ".join(seg["text"] for seg in segments)

    print(f"  {len(segments)} segments, langue={result.detected_language}")

    # Free Whisper VRAM
    import gc
    import torch
    from asr import _model
    global _asr_model
    try:
        from asr import get_model as _get_asr
        # Force unload
        import asr as _asr_mod
        if _asr_mod._model is not None:
            if hasattr(_asr_mod._model, "model") and hasattr(_asr_mod._model.model, "unload_model"):
                _asr_mod._model.model.unload_model()
            del _asr_mod._model
            _asr_mod._model = None
            gc.collect()
            torch.cuda.empty_cache()
            print("  Whisper VRAM libérée")
    except Exception:
        pass

    return {
        "text": full_text,
        "segments_json": segments_json,
        "segments_path": result.transcript_path,
    }


def step_3_reformulate(text: str, src_lang: str, job_dir: Path) -> dict:
    """Reformulate text via direct Ollama HTTP call"""
    print("\n[3/8] Reformulation (Ollama directe)...")

    from shared.config import OLLAMA_HOST, OLLAMA_MODEL

    instruction = (
        "Tu es un journaliste TV français professionnel. "
        "Reformule ce texte pour un reportage de 30 secondes. "
        "Garde l'essentiel, rends-le percutant et dynamique. "
        "Réponds uniquement avec le texte reformulé, en français."
    )
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": f"{instruction}\n\n{text}",
        "stream": False,
        "options": {"temperature": 0.3},
    }

    try:
        resp = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120)
        resp.raise_for_status()
        reformulated = resp.json().get("response", "").strip()
        if not reformulated:
            raise ValueError("Réponse vide")
    except Exception as e:
        print(f"  Reformulation échouée ({e}) — utilisation du texte original")
        reformulated = text

    reform_path = job_dir / "reformulated.txt"
    reform_path.write_text(reformulated, encoding="utf-8")
    print(f"  Texte reformulé: {reformulated[:100]}...")
    return {"text": reformulated, "path": str(reform_path)}


def step_4_tts(text: str, voice_ref: str, language: str,
               job_dir: Path, target_duration: float = 0) -> dict:
    """TTS via ComfyUI XTTS2 (voice cloning) → dubbed_audio.wav, stretched to target duration."""
    print("\n[4/8] TTS (XTTS2 voice cloning)...")
    prompt = {
        "1": {
            "class_type": "PipelineTTSXTTS2",
            "inputs": {
                "text": text,
                "reference_voice": voice_ref,
                "language": language,
                "speed": 1.0,
                "max_chars_per_chunk": 200,
            },
        },
        "2": {
            "class_type": "SaveAudio",
            "inputs": {"audio": ["1", 0], "filename_prefix": "orch_dubbed"},
        },
    }
    result = _comfyui_queue(prompt)
    raw_path = job_dir / "dubbed_audio_raw.wav"
    dubbed_path = job_dir / "dubbed_audio.wav"
    _save_comfyui_audio(result, "2", raw_path, filename_prefix="orch_dubbed")

    # Stretch audio to match source video duration (avoid silence gap at end)
    if target_duration > 0:
        raw_info = sf.info(str(raw_path))
        ratio = raw_info.duration / target_duration
        if abs(ratio - 1.0) > 0.02:  # >2% difference → stretch
            # FFmpeg atempo filter: range [0.5, 2.0], chain for larger ratios
            atempo_filters = []
            r = ratio
            while r > 2.0:
                atempo_filters.append("atempo=2.0")
                r /= 2.0
            while r < 0.5:
                atempo_filters.append("atempo=0.5")
                r *= 2.0
            atempo_filters.append(f"atempo={r:.4f}")
            af = ",".join(atempo_filters)
            print(f"  Stretching audio: {raw_info.duration:.1f}s → {target_duration:.1f}s (ratio={ratio:.3f})")
            res = subprocess.run(
                ["ffmpeg", "-y", "-i", str(raw_path), "-af", af, str(dubbed_path)],
                capture_output=True, text=True,
            )
            if res.returncode != 0:
                print(f"  Stretching échoué, utilisation audio brut")
                import shutil
                shutil.copy2(str(raw_path), str(dubbed_path))
        else:
            import shutil
            shutil.copy2(str(raw_path), str(dubbed_path))
    else:
        import shutil
        shutil.copy2(str(raw_path), str(dubbed_path))

    dub_info = sf.info(str(dubbed_path))
    print(f"  Audio final: {dub_info.duration:.1f}s")
    return {"dubbed_audio": str(dubbed_path)}


def _text_to_segments(text: str, audio_duration: float) -> list:
    """Split text into sentence-level segments with proportional timestamps."""
    import re
    sentences = re.split(r'(?<=[.!?;])\s+', text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        return [{"text": text, "start": 0.0, "end": audio_duration, "words": []}]

    total_chars = sum(len(s) for s in sentences)
    segments = []
    t = 0.0
    for s in sentences:
        ratio = len(s) / total_chars if total_chars > 0 else 1.0 / len(sentences)
        dur = ratio * audio_duration
        segments.append({"text": s, "start": t, "end": t + dur, "words": []})
        t += dur
    return segments


def step_5_align(dubbed_audio: str, text: str, segments_path: str,
                 language: str, job_dir: Path, job_id: str,
                 was_reformulated: bool = False) -> dict:
    """Forced alignment + subtitle generation (legacy brick 05)"""
    print("\n[5/8] Alignement + sous-titres (legacy)...")

    audio_info = sf.info(dubbed_audio)

    if not was_reformulated and segments_path and Path(segments_path).exists():
        # Use original ASR segments (proper multi-segment timestamps)
        text_path = segments_path
        segs = json.loads(Path(segments_path).read_text(encoding="utf-8"))
        print(f"  Segments ASR originaux: {len(segs)}")
    else:
        # Reformulated text: split into sentences with proportional timestamps
        segs = _text_to_segments(text, audio_info.duration)
        text_path = str(job_dir / "aligned_segments.json")
        Path(text_path).write_text(json.dumps(segs, ensure_ascii=False), encoding="utf-8")
        print(f"  Segments recréés: {len(segs)}")

    # Import and call aligner directly (same venv)
    sys.path.insert(0, str(ROOT / "05_aligner"))
    from aligner import align

    result = align(
        audio_path=dubbed_audio,
        text_path=text_path,
        job_id=job_id,
        language=language,
        subtitle_style="hormozi",
        font_size=44,
        margin_v=380,
    )

    print(f"  ASS: {result.ass_path}")
    print(f"  SRT: {result.srt_path}")
    return {
        "ass_path": result.ass_path,
        "srt_path": result.srt_path,
        "emojis_path": result.emojis_json_path,
    }


def step_6_presenter(text: str, presenter_image: str, duration: float,
                     job_dir: Path) -> dict:
    """Generate presenter video via ComfyUI LTX-2.3"""
    print("\n[6/8] Génération vidéo présentateur (LTX-2.3)...")

    # Load and submit the LTX workflow with modifications
    wf_path = ROOT / "comfyui" / "user" / "default" / "workflows" / "video_ltx2_3_ia2v_adam.json"
    if not wf_path.exists():
        print("  LTX workflow introuvable — skip présentateur")
        return {"presenter_video": ""}

    sys.path.insert(0, str(ROOT / "comfyui"))
    from run_workflow import get_object_info, expand_workflow

    with open(wf_path) as f:
        wf = json.load(f)

    object_info = get_object_info(COMFYUI_API)
    prompt = expand_workflow(wf, object_info)

    # Remove the pipeline nodes (we don't need VideoLoad/Separator/ASR/TTS)
    for nid in ["366", "368", "367", "369"]:
        prompt.pop(nid, None)

    # Override the TTS audio input with our dubbed audio
    # TrimAudioDuration [332] normally gets audio from TTS [369]
    # We need to provide our audio instead — but we can't inject a file path directly
    # Solution: skip presenter for now if too complex, or use the LTX text-only mode

    # For now: use text-to-video mode (no audio conditioning)
    # Override the prompt text
    if "319" in prompt:
        prompt["319"]["inputs"]["value"] = (
            f"A charismatic male French TV news presenter in a modern studio "
            f"delivers breaking news with dynamic gestures and confident expression. "
            f"Professional lighting, shallow depth of field."
        )

    # Set duration
    if "331" in prompt:
        prompt["331"]["inputs"]["value"] = duration

    # Remove audio-dependent nodes if they reference removed TTS node
    for nid in list(prompt.keys()):
        node = prompt[nid]
        for inp_name, val in list(node["inputs"].items()):
            if isinstance(val, list) and str(val[0]) in ["366", "367", "368", "369"]:
                del node["inputs"][inp_name]

    try:
        result = _comfyui_queue(prompt, timeout=900)
        # Find the output video
        video_dir = ROOT / "comfyui" / "output" / "video"
        if video_dir.exists():
            videos = sorted(video_dir.glob("LTX_2.3_ia2v_*.mp4"), key=lambda p: p.stat().st_mtime)
            if videos:
                presenter_path = job_dir / "presenter.mp4"
                import shutil
                shutil.copy2(str(videos[-1]), str(presenter_path))
                print(f"  Présentateur: {presenter_path.name}")
                return {"presenter_video": str(presenter_path)}
    except Exception as e:
        print(f"  LTX-2.3 échoué: {e}")

    return {"presenter_video": ""}


def step_7_render(video_path: str, dubbed_audio: str, background: str,
                  ass_path: str, emojis_path: str, presenter_video: str,
                  job_id: str) -> dict:
    """Final render: blur + presenter overlay + subtitles + audio mix"""
    print("\n[7/8] Rendu final (FFmpeg)...")

    sys.path.insert(0, str(ROOT / "06_renderer"))
    from renderer import render

    result = render(
        video_path=video_path,
        dubbed_audio_path=dubbed_audio,
        background_audio_path=background,
        subtitles_ass_path=ass_path,
        job_id=job_id,
        bgm_volume=BGM_VOLUME,
        voice_volume=VOICE_VOLUME,
        emojis_json_path=emojis_path,
        presenter_video_path=presenter_video,
    )

    print(f"  Vidéo finale: {result.output_path} ({result.file_size_mb:.1f} MB)")
    return {"output": result.output_path}


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Orchestrateur unifié : short complet à partir d'une URL YouTube"
    )
    parser.add_argument("--url", required=True, help="URL YouTube Shorts")
    parser.add_argument("--voice", default=str(DEFAULT_VOICE_REF),
                        help="WAV référence voix (Qwen3 preset)")
    parser.add_argument("--presenter-image", default=DEFAULT_PRESENTER_IMAGE,
                        help="Image du présentateur (pour LTX-2.3)")
    parser.add_argument("--duration", type=float, default=12.0,
                        help="Durée vidéo présentateur (secondes)")
    parser.add_argument("--lang", default="fr", help="Langue source")
    parser.add_argument("--tgt-lang", default="fr", help="Langue cible (fr=reformulation)")
    parser.add_argument("--job-id", default=None)
    parser.add_argument("--start-from", type=int, default=1,
                        help="Reprendre à l'étape N (1-7)")
    parser.add_argument("--skip-presenter", action="store_true",
                        help="Sauter la génération LTX présentateur")
    parser.add_argument("--skip-reformulate", action="store_true",
                        help="Utiliser la transcription brute sans reformulation")
    parser.add_argument("--stretch-mode", choices=["global", "none"], default="global",
                        help="Alignement durée audio: global=stretch total, none=pas de stretch")
    parser.add_argument("--comfyui-api", default=COMFYUI_API,
                        help="URL ComfyUI API")
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    job_dir = INTER_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    state_path = job_dir / "state.json"

    print(f"{'='*60}")
    print(f"  Orchestrate Short — job_id: {job_id}")
    print(f"  URL: {args.url}")
    print(f"  Voice: {Path(args.voice).name}")
    print(f"  Duration: {args.duration}s")
    print(f"{'='*60}")

    # Load state if resuming
    state = {}
    if state_path.exists() and args.start_from > 1:
        state = json.loads(state_path.read_text())
        print(f"  Reprise depuis étape {args.start_from}, state chargé")

    def save_state():
        state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False))

    # ── Step 1: Download + Separate ──────────────────────────────────────
    if args.start_from <= 1:
        result = step_1_download_and_separate(args.url, job_dir)
        state.update(result)
        save_state()

    # ── Step 2: ASR ──────────────────────────────────────────────────────
    if args.start_from <= 2:
        result = step_2_asr(state["vocals"], args.lang, job_dir, job_id)
        state.update(result)
        save_state()

    # ── Step 3: Reformulate ──────────────────────────────────────────────
    if args.start_from <= 3:
        if args.skip_reformulate:
            state["reformulated_text"] = state["text"]
            print("\n[3/8] Reformulation skippée")
        else:
            result = step_3_reformulate(state["text"], args.lang, job_dir)
            state["reformulated_text"] = result["text"]
        save_state()

    # ── Step 4: TTS ──────────────────────────────────────────────────────
    if args.start_from <= 4:
        # Get source video duration for audio stretching
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", state["video"]],
            capture_output=True, text=True,
        )
        video_duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0
        target_dur = video_duration if args.stretch_mode == "global" else 0
        result = step_4_tts(
            state["reformulated_text"], args.voice, args.tgt_lang, job_dir,
            target_duration=target_dur,
        )
        state.update(result)
        save_state()

    # ── Step 5: Align + Subtitles ────────────────────────────────────────
    if args.start_from <= 5:
        result = step_5_align(
            dubbed_audio=state["dubbed_audio"],
            text=state["reformulated_text"],
            segments_path=state.get("segments_path", ""),
            language=args.tgt_lang,
            job_dir=job_dir,
            job_id=job_id,
            was_reformulated=not args.skip_reformulate,
        )
        state.update(result)
        save_state()

    # ── Step 6: Presenter Video ──────────────────────────────────────────
    if args.start_from <= 6:
        if args.skip_presenter:
            state["presenter_video"] = ""
            print("\n[6/8] Présentateur skippé")
        else:
            result = step_6_presenter(
                state["reformulated_text"], args.presenter_image,
                args.duration, job_dir,
            )
            state.update(result)
        save_state()

    # ── Step 7: Final Render ─────────────────────────────────────────────
    if args.start_from <= 7:
        result = step_7_render(
            video_path=state["video"],
            dubbed_audio=state["dubbed_audio"],
            background=state["background"],
            ass_path=state["ass_path"],
            emojis_path=state.get("emojis_path", ""),
            presenter_video=state.get("presenter_video", ""),
            job_id=job_id,
        )
        state.update(result)
        save_state()

    print(f"\n{'='*60}")
    print(f"  TERMINÉ — {state.get('output', '?')}")
    print(f"  Job: {job_id}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()

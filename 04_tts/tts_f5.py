"""
04_tts/tts_f5.py
─────────────────
Backend F5-TTS — synthèse vocale non-autorégressive (Flow Matching + DiT).

F5-TTS utilise un modèle de diffusion (non-autorégressif), ce qui élimine
le problème de troncature/corruption des derniers mots typique des modèles
autorégressifs comme Chatterbox.

Repo : https://github.com/SWivid/F5-TTS  (14k+ ⭐)
Install : pip install f5-tts
"""
import os
import sys
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from shared.config import HF_HOME_DIR, TTS_MAX_PROMPT_SECONDS

os.environ.setdefault("HF_HOME", str(HF_HOME_DIR))

import torch
import torchaudio
import soundfile as sf

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None


def _get_model(model_name: str = "F5TTS_v1_Base"):
    global _model
    if _model is None:
        from f5_tts.api import F5TTS
        print(f"[tts-f5] Chargement F5-TTS ({model_name}) sur {DEVICE}…")
        _model = F5TTS(
            model=model_name,
            device=DEVICE,
            hf_cache_dir=str(HF_HOME_DIR),
        )
        print("[tts-f5] Modèle F5-TTS chargé.")
    return _model


def _trim_reference(wav_path: str, max_seconds: float = TTS_MAX_PROMPT_SECONDS) -> str:
    """Tronque le WAV de référence si > max_seconds."""
    import tempfile
    info = sf.info(wav_path)
    if info.duration <= max_seconds:
        return wav_path
    data, sr_rate = sf.read(wav_path)
    trimmed = data[:int(sr_rate * max_seconds)]
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, trimmed, sr_rate)
    print(f"[tts-f5] Référence tronquée : {info.duration:.1f}s → {max_seconds}s")
    return tmp.name


def _time_stretch(audio: torch.Tensor, sr: int, ratio: float) -> torch.Tensor:
    """Étire/compresse audio via ffmpeg atempo (préserve la hauteur tonale)."""
    import subprocess
    import tempfile

    ratio = max(0.4, min(ratio, 4.0))
    filters, r = [], ratio
    while r > 2.0:
        filters.append("atempo=2.0")
        r /= 2.0
    while r < 0.5:
        filters.append("atempo=0.5")
        r *= 2.0
    filters.append(f"atempo={r:.6f}")

    tmp_in  = tempfile.mktemp(suffix=".wav")
    tmp_out = tempfile.mktemp(suffix=".wav")
    try:
        torchaudio.save(tmp_in, audio, sr)
        subprocess.run(
            ["ffmpeg", "-y", "-i", tmp_in, "-filter:a", ",".join(filters), tmp_out],
            check=True, capture_output=True,
        )
        data, _ = sf.read(tmp_out)
        if data.ndim == 1:
            return torch.tensor(data, dtype=torch.float32).unsqueeze(0)
        return torch.tensor(data.T, dtype=torch.float32)
    finally:
        for f in [tmp_in, tmp_out]:
            try:
                os.unlink(f)
            except OSError:
                pass


def synthesize_f5(
    segments: List[dict],
    reference_wav: str,
    output_path: Path,
    model_name: str = "F5TTS_v1_Base",
    nfe_step: int = 32,
    speed: float = 1.0,
    ref_text: str = "",
) -> None:
    """
    Synthèse F5-TTS segment par segment + placement aux timestamps source.

    Parameters
    ----------
    segments      : liste de dicts {text, start, end, words}
    reference_wav : chemin vers le WAV de référence (voix à cloner)
    output_path   : chemin de sortie du WAV final
    model_name    : nom du modèle F5-TTS (défaut: F5TTS_v1_Base)
    nfe_step      : nombre de pas de diffusion (plus = qualité, moins = vitesse)
    speed         : multiplicateur de vitesse (1.0 = normal)
    ref_text      : transcription de la référence (vide = ASR automatique)
    """
    model = _get_model(model_name)
    ref   = _trim_reference(str(Path(reference_wav).resolve()))

    # F5-TTS output sample rate = 24000
    sr = 24000

    seg_results: List[tuple] = []   # (src_start, src_end, audio [1, T])
    total = len([s for s in segments if s.get("text", "").strip()])
    done  = 0

    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue

        src_start = float(seg.get("start", 0.0))
        src_end   = float(seg.get("end",   src_start + 1.0))
        done += 1
        print(f"[tts-f5] Segment {done}/{total} : "
              f"'{text[:70]}{'…' if len(text) > 70 else ''}'")

        try:
            wav, out_sr, _ = model.infer(
                ref_file=ref,
                ref_text=ref_text,
                gen_text=text,
                nfe_step=nfe_step,
                speed=speed,
                show_info=lambda x: None,   # suppress verbose info
            )
            sr = out_sr  # use actual output sample rate

            # wav can be numpy array or torch tensor
            if not isinstance(wav, torch.Tensor):
                wav = torch.tensor(wav, dtype=torch.float32)
            if wav.dim() == 1:
                wav = wav.unsqueeze(0)
            wav = wav.cpu()

            if wav.shape[1] >= int(sr * 0.05):   # ignore artifacts < 50 ms
                seg_results.append((src_start, src_end, wav))
            else:
                print(f"[tts-f5]   ⚠️  Audio trop court (< 50ms), segment ignoré")
        except Exception as e:
            print(f"[tts-f5]   ⚠️  Segment échoué : {e}")

    if not seg_results:
        raise RuntimeError("[tts-f5] F5-TTS : aucun audio généré.")

    # ── Phase 2 : placement aux timestamps sources + étirement temporel ───────
    max_src_end = max(e for _, e, _ in seg_results)
    output      = torch.zeros(1, int((max_src_end + 0.5) * sr))

    for i, (src_start, src_end, seg_audio) in enumerate(seg_results):
        src_dur = src_end - src_start
        tts_dur = seg_audio.shape[1] / sr

        if src_dur > 0.2 and abs(tts_dur / src_dur - 1.0) > 0.05:
            ratio = tts_dur / src_dur
            print(f"[tts-f5]   ↔  seg {i+1} : {tts_dur:.2f}s → {src_dur:.2f}s "
                  f"(atempo ×{ratio:.2f})")
            seg_audio = _time_stretch(seg_audio, sr, ratio)

        start_s = max(0, int(src_start * sr))
        if i + 1 < len(seg_results):
            max_n = int(seg_results[i + 1][0] * sr) - start_s
        else:
            max_n = output.shape[1] - start_s
        n = min(seg_audio.shape[1], max(0, max_n))
        if n > 0:
            output[0, start_s:start_s + n] = seg_audio[0, :n]

    torchaudio.save(str(output_path), output, sr)
    duration = output.shape[1] / sr
    print(f"[tts-f5] ✅  dubbed_audio.wav → {output_path.name} ({duration:.1f}s)")

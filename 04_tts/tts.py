"""
04_tts/tts.py
──────────────
Brique 4 — Synthèse vocale avec clonage de voix (Chatterbox-TTS).

Entrée  :
  - workspace/intermediate/<job_id>/translated_<tgt_lang>.json
  - workspace/input/reference_voice.wav  (5 à 30 s, voix propre et sans bruit)

Sortie  : workspace/intermediate/<job_id>/dubbed_audio.wav

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
STRATÉGIE ANTI-HALLUCINATION (Chatterbox)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Chatterbox peut produire des répétitions ou des sons parasites quand
le texte d'un seul appel `generate()` dépasse ~220 caractères.

Corrections appliquées :
  A. Synthèse SEGMENT PAR SEGMENT (chaque entrée JSON = 1 appel)
  B. Découpage automatique des segments trop longs (> TTS_MAX_CHARS_PER_CHUNK)
     aux frontières de phrases/clauses (., !, ?, ;, ,)
  C. Silences inter-segments proportionnels aux gaps temporels JSON
  D. Post-filtrage : chunks audio < 50 ms ignorés (artefacts de fin)
  E. Paramètres exaggeration/cfg_weight calibrés pour la stabilité
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Usage CLI :
  python 04_tts/tts.py \\
    --translated workspace/intermediate/test01/translated_en.json \\
    --reference  workspace/input/ref_voice.wav \\
    --tgt-lang   en \\
    --job-id     test01

  # Paramètres Chatterbox ajustables :
  python 04_tts/tts.py ... --exaggeration 0.4 --cfg-weight 0.6

Dépendances : bash 04_tts/install_chatterbox.sh
"""
import argparse
import gc
import importlib.util
import json
import os
import re
import sys
import uuid
from pathlib import Path
from typing import List

# ── Cache → SSD (must be set before importing torch / chatterbox) ─────────────
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
from shared.config import TTS_BACKEND, TTS_MAX_CHARS_PER_CHUNK, TTS_MAX_PROMPT_SECONDS, HF_HOME_DIR
os.environ.setdefault("HF_HOME", str(HF_HOME_DIR))

import torch
import torchaudio
import soundfile as sf

from shared.models import SynthesizeResult

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

_model = None


# ─────────────────────────────────────────────────────────────────────────────
# Chargement du modèle (singleton)
# ─────────────────────────────────────────────────────────────────────────────

def get_model():
    global _model
    if _model is None:
        from chatterbox.tts import ChatterboxTTS
        print(f"[tts] Chargement Chatterbox sur {DEVICE}…")
        _model = ChatterboxTTS.from_pretrained(device=DEVICE)
        print("[tts] Modèle Chatterbox chargé.")
    return _model


# ─────────────────────────────────────────────────────────────────────────────
# Troncature du prompt audio de référence (fix hallucination)
# ─────────────────────────────────────────────────────────────────────────────

def _trim_reference(wav_path: str, max_seconds: float = TTS_MAX_PROMPT_SECONDS) -> str:
    """
    Si le WAV de référence dépasse max_seconds, écrit une copie tronquée dans /tmp
    et retourne son chemin. Retourne le chemin original si déjà assez court.
    """
    import atexit
    import tempfile
    info = sf.info(wav_path)
    if info.duration <= max_seconds:
        return wav_path
    data, sr_rate = sf.read(wav_path)
    trimmed = data[:int(sr_rate * max_seconds)]
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    sf.write(tmp.name, trimmed, sr_rate)
    atexit.register(lambda p=tmp.name: os.unlink(p) if os.path.exists(p) else None)
    print(f"[tts] Référence tronquée : {info.duration:.1f}s → {max_seconds}s ({tmp.name})")
    return tmp.name


# ─────────────────────────────────────────────────────────────────────────────
# Découpage de texte long (fix B)
# ─────────────────────────────────────────────────────────────────────────────

def _split_text(text: str, max_chars: int = TTS_MAX_CHARS_PER_CHUNK) -> List[str]:
    """
    Découpe `text` en morceaux de <= max_chars caractères.
    Coupe prioritairement aux fins de phrases (. ! ? ;),
    puis aux virgules, puis brutalement si nécessaire.
    Retourne une liste de chaînes non vides.
    """
    text = text.strip()
    if len(text) <= max_chars:
        return [text] if text else []

    chunks: List[str] = []
    # Délimiteurs par ordre de préférence
    for pattern in [r"(?<=[.!?;])\s+", r"(?<=,)\s+", r"\s+"]:
        parts = re.split(pattern, text)
        current = ""
        for part in parts:
            candidate = (current + " " + part).strip() if current else part
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    chunks.append(current)
                # Si le part seul est encore trop long → découpe dure
                while len(part) > max_chars:
                    chunks.append(part[:max_chars])
                    part = part[max_chars:]
                current = part
        if current:
            chunks.append(current)
        # Stopper dès qu'on a bien découpé
        if all(len(c) <= max_chars for c in chunks):
            break

    return [c for c in chunks if c.strip()]


# ─────────────────────────────────────────────────────────────────────────────
# Étirement temporel via ffmpeg atempo (préserve la hauteur tonale)
# ─────────────────────────────────────────────────────────────────────────────

def _time_stretch(audio: torch.Tensor, sr: int, ratio: float) -> torch.Tensor:
    """
    Étire/compresse `audio` via ffmpeg atempo.
    ratio = tts_duration / src_duration :
      > 1 → accélérer (audio trop long), < 1 → ralentir (audio trop court).
    Chaîne les filtres automatiquement si ratio hors de [0.5, 2.0].
    """
    import subprocess
    import tempfile

    ratio = max(0.4, min(ratio, 4.0))  # borne de sécurité

    # Chaîne de filtres atempo (chaque étage ∈ [0.5, 2.0])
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


# TODO (amélioration future) : au lieu de compresser chaque segment individuellement
# via atempo, appliquer un facteur de vitesse global unique (durée_total_tts / durée_source)
# pour un rythme vocal plus uniforme, sans changements de tempo audibles entre segments.
# L'approche actuelle (par segment) est plus précise mais peut créer des micro-décalages
# de rythme perceptibles sur les transitions de segments.

# ─────────────────────────────────────────────────────────────────────────────
# Synthèse Chatterbox — deux phases : synthèse puis placement aux timestamps
# ─────────────────────────────────────────────────────────────────────────────

def synthesize_chatterbox(
    segments: List[dict],
    reference_wav: str,
    output_path: Path,
    exaggeration: float = 0.5,
    cfg_weight: float = 0.5,
) -> None:
    """
    Phase 1 : synthèse Chatterbox segment par segment.
    Phase 2 : placement de chaque segment à son timestamp SOURCE avec étirement
              temporel (ffmpeg atempo) si la durée TTS s'écarte de > 5% de la
              durée source. Garantit la synchronisation voix ↔ vidéo.

    Parameters
    ----------
    segments      : liste de dicts {text, start, end, words} (timestamps source)
    reference_wav : chemin vers le WAV de référence (voix à cloner)
    output_path   : chemin de sortie du WAV final
    exaggeration  : expressivité Chatterbox (0.3-0.7 recommandé, défaut 0.5)
    cfg_weight    : guidance scale (0.4-0.7 recommandé, défaut 0.5)
    """
    model = get_model()
    sr    = model.sr
    ref   = _trim_reference(str(Path(reference_wav).resolve()))

    # ── Phase 1 : synthèse ────────────────────────────────────────────────────
    seg_results: List[tuple] = []   # (src_start, src_end, audio [1, T])
    total = len([s for s in segments if s.get("text", "").strip()])
    done  = 0

    for seg in segments:
        text = seg.get("text", "").strip()
        if not text:
            continue

        src_start = float(seg.get("start", 0.0))
        src_end   = float(seg.get("end",   src_start + 1.0))
        sub_texts = _split_text(text, TTS_MAX_CHARS_PER_CHUNK)
        done += 1
        print(f"[tts] Segment {done}/{total} ({len(sub_texts)} chunk(s)) : "
              f"'{text[:70]}{'…' if len(text) > 70 else ''}'")

        seg_parts: List[torch.Tensor] = []
        for sub in sub_texts:
            try:
                wav = model.generate(
                    text=sub,
                    audio_prompt_path=ref,
                    exaggeration=exaggeration,
                    cfg_weight=cfg_weight,
                )
                if wav.dim() == 1:
                    wav = wav.unsqueeze(0)
                wav = wav.cpu()
                if wav.shape[1] >= int(sr * 0.05):   # ignorer artefacts < 50 ms
                    seg_parts.append(wav)
            except Exception as e:
                print(f"[tts]   ⚠️  chunk '{sub[:40]}…' échoué : {e}")

        if seg_parts:
            seg_results.append((src_start, src_end, torch.cat(seg_parts, dim=1)))
        else:
            print(f"[tts]   ⚠️  Segment entièrement ignoré (aucun audio produit)")

    if not seg_results:
        raise RuntimeError("[tts] Chatterbox : aucun audio généré pour l'ensemble des segments.")

    # ── Phase 2 : placement aux timestamps sources + étirement temporel ───────
    max_src_end = max(e for _, e, _ in seg_results)
    output      = torch.zeros(1, int((max_src_end + 0.5) * sr))

    for i, (src_start, src_end, seg_audio) in enumerate(seg_results):
        src_dur = src_end - src_start
        tts_dur = seg_audio.shape[1] / sr

        # Étirer/compresser si écart > 5% (et segment assez long pour être utile)
        if src_dur > 0.2 and abs(tts_dur / src_dur - 1.0) > 0.05:
            ratio = tts_dur / src_dur
            print(f"[tts]   ↔  seg {i+1} : {tts_dur:.2f}s → {src_dur:.2f}s "
                  f"(atempo ×{ratio:.2f})")
            seg_audio = _time_stretch(seg_audio, sr, ratio)

        start_s = max(0, int(src_start * sr))
        # Ne pas dépasser le départ du segment suivant (éviter chevauchement)
        if i + 1 < len(seg_results):
            max_n = int(seg_results[i + 1][0] * sr) - start_s
        else:
            max_n = output.shape[1] - start_s
        n = min(seg_audio.shape[1], max(0, max_n))
        if n > 0:
            output[0, start_s:start_s + n] = seg_audio[0, :n]

    torchaudio.save(str(output_path), output, sr)
    duration = output.shape[1] / sr
    print(f"[tts] ✅  dubbed_audio.wav → {output_path.name} ({duration:.1f}s)")


# ─────────────────────────────────────────────────────────────────────────────
# Point d'entrée public (utilisé par orchestrator.py)
# ─────────────────────────────────────────────────────────────────────────────

def synthesize(
    translated_path: str,
    job_id: str,
    reference_voice_path: str,
    tgt_lang: str = "en",
    backend: str | None = None,
    exaggeration: float = 0.5,
    cfg_weight: float = 0.5,
    # F5-TTS params
    f5_model: str = "F5TTS_v1_Base",
    f5_steps: int = 32,
    f5_speed: float = 1.0,
    f5_ref_text: str = "",
) -> SynthesizeResult:
    """
    Génère l'audio doublé à partir du JSON traduit + voix de référence.

    Parameters
    ----------
    translated_path      : chemin vers translated_<lang>.json
    job_id               : identifiant du job
    reference_voice_path : WAV de référence (5-30 s, voix propre)
    tgt_lang             : code ISO 639-1 cible
    backend              : "chatterbox" | "f5" (défaut: config TTS_BACKEND)
    exaggeration         : expressivité Chatterbox (0.3-0.7)
    cfg_weight           : guidance scale Chatterbox (0.4-0.7)
    f5_model             : nom du modèle F5-TTS
    f5_steps             : pas de diffusion F5-TTS (plus = qualité)
    f5_speed             : vitesse F5-TTS (1.0 = normal)
    f5_ref_text          : transcription de la référence F5 (vide = ASR auto)

    Returns
    -------
    SynthesizeResult avec chemin WAV + durée + backend
    """
    backend = backend or TTS_BACKEND

    translated_path      = Path(translated_path).resolve()
    reference_voice_path = Path(reference_voice_path).resolve()

    for p in [translated_path, reference_voice_path]:
        if not p.exists():
            raise FileNotFoundError(f"Fichier introuvable : {p}")

    with open(translated_path, "r", encoding="utf-8") as f:
        segments = json.load(f)

    job_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    output_path = job_dir / "dubbed_audio.wav"

    print(f"[tts] Backend={backend} | segments={len(segments)} | lang={tgt_lang}")
    print(f"[tts] Référence  : {reference_voice_path.name}")

    if backend == "chatterbox":
        print(f"[tts] Params     : exaggeration={exaggeration}, cfg_weight={cfg_weight}")
        synthesize_chatterbox(
            segments,
            str(reference_voice_path),
            output_path,
            exaggeration=exaggeration,
            cfg_weight=cfg_weight,
        )
    elif backend == "f5":
        # importlib.util loading prevents relative imports; use absolute path
        _f5_path = Path(__file__).resolve().parent / "tts_f5.py"
        _f5_spec = importlib.util.spec_from_file_location("tts_f5", _f5_path)
        _f5_mod  = importlib.util.module_from_spec(_f5_spec)
        _f5_spec.loader.exec_module(_f5_mod)
        synthesize_f5 = _f5_mod.synthesize_f5
        print(f"[tts] Params     : model={f5_model}, steps={f5_steps}, speed={f5_speed}")
        synthesize_f5(
            segments,
            str(reference_voice_path),
            output_path,
            model_name=f5_model,
            nfe_step=f5_steps,
            speed=f5_speed,
            ref_text=f5_ref_text,
        )
    else:
        raise ValueError(f"[tts] Backend inconnu : {backend!r}. "
                         f"Backends disponibles : chatterbox, f5")

    info = sf.info(str(output_path))
    gc.collect()
    torch.cuda.empty_cache()

    return SynthesizeResult(
        audio_path=str(output_path),
        duration_seconds=info.duration,
        backend_used=backend,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Brique 4 — TTS + voice cloning (multi-backend)",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--translated",     required=True,  help="JSON traduit")
    parser.add_argument("--reference",      required=True,  help="WAV de référence (5-30s)")
    parser.add_argument("--tgt-lang",       default="en",   help="Langue cible ISO 639-1")
    parser.add_argument("--job-id",         default=None)
    parser.add_argument("--backend",        default=None,
                        help="Backend TTS : chatterbox | f5 (défaut: config)")
    parser.add_argument("--exaggeration",   type=float, default=0.5,
                        help="Expressivité Chatterbox [0.3-0.7]")
    parser.add_argument("--cfg-weight",     type=float, default=0.5,
                        help="Guidance scale Chatterbox [0.4-0.7]")
    parser.add_argument("--f5-steps",       type=int, default=32,
                        help="F5-TTS diffusion steps [16-64]")
    parser.add_argument("--f5-speed",       type=float, default=1.0,
                        help="F5-TTS speed multiplier")
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[tts] Job ID : {job_id}")

    result = synthesize(
        args.translated,
        job_id,
        args.reference,
        args.tgt_lang,
        backend=args.backend,
        exaggeration=args.exaggeration,
        cfg_weight=args.cfg_weight,
        f5_steps=args.f5_steps,
        f5_speed=args.f5_speed,
    )

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  audio doublé : {result.audio_path}")
    print(f"  durée        : {result.duration_seconds:.1f}s")
    print(f"  backend      : {result.backend_used}")
    print(f"  job_id       : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()


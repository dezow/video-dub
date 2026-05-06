"""
06_renderer/renderer.py
────────────────────────
Brique 6 — Rendu final FFmpeg.

Assemble :
  - Flux vidéo recomposé (crop centre + blur background, efface les zones flou d'origine)
  - Audio doublé (TTS, volume ajustable)
  - Musique de fond isolée (volume très bas)
  - Sous-titres incrustés (ASS hardcoded dans la vidéo)
  - Overlays emoji (Twemoji SVG via FFmpeg librsvg, rendu séparé pour les color fonts)

Format d'entrée attendu : vidéo verticale 1080×1920 (9:16, format TikTok/Shorts) avec :
  - Zone haute flou  : 1080×656 px (y=0)    ← remplacée par notre blur
  - Zone centrale nette : 1080×608 px (y=656) ← conservée telle quelle
  - Zone basse flou  : 1080×656 px (y=1264) ← remplacée par notre blur + sous-titres

Sortie : workspace/output/<job_id>_dubbed.mp4

Usage CLI :
  python renderer.py \\
    --video      workspace/input/video.mp4 \\
    --dubbed     workspace/intermediate/test01/dubbed_audio.wav \\
    --background workspace/intermediate/test01/background.wav \\
    --subs       workspace/intermediate/test01/subtitles.ass \\
    --emojis     workspace/intermediate/test01/emojis.json \\
    --job-id     test01

Options :
  --bgm-volume   0.07   Volume de la musique de fond (0.0 = muet)
  --voice-volume 1.15   Gain sur la voix doublée

Dépendances :
  ffmpeg installé système (apt install ffmpeg), compilé avec --enable-librsvg
"""

import argparse
import json
import subprocess
import sys
import urllib.request
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.config import BGM_VOLUME, VOICE_VOLUME
from shared.models import RenderResult

# ── Layout 9:16 (1080×1920) ───────────────────────────────────────────────────
_VW = 1080  # largeur totale
_VH = 1920  # hauteur totale
_BLUR_H = 656  # hauteur de chaque zone de remplissage flou
_CENTER_H = 608  # hauteur de la zone centrale nette
_CENTER_Y = 656  # offset y du début de la zone centrale (= _BLUR_H)
_EMOJI_SIZE = 180  # taille de l'emoji carré (px) — 2× plus grand
_EMOJI_X = (_VW - _EMOJI_SIZE) // 2  # 450 — centré horizontalement
_EMOJI_Y = 1700  # EN DESSOUS des sous-titres (texte à y≈1570-1630, emoji y=1700-1880)

# ── Cache Twemoji ─────────────────────────────────────────────────────────────
_TWEMOJI_CACHE = REPO_ROOT / "workspace" / ".cache" / "twemoji"
_TWEMOJI_BASE = "https://raw.githubusercontent.com/twitter/twemoji/master/assets/svg"


def _get_twemoji_svg(emoji_char: str) -> Path:
    """
    Télécharge le SVG Twemoji correspondant à emoji_char (cache local).
    Strips U+FE0F (variation selector) du calcul du nom de fichier.
    Retourne le chemin local du SVG.
    """
    code = "-".join(f"{ord(c):x}" for c in emoji_char if ord(c) != 0xFE0F)
    svg_path = _TWEMOJI_CACHE / f"{code}.svg"
    if not svg_path.exists():
        _TWEMOJI_CACHE.mkdir(parents=True, exist_ok=True)
        url = f"{_TWEMOJI_BASE}/{code}.svg"
        print(f"[renderer] Téléchargement Twemoji : {code}.svg")
        urllib.request.urlretrieve(url, str(svg_path))
    return svg_path


def render(
    video_path: str,
    dubbed_audio_path: str,
    background_audio_path: str,
    subtitles_ass_path: str,
    job_id: str,
    bgm_volume: float = BGM_VOLUME,
    voice_volume: float = VOICE_VOLUME,
    emojis_json_path: str = "",
    # Vidéo présentateur (overlay zone haute)
    presenter_video_path: str = "",
    # Mise en page vidéo
    video_width: int = 1080,
    video_height: int = 1920,
    blur_zone_height: int = 656,
    blur_top_y: int = -1,  # -1 → utilise blur_zone_height (symétrique)
    blur_bottom_y: int = -1,  # -1 → utilise video_height - blur_zone_height
    blur_sigma: int = 30,
    # Emojis
    emoji_enabled: bool = True,
    emoji_size: int = 180,
    emoji_y: int = 1700,
    # Encodage
    video_codec: str = "libx264",
    crf: int = 18,
    preset: str = "fast",
    audio_codec: str = "aac",
    audio_bitrate: str = "192k",
    # Rendu conditionnel
    burn_subtitles: bool = True,  # False → rendu propre sans ASS ni emojis
    output_name: str = None,  # None → nommage automatique
    duration_mode: str = "full",  # full → durée vidéo source, presenter → durée présentateur
) -> RenderResult:
    """
    Rendu final FFmpeg : recomposition vidéo + voix doublée + BGM + sous-titres + emojis.

    Parameters
    ----------
    video_path            : vidéo source (format TikTok/Shorts)
    dubbed_audio_path     : WAV doublé (TTS)
    background_audio_path : WAV fond musical (Demucs no_vocals)
    subtitles_ass_path    : fichier ASS des sous-titres (sans emoji)
    job_id                : identifiant du job
    bgm_volume            : gain musique de fond
    voice_volume          : gain voix doublée
    emojis_json_path      : JSON [{emoji, start, end}] (optionnel)
    video_width/height    : dimensions de la vidéo source
    blur_zone_height      : hauteur des bandes flou haute et basse
    blur_sigma            : intensité du flou gaussien
    emoji_enabled         : activer/désactiver les overlays emoji
    emoji_size            : taille en px des emojis (carré)
    emoji_y               : position verticale (bord supérieur)
    video_codec           : libx264 | libx265
    crf                   : qualité H.264/H.265 (0=sans perte, 18=haute, 23=défaut)
    preset                : vitesse d'encodage (ultrafast → veryslow)
    audio_codec           : aac | mp3
    audio_bitrate         : débit audio (192k, 320k…)

    Returns
    -------
    RenderResult avec chemin MP4 final + taille
    """
    video_path = Path(video_path).resolve()
    dubbed_audio_path = Path(dubbed_audio_path).resolve()
    background_audio_path = Path(background_audio_path).resolve()
    subtitles_ass_path = Path(subtitles_ass_path).resolve()

    paths_to_check = [video_path, dubbed_audio_path, background_audio_path]
    if burn_subtitles:
        paths_to_check.append(subtitles_ass_path)
    for p in paths_to_check:
        if not p.exists():
            raise FileNotFoundError(f"Fichier introuvable : {p}")

    # ── Chemin de sortie ──────────────────────────────────────────────────────
    if output_name:
        output_dir = REPO_ROOT / "workspace" / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{output_name}.mp4"
    elif not burn_subtitles:
        output_dir = REPO_ROOT / "workspace" / "intermediate" / job_id
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / "clean_dubbed.mp4"
    else:
        output_dir = REPO_ROOT / "workspace" / "output"
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{job_id}_dubbed.mp4"

    # ── Dériver les dimensions du layout depuis les paramètres ────────────────
    # Support asymétrique si blur_top_y / blur_bottom_y sont fournis
    if blur_top_y >= 0 and blur_bottom_y >= 0:
        center_y = blur_top_y
        center_h = blur_bottom_y - blur_top_y
    else:
        center_h = video_height - 2 * blur_zone_height
        center_y = blur_zone_height
    emoji_x = (video_width - emoji_size) // 2

    # ── Chargement des événements emoji ──────────────────────────────────────
    emoji_events = []
    if emoji_enabled and emojis_json_path and Path(emojis_json_path).exists():
        with open(emojis_json_path, encoding="utf-8") as f:
            raw_events = json.load(f)
        for ev in raw_events:
            try:
                svg_path = _get_twemoji_svg(ev["emoji"])
                emoji_events.append(
                    {
                        "emoji": ev["emoji"],
                        "start": ev["start"],
                        "end": ev["end"],
                        "svg_path": svg_path,
                    }
                )
            except Exception as e:
                print(f"[renderer]   ⚠️  emoji '{ev['emoji']}' ignoré : {e}")

    # ── Échappement du chemin ASS pour FFmpeg ─────────────────────────────────
    ass_escaped = (
        str(subtitles_ass_path).replace("\\", "\\\\").replace("'", "\\'").replace(":", "\\:")
    )

    # ── Construction du filter_complex ───────────────────────────────────────
    #
    # Entrées FFmpeg :
    #   [0:v] = vidéo source
    #   [1:a] = audio doublé
    #   [2:a] = fond musical
    #   [3:v], [4:v], ... = SVG emoji (un par événement)
    #
    filter_parts = [
        # Reconstruire le frame : extraire le centre, créer le fond flouté
        # split nécessaire car [clean] est utilisé deux fois (scale + overlay)
        f"[0:v]crop={video_width}:{center_h}:0:{center_y}[clean_raw]",
        "[clean_raw]split[clean1][clean2]",
        f"[clean1]scale={video_width}:{video_height}:flags=lanczos,gblur=sigma={blur_sigma},setsar=1[bg]",
        f"[bg][clean2]overlay=0:{center_y}[composite]",
        # Audio
        f"[1:a]volume={voice_volume}[voice]",
        f"[2:a]volume={bgm_volume}[bgm]",
        "[voice][bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
    ]

    # ── Overlay présentateur dans la zone haute ──────────────────────────
    has_presenter = presenter_video_path and Path(presenter_video_path).exists()
    if has_presenter:
        # presenter_idx = index de l'entrée FFmpeg pour la vidéo présentateur
        presenter_idx = 3 + len(emoji_events) if burn_subtitles else 3
        # Scale le présentateur pour remplir la zone haute (hauteur = blur_zone_height)
        # en conservant l'aspect ratio, puis centrer horizontalement
        filter_parts += [
            f"[{presenter_idx}:v]scale=-2:{blur_zone_height}[pres_scaled]",
            "[composite][pres_scaled]overlay=(W-w)/2:0:shortest=1[with_presenter]",
        ]
        composite_label = "with_presenter"
    else:
        composite_label = "composite"

    if burn_subtitles:
        # Incruster les sous-titres ASS
        filter_parts.append(f"[{composite_label}]ass='{ass_escaped}'[subtitled]")
        # Chaîne d'overlays emoji (SVG via librsvg → scale → overlay temporisé)
        prev_label = "subtitled"
        for i, ev in enumerate(emoji_events):
            is_last = i == len(emoji_events) - 1
            out_lbl = "vout" if is_last else f"emo{i}"
            svg_idx = 3 + i  # index de l'entrée FFmpeg (0=video, 1=voice, 2=bgm, 3+=svg)
            filter_parts += [
                f"[{svg_idx}:v]scale={emoji_size}:{emoji_size}[esi{i}]",
                (
                    f"[{prev_label}][esi{i}]overlay="
                    f"x={emoji_x}:y={emoji_y}:"
                    f"enable='between(t,{ev['start']},{ev['end']})'[{out_lbl}]"
                ),
            ]
            prev_label = out_lbl
        video_out = prev_label  # "vout" si des emoji, "subtitled" sinon
    else:
        video_out = composite_label

    filter_complex = ";".join(filter_parts)

    # ── Inputs FFmpeg ─────────────────────────────────────────────────────────
    inputs = [
        "-i",
        str(video_path),
        "-i",
        str(dubbed_audio_path),
        "-i",
        str(background_audio_path),
    ]
    if burn_subtitles:
        for ev in emoji_events:
            inputs += ["-i", str(ev["svg_path"])]
    if has_presenter:
        inputs += ["-i", str(Path(presenter_video_path).resolve())]

    mode_str = "avec sous-titres" if burn_subtitles else "propre (sans sous-titres)"
    print(f"[renderer] Rendu final FFmpeg — {mode_str}…")
    print(f"  vidéo  : {video_path.name}")
    print(f"  voix   : {dubbed_audio_path.name}")
    print(f"  BGM    : {background_audio_path.name}")
    if burn_subtitles:
        print(f"  subs   : {subtitles_ass_path.name}")
        print(f"  emojis : {len(emoji_events)} overlay(s)")
    if has_presenter:
        print(f"  pres.  : {Path(presenter_video_path).name}")

    # Déterminer la durée cible selon le mode
    target_duration = 0
    if duration_mode == "presenter" and has_presenter:
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(Path(presenter_video_path).resolve()),
            ],
            capture_output=True,
            text=True,
        )
        target_duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0
        if target_duration > 0:
            print(f"  durée : {target_duration:.1f}s (limité au présentateur)")
    if target_duration <= 0:
        probe = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
        )
        target_duration = float(probe.stdout.strip()) if probe.returncode == 0 else 0

    cmd = (
        ["ffmpeg", "-y"]
        + inputs
        + [
            "-filter_complex",
            filter_complex,
            "-map",
            f"[{video_out}]",
            "-map",
            "[aout]",
            "-c:v",
            video_codec,
            "-preset",
            preset,
            "-crf",
            str(crf),
            "-c:a",
            audio_codec,
            "-b:a",
            audio_bitrate,
        ]
        + (["-t", f"{target_duration:.2f}"] if target_duration > 0 else ["-shortest"])
        + [str(output_path)]
    )

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg rendu échoué :\n{result.stderr[-3000:]}")

    size_mb = output_path.stat().st_size / 1e6
    print(f"[renderer] ✅  Vidéo finale : {output_path} ({size_mb:.1f} MB)")

    return RenderResult(output_path=str(output_path), file_size_mb=size_mb)


# ── CLI ───────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Brique 6 — Rendu final FFmpeg")
    parser.add_argument("--video", required=True)
    parser.add_argument("--dubbed", required=True, help="WAV voix doublée")
    parser.add_argument("--background", required=True, help="WAV fond musical")
    parser.add_argument("--subs", required=True, help="Fichier ASS sous-titres")
    parser.add_argument("--emojis", default="", help="JSON événements emoji")
    parser.add_argument("--presenter", default="", help="Vidéo présentateur (overlay zone haute)")
    parser.add_argument(
        "--duration-mode",
        default="full",
        choices=["full", "presenter"],
        help="full=durée vidéo source, presenter=limité à la durée du présentateur",
    )
    parser.add_argument("--job-id", default=None)
    parser.add_argument("--bgm-volume", type=float, default=BGM_VOLUME)
    parser.add_argument("--voice-volume", type=float, default=VOICE_VOLUME)
    args = parser.parse_args()

    job_id = args.job_id or str(uuid.uuid4())[:8]
    print(f"[renderer] Job ID : {job_id}")

    result = render(
        args.video,
        args.dubbed,
        args.background,
        args.subs,
        job_id,
        args.bgm_volume,
        args.voice_volume,
        emojis_json_path=args.emojis,
        presenter_video_path=args.presenter,
        duration_mode=args.duration_mode,
    )

    print("\n─── Résultat ───────────────────────────────────")
    print(f"  sortie : {result.output_path}")
    print(f"  taille : {result.file_size_mb:.1f} MB")
    print(f"  job_id : {job_id}")
    print("────────────────────────────────────────────────")


if __name__ == "__main__":
    main()

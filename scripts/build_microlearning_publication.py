"""Bundle a Petit Malin episode for YouTube upload (metadata-stripped).

Pipeline (fully automated, no manual step):

  1. Pick a thumbnail (default override-able via --thumbnail flag).
  2. Read selected title from `_publication.json` (or use built-in default).
  3. Regenerate chapter timestamps from voice_timings (post-speedup).
  4. Render final description.txt (title + body + chapters + sources + hashtags).
  5. Strip ALL metadata from video.mp4 + thumbnail.png.
  6. Bundle in projects/<project>/output/<ep>/publication/ folder:
       - video.mp4      ← stripped, ready for YouTube upload
       - thumbnail.png  ← stripped EXIF/tEXt/iTXt PNG metadata
       - description.txt ← title + body + chapters + hashtags + everything
       - PUBLISH.txt    ← human-readable instructions to copy-paste

Usage::
    python scripts/build_microlearning_publication.py --episode v04_confiance
    python scripts/build_microlearning_publication.py --episode v04_confiance \
        --thumbnail elite_05_signe_compete_v1 --title-id T03

`--thumbnail` selects filename suffix : `v04_confiance_<suffix>.png`.
`--title-id` selects from the title bank in `_publication.json`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def strip_mp4_metadata(src: Path, dst: Path) -> bool:
    """Remove ALL metadata from MP4 (title, encoder, comment, timestamps)."""
    subprocess.run([
        "ffmpeg", "-y", "-i", str(src),
        "-map_metadata", "-1",
        "-map_metadata:s:v", "-1",
        "-map_metadata:s:a", "-1",
        "-map_chapters", "-1",
        "-c", "copy",
        "-fflags", "+bitexact",
        "-flags:v", "+bitexact",
        "-flags:a", "+bitexact",
        str(dst),
    ], capture_output=True)
    if not (dst.exists() and dst.stat().st_size > 1000):
        return False
    # Binary overwrite hdlr handler_name strings
    data = bytearray(dst.read_bytes())
    for pat in (b"VideoHandler\x00", b"SoundHandler\x00"):
        pos = 0
        while True:
            idx = data.find(pat, pos)
            if idx < 0:
                break
            data[idx:idx + len(pat)] = b"\x00" * len(pat)
            pos = idx + 1
    dst.write_bytes(bytes(data))
    return True


def strip_png_metadata(src: Path, dst: Path) -> bool:
    """Remove ALL ancillary chunks from PNG (tEXt, iTXt, zTXt, tIME, eXIf)."""
    data = src.read_bytes()
    PNG_SIG = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(PNG_SIG):
        return False
    out = bytearray(PNG_SIG)
    pos = len(PNG_SIG)
    drop = {b"tEXt", b"iTXt", b"zTXt", b"tIME", b"eXIf", b"pHYs", b"sRGB",
            b"gAMA", b"cHRM", b"iCCP", b"sBIT", b"hIST", b"sPLT"}
    while pos < len(data):
        if pos + 8 > len(data):
            break
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        chunk_type = data[pos + 4:pos + 8]
        chunk_end = pos + 8 + length + 4  # +4 for CRC
        if chunk_type not in drop:
            out.extend(data[pos:chunk_end])
        pos = chunk_end
        if chunk_type == b"IEND":
            break
    dst.write_bytes(bytes(out))
    return dst.exists() and dst.stat().st_size > 100


def build_chapters_block(project: str, episode: str, voice: str, speed: float) -> str:
    """Return the `⏱ Chapitres\\n00:00 …` block via shared.youtube_chapters."""
    from shared import youtube_chapters
    return youtube_chapters.chapters_block(
        project=project, episode=episode, voice=voice, speed=speed)


def render_description(
    title: str,
    intro: list[str],
    chapters_block: str,
    sources: list[str],
    closer: list[str],
    hashtags: list[str],
) -> str:
    lines = []
    lines.append(title)
    lines.append("")
    lines.extend(intro)
    lines.append("")
    lines.append(chapters_block)
    lines.append("")
    lines.append("🔬 Sources")
    lines.extend(sources)
    lines.append("")
    lines.extend(closer)
    lines.append("")
    lines.append(" ".join(f"#{h}" for h in hashtags))
    return "\n".join(lines) + "\n"


def render_publish_md(
    title: str,
    alternatives: list[dict],
    chapter_lines: list[str],
    duration_s: float,
    thumbnail_name: str,
    hashtags: list[str],
) -> str:
    mins = int(duration_s // 60)
    secs = int(duration_s % 60)
    lines = [
        "=" * 70,
        "  PETIT MALIN — v04_confiance — PACK PUBLICATION",
        "=" * 70,
        "",
        f"DURÉE FINALE : {mins}:{secs:02d} ({duration_s:.1f} s, post-speedup x1.10)",
        f"THUMBNAIL    : {thumbnail_name}",
        "",
        "─" * 70,
        "TITRE SÉLECTIONNÉ (à coller dans YouTube Studio) :",
        "─" * 70,
        f"  {title}",
        "",
        "ALTERNATIVES (au cas où) :",
    ]
    for alt in alternatives:
        lines.append(f"  [{alt['id']}] {alt['title']}   ({alt['why']})")
    lines.extend([
        "",
        "─" * 70,
        "CHAPITRES (déjà inclus dans description.txt) :",
        "─" * 70,
    ])
    for cl in chapter_lines:
        lines.append(f"  {cl}")
    lines.extend([
        "",
        "─" * 70,
        "HASHTAGS (déjà à la fin de description.txt) :",
        "─" * 70,
        "  " + " ".join(f"#{h}" for h in hashtags),
        "",
        "─" * 70,
        "FICHIERS UPLOADER :",
        "─" * 70,
        "  - video.mp4         (final, metadata stripped, ready upload)",
        "  - thumbnail.png     (1280×720, metadata stripped)",
        "  - description.txt   (titre + body + chapters + hashtags)",
        "",
        "─" * 70,
        "SETTINGS YOUTUBE STUDIO :",
        "─" * 70,
        "  - Catégorie : Éducation",
        "  - Langue : Français",
        "  - Sous-titres : Auto-générés YouTube",
        "  - Audience : Pas spécifiquement pour enfants",
        "  - Playlist : Petit Malin — Saison 1",
        "  - Premiere mode : NON (chaîne < 500 subs)",
        "",
        "=" * 70,
    ])
    return "\n".join(lines) + "\n"


PUBLICATION_DB = {
    "v04_confiance": {
        # Default title (post-feedback rework — punchier than the original bof set)
        "default_title_id": "T01",
        "titles": [
            {"id": "T01", "title": "Pourquoi les plus brillants doutent (et les nuls jamais)",
             "why": "Counter-intuitive + élite identity flatter par opposition"},
            {"id": "T02", "title": "T'es pas un imposteur. T'es exactement ce qu'il faut.",
             "why": "Reframe direct + reassurance"},
            {"id": "T03", "title": "70% des gens compétents se croient nuls. La preuve.",
             "why": "Social proof + chiffre"},
            {"id": "T04", "title": "Si tu doutes de toi, lis ça (c'est scientifique)",
             "why": "Direct address + authority hook"},
            {"id": "T05", "title": "5 hacks pour faire taire ta voix d'imposteur",
             "why": "Listicle + payoff concret"},
        ],
        "intro": [
            "T'as réussi un truc. Et au lieu d'en être fier, t'as cette petite",
            "voix : « C'est de la chance. Bientôt ils vont se rendre compte. »",
            "",
            "C'est le syndrome de l'imposteur. 70 % des gens le vivent —",
            "chirurgiens, P.D.G., artistes, étudiants. Einstein lui-même disait",
            "qu'il se sentait comme un escroc involontaire.",
            "",
            "Plus tu es compétent, plus tu doutes. C'est pas une preuve que",
            "t'es nul. C'est une preuve que ton cerveau fait exactement son",
            "travail — avec un vieux logiciel qui n'est pas adapté à 2026.",
            "",
            "Dans cette vidéo, on décortique POURQUOI ton cerveau te",
            "sous-estime — et 5 outils validés par la psychologie cognitive",
            "pour faire taire l'imposteur. Pas d'affirmations devant le miroir,",
            "juste des techniques qui marchent.",
        ],
        "sources": [
            "- Clance & Imes (1978) — \"The Impostor Phenomenon in High Achieving Women\"",
            "- Bandura (1997) — \"Self-Efficacy: The Exercise of Control\"",
            "- Dweck (2006) — \"Mindset: The New Psychology of Success\"",
            "- Dunning & Kruger (1999) — \"Unskilled and Unaware of It\"",
            "- Baumeister (2001) — \"Bad is Stronger than Good\" (biais de négativité)",
            "- Hayes — Acceptance and Commitment Therapy (défusion cognitive)",
        ],
        "closer": [
            "📩 Dis-moi en commentaire : dans quel domaine tu te sens imposteur",
            "en ce moment ? Je lis tout pendant 48h.",
            "",
            "👉 Abonne-toi pour reprendre confiance, une technique à la fois.",
            "Nouvelle vidéo tous les mardis.",
        ],
        "hashtags": [
            "confianceensoi", "syndromeimposteur", "psychologie",
            "neurosciences", "cerveau", "petitmalin", "developpementpersonnel",
        ],
        # Default thumbnail (override via --thumbnail flag)
        "default_thumbnail": "elite_05_signe_compete_v1",
    },
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="microlearning_youtube")
    ap.add_argument("--episode", required=True, choices=list(PUBLICATION_DB))
    ap.add_argument("--voice", default="youtube500")
    ap.add_argument("--speed", type=float, default=1.10)
    ap.add_argument("--thumbnail", help="Suffix for v04_confiance_<suffix>.png "
                                       "(overrides default in DB)")
    ap.add_argument("--title-id", help="Pick a title from the bank (e.g. T01)")
    args = ap.parse_args()

    db = PUBLICATION_DB[args.episode]
    proj = ROOT / "projects" / args.project
    out_dir = proj / "output" / args.episode / "publication"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Source assets
    src_video = proj / "output" / f"{args.episode}_{args.voice}.mp4"
    if not src_video.exists():
        sys.exit(f"Video not found: {src_video}")

    # Auto-read thumbnail_winner from output_manifest if no --thumbnail flag
    if not args.thumbnail:
        manifest_path = proj / "output" / "output_manifest.json"
        if manifest_path.exists():
            om = json.loads(manifest_path.read_text())
            winner = (om.get("episodes", {}).get(args.episode, {})
                        .get("thumbnail_winner"))
            if winner:
                # Path looks like: /projects/<proj>/.../<ep>_<suffix>.png
                name = Path(winner).stem  # e.g. "v04_confiance_p01_hack_confiance"
                prefix = f"{args.episode}_"
                if name.startswith(prefix):
                    args.thumbnail = name[len(prefix):]
                    print(f"  → thumbnail_winner from manifest : {args.thumbnail}")
    thumb_suffix = args.thumbnail or db["default_thumbnail"]
    thumb_candidates = [
        proj / "youtube_preview/variants/v6_postaudit/assets/thumbnails"
        / f"{args.episode}_{thumb_suffix}.png",
        proj / "youtube_preview/variants/v3_multi/assets/thumbnails"
        / f"{args.episode}_{thumb_suffix}.png",
        proj / "youtube_preview/variants/v1_doodle_minimal/assets/thumbnails"
        / f"{args.episode}_{thumb_suffix}.png",
    ]
    src_thumb = next((p for p in thumb_candidates if p.exists()), None)
    if not src_thumb:
        sys.exit(f"Thumbnail not found: {args.episode}_{thumb_suffix}.png "
                 f"(searched {len(thumb_candidates)} variants)")

    print(f"=== Build publication : {args.episode} ===")
    print(f"  Video   : {src_video}")
    print(f"  Thumb   : {src_thumb}")
    print(f"  Output  : {out_dir}/")

    # 1. Strip MP4 metadata
    dst_video = out_dir / "video.mp4"
    if not strip_mp4_metadata(src_video, dst_video):
        sys.exit("MP4 metadata strip failed")
    print(f"  ✓ video.mp4 (metadata stripped)")

    # 2. Strip PNG metadata
    dst_thumb = out_dir / "thumbnail.png"
    if not strip_png_metadata(src_thumb, dst_thumb):
        sys.exit("PNG metadata strip failed")
    print(f"  ✓ thumbnail.png (metadata stripped)")

    # 3. Pick title
    title_id = args.title_id or db["default_title_id"]
    title_entry = next(t for t in db["titles"] if t["id"] == title_id)
    title = title_entry["title"]

    # 4. Regenerate chapters
    chapters_block = build_chapters_block(
        args.project, args.episode, args.voice, args.speed)
    chapter_lines = [l for l in chapters_block.split("\n")[1:] if l.strip()]
    print(f"  ✓ chapters ({len(chapter_lines)} lines)")

    # 5. Description
    desc = render_description(
        title=title,
        intro=db["intro"],
        chapters_block=chapters_block,
        sources=db["sources"],
        closer=db["closer"],
        hashtags=db["hashtags"],
    )
    (out_dir / "description.txt").write_text(desc, encoding="utf-8")
    print(f"  ✓ description.txt ({len(desc)} chars)")

    # 6. PUBLISH.txt (human-readable bundle)
    dur = float(subprocess.check_output([
        "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(dst_video)
    ]).decode().strip())
    publish_md = render_publish_md(
        title=title,
        alternatives=[t for t in db["titles"] if t["id"] != title_id],
        chapter_lines=chapter_lines,
        duration_s=dur,
        thumbnail_name=f"{args.episode}_{thumb_suffix}.png",
        hashtags=db["hashtags"],
    )
    (out_dir / "PUBLISH.txt").write_text(publish_md, encoding="utf-8")
    print(f"  ✓ PUBLISH.txt")

    print(f"\n=== Done: {out_dir} ===")
    return 0


if __name__ == "__main__":
    sys.exit(main())

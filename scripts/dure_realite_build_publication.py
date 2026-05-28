"""Belles Années Jadis — End-to-end publication builder.

Pipeline (fully automated, no manual step):

  for each figure in content_db.FIGURES (sorted by publication_order):
    1. Render composite PNG via v16 renderer (from content + bg)
    2. Produce 8s MP4 with camera effect (Chopin + Pexels overlay + scratches)
    3. Strip ALL metadata from MP4 (clean upload, no encoder/title trace)
    4. Bundle in output/publication/NN_id/ folder:
       - video.mp4              ← stripped MP4, ready for YouTube
       - thumbnail.png          ← composite PNG (recommended thumbnail per user)
       - title.txt              ← YouTube title (single line)
       - description.txt        ← YouTube description + hashtags appended
       - hashtags.txt           ← hashtags one per line (#prefixed)
       - metadata.json          ← machine-readable bundle (all of above)
  Also write CHANNEL_INFO.txt at output/publication/ root with channel-level
  setup (name, handle, tagline, description, keywords, calendar, platforms).

Usage::
    python scripts/dure_realite_build_publication.py
    python scripts/dure_realite_build_publication.py --only de_gaulle_ch1
    python scripts/dure_realite_build_publication.py --dry-run

Outputs go to: projects/dure_realite/output/publication/
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "projects/dure_realite"))

from shared.shorts.dure_realite_v16_renderer import render_v16  # noqa: E402
from scripts.dure_realite_render_channel1 import make_mp4       # noqa: E402

from content_db import FIGURES, CHANNEL, figures_in_order      # noqa: E402

PROJ = ROOT / "projects/dure_realite"
STRAT = PROJ / "_strategies/B_flux2"
OUT_DIR = PROJ / "output/publication"


def strip_mp4_metadata(src: Path, dst: Path) -> bool:
    """Remove ALL metadata from MP4 (title, encoder, comment, timestamps).

    Uses ffmpeg -map_metadata -1. Copy streams (no re-encoding).
    """
    # Step 1 : ffmpeg strip (encoder, chapters, container metadata).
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

    # Step 2 : binary-overwrite the hdlr box handler_name strings.
    # ffmpeg can't remove them (they're in the mandatory hdlr atom). We zero
    # them in-place — file stays structurally valid, handler_name reads empty.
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


def figure_to_script(fig_id: str, content: dict) -> dict:
    """Convert content_db entry → script dict for v16 renderer."""
    items = [{"head": h, "body": b} for h, b in content["items"]]
    return {
        "title": content["title"],
        "title_accent_words": content["title_accent_words"],
        "items": items,
        "name": content["name"],
        "focus": "right",
    }


def build_one(fig_id: str, content: dict, da: dict, dry_run: bool = False) -> Path:
    order = content["publication_order"]
    slug = fig_id.replace("_ch1", "").replace("_", "-")
    folder = OUT_DIR / f"{order:02d}_{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    print(f"\n[#{order:02d}] {fig_id} → {folder}/")

    bg_path = STRAT / content["bg"]
    if not bg_path.exists():
        print(f"  ✗ Background missing: {content['bg']}")
        return folder

    # 1. Render composite PNG (also used as thumbnail per user choice)
    thumb = folder / "thumbnail.png"
    if not dry_run:
        script = figure_to_script(fig_id, content)
        render_v16(bg_path=bg_path, script=script, da=da,
                   out_path=thumb, base=PROJ)
    print(f"  ✓ thumbnail.png (composite PNG)")

    # 2. Produce MP4 with camera effect
    mp4_raw = folder / "_raw.mp4"
    if not dry_run:
        if not make_mp4(thumb, mp4_raw):
            print(f"  ✗ MP4 production failed")
            return folder
    print(f"  ✓ _raw.mp4 (composite + Chopin + film overlay + scratches)")

    # 3. Strip metadata
    mp4_final = folder / "video.mp4"
    if not dry_run:
        if not strip_mp4_metadata(mp4_raw, mp4_final):
            print(f"  ✗ Metadata strip failed")
            return folder
        mp4_raw.unlink(missing_ok=True)
    print(f"  ✓ video.mp4 (metadata stripped, ready upload)")

    # 4. YouTube metadata files
    yt = content["youtube"]
    if not dry_run:
        (folder / "title.txt").write_text(yt["title"] + "\n", encoding="utf-8")
        hashtags_str = " ".join(f"#{h}" for h in yt["hashtags"])
        desc_full = yt["description"] + "\n\n" + hashtags_str + "\n"
        (folder / "description.txt").write_text(desc_full, encoding="utf-8")
        (folder / "hashtags.txt").write_text(
            "\n".join(f"#{h}" for h in yt["hashtags"]) + "\n",
            encoding="utf-8",
        )
        meta = {
            "publication_order": order,
            "figure_id": fig_id,
            "name": content["name"],
            "youtube": yt,
            "assets": {
                "video": "video.mp4",
                "thumbnail": "thumbnail.png",
            },
        }
        (folder / "metadata.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    print(f"  ✓ title.txt, description.txt, hashtags.txt, metadata.json")
    return folder


def write_channel_info(dry_run: bool = False) -> Path:
    info_path = OUT_DIR / "CHANNEL_INFO.txt"
    if dry_run:
        return info_path
    cal = CHANNEL["publication_calendar"]
    lines = [
        "=" * 70,
        f"  CHAÎNE : {CHANNEL['name']}",
        f"  HANDLE : {CHANNEL['handle']}",
        f"  TAGLINE : {CHANNEL['tagline']}",
        "=" * 70,
        "",
        "DESCRIPTION DE CHAÎNE (à copier dans YouTube About) :",
        "─" * 70,
        CHANNEL["description"],
        "─" * 70,
        "",
        f"LANGUE   : {CHANNEL['language']}",
        f"CATÉGORIE : {CHANNEL['category']}",
        "",
        "MOTS-CLÉS DE CHAÎNE (Settings → Channel → Keywords) :",
        "─" * 70,
        ", ".join(CHANNEL["channel_keywords"]),
        "─" * 70,
        "",
        "CALENDRIER DE PUBLICATION :",
        "─" * 70,
        f"  • Cadence   : {cal['cadence']}",
        f"  • Heure     : {cal['time']} ({cal['timezone']})",
        f"  • Plateformes : {', '.join(cal['platforms'])}",
        "─" * 70,
        "",
        "ORDRE DE PUBLICATION (top 10 validé) :",
        "─" * 70,
    ]
    for fig_id, content in figures_in_order():
        order = content["publication_order"]
        lines.append(f"  #{order:02d}  {content['name']:30s}  ({fig_id})")
    lines.extend([
        "─" * 70,
        "",
        "ASSETS À UPLOADER MANUELLEMENT (user) :",
        "─" * 70,
        "  • Photo de profil (PP) → à fournir",
        "  • Bannière chaîne     → à fournir",
        "─" * 70,
        "",
        "STRUCTURE DOSSIER OUTPUT/PUBLICATION/ :",
        "─" * 70,
        "  Chaque short a son sous-dossier NN_slug/ avec :",
        "    - video.mp4         (final, metadata stripped, ready upload)",
        "    - thumbnail.png     (composite PNG, recommandé pour thumbnail)",
        "    - title.txt         (titre YouTube)",
        "    - description.txt   (description + hashtags)",
        "    - hashtags.txt      (hashtags 1/ligne)",
        "    - metadata.json     (machine-readable bundle)",
        "─" * 70,
        "",
        "REGÉNÉRATION TOTALE (à tout moment) :",
        "  cd /media/adam/ssd1to/ClaudeCode_video-dub",
        "  .venv/bin/python scripts/dure_realite_build_publication.py",
        "",
    ])
    info_path.write_text("\n".join(lines), encoding="utf-8")
    return info_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="Build a single figure id")
    ap.add_argument("--dry-run", action="store_true",
                    help="List actions without producing files")
    args = ap.parse_args()

    config = json.loads((PROJ / "config.json").read_text())
    da = config["da"]

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    items = figures_in_order()
    if args.only:
        items = [(fid, c) for fid, c in items if fid == args.only]
        if not items:
            sys.exit(f"Figure '{args.only}' not in content_db.FIGURES")

    print(f"=== Belles Années Jadis — Build publication ({len(items)} figures) ===")
    print(f"    Mode : {'DRY-RUN' if args.dry_run else 'PRODUCE'}")
    print(f"    Output : {OUT_DIR}/")

    for fig_id, content in items:
        build_one(fig_id, content, da, dry_run=args.dry_run)

    info = write_channel_info(dry_run=args.dry_run)
    print(f"\n[CHANNEL] CHANNEL_INFO.txt → {info}")
    print(f"\n=== Done ===")


if __name__ == "__main__":
    main()

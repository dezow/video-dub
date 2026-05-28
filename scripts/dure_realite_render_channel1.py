"""Belles Années Jadis — Channel 1 batch renderer.

Produces 13 composite PNG + 13 MP4 finals using the LOCKED v16 renderer
(shared/shorts/dure_realite_v16_renderer.py).

Pipeline per figure:
  1. Read figure JSON (title, items, name, bg)
  2. Render composite PNG via render_v16()
  3. Produce 8s MP4 base : PIL composite + Chopin music (ss=1)
  4. Apply film overlay : Pexels 4514642 desaturated screen blend 10% + scratches
  5. Output to projects/dure_realite/output/publication/

Usage::
    python scripts/dure_realite_render_channel1.py
    python scripts/dure_realite_render_channel1.py --only de_gaulle_ch1
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.dure_realite_v16_renderer import render_v16  # noqa: E402

PROJ = ROOT / "projects/dure_realite"
STRAT = PROJ / "_strategies/B_flux2"
CH1_DIR = PROJ / "demos/channel1_fr"
OUT_DIR = PROJ / "output/publication"
MUSIC = PROJ / "music_library/chopin_nocturne_op9_no2_frank_levy.mp3"
OVERLAY = PROJ / "assets/overlays/pexels_4514642.mp4"


def make_mp4(composite_png: Path, mp4_path: Path) -> bool:
    """8s MP4 : composite + Chopin (ss=1) + film overlay 10% desat + scratches."""
    tmp_base = mp4_path.with_name(f"_tmp_{mp4_path.stem}.mp4")
    # Step 1 : base 8s
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(composite_png),
        "-ss", "1", "-i", str(MUSIC),
        "-t", "8",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,"
               "pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ac", "2",
        "-shortest", str(tmp_base),
    ], capture_output=True)
    if not tmp_base.exists() or tmp_base.stat().st_size < 1000:
        return False
    # Step 2 : overlay film + scratches (scale overlay to portrait first)
    result = subprocess.run([
        "ffmpeg", "-y",
        "-i", str(tmp_base),
        "-i", str(OVERLAY),
        "-t", "8",
        "-filter_complex",
        "[1:v]scale=1080:1920:force_original_aspect_ratio=increase,"
        "crop=1080:1920,hue=s=0,format=rgba[grain];"
        "[0:v][grain]blend=all_mode=screen:all_opacity=0.10,"
        "drawbox=x=247:y=0:w=1:h=1920:color=white@0.03:t=fill,"
        "drawbox=x=583:y=0:w=1:h=1920:color=white@0.02:t=fill,"
        "drawbox=x=814:y=0:w=1:h=1920:color=white@0.04:t=fill,"
        "drawbox=x=391:y=0:w=1:h=1920:color=white@0.02:t=fill[out]",
        "-map", "[out]", "-map", "0:a",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-c:a", "copy", "-t", "8", str(mp4_path),
    ], capture_output=True)
    tmp_base.unlink(missing_ok=True)
    return mp4_path.exists() and mp4_path.stat().st_size > 1000


def load_figures() -> list[dict]:
    figs = json.loads((PROJ / "demos/ab_test/_figures_ch1.json").read_text())
    extra_path = CH1_DIR / "_new_3_figures.json"
    if extra_path.exists():
        figs += json.loads(extra_path.read_text())
    return figs


def figure_to_script(fig: dict) -> dict:
    """Convert figure JSON (with title/accent/items/conclusion) → v16 script dict."""
    items = []
    for it in fig.get("items", []):
        # JSON items are [head, body] tuples in _figures_ch1.json
        if isinstance(it, list) and len(it) == 2:
            items.append({"head": it[0], "body": it[1]})
        elif isinstance(it, dict):
            items.append(it)
    # name = conclusion stripped of em-dash prefix
    conc = fig.get("conclusion", "")
    name = conc.lstrip("— ").strip() or fig.get("name", "")
    return {
        "title": fig.get("title", []),
        "title_accent_words": fig.get("accent", []),
        "items": items,
        "name": name,
        "focus": "right",
    }


def next_version_dir() -> Path:
    """Return next _vNN/ folder (one above the highest existing)."""
    existing = sorted(
        int(p.name[2:]) for p in CH1_DIR.glob("_v[0-9][0-9]") if p.is_dir()
    )
    next_n = (existing[-1] + 1) if existing else 1
    return CH1_DIR / f"_v{next_n:02d}"


def snapshot_current(figures: list[dict]) -> Path:
    """Snapshot the CURRENT PNGs to _vNN/ before re-rendering them.

    After the snapshot, the freshly-rendered PNGs become the LATEST in the root
    folder, while _v01/, _v02/, ..., _vNN/ keep the historical versions.
    The compare.html page renders ALL versions side-by-side.
    """
    snap_dir = next_version_dir()
    snap_dir.mkdir(parents=True, exist_ok=True)
    for fig in figures:
        fig_id = fig.get("id", "")
        current = CH1_DIR / f"{fig_id}.png"
        if current.exists():
            (snap_dir / f"{fig_id}.png").write_bytes(current.read_bytes())
    return snap_dir


def write_versions_manifest() -> None:
    """Scan _vNN/ folders and write versions.js (used by compare.html in file://)."""
    dirs = sorted(
        p.name for p in CH1_DIR.glob("_v[0-9][0-9]") if p.is_dir()
    )
    js = (CH1_DIR / "versions.js")
    js.write_text(
        "// Auto-generated by dure_realite_render_channel1.py at every run.\n"
        f"const VERSIONS = {dirs!r};\n".replace("'", '"')
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="Render a single figure id (e.g. de_gaulle_ch1)")
    ap.add_argument("--no-mp4", action="store_true", help="Only PNG, skip MP4")
    ap.add_argument("--no-snapshot", action="store_true",
                    help="Skip BEFORE snapshot (don't auto-copy current PNGs to _v_before/)")
    args = ap.parse_args()

    config = json.loads((PROJ / "config.json").read_text())
    da = config["da"]

    figures = load_figures()
    if args.only:
        figures = [f for f in figures if f.get("id") == args.only]
        if not figures:
            sys.exit(f"Figure id '{args.only}' not found")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # Snapshot current PNGs to _vNN/ before overwriting (for compare.html)
    if not args.no_snapshot:
        snap_dir = snapshot_current(figures)
        print(f"  → Snapshot → {snap_dir}/\n")

    print(f"=== Channel 1 batch — {len(figures)} figure(s) — signature={da.get('signature_text')!r} ===\n")

    for fig in figures:
        fig_id = fig["id"]
        bg_file = fig.get("bg", "")
        bg_path = STRAT / bg_file
        if not bg_path.exists():
            print(f"  SKIP {fig_id}: bg {bg_file} not found")
            continue
        composite_path = CH1_DIR / f"{fig_id}.png"
        script = figure_to_script(fig)
        render_v16(bg_path=bg_path, script=script, da=da,
                   out_path=composite_path, base=PROJ)
        print(f"  PNG  {fig_id} ✓")

        if args.no_mp4:
            continue
        mp4_path = OUT_DIR / f"{fig_id}.mp4"
        if make_mp4(composite_path, mp4_path):
            size_mb = mp4_path.stat().st_size / 1024 / 1024
            print(f"  MP4  {fig_id} ✓  ({size_mb:.1f} MB)")
            # Copy MP4 next to composites for local viewer
            (CH1_DIR / f"{fig_id}.mp4").write_bytes(mp4_path.read_bytes())
        else:
            print(f"  MP4  {fig_id} FAILED")

    # Update versions.js so compare.html shows the full lineage
    write_versions_manifest()
    print(f"\n=== Done ===")


if __name__ == "__main__":
    main()

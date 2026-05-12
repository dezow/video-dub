"""Phase 2 — Ingest cloned source repos into the sqlite catalog.

Walks each source's known SVG directory and writes one row per asset.
Files stay in their cloned location (paths recorded in DB).
"""
from __future__ import annotations

import datetime as _dt
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

from shared.stock.catalog import (
    ROOT,
    STOCK_ROOT,
    db,
    normalize_slug,
    upsert_asset,
    write_ingest_log,
    asset_count,
)

# (channel, source_name, source_root_relative_to_STOCK_ROOT, license, attribution)
ICON_SOURCES = [
    # SMM-style BOLD-FILLED black pictograms (re-added) — used to deliver
    # the "thick solid silhouette" look the user wants. Outline-only variants
    # were dropped from the catalog because they render too thin at 1920×1080.
    ("I", "phosphor-fill",     "I/_raw_clones/phosphor-core/assets/fill",          "MIT",        ""),
    ("I", "phosphor-bold",     "I/_raw_clones/phosphor-core/assets/bold",          "MIT",        ""),
    ("I", "phosphor-duotone",  "I/_raw_clones/phosphor-core/assets/duotone",       "MIT",        ""),
    ("I", "tabler-filled",     "I/_raw_clones/tabler/icons/filled",                "MIT",        ""),
    ("I", "heroicons-solid",   "I/_raw_clones/heroicons/optimized/24/solid",       "MIT",        ""),
    # Carbon colored pictograms (kept — already in catalog, listed for clarity)
    ("I", "carbon-pictograms", "I/_raw_clones/carbon/packages/pictograms/src/svg", "Apache-2.0", ""),
    # Lukasz Adam icon pack (commercial single-user license, internal use only)
    ("I", "lukasz-adam-icons", "I/_raw_clones/lukasz_adam/lukasz_adam_illustrations/02_icons", "Commercial-LukaszAdam", "Icons by Lukasz Adam (commercial license)"),
    # Public-domain pictogram pack (CC0 — by Andrej Pancik)
    ("I", "public-domain",    "S/_raw_clones/public-domain-icons/dist",                          "CC0",       "Public Domain Icons by Andrej Pancik (CC0)"),
]

ILLUSTRATION_SOURCES = [
    # (channel, source_name, source_root_rel, license, attribution, path_filter)
    ("S", "undraw",        "S/_raw_clones/undraw/svgs",                                          "MIT",   "Illustrations by Katerina Limpitsouni (unDraw)",     None),
    ("S", "ira-design",    "S/ira_design",                                                       "MIT",   "IRA Design by Creative Tim",                          None),
    ("S", "open-doodles",  "S/open_doodles",                                                     "CC0",   "Open Doodles by Pablo Stanley",                       None),
    ("S", "fluent-flat",   "S/_raw_clones/fluent_emoji/assets",                                  "MIT",   "Microsoft Fluent Emoji (Flat style)",                "/Flat/"),
    ("S", "fluent-color",  "S/_raw_clones/fluent_emoji/assets",                                  "MIT",   "Microsoft Fluent Emoji (Color style)",               "/Color/"),
    ("S", "twemoji",       "S/_raw_clones/twemoji/assets/svg",                                   "MIT",   "Twitter Twemoji",                                     None),
    ("S", "noto-emoji",    "S/_raw_clones/noto_emoji/svg",                                       "OFL-1.1", "Google Noto Emoji",                                None),
    # Storyset : only `pana` for THIS project, others reserved for future DAs.
    # Pana SVGs are pre-processed to strip bg groups → transparent illustrations.
    ("S", "storyset-pana",   "S/storyset_pana_clean",                                            "Freepik-Free", "Illustrations by Storyset.com",              None),
    # SMM-style hand-drawn sketches (CC BY-SA 4.0, attribution required)
    ("S", "mega-doodles",    "S/_raw_clones/mega_doodles/doodles/svg",                           "CC-BY-SA-4.0", "Mega Doodles Pack by Maria Letta (CC BY-SA 4.0)", None),
    # Lukasz Adam SVG scene illustrations (commercial single-user license)
    ("S", "lukasz-adam",     "S/_raw_clones/lukasz_adam/lukasz_adam_illustrations/01_illustrations", "Commercial-LukaszAdam", "Illustrations by Lukasz Adam (commercial license)", None),
    # Flowbite 3D illustrations — light variant only (dark is for dark UI)
    ("S", "flowbite-3d",     "S/_raw_clones/flowbite-illustrations/src/3d/light",                "MIT",          "Flowbite 3D Illustrations by Themesberg (MIT)",   None),
    # ManyPixels SVG mirror (npm package) — 5 styles × ~580 illustrations
    ("S", "manypixels-monochrome", "S/_raw_clones/manypixels-illustrations/packages/svg/src/monochromatic", "MIT", "ManyPixels Gallery — monochromatic (MIT)",        None),
    ("S", "manypixels-flatline",   "S/_raw_clones/manypixels-illustrations/packages/svg/src/flatline",     "MIT", "ManyPixels Gallery — flatline (MIT)",             None),
    ("S", "manypixels-two-color",  "S/_raw_clones/manypixels-illustrations/packages/svg/src/two_color",    "MIT", "ManyPixels Gallery — two-color (MIT)",            None),
    ("S", "manypixels-outline",    "S/_raw_clones/manypixels-illustrations/packages/svg/src/outline",      "MIT", "ManyPixels Gallery — outline (MIT)",              None),
    ("S", "manypixels-isometric",  "S/_raw_clones/manypixels-illustrations/packages/svg/src/isometric",    "MIT", "ManyPixels Gallery — isometric (MIT)",            None),
    # OpenMoji color — 4495 hand-drawn-style colored emoji icons
    ("S", "openmoji-color",  "S/_raw_clones/openmoji/color/svg",                                  "CC-BY-SA-4.0", "OpenMoji (HfG Schwäbisch Gmünd, CC BY-SA 4.0)",   None),
    # Open Doodles by Pablo Stanley — extracted from React TSX (33 hand-drawn scenes)
    ("S", "open-doodles-stanley", "S/_raw_clones/open_doodles_extracted",                         "CC0",          "Open Doodles by Pablo Stanley (CC0)",             None),
    # Healthicons — colored health/medical/wellness pictograms (CC0)
    # Relevant for microlearning topics like anxiety/sleep/dopamine/memory.
    ("S", "healthicons-filled", "S/_raw_clones/healthicons/public/icons/svg/filled",              "CC0",          "Healthicons by Resolve to Save Lives (CC0)",      None),
]

# Bitmap-based sources (PNG/JPG, no rasterization needed)
PNG_SOURCES: list[tuple[str, str, str, str, str, str | None]] = [
    # Animated Fluent Emojis — 3059 PNG static thumbnails of Microsoft animated emojis
    ("S", "fluent-animated-png", "S/_raw_clones/Animated-Fluent-Emojis/Emojis",                  "Apache-2.0",    "Microsoft Fluent Animated Emojis (Apache 2.0)",   None),
]


_SLUG_CLEANUP_RE = re.compile(r"[^a-z0-9]+")


def _slug_to_keywords(slug: str) -> list[str]:
    """Split slug into individual keywords (used for matching later)."""
    parts = _SLUG_CLEANUP_RE.split(slug.lower())
    return [p for p in parts if p and len(p) > 1]


def _ingest_source(conn, channel: str, source_name: str, source_root_rel: str, license_id: str, attribution: str, path_filter: str | None = None, file_ext: str = "svg") -> tuple[int, int]:
    src_dir = STOCK_ROOT / source_root_rel
    if not src_dir.exists():
        print(f"  [skip] {source_name}: {src_dir} does not exist")
        return (0, 0)

    n_added = n_skipped = 0
    now_iso = _dt.datetime.now().isoformat(timespec="seconds")

    # Material/some sets nest deeper — recursively walk
    for svg_path in src_dir.rglob(f"*.{file_ext}"):
        # Apply path_filter if any (e.g. "/Flat/" for Fluent emoji Flat style only)
        if path_filter and path_filter not in str(svg_path):
            continue
        try:
            stat = svg_path.stat()
            if stat.st_size < 50:  # tiny files = probably broken
                n_skipped += 1
                continue
            rel = svg_path.relative_to(ROOT)
            slug = normalize_slug(svg_path.name)
            keywords = _slug_to_keywords(slug)
            row = {
                "channel": channel,
                "source": source_name,
                "source_id": svg_path.stem,
                "slug": slug,
                "filename": svg_path.name,
                "local_path": str(rel),
                "file_format": file_ext,
                "has_transparent_bg": 1 if file_ext == "svg" else 0,  # SVG default; PNG depends
                "width": None,
                "height": None,
                "provider_title": svg_path.stem.replace("-", " ").replace("_", " "),
                "provider_tags": json.dumps(keywords),
                "provider_alt": None,
                "author": None,
                "original_url": None,
                "license": license_id,
                "attribution_text": attribution,
                "vision_caption": None,
                "emotions": None,
                "actions": None,
                "subjects": None,
                "setting": None,
                "style_tags": json.dumps(["icon" if channel == "I" else "illustration", "flat"]),
                "clip_embedding": None,
                "caption_embedding": None,
                "used_count": 0,
                "last_used_at": None,
                "fetched_at": now_iso,
                "ingested_at": now_iso,
            }
            upsert_asset(conn, row)
            n_added += 1
        except Exception as e:
            print(f"  [err] {svg_path}: {e}")
            n_skipped += 1

    return (n_added, n_skipped)


def main():
    with db() as conn:
        # Icon sources use 5-field tuples, illustration sources 6-field (with path_filter)
        all_sources = (
            [(*s, None) for s in ICON_SOURCES] + list(ILLUSTRATION_SOURCES)
        )
        for channel, source_name, src_rel, license_id, attribution, path_filter in all_sources:
            print(f"\nIngesting {channel}/{source_name} ...")
            n_added, n_skipped = _ingest_source(conn, channel, source_name, src_rel, license_id, attribution, path_filter)
            print(f"  → +{n_added} added, {n_skipped} skipped")
            write_ingest_log(conn, channel, source_name, n_added, n_skipped)

        # PNG-based sources (Animated Fluent Emojis etc.)
        for channel, source_name, src_rel, license_id, attribution, path_filter in PNG_SOURCES:
            print(f"\nIngesting (PNG) {channel}/{source_name} ...")
            n_added, n_skipped = _ingest_source(conn, channel, source_name, src_rel, license_id, attribution, path_filter, file_ext="png")
            print(f"  → +{n_added} added, {n_skipped} skipped")
            write_ingest_log(conn, channel, source_name, n_added, n_skipped)

        # Summary
        print("\n=== Catalog summary ===")
        for ch in ("I", "S", "P"):
            n = asset_count(conn, channel=ch)
            print(f"  Channel {ch}: {n} assets")
        print(f"  TOTAL: {asset_count(conn)} assets")

        cur = conn.execute("SELECT source, COUNT(*) AS n FROM assets GROUP BY source ORDER BY n DESC")
        print("\n  Per-source:")
        for row in cur.fetchall():
            print(f"    {row['source']:20s} {row['n']:6d}")


if __name__ == "__main__":
    main()

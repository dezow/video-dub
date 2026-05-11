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
    ("I", "lucide",          "I/_raw_clones/lucide/icons",                   "ISC",        ""),
    ("I", "tabler",          "I/_raw_clones/tabler/icons/outline",           "MIT",        ""),
    ("I", "phosphor",        "I/_raw_clones/phosphor-core/assets/regular",   "MIT",        ""),
    ("I", "heroicons",       "I/_raw_clones/heroicons/optimized/24/outline", "MIT",        ""),
    ("I", "iconoir",         "I/_raw_clones/iconoir/icons/regular",          "MIT",        ""),
    ("I", "bootstrap-icons", "I/_raw_clones/bootstrap-icons/icons",          "MIT",        ""),
    ("I", "feather",         "I/_raw_clones/feather/icons",                  "MIT",        ""),
    ("I", "remixicon",       "I/_raw_clones/remixicon/icons",                "Apache-2.0", ""),
    ("I", "akar",            "I/_raw_clones/akar/src/svg",                   "MIT",        ""),
    ("I", "humbleicons",     "I/_raw_clones/humbleicons/icons",              "MIT",        ""),
    ("I", "iconpark",        "I/_raw_clones/iconpark/source",                "Apache-2.0", ""),
    ("I", "cssgg",           "I/_raw_clones/cssgg/icons/svg",                "MIT",        ""),
    ("I", "carbon-icons",    "I/_raw_clones/carbon/packages/icons/src/svg",  "Apache-2.0", ""),
    ("I", "carbon-pictograms", "I/_raw_clones/carbon/packages/pictograms/src/svg", "Apache-2.0", ""),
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
]


_SLUG_CLEANUP_RE = re.compile(r"[^a-z0-9]+")


def _slug_to_keywords(slug: str) -> list[str]:
    """Split slug into individual keywords (used for matching later)."""
    parts = _SLUG_CLEANUP_RE.split(slug.lower())
    return [p for p in parts if p and len(p) > 1]


def _ingest_source(conn, channel: str, source_name: str, source_root_rel: str, license_id: str, attribution: str, path_filter: str | None = None) -> tuple[int, int]:
    src_dir = STOCK_ROOT / source_root_rel
    if not src_dir.exists():
        print(f"  [skip] {source_name}: {src_dir} does not exist")
        return (0, 0)

    n_added = n_skipped = 0
    now_iso = _dt.datetime.now().isoformat(timespec="seconds")

    # Material/some sets nest deeper — recursively walk
    for svg_path in src_dir.rglob("*.svg"):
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
                "file_format": "svg",
                "has_transparent_bg": 1,  # SVG default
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

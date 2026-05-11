"""Scrape Storyset illustrations via the public freepiklabs API.

For each of the 5 styles (amico, bro, rafiki, pana, cuate), fetches all
pages of the catalog and downloads SVGs to:
  workspace/.cache/stock/S/storyset/{style}/{slug}.svg

License : Storyset = Freepik Free w/ attribution. Add to YouTube
description : "Illustrations by Storyset (storyset.com)".
"""
from __future__ import annotations

import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
DEST = ROOT / "workspace" / ".cache" / "stock" / "S" / "storyset"
META_DIR = DEST / "_meta"
DEST.mkdir(parents=True, exist_ok=True)
META_DIR.mkdir(parents=True, exist_ok=True)

STYLES = ["amico", "bro", "rafiki", "pana", "cuate"]

HEADERS = {
    "accept": "application/json",
    "accept-language": "en-GB,en;q=0.9,fr;q=0.8",
    "Referer": "https://storyset.com/",
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
}

API = "https://stories.freepiklabs.com/api/vectors"


_SLUG_RE = re.compile(r"[^a-z0-9-]+")


def normalize(slug: str) -> str:
    """slug like 'muslim-graduation/amico' → 'muslim-graduation'."""
    head = slug.split("/")[0].lower()
    return _SLUG_RE.sub("", head)


def fetch_pages(style: str) -> list[dict]:
    """Fetch all vector items for a given style."""
    print(f"[{style}] fetching pages…", flush=True)
    r = requests.get(API, params={"style": style, "page": 1, "order": "recent", "app": "true"}, headers=HEADERS, timeout=15)
    r.raise_for_status()
    j = r.json()
    last = int(j["meta"]["last_page"])
    items = list(j["data"])
    for page in range(2, last + 1):
        time.sleep(0.15)
        try:
            r = requests.get(API, params={"style": style, "page": page, "order": "recent", "app": "true"}, headers=HEADERS, timeout=15)
            r.raise_for_status()
            items.extend(r.json().get("data", []))
            if page % 10 == 0:
                print(f"[{style}] page {page}/{last} · {len(items)} items", flush=True)
        except Exception as e:
            print(f"[{style}] page {page} ERR : {e}", flush=True)
    print(f"[{style}] total : {len(items)} items", flush=True)
    META_DIR.joinpath(f"{style}.json").write_text(json.dumps(items, indent=2))
    return items


def download_one(item: dict, style: str, style_dir: Path) -> int:
    src = item.get("src")
    slug = normalize(item.get("slug", "unknown"))
    out = style_dir / f"{slug}-{item.get('id')}.svg"
    if out.exists() and out.stat().st_size > 200:
        return 0  # already exists
    try:
        r = requests.get(src, headers=HEADERS, timeout=20)
        if r.status_code == 200 and len(r.content) > 200:
            out.write_bytes(r.content)
            return 1
    except Exception as e:
        print(f"  err {slug} : {e}", flush=True)
    return -1


def download_style(items: list[dict], style: str, workers: int = 8) -> int:
    style_dir = DEST / style
    style_dir.mkdir(parents=True, exist_ok=True)
    n_ok = 0
    n_done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(download_one, item, style, style_dir) for item in items]
        for fut in as_completed(futures):
            r = fut.result()
            n_done += 1
            if r > 0:
                n_ok += 1
            if n_done % 200 == 0:
                print(f"[{style}] downloaded {n_ok}/{n_done} ...", flush=True)
    print(f"[{style}] FINAL : {n_ok} new SVGs / {len(items)} items", flush=True)
    return n_ok


def main(only_style: str | None = None) -> None:
    total = 0
    for style in STYLES:
        if only_style and style != only_style:
            continue
        items = fetch_pages(style)
        n = download_style(items, style)
        total += n
    print(f"\n=== ALL DONE : {total} new SVGs ===", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

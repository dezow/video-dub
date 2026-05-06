"""
00_downloader/downloader.py — Download TikTok/YouTube videos with metadata registry.

Step 0 of the dubbing pipeline: fetch source videos from a creator's profile
and maintain a searchable registry (JSON + CSV) with title, URL, views, date.

Usage:
    # Download all videos from a TikTok profile
    python 00_downloader/downloader.py --profile https://www.tiktok.com/@philipfinch808

    # Download a single video
    python 00_downloader/downloader.py --url https://www.tiktok.com/@user/video/12345

    # List registry sorted by views
    python 00_downloader/downloader.py --list --sort-by views

    # Search registry by keyword
    python 00_downloader/downloader.py --search "railroad"
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOWNLOAD_DIR = ROOT / "workspace" / "input" / "downloads"
REGISTRY_JSON = DOWNLOAD_DIR / "registry.json"
REGISTRY_CSV = DOWNLOAD_DIR / "registry.csv"

# yt-dlp binary — user has it at ~/.local/bin/yt-dlp
YTDLP = os.environ.get("YTDLP_PATH", str(Path.home() / ".local" / "bin" / "yt-dlp"))


@dataclass
class VideoEntry:
    video_id: str
    title: str
    url: str
    view_count: int
    like_count: int
    upload_date: str  # YYYYMMDD
    duration: float  # seconds
    filename: str  # relative to DOWNLOAD_DIR
    platform: str  # tiktok | youtube
    channel: str
    downloaded_at: str  # ISO timestamp


# ── Registry I/O ────────────────────────────────────────────────────────────


def _load_registry() -> dict[str, VideoEntry]:
    """Load registry from JSON. Returns {video_id: VideoEntry}."""
    if not REGISTRY_JSON.exists():
        return {}
    with open(REGISTRY_JSON, encoding="utf-8") as f:
        data = json.load(f)
    return {vid: VideoEntry(**entry) for vid, entry in data.items()}


def _save_registry(registry: dict[str, VideoEntry]):
    """Save registry to both JSON and CSV."""
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

    # JSON
    with open(REGISTRY_JSON, "w", encoding="utf-8") as f:
        json.dump({vid: asdict(e) for vid, e in registry.items()}, f, indent=2, ensure_ascii=False)

    # CSV
    if not registry:
        return
    fields = list(asdict(next(iter(registry.values()))).keys())
    with open(REGISTRY_CSV, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for entry in sorted(registry.values(), key=lambda e: e.view_count, reverse=True):
            writer.writerow(asdict(entry))


# ── Metadata fetching ──────────────────────────────────────────────────────


def _detect_platform(url: str) -> str:
    if "tiktok.com" in url:
        return "tiktok"
    if "youtube.com" in url or "youtu.be" in url:
        return "youtube"
    return "unknown"


def _fetch_playlist_metadata(profile_url: str) -> list[dict]:
    """Fetch metadata for all videos in a profile/playlist without downloading."""
    cmd = [
        YTDLP,
        "--flat-playlist",
        "--print",
        "%(id)s\t%(title)s\t%(view_count)s\t%(like_count)s\t%(upload_date)s\t%(duration)s\t%(url)s\t%(channel)s",
        profile_url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    entries = []
    for line in result.stdout.strip().split("\n"):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 8:
            continue
        entries.append(
            {
                "video_id": parts[0],
                "title": parts[1],
                "view_count": _safe_int(parts[2]),
                "like_count": _safe_int(parts[3]),
                "upload_date": parts[4] if parts[4] != "NA" else "",
                "duration": _safe_float(parts[5]),
                "url": parts[6],
                "channel": parts[7],
            }
        )
    return entries


def _safe_int(s: str) -> int:
    try:
        return int(s)
    except (ValueError, TypeError):
        return 0


def _safe_float(s: str) -> float:
    try:
        return float(s)
    except (ValueError, TypeError):
        return 0.0


# ── Download ────────────────────────────────────────────────────────────────


def download_single(url: str, platform: str = "") -> VideoEntry | None:
    """Download a single video and add to registry."""
    if not platform:
        platform = _detect_platform(url)

    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    registry = _load_registry()

    # Output template: ID + sanitized title
    outtmpl = str(DOWNLOAD_DIR / "%(id)s - %(title).80s.%(ext)s")

    cmd = [
        YTDLP,
        "-f",
        "bestvideo+bestaudio/best",
        "--merge-output-format",
        "mp4",
        "-o",
        outtmpl,
        "--print-to-file",
        "after_move:filepath",
        str(DOWNLOAD_DIR / ".last_download"),
        "--write-info-json",
        "--no-overwrites",
        url,
    ]
    result = subprocess.run(cmd, capture_output=False, timeout=600)
    if result.returncode != 0:
        print(f"   [downloader] Echec du telechargement : {url}")
        return None

    # Read the info JSON to get metadata
    last_file = (DOWNLOAD_DIR / ".last_download").read_text().strip()
    info_json = Path(last_file).with_suffix(".info.json")

    if info_json.exists():
        with open(info_json, encoding="utf-8") as f:
            info = json.load(f)
        entry = VideoEntry(
            video_id=info.get("id", ""),
            title=info.get("title", ""),
            url=info.get("webpage_url", url),
            view_count=info.get("view_count", 0) or 0,
            like_count=info.get("like_count", 0) or 0,
            upload_date=info.get("upload_date", ""),
            duration=info.get("duration", 0) or 0,
            filename=str(Path(last_file).relative_to(DOWNLOAD_DIR)),
            platform=platform,
            channel=info.get("channel", info.get("uploader", "")),
            downloaded_at=datetime.now().isoformat(),
        )
    else:
        entry = VideoEntry(
            video_id=Path(last_file).stem.split(" - ")[0],
            title=Path(last_file).stem,
            url=url,
            view_count=0,
            like_count=0,
            upload_date="",
            duration=0,
            filename=str(Path(last_file).relative_to(DOWNLOAD_DIR)),
            platform=platform,
            channel="",
            downloaded_at=datetime.now().isoformat(),
        )

    registry[entry.video_id] = entry
    _save_registry(registry)
    return entry


def download_profile(profile_url: str, max_videos: int = 0, skip_existing: bool = True):
    """Download all videos from a TikTok/YouTube profile."""
    platform = _detect_platform(profile_url)
    print(f"[downloader] Fetching video list from {profile_url}...")

    entries = _fetch_playlist_metadata(profile_url)
    print(f"[downloader] {len(entries)} videos found")

    registry = _load_registry()
    to_download = []
    for e in entries:
        if skip_existing and e["video_id"] in registry:
            continue
        to_download.append(e)

    if max_videos > 0:
        to_download = to_download[:max_videos]

    skipped = len(entries) - len(to_download)
    if skipped > 0:
        print(f"[downloader] {skipped} already downloaded, {len(to_download)} to fetch")

    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    outtmpl = str(DOWNLOAD_DIR / "%(id)s - %(title).80s.%(ext)s")

    for i, meta in enumerate(to_download):
        video_url = meta["url"]
        if not video_url.startswith("http"):
            # Reconstruct TikTok URL from ID
            video_url = f"https://www.tiktok.com/@{meta['channel']}/video/{meta['video_id']}"

        print(f"\n[downloader] [{i + 1}/{len(to_download)}] {meta['title'][:60]}...")

        cmd = [
            YTDLP,
            "-f",
            "bestvideo+bestaudio/best",
            "--merge-output-format",
            "mp4",
            "-o",
            outtmpl,
            "--print-to-file",
            "after_move:filepath",
            str(DOWNLOAD_DIR / ".last_download"),
            "--no-overwrites",
            video_url,
        ]
        result = subprocess.run(cmd, capture_output=False, timeout=600)
        if result.returncode != 0:
            print(f"   ECHEC: {video_url}")
            continue

        last_file = (DOWNLOAD_DIR / ".last_download").read_text().strip()
        entry = VideoEntry(
            video_id=meta["video_id"],
            title=meta["title"],
            url=video_url,
            view_count=meta["view_count"],
            like_count=meta["like_count"],
            upload_date=meta["upload_date"],
            duration=meta["duration"],
            filename=str(Path(last_file).relative_to(DOWNLOAD_DIR)),
            platform=platform,
            channel=meta["channel"],
            downloaded_at=datetime.now().isoformat(),
        )
        registry[entry.video_id] = entry

        # Save after each video (crash-safe)
        _save_registry(registry)

    print(f"\n[downloader] Done. {len(registry)} videos in registry.")
    return registry


# ── Registry queries ────────────────────────────────────────────────────────


def list_registry(sort_by: str = "views", limit: int = 0) -> list[VideoEntry]:
    """List videos from registry, sorted by given field."""
    registry = _load_registry()
    entries = list(registry.values())

    if sort_by == "views":
        entries.sort(key=lambda e: e.view_count, reverse=True)
    elif sort_by == "date":
        entries.sort(key=lambda e: e.upload_date, reverse=True)
    elif sort_by == "duration":
        entries.sort(key=lambda e: e.duration, reverse=True)
    elif sort_by == "title":
        entries.sort(key=lambda e: e.title.lower())

    if limit > 0:
        entries = entries[:limit]
    return entries


def search_registry(query: str) -> list[VideoEntry]:
    """Search videos by keyword in title."""
    registry = _load_registry()
    q = query.lower()
    return [e for e in registry.values() if q in e.title.lower()]


# ── CLI ────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Step 0: Download source videos")
    parser.add_argument("--profile", help="Download all videos from profile URL")
    parser.add_argument("--url", help="Download a single video URL")
    parser.add_argument("--max", type=int, default=0, help="Max videos to download (0=all)")
    parser.add_argument("--list", action="store_true", help="List registry")
    parser.add_argument("--search", help="Search registry by keyword")
    parser.add_argument(
        "--sort-by", default="views", choices=["views", "date", "duration", "title"]
    )
    parser.add_argument("--limit", type=int, default=20, help="Max entries to display")
    args = parser.parse_args()

    if args.profile:
        download_profile(args.profile, max_videos=args.max)

    elif args.url:
        entry = download_single(args.url)
        if entry:
            print(f"   Downloaded: {entry.title} ({entry.view_count} views)")

    elif args.list:
        entries = list_registry(sort_by=args.sort_by, limit=args.limit)
        if not entries:
            print("Registry is empty. Use --profile or --url to download videos.")
            return
        print(f"\n{'Views':>10}  {'Duration':>8}  {'Date':>10}  Title")
        print("-" * 80)
        for e in entries:
            dur = f"{e.duration:.0f}s" if e.duration else "?"
            print(f"{e.view_count:>10,}  {dur:>8}  {e.upload_date:>10}  {e.title[:50]}")
        print(f"\nTotal: {len(entries)} videos shown")

    elif args.search:
        results = search_registry(args.search)
        if not results:
            print(f"No results for '{args.search}'")
            return
        results.sort(key=lambda e: e.view_count, reverse=True)
        print(f"\n{'Views':>10}  Title")
        print("-" * 60)
        for e in results:
            print(f"{e.view_count:>10,}  {e.title[:50]}")
        print(f"\n{len(results)} results")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()

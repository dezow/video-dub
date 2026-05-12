"""Stock library catalog — sqlite schema + ingestion helpers.

Single source of truth for the local stock library. Tracks every asset
(icon, illustration, photo) with provider metadata and (later) embeddings.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
STOCK_ROOT = ROOT / "workspace" / ".cache" / "stock"
DB_PATH = STOCK_ROOT / "_index.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel TEXT NOT NULL,           -- I | S | P
    source TEXT NOT NULL,            -- lucide | undraw | pexels | ...
    source_id TEXT,                  -- provider's native id (filename stem usually)
    slug TEXT,                       -- normalized lookup slug (lowercase, hyphens)
    filename TEXT,
    local_path TEXT NOT NULL UNIQUE, -- relative to ROOT
    file_format TEXT,                -- svg | png | jpg
    has_transparent_bg INTEGER,
    width INTEGER,
    height INTEGER,

    -- Provider semantics (from filename / API)
    provider_title TEXT,
    provider_tags TEXT,              -- JSON array
    provider_alt TEXT,
    author TEXT,
    original_url TEXT,
    license TEXT,                    -- CC0 | MIT | ISC | Apache-2.0 | Pixabay | ...
    attribution_text TEXT,

    -- Enrichment (computed later)
    vision_caption TEXT,
    emotions TEXT,                   -- JSON array
    actions TEXT,                    -- JSON array
    subjects TEXT,                   -- JSON array
    setting TEXT,                    -- JSON array
    style_tags TEXT,                 -- JSON array

    -- Embeddings (BLOB, float32 little-endian)
    clip_embedding BLOB,
    caption_embedding BLOB,

    used_count INTEGER DEFAULT 0,
    last_used_at TEXT,
    fetched_at TEXT,
    ingested_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_assets_channel_source ON assets(channel, source);
CREATE INDEX IF NOT EXISTS idx_assets_slug ON assets(slug);
CREATE INDEX IF NOT EXISTS idx_assets_local_path ON assets(local_path);

CREATE TABLE IF NOT EXISTS ingest_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    channel TEXT,
    source TEXT,
    n_added INTEGER,
    n_skipped INTEGER,
    notes TEXT
);
"""


@contextmanager
def db():
    """Open sqlite connection with row factory + ensure schema."""
    STOCK_ROOT.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    try:
        yield conn
    finally:
        conn.commit()
        conn.close()


def normalize_slug(name: str) -> str:
    """lowercase, strip extensions, hyphenate spaces+underscores."""
    s = name.lower().strip()
    for ext in (".svg", ".png", ".jpg", ".jpeg", ".webp"):
        if s.endswith(ext):
            s = s[: -len(ext)]
            break
    # Replace common separators with single hyphen
    for ch in ("_", " ", ".", "/"):
        s = s.replace(ch, "-")
    while "--" in s:
        s = s.replace("--", "-")
    return s.strip("-")


def upsert_asset(conn: sqlite3.Connection, row: dict) -> int:
    """Insert or update a single asset row. Returns asset id.

    Uses local_path as unique key (ON CONFLICT updates the row).
    """
    # Columns whose value must NEVER be wiped by a re-ingest.
    # Ingest passes None for embeddings + used_count + last_used_at, but those
    # are populated by later steps (CLIP encoder, selection events) and would
    # be lost on every re-ingest if we let `ON CONFLICT DO UPDATE` overwrite them.
    _PRESERVE_ON_CONFLICT = {
        "clip_embedding", "caption_embedding", "vision_caption",
        "emotions", "actions", "subjects", "setting",
        "used_count", "last_used_at",
    }
    cols = ", ".join(row.keys())
    placeholders = ", ".join(f":{k}" for k in row.keys())
    update_cols = [k for k in row.keys() if k != "local_path" and k not in _PRESERVE_ON_CONFLICT]
    sql = (
        f"INSERT INTO assets ({cols}) VALUES ({placeholders}) "
        f"ON CONFLICT(local_path) DO UPDATE SET "
        + ", ".join(f"{k}=excluded.{k}" for k in update_cols)
    )
    cur = conn.execute(sql, row)
    if cur.lastrowid:
        return cur.lastrowid
    # Otherwise fetch the existing id
    cur = conn.execute("SELECT id FROM assets WHERE local_path = ?", (row["local_path"],))
    return cur.fetchone()["id"]


def asset_count(conn: sqlite3.Connection, channel: str | None = None, source: str | None = None) -> int:
    sql = "SELECT COUNT(*) AS n FROM assets"
    clauses, params = [], []
    if channel:
        clauses.append("channel = ?")
        params.append(channel)
    if source:
        clauses.append("source = ?")
        params.append(source)
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    return conn.execute(sql, params).fetchone()["n"]


def write_ingest_log(conn: sqlite3.Connection, channel: str, source: str, n_added: int, n_skipped: int, notes: str = "") -> None:
    import datetime as _dt
    conn.execute(
        "INSERT INTO ingest_log (timestamp, channel, source, n_added, n_skipped, notes) VALUES (?, ?, ?, ?, ?, ?)",
        (_dt.datetime.now().isoformat(timespec="seconds"), channel, source, n_added, n_skipped, notes),
    )

"""Regression tests for shared.stock.catalog.upsert_asset.

The 2026-05-11 bug: re-ingest wiped clip_embedding (and other post-ingest
columns) because the ON CONFLICT clause was overwriting EVERY column,
including those populated by later pipeline steps. The fix introduced
`_PRESERVE_ON_CONFLICT`.

This test ensures the preservation works for the columns the pipeline
relies on (CLIP embedding, used_count, captions).

Run with: `.venv/bin/python -m pytest tests/test_catalog_upsert.py -v`
"""
from __future__ import annotations

import pickle
import sqlite3
import tempfile
from pathlib import Path

import pytest


@pytest.fixture
def temp_catalog(monkeypatch):
    """Create a temporary sqlite catalog isolated from the real one."""
    tmp = tempfile.TemporaryDirectory()
    db_path = Path(tmp.name) / "_index.sqlite"

    # Override the catalog DB path
    from shared.stock import catalog as cat_mod
    monkeypatch.setattr(cat_mod, "DB_PATH", db_path)

    # Recreate connection function targeting the temp DB
    import contextlib

    @contextlib.contextmanager
    def temp_db():
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        # Apply schema (catalog uses module-level SCHEMA string)
        c.executescript(cat_mod.SCHEMA)
        try:
            yield c
            c.commit()
        finally:
            c.close()

    monkeypatch.setattr(cat_mod, "db", temp_db)
    yield db_path
    tmp.cleanup()


def _sample_row(local_path: str = "test/path.svg", **overrides):
    """Build a minimal row dict suitable for upsert_asset."""
    row = {
        "channel": "I",
        "source": "test-source",
        "source_id": "abc",
        "slug": "test-slug",
        "filename": "path.svg",
        "local_path": local_path,
        "file_format": "svg",
        "has_transparent_bg": 1,
        "width": None,
        "height": None,
        "provider_title": "test",
        "provider_tags": "[]",
        "provider_alt": None,
        "author": None,
        "original_url": None,
        "license": "MIT",
        "attribution_text": "",
        "vision_caption": None,
        "emotions": None,
        "actions": None,
        "subjects": None,
        "setting": None,
        "style_tags": "[]",
        "clip_embedding": None,
        "caption_embedding": None,
        "used_count": 0,
        "last_used_at": None,
        "fetched_at": "2026-05-12T00:00:00",
        "ingested_at": "2026-05-12T00:00:00",
    }
    row.update(overrides)
    return row


def test_upsert_does_not_wipe_clip_embedding(temp_catalog):
    """The core regression : after CLIP encoding, re-running ingest must
    NOT NULL out the clip_embedding column.
    """
    from shared.stock.catalog import db, upsert_asset

    # Step 1: ingest a new row (no embedding yet)
    with db() as conn:
        upsert_asset(conn, _sample_row())

    # Step 2: simulate the CLIP encoder writing an embedding
    fake_embedding = pickle.dumps([0.1, 0.2, 0.3, 0.4])
    with db() as conn:
        conn.execute(
            "UPDATE assets SET clip_embedding = ? WHERE local_path = ?",
            (fake_embedding, "test/path.svg"),
        )
        n_before = conn.execute(
            "SELECT COUNT(*) FROM assets WHERE clip_embedding IS NOT NULL"
        ).fetchone()[0]
        assert n_before == 1

    # Step 3: re-ingest the SAME row (would normally wipe in the buggy version)
    with db() as conn:
        upsert_asset(conn, _sample_row())  # clip_embedding=None in the row dict

    # Step 4: the embedding must still be there
    with db() as conn:
        row = conn.execute(
            "SELECT clip_embedding FROM assets WHERE local_path = ?",
            ("test/path.svg",),
        ).fetchone()
        assert row["clip_embedding"] == fake_embedding, (
            "clip_embedding was wiped by re-ingest — the fix has regressed!"
        )


def test_upsert_does_not_wipe_used_count(temp_catalog):
    """used_count is incremented every time a user selects an asset.
    Re-ingest must not reset it to 0.
    """
    from shared.stock.catalog import db, upsert_asset

    with db() as conn:
        upsert_asset(conn, _sample_row())
        conn.execute(
            "UPDATE assets SET used_count = 7 WHERE local_path = ?",
            ("test/path.svg",),
        )

    with db() as conn:
        upsert_asset(conn, _sample_row())

    with db() as conn:
        row = conn.execute(
            "SELECT used_count FROM assets WHERE local_path = ?",
            ("test/path.svg",),
        ).fetchone()
        assert row["used_count"] == 7, "used_count was reset by re-ingest"


def test_upsert_does_overwrite_metadata_columns(temp_catalog):
    """The OTHER side of the contract : columns NOT in _PRESERVE_ON_CONFLICT
    SHOULD be updated on re-ingest (e.g. slug rename, license correction).
    """
    from shared.stock.catalog import db, upsert_asset

    with db() as conn:
        upsert_asset(conn, _sample_row(slug="old-slug", license="MIT"))

    with db() as conn:
        upsert_asset(conn, _sample_row(slug="new-slug", license="CC0"))

    with db() as conn:
        row = conn.execute(
            "SELECT slug, license FROM assets WHERE local_path = ?",
            ("test/path.svg",),
        ).fetchone()
        assert row["slug"] == "new-slug"
        assert row["license"] == "CC0"

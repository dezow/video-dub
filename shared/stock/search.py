"""Stock library search — keyword-based ranking (CLIP comes later).

Given a query (list of keywords), returns top-K assets per channel
ranked by keyword overlap with the asset's slug + provider_tags.
"""
from __future__ import annotations

import json
import re
from typing import Iterable

from .catalog import db


_TOKEN_RE = re.compile(r"[a-z0-9]+")

# Stopwords that are too generic to help matching
_STOPWORDS = {
    "up", "in", "on", "to", "of", "at", "by", "for", "and", "or", "the", "a", "an",
    "with", "off", "out", "is", "it", "be", "as", "no", "do",
    # Microlearning-specific noise from our keyword tables
    "attention", "catchy", "first", "impression", "step", "solution", "technique",
    "explanation", "diagram", "concept",
}


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if len(t) > 1 and t not in _STOPWORDS]


def score_asset(asset_slug: str, asset_tags_json: str | None, query_tokens: Iterable[str]) -> int:
    """Score = sum of weighted matches: full-slug exact (3pt) + tag overlap (1pt each).

    Returns 0 if no overlap.
    """
    qset = set(query_tokens)
    if not qset:
        return 0

    slug_tokens = set(tokenize(asset_slug))
    tag_tokens: set[str] = set()
    if asset_tags_json:
        try:
            tag_tokens = set(tokenize(" ".join(json.loads(asset_tags_json))))
        except Exception:
            pass

    overlap_slug = qset & slug_tokens
    overlap_tags = qset & tag_tokens

    # Bonus if the FULL query matches a single asset token (rare but strong signal)
    full_query = "-".join(sorted(qset))
    bonus = 5 if full_query in asset_slug else 0

    return 3 * len(overlap_slug) + 1 * len(overlap_tags) + bonus


def search(query: str, channel: str = "I", source: str | None = None, limit: int = 30) -> list[dict]:
    """Return top-K asset dicts ranked by keyword overlap.

    Each dict has: id, source, slug, filename, local_path, license, score, matched_tokens.
    """
    tokens = tokenize(query)
    if not tokens:
        return []

    with db() as conn:
        clauses = ["channel = ?"]
        params: list = [channel]
        if source:
            clauses.append("source = ?")
            params.append(source)

        # Naive prefilter: LIKE on slug for any token (reduces from 16k to ~1k typically)
        like_clauses = " OR ".join("slug LIKE ?" for _ in tokens)
        clauses.append(f"({like_clauses})")
        params.extend(f"%{t}%" for t in tokens)

        sql = (
            "SELECT id, source, slug, filename, local_path, license, provider_tags "
            f"FROM assets WHERE {' AND '.join(clauses)} LIMIT 5000"
        )
        rows = conn.execute(sql, params).fetchall()

    scored: list[tuple[int, dict]] = []
    for r in rows:
        s = score_asset(r["slug"], r["provider_tags"], tokens)
        if s > 0:
            scored.append((s, {
                "id": r["id"],
                "source": r["source"],
                "slug": r["slug"],
                "filename": r["filename"],
                "local_path": r["local_path"],
                "license": r["license"],
                "score": s,
            }))

    # Stable sort: higher score, then alphabetical slug
    scored.sort(key=lambda x: (-x[0], x[1]["slug"]))
    return [item for _, item in scored[:limit]]


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "sleeping tired person bed"
    print(f"Query: {q!r}\n")
    for ch in ("I", "S"):
        print(f"--- Channel {ch} ---")
        results = search(q, channel=ch, limit=10)
        for r in results:
            print(f"  [{r['score']:2d}] {r['source']:18s} {r['slug']}")
        print()

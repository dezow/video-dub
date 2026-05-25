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


def _tokens_from_json(blob: str | None) -> set[str]:
    """Parse a JSON-array column into a tokenized set. Safe on null/garbage."""
    if not blob:
        return set()
    try:
        arr = json.loads(blob)
        if not isinstance(arr, list):
            return set()
        return set(tokenize(" ".join(str(x) for x in arr)))
    except Exception:
        return set()


def score_asset(asset_slug: str, asset_tags_json: str | None, query_tokens: Iterable[str],
                *, subjects_json: str | None = None,
                actions_json: str | None = None,
                emotions_json: str | None = None,
                setting_json: str | None = None,
                vision_caption: str | None = None) -> int:
    """Score = weighted overlap across slug + provider_tags + Ollama semantic columns.

    Weights :
      - slug exact-match  : 3 pt per token
      - provider_tags     : 1 pt per token (legacy)
      - subjects          : 2 pt per token (semantic concepts, high signal)
      - actions           : 2 pt per token (semantic verbs)
      - emotions          : 1 pt per token (mood/affect)
      - setting           : 1 pt per token (background context)
      - vision_caption    : 0.5 pt per token (broad semantic prose)
      - full-query bonus  : +5 if joined query is substring of slug

    T-15 audit 2026-05-19 fix : auparavant les 4 colonnes Ollama
    (subjects/actions/emotions/setting) + vision_caption étaient stockées
    par `04_vision_caption.py` mais JAMAIS lues par le matcher → tokens
    Ollama gaspillés. Now read + scored.
    Returns 0 if no overlap.
    """
    qset = set(query_tokens)
    if not qset:
        return 0

    slug_tokens = set(tokenize(asset_slug))
    tag_tokens = _tokens_from_json(asset_tags_json)
    subj_tokens = _tokens_from_json(subjects_json)
    act_tokens = _tokens_from_json(actions_json)
    emo_tokens = _tokens_from_json(emotions_json)
    setting_tokens = _tokens_from_json(setting_json)
    caption_tokens = set(tokenize(vision_caption)) if vision_caption else set()

    full_query = "-".join(sorted(qset))
    bonus = 5 if full_query in asset_slug else 0

    return (
        3 * len(qset & slug_tokens)
        + 1 * len(qset & tag_tokens)
        + 2 * len(qset & subj_tokens)
        + 2 * len(qset & act_tokens)
        + 1 * len(qset & emo_tokens)
        + 1 * len(qset & setting_tokens)
        # vision_caption weighted at 0.5 (rounded by len → effectively
        # 0/1/2... after int division) via halving the overlap count :
        + max(0, len(qset & caption_tokens) // 2)
        + bonus
    )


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

        # T-15 audit 2026-05-19 : select also Ollama semantic columns +
        # vision_caption so score_asset can use them.
        sql = (
            "SELECT id, source, slug, filename, local_path, license, provider_tags, "
            "subjects, actions, emotions, setting, vision_caption "
            f"FROM assets WHERE {' AND '.join(clauses)} LIMIT 5000"
        )
        rows = conn.execute(sql, params).fetchall()

    scored: list[tuple[int, dict]] = []
    for r in rows:
        s = score_asset(
            r["slug"], r["provider_tags"], tokens,
            subjects_json=r["subjects"], actions_json=r["actions"],
            emotions_json=r["emotions"], setting_json=r["setting"],
            vision_caption=r["vision_caption"],
        )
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

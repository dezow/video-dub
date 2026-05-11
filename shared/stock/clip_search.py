"""CLIP-based semantic search over the local stock catalog.

Loads ViT-L-14 CLIP, encodes a text query, computes cosine similarity
against precomputed image embeddings in sqlite, returns top-K.

Hybrid mode (recommended): combine CLIP score with keyword overlap score
to give a final blended ranking. CLIP handles semantic, keywords handle
exact match precision.
"""
from __future__ import annotations

import io
import threading
from functools import lru_cache
from pathlib import Path
from typing import Iterable

import numpy as np

from .catalog import db
from .search import score_asset, tokenize  # keyword scorer

_MODEL_NAME = "ViT-L-14"
_PRETRAINED = "laion2b_s32b_b82k"

# Singleton CLIP model — loaded once on first query
_clip_lock = threading.Lock()
_clip_model = None
_clip_tokenizer = None
_clip_device = "cpu"


def _load_clip():
    """Idempotent CLIP model loader. Tries GPU 1 first then CPU."""
    global _clip_model, _clip_tokenizer, _clip_device
    if _clip_model is not None:
        return _clip_model, _clip_tokenizer, _clip_device
    with _clip_lock:
        if _clip_model is not None:
            return _clip_model, _clip_tokenizer, _clip_device
        import open_clip
        import torch

        device = "cuda:1" if torch.cuda.is_available() else "cpu"
        model, _, _ = open_clip.create_model_and_transforms(_MODEL_NAME, pretrained=_PRETRAINED, device=device)
        model.eval()
        tokenizer = open_clip.get_tokenizer(_MODEL_NAME)
        _clip_model = model
        _clip_tokenizer = tokenizer
        _clip_device = device
        return _clip_model, _clip_tokenizer, _clip_device


def encode_text(query: str) -> np.ndarray:
    """CLIP-encode a text query, returns L2-normalized 768-d float32 vector."""
    import torch

    model, tokenizer, device = _load_clip()
    tokens = tokenizer([query]).to(device)
    with torch.no_grad():
        feats = model.encode_text(tokens)
        feats = feats / feats.norm(dim=-1, keepdim=True)
    return feats.cpu().numpy().astype(np.float32)[0]  # (768,)


_EMB_CACHE: dict[int, tuple] = {}  # (gpu_tensor, meta)
_EMB_CACHE_LOCK = threading.Lock()


def _load_all_embeddings(channel: str | None = None, source: str | None = None):
    """Load embeddings as a torch tensor on the same device as CLIP (GPU when
    available). Cached per (channel, source) key.

    Returns (gpu_tensor [N×768], list of (id, source, slug, local_path, license, tags)).
    """
    import torch

    key_hash = hash((channel, source))
    with _EMB_CACHE_LOCK:
        if key_hash in _EMB_CACHE:
            return _EMB_CACHE[key_hash]

    with db() as conn:
        sql = "SELECT id, source, slug, local_path, license, clip_embedding, provider_tags FROM assets WHERE clip_embedding IS NOT NULL"
        params: list = []
        if channel:
            sql += " AND channel = ?"
            params.append(channel)
        if source:
            sql += " AND source = ?"
            params.append(source)
        rows = conn.execute(sql, params).fetchall()

    if not rows:
        _, _, device = _load_clip()
        empty = torch.zeros((0, 768), dtype=torch.float32, device=device)
        with _EMB_CACHE_LOCK:
            _EMB_CACHE[key_hash] = (empty, [])
        return empty, []

    _, _, device = _load_clip()
    n = len(rows)
    mat_np = np.zeros((n, 768), dtype=np.float32)
    meta: list[tuple] = []
    for i, r in enumerate(rows):
        emb = np.frombuffer(r["clip_embedding"], dtype=np.float32)
        if emb.shape[0] == 768:
            mat_np[i] = emb
        meta.append((r["id"], r["source"], r["slug"], r["local_path"], r["license"], r["provider_tags"]))

    # Move to GPU once and keep there for all subsequent queries
    mat_gpu = torch.from_numpy(mat_np).to(device)

    with _EMB_CACHE_LOCK:
        _EMB_CACHE[key_hash] = (mat_gpu, meta)
    return mat_gpu, meta


def clip_search(
    query: str,
    channel: str | None = None,
    source: str | None = None,
    limit: int = 100,
    alpha: float = 0.8,
) -> list[dict]:
    """Hybrid CLIP + keyword search (GPU-accelerated cosine).

    score = alpha * clip_cos + (1 - alpha) * keyword_score_norm

    Args:
        query : English search text (from FR→EN expansion).
        channel : restrict to I / S / P (or None for all).
        source : restrict to a specific source (or None).
        limit : top-K to return.
        alpha : weight of CLIP score vs keyword. 1.0 = pure CLIP, 0.0 = pure keyword.

    Returns list of dicts (id, source, slug, local_path, license, score, clip_score, keyword_score).
    """
    import torch

    mat, meta = _load_all_embeddings(channel=channel, source=source)
    if not len(meta):
        return []

    # Text encode (GPU)
    _, _, device = _load_clip()
    q_np = encode_text(query)
    q_tensor = torch.from_numpy(q_np).to(device)

    # Cosine on GPU
    with torch.no_grad():
        clip_scores_gpu = mat @ q_tensor  # (N,) since both L2-normalized
    clip_scores = clip_scores_gpu.cpu().numpy()

    # Keyword boost on CPU (cheap, no need to GPU it)
    tokens = tokenize(query)
    keyword_scores = np.zeros(len(meta), dtype=np.float32)
    if tokens:
        for i, m in enumerate(meta):
            keyword_scores[i] = score_asset(m[2], m[5], tokens)
    max_kw = max(1.0, float(keyword_scores.max()))
    keyword_norm = keyword_scores / max_kw

    final = alpha * clip_scores + (1 - alpha) * keyword_norm

    # Top-K via GPU argsort would be marginal; stay numpy here
    top_idx = np.argpartition(-final, min(limit, len(final) - 1))[:limit]
    top_idx = top_idx[np.argsort(-final[top_idx])]

    out = []
    for idx in top_idx:
        m = meta[idx]
        out.append({
            "id": m[0],
            "source": m[1],
            "slug": m[2],
            "local_path": m[3],
            "license": m[4],
            "score": float(final[idx]),
            "clip_score": float(clip_scores[idx]),
            "keyword_score": float(keyword_norm[idx]),
        })
    return out


def clear_cache():
    with _EMB_CACHE_LOCK:
        _EMB_CACHE.clear()


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "tired person waking up in bed morning"
    print(f"Query : {q!r}\n")
    for ch in ("S", "I"):
        print(f"--- Channel {ch} ---")
        for r in clip_search(q, channel=ch, limit=8)[:8]:
            print(f"  [{r['score']:.3f}] {r['source']:18s} {r['slug']:50s} (clip={r['clip_score']:.3f}, kw={r['keyword_score']:.2f})")
        print()

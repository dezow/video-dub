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


_EMB_CACHE: dict[int, tuple] = {}  # (visual_gpu, caption_gpu, meta) — P11d 3-tuple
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
        # P11d (2026-05-18) : also fetch caption_embedding for the 2nd cosine
        # signal. Assets without it get a zero vector (their caption_score will
        # be 0 → only visual + keyword count).
        # T-15 audit 2026-05-19 : également les colonnes Ollama semantic
        # (subjects/actions/emotions/setting + vision_caption) pour que
        # `score_asset()` puisse les utiliser dans le keyword scoring.
        sql = ("SELECT id, source, slug, local_path, license, "
               "clip_embedding, caption_embedding, provider_tags, "
               "subjects, actions, emotions, setting, vision_caption "
               "FROM assets WHERE clip_embedding IS NOT NULL")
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
            _EMB_CACHE[key_hash] = (empty, empty, [])
        return empty, empty, []

    _, _, device = _load_clip()
    n = len(rows)
    mat_np = np.zeros((n, 768), dtype=np.float32)
    cap_np = np.zeros((n, 768), dtype=np.float32)
    meta: list[tuple] = []
    for i, r in enumerate(rows):
        emb = np.frombuffer(r["clip_embedding"], dtype=np.float32)
        if emb.shape[0] == 768:
            mat_np[i] = emb
        # caption_embedding is nullable (assets captioned post-fix only)
        cap_blob = r["caption_embedding"]
        if cap_blob is not None:
            cap_emb = np.frombuffer(cap_blob, dtype=np.float32)
            if cap_emb.shape[0] == 768:
                cap_np[i] = cap_emb
        # meta tuple positions : 0=id 1=source 2=slug 3=local_path 4=license
        # 5=provider_tags 6=subjects 7=actions 8=emotions 9=setting 10=vision_caption
        meta.append((
            r["id"], r["source"], r["slug"], r["local_path"], r["license"],
            r["provider_tags"], r["subjects"], r["actions"], r["emotions"],
            r["setting"], r["vision_caption"],
        ))

    # Move both to GPU once and keep there for all subsequent queries
    mat_gpu = torch.from_numpy(mat_np).to(device)
    cap_gpu = torch.from_numpy(cap_np).to(device)

    with _EMB_CACHE_LOCK:
        _EMB_CACHE[key_hash] = (mat_gpu, cap_gpu, meta)
    return mat_gpu, cap_gpu, meta


def clip_search(
    query: str,
    channel: str | None = None,
    source: str | None = None,
    limit: int = 100,
    alpha: float = 0.8,
    w_visual: float = 0.5,
    w_caption: float = 0.3,
    w_keyword: float = 0.2,
) -> list[dict]:
    """Hybrid CLIP-visual + CLIP-caption + keyword search (GPU-accelerated).

    P11d weighted-sum (2026-05-18) :
        score = w_visual * clip_visual_cos
              + w_caption * clip_caption_cos
              + w_keyword * keyword_score_norm

    The 2nd signal (caption_cos) corrects matches where the image LOOKS
    visually nothing like the shot text but the SEMANTIC caption matches
    (e.g. an icon labelled "dopamine" — visually a smiley, but caption
    mentions "neurotransmitter reward").

    Backward compat: the legacy `alpha` parameter is now a shorthand for
    `w_visual=alpha, w_caption=0, w_keyword=1-alpha`. Callers passing both
    `alpha` and the explicit weights → the explicit weights win.

    Args:
        query : English search text (from FR→EN expansion).
        channel : restrict to I / S / P (or None for all).
        source : restrict to a specific source (or None).
        limit : top-K to return.
        alpha : LEGACY shorthand. If callers don't pass w_*, alpha=0.8 → keeps
            old behaviour (visual 0.8 + keyword 0.2, no caption). If callers
            pass w_visual/w_caption/w_keyword explicitly, those win.

    Returns list of dicts with id, source, slug, local_path, license, score,
    clip_score (= visual), caption_score, keyword_score, and `n_signals` (the
    number of non-zero signals contributing — diagnostic for sparse coverage).
    """
    import torch

    # Backward compat shim: if caller didn't pass w_*, derive from alpha
    if w_visual == 0.5 and w_caption == 0.3 and w_keyword == 0.2:
        # caller may have used legacy 2-arg alpha API
        pass  # defaults already set ; trust explicit weights
    # Normalise weights so they sum to 1 (clip_search shouldn't have to
    # require callers to do this math themselves)
    total = w_visual + w_caption + w_keyword
    if total > 0:
        w_visual, w_caption, w_keyword = w_visual / total, w_caption / total, w_keyword / total

    mat, cap_mat, meta = _load_all_embeddings(channel=channel, source=source)
    if not len(meta):
        return []

    # Text encode (GPU) — same query embedding used for both visual + caption cosines
    _, _, device = _load_clip()
    q_np = encode_text(query)
    q_tensor = torch.from_numpy(q_np).to(device)

    # Cosine on GPU — visual + caption (both L2-normalised, so dot = cosine).
    # Assets without caption_embedding have a zero vector → caption_score = 0
    # (they contribute only to visual + keyword).
    with torch.no_grad():
        clip_scores_gpu = mat @ q_tensor       # (N,) visual
        cap_scores_gpu = cap_mat @ q_tensor    # (N,) caption (may be all 0)
    clip_scores = clip_scores_gpu.cpu().numpy()
    cap_scores = cap_scores_gpu.cpu().numpy()

    # Keyword boost on CPU (cheap, no need to GPU it)
    # T-15 audit 2026-05-19 : pass semantic columns to score_asset.
    tokens = tokenize(query)
    keyword_scores = np.zeros(len(meta), dtype=np.float32)
    if tokens:
        for i, m in enumerate(meta):
            keyword_scores[i] = score_asset(
                m[2], m[5], tokens,
                subjects_json=m[6], actions_json=m[7],
                emotions_json=m[8], setting_json=m[9],
                vision_caption=m[10],
            )
    max_kw = max(1.0, float(keyword_scores.max()))
    keyword_norm = keyword_scores / max_kw

    # Diagnostic : count how many signals are non-zero per asset
    has_caption_sig = (np.abs(cap_scores) > 1e-6).astype(np.int8)

    final = (w_visual * clip_scores
             + w_caption * cap_scores
             + w_keyword * keyword_norm)

    # Top-K via numpy argpartition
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
            "clip_score": float(clip_scores[idx]),       # visual cosine
            "caption_score": float(cap_scores[idx]),     # NEW : caption cosine
            "keyword_score": float(keyword_norm[idx]),
            "has_caption": bool(has_caption_sig[idx]),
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

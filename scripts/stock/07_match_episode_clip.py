"""Phase 5 — CLIP-powered match (replaces keyword-only 03_match_episode).

For each shot of an episode :
1. FR→EN expand query via shared.stock.query_gen
2. CLIP-encode the EN query
3. Cosine sim vs all clip_embedding in catalog (channel I / S separately)
4. Hybrid blend with keyword overlap score (alpha=0.7 CLIP / 0.3 keyword)
5. Output projects/<p>/segments/<ep>/stock_matches.json

Run :
    .venv_comfyui/bin/python scripts/stock/07_match_episode_clip.py --episode v02_dopamine
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

from shared.stock.query_gen import expand_query_fr_to_en
from shared.stock.clip_search import clip_search, _load_clip

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
MICRO_DIR = ROOT / "projects" / "microlearning_youtube"


def match_episode(episode: str, top_k: int = 200, alpha: float = 0.7) -> dict:
    script_path = MICRO_DIR / "scripts" / f"script_{episode}.json"
    seg_dir = MICRO_DIR / "segments" / episode
    seg_dir.mkdir(parents=True, exist_ok=True)

    script = json.loads(script_path.read_text(encoding="utf-8"))
    shots = script.get("shots", [])
    topic = episode.split("_", 1)[-1] if "_" in episode else ""

    print(f"[{episode}] preheating CLIP…", flush=True)
    _load_clip()
    print(f"[{episode}] matching {len(shots)} shots (alpha={alpha})…", flush=True)

    matches: dict[str, dict] = {}
    coverage = {"I": 0, "S": 0, "total_shots": len(shots)}
    t0 = time.time()

    for shot in shots:
        sid = shot.get("id") or shot.get("shot_id")
        if not sid:
            continue
        text = shot.get("text", "")
        section = shot.get("section", "")
        expanded = expand_query_fr_to_en(text, section=section, topic=topic)
        q_en = expanded["query_text_en"] or text

        # Send the ORIGINAL French sentence AND the EN expansion to CLIP.
        # CLIP ViT-L-14 (laion2b_s32b_b82k) is trained on multilingual
        # alt-text and has decent FR understanding ; the EN expansion
        # provides the dominant signal for terms in the dictionary, while
        # the FR text acts as a multilingual fallback for terms missed by
        # the rule-based expander (e.g. "jeux vidéo" → CLIP recognises the
        # French phrase even when the dict doesn't translate it).
        q_clip = f"{text} {q_en}".strip() if text else q_en

        m = {"text": text, "section": section, "query_en": q_en, "query_clip": q_clip}
        for ch in ("I", "S"):
            results = clip_search(q_clip, channel=ch, limit=top_k, alpha=alpha)
            m[ch] = results
            if results:
                coverage[ch] += 1
        matches[str(sid)] = m

    elapsed = time.time() - t0
    print(f"[{episode}] done in {elapsed:.1f}s ({len(shots)/elapsed:.1f} shots/sec)", flush=True)

    out = {
        "episode": episode,
        "topic": topic,
        "matcher": "clip_hybrid",
        "alpha": alpha,
        "shots": matches,
        "coverage": coverage,
    }
    out_path = seg_dir / "stock_matches.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ {episode}: {len(matches)} shots → {out_path}")
    print(f"  Coverage: I={coverage['I']}/{len(shots)}, S={coverage['S']}/{len(shots)}")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episode", required=True, help="ep or 'all' to process all 7")
    p.add_argument("--top-k", type=int, default=200)
    p.add_argument("--alpha", type=float, default=0.7,
                   help="CLIP weight (1.0=pure CLIP, 0.0=pure keyword)")
    args = p.parse_args()

    if args.episode == "all":
        for ep in ("v02_dopamine", "v03_anxiete", "v04_confiance", "v05_procrastination",
                   "v06_sommeil", "v07_memoire", "v08_charisme"):
            match_episode(ep, top_k=args.top_k, alpha=args.alpha)
    else:
        match_episode(args.episode, top_k=args.top_k, alpha=args.alpha)

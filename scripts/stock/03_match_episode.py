"""Phase 5 — Match a microlearning episode's shots to stock library.

For each shot, expand FR→EN keywords + search() across channels I/S → top-K candidates.
Saves projects/microlearning_youtube/segments/{ep}/stock_matches.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

from shared.stock.query_gen import expand_query_fr_to_en
from shared.stock.search import search

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
MICRO_DIR = ROOT / "projects" / "microlearning_youtube"


def match_episode(episode: str, top_k: int = 30) -> dict:
    script_path = MICRO_DIR / "scripts" / f"script_{episode}.json"
    seg_dir = MICRO_DIR / "segments" / episode
    seg_dir.mkdir(parents=True, exist_ok=True)

    script = json.loads(script_path.read_text(encoding="utf-8"))
    shots = script.get("shots", [])
    topic = episode.split("_", 1)[-1] if "_" in episode else ""

    matches: dict[str, dict] = {}
    coverage = {"I": 0, "S": 0, "total_shots": len(shots)}

    for shot in shots:
        sid = shot.get("id") or shot.get("shot_id")
        if not sid:
            continue
        text = shot.get("text", "")
        section = shot.get("section", "")

        expanded = expand_query_fr_to_en(text, section=section, topic=topic)
        q_en = expanded["query_text_en"]

        m = {"text": text, "section": section, "query_en": q_en}
        for ch in ("I", "S"):
            results = search(q_en, channel=ch, limit=top_k)
            m[ch] = results
            if results:
                coverage[ch] += 1

        matches[str(sid)] = m

    out = {
        "episode": episode,
        "topic": topic,
        "shots": matches,
        "coverage": coverage,
    }
    out_path = seg_dir / "stock_matches.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"✓ {episode}: {len(matches)} shots matched → {out_path}")
    print(f"  Coverage: I={coverage['I']}/{len(shots)}, S={coverage['S']}/{len(shots)}")
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--episode", required=True)
    p.add_argument("--top-k", type=int, default=30)
    args = p.parse_args()
    match_episode(args.episode, top_k=args.top_k)

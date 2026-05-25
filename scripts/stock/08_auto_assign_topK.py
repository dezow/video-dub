"""Phase 8 — Auto-assign best stock match per shot with NO duplicates.

Iterates shots in chronological order (shot_id ascending) and greedy-picks
the highest-scoring available candidate per channel, refusing any asset_id
already used in earlier shots of the same episode.

WHY chronological greedy :
The first N shots have the highest retention impact (viewer drops off fast).
Giving them the absolute best matches means later shots get whatever is
left — a graceful quality decay that the GenAI fallback (Klein F) can
compensate for. The alternative (Hungarian bipartite optimal) would balance
quality across the episode, which is wrong for retention.

USAGE:
    .venv_comfyui/bin/python scripts/stock/08_auto_assign_topK.py --episode v09_intelligence
    .venv_comfyui/bin/python scripts/stock/08_auto_assign_topK.py --episode all
    # --channels I,S  : restrict to specific channel(s) (default both)
    # --dry-run       : print plan, write nothing
    # --score-floor 0.20 : skip auto-pick when no candidate scores ≥ floor (lets
    #                      Klein fallback take over for low-confidence shots)

Reads:
    projects/microlearning_youtube/segments/<ep>/stock_matches.json (top-K per shot)
    projects/microlearning_youtube/tracking.json                    (existing selections)

Writes:
    projects/microlearning_youtube/tracking.json  (selected_image, _file, verdict_X_approved)
    + a `_auto_assign_log` block with picks + scores for forensic recovery

Safety :
- NEVER overwrites a `verdict_*_image == "approved"` already set by the user
  (the user's manual picks are sacred).
- Records a backup at tracking.json.bak_<ts>_pre_auto_assign before writing.
- Idempotent : second run on the same episode produces same output unless
  stock_matches.json or tracking.json changed.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
PROJECT = ROOT / "projects" / "microlearning_youtube"
TRACKING_PATH = PROJECT / "tracking.json"

# Map matcher channel (I/S) → tracking channel label (G/H/I historic).
# Channel I in stock_matches = "icons / pictograms" → viewer surfaces as "I".
# Channel S in stock_matches = "storyset / drawings" → viewer surfaces as "S".
# tracking.json uses single-letter `selected_image` channel codes ; we write
# the matcher channel verbatim.


def _load_tracking() -> dict:
    if not TRACKING_PATH.exists():
        return {"episodes": {}}
    return json.loads(TRACKING_PATH.read_text())


def _episode_lines(tracking: dict, episode: str) -> dict:
    """Get the per-line dict for an episode, creating if missing.

    Tracking schema : tracking["episodes"][<ep>]["lines"][<str(0-indexed)>] = {...}
    Shot IDs in script are 1-indexed ; line keys are shot_id - 1.
    """
    eps = tracking.setdefault("episodes", {})
    ep = eps.setdefault(episode, {})
    return ep.setdefault("lines", {})


def _user_approved_any(line: dict, channels: list[str]) -> str | None:
    """Return the channel where the user manually approved, or None.

    Distinguishes user-approved (sacred, NEVER overwrite without --force) from
    auto_assigned (a previous run of this script, overwritable). The original
    /studio UI writes verdict=`approved` ; this script writes `auto_assigned`.
    """
    for ch in channels:
        if line.get("selected_image") == ch and line.get(f"verdict_{ch}_image") == "approved":
            return ch
    return None


def auto_assign(
    episode: str,
    channels: list[str],
    score_floor: float = 0.0,
    dry_run: bool = False,
    force: bool = False,
) -> dict:
    """Greedy chronological assignment with GLOBAL no-duplicates across channels.

    For each shot (chronological), pick the highest-scoring candidate across all
    `channels` whose asset_id hasn't been used yet in this episode. The score
    floor short-circuits low-confidence picks so the Klein/Flux GenAI fallback
    handles those.

    `force=False` (default) : skip shots where user has `verdict_<ch>_image=approved`.
    `force=True`            : overwrite everything (use to seed initial auto-assign
                              on an episode whose current picks were made
                              without no-dup constraint, like v09).

    Returns a report dict with the full pick list for forensic recovery.
    """
    matches_path = PROJECT / "segments" / episode / "stock_matches.json"
    if not matches_path.exists():
        raise FileNotFoundError(f"No stock_matches.json for {episode} at {matches_path}")
    matches = json.loads(matches_path.read_text())
    shots_map = matches.get("shots", {})

    tracking = _load_tracking()
    lines = _episode_lines(tracking, episode)

    shot_ids = sorted((int(k) for k in shots_map.keys()))
    report: dict = {
        "episode": episode,
        "n_shots": len(shot_ids),
        "score_floor": score_floor,
        "force": force,
        "channels": channels,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "picks": [],
    }

    # GLOBAL no-dup pool : asset_id used across BOTH channels in this episode.
    # User-approved picks pre-claim their asset_id even when force=False (we
    # don't double-claim something the user wanted).
    used_global: set[int] = set()
    for line in lines.values():
        approved_ch = _user_approved_any(line, channels)
        if approved_ch is not None:
            aid = (line.get(f"verdict_{approved_ch}_image_asset_id")
                   or line.get("selected_image_asset_id"))
            if isinstance(aid, int):
                used_global.add(aid)

    n_assigned = 0
    n_skipped_locked = 0
    n_skipped_lowscore = 0
    n_skipped_nopool = 0

    for sid in shot_ids:
        line_key = str(sid - 1)
        line = lines.setdefault(line_key, {})

        approved_ch = _user_approved_any(line, channels)
        if approved_ch is not None and not force:
            n_skipped_locked += 1
            report["picks"].append({
                "shot_id": sid, "assigned": False, "reason": "user_approved",
                "kept_channel": approved_ch,
                "kept_file": line.get("selected_image_file", ""),
            })
            continue

        # Build the merged candidate list across all channels, score-sorted desc.
        shot_entry = shots_map.get(str(sid), {})
        merged: list[tuple[float, str, dict]] = []
        for ch in channels:
            for c in shot_entry.get(ch, []):
                merged.append((float(c.get("score", 0)), ch, c))
        merged.sort(key=lambda x: x[0], reverse=True)

        pick = None
        for score, ch, cand in merged:
            if score < score_floor:
                # Sorted descending → all remaining are below floor too
                break
            if cand["id"] in used_global:
                continue
            pick = (ch, cand)
            break

        if pick is None:
            # Either no candidate above floor, or all above-floor IDs already used
            if merged and merged[0][0] < score_floor:
                n_skipped_lowscore += 1
                reason = "low_score"
            else:
                n_skipped_nopool += 1
                reason = "pool_exhausted"
            report["picks"].append({"shot_id": sid, "assigned": False, "reason": reason})
            continue

        ch, cand = pick
        used_global.add(cand["id"])
        n_assigned += 1
        report["picks"].append({
            "shot_id": sid,
            "assigned": True,
            "channel": ch,
            "asset_id": cand["id"],
            "slug": cand["slug"],
            "source": cand["source"],
            "score": round(cand.get("score", 0), 4),
            "clip_score": round(cand.get("clip_score", 0), 4),
            "caption_score": round(cand.get("caption_score", 0), 4),
            "keyword_score": round(cand.get("keyword_score", 0), 4),
            "overwrote": (approved_ch is not None and force),
        })

        if not dry_run:
            # Clear any prior selection on the OTHER channels for this shot
            # (only one selected_image per shot per the viewer rule).
            for other_ch in channels:
                if other_ch != ch and line.get(f"verdict_{other_ch}_image") in (
                    "auto_assigned", "approved"
                ) and force:
                    # Strip auto_assigned ; preserve `approved` history with an
                    # explicit demoted_at stamp for audit
                    if line.get(f"verdict_{other_ch}_image") == "approved":
                        line[f"verdict_{other_ch}_image_demoted_at"] = report["generated_at"]
                    line[f"verdict_{other_ch}_image"] = None
            line["selected_image"] = ch
            line["selected_image_file"] = cand["local_path"]
            line["selected_image_asset_id"] = cand["id"]
            line[f"verdict_{ch}_image"] = "auto_assigned"
            line[f"verdict_{ch}_image_timestamp"] = report["generated_at"]
            line[f"verdict_{ch}_image_source"] = cand["source"]
            line[f"verdict_{ch}_image_asset_id"] = cand["id"]
            line[f"verdict_{ch}_image_score"] = round(cand.get("score", 0), 4)

    report["summary"] = {
        "assigned": n_assigned,
        "skipped_locked": n_skipped_locked,
        "skipped_lowscore": n_skipped_lowscore,
        "skipped_pool_exhausted": n_skipped_nopool,
        "unique_assets_used": len(used_global),
    }

    # Persist (with backup) — unless dry-run
    if not dry_run:
        ts = time.strftime("%Y%m%d_%H%M%S")
        backup = TRACKING_PATH.with_name(f"tracking.json.bak_{ts}_pre_auto_assign")
        shutil.copy2(TRACKING_PATH, backup)
        # T-07 audit 2026-05-18 : `report["channels"]` est list[str] (L123,
        # `channels` paramètre = ["I", "S"]). L'ancien code appelait `.items()`
        # dessus → AttributeError crash APRÈS le tracking.json.write_text donc
        # state corrompu. Le `report["summary"]` agrégé existe déjà (L228).
        tracking.setdefault("_auto_assign_log", []).append({
            "episode": episode,
            "ts": report["generated_at"],
            "channels": channels,
            "score_floor": score_floor,
            "summary": report.get("summary", {}),
        })
        TRACKING_PATH.write_text(json.dumps(tracking, indent=2, ensure_ascii=False))
        print(f"✓ Wrote {TRACKING_PATH} (backup at {backup.name})")
    else:
        print("DRY-RUN — no writes")

    return report


def _print_summary(report: dict, verbose: bool = False) -> None:
    summary = report["summary"]
    print(f"\n=== {report['episode']} — {report['n_shots']} shots "
          f"(channels {','.join(report['channels'])}, force={report['force']}) ===")
    print(f"  assigned          : {summary['assigned']:3d}")
    print(f"  skipped (user-approved): {summary['skipped_locked']:3d}")
    print(f"  skipped (low score)    : {summary['skipped_lowscore']:3d}")
    print(f"  skipped (pool exhausted): {summary['skipped_pool_exhausted']:3d}")
    print(f"  unique assets used : {summary['unique_assets_used']:3d}  "
          f"(= no-dup count)")

    picks_ok = [p for p in report["picks"] if p["assigned"]]
    if not picks_ok:
        return
    print(f"\n  first 5 picks (best retention) :")
    for p in picks_ok[:5]:
        print(f"    shot {p['shot_id']:3d} [ch={p['channel']}] [{p['score']:.3f}] "
              f"clip={p['clip_score']:.2f} cap={p['caption_score']:.2f} "
              f"kw={p['keyword_score']:.2f}  {p['slug'][:60]}")
    if len(picks_ok) > 5:
        print(f"\n  last 3 picks (lowest score, expect Klein fallback compensation) :")
        for p in picks_ok[-3:]:
            print(f"    shot {p['shot_id']:3d} [ch={p['channel']}] [{p['score']:.3f}] "
                  f"{p['slug'][:60]}")
    if verbose:
        print(f"\n  FULL PICKS :")
        for p in report["picks"]:
            if p["assigned"]:
                print(f"    shot {p['shot_id']:3d} [ch={p['channel']}] [{p['score']:.3f}] {p['slug']}")
            else:
                print(f"    shot {p['shot_id']:3d} SKIP ({p.get('reason')})")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--episode", required=True,
                   help="Episode slug (e.g. v09_intelligence) or 'all'")
    p.add_argument("--channels", default="I,S",
                   help="Channels to auto-assign (default 'I,S' — joint pool, no dup across)")
    p.add_argument("--score-floor", type=float, default=0.0,
                   help="Skip pick when no candidate scores ≥ floor (lets Klein fallback take over)")
    p.add_argument("--dry-run", action="store_true",
                   help="Print plan without writing tracking.json")
    p.add_argument("--force", action="store_true",
                   help="Overwrite even user-approved selections (use when current picks "
                        "were made WITHOUT the no-dup constraint, e.g. legacy v09 with "
                        "55 duplicates).")
    p.add_argument("--verbose", action="store_true",
                   help="Print every pick (not just first 5 + last 3)")
    args = p.parse_args()

    channels = [c.strip() for c in args.channels.split(",") if c.strip()]

    if args.episode == "all":
        episodes = [d.name for d in (PROJECT / "segments").iterdir()
                    if d.is_dir() and (d / "stock_matches.json").exists()]
        episodes = sorted(episodes)
    else:
        episodes = [args.episode]

    for ep in episodes:
        try:
            report = auto_assign(ep, channels, args.score_floor, args.dry_run, args.force)
            _print_summary(report, verbose=args.verbose)
        except FileNotFoundError as e:
            print(f"✗ {ep}: {e}", file=sys.stderr)


if __name__ == "__main__":
    main()

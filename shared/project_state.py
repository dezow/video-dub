"""
shared/project_state.py
───────────────────────
Global project state — aggregates ALL projects into a single view.

Hard-coded state engine: scans projects/, tracking.json, asset_registry.json
and produces a structured status report.

Usage:
    from shared.project_state import get_global_state, print_global_state

    state = get_global_state()
    print_global_state()
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"


def _load_config(project_dir: Path) -> dict:
    config_path = project_dir / "config.json"
    if config_path.exists():
        return json.loads(config_path.read_text(encoding="utf-8"))
    return {}


def _load_tracking(project_dir: Path) -> dict:
    tracking_path = project_dir / "tracking.json"
    if tracking_path.exists():
        return json.loads(tracking_path.read_text(encoding="utf-8"))
    return {"episodes": {}, "voices": {}}


def _load_registry_stats(project_dir: Path) -> dict:
    registry_path = project_dir / "asset_registry.json"
    if not registry_path.exists():
        return {"total_assets": 0, "by_type": {}, "total_size_mb": 0}
    data = json.loads(registry_path.read_text(encoding="utf-8"))
    assets = data.get("assets", [])
    types = {}
    for a in assets:
        t = a.get("asset_type", "unknown")
        types[t] = types.get(t, 0) + 1
    return {
        "total_assets": len(assets),
        "by_type": types,
        "total_size_mb": round(sum(a.get("file_size", 0) for a in assets) / 1e6, 1),
    }


def _count_segments(project_dir: Path, episode: str) -> dict:
    """Count existing segment files for an episode."""
    seg_dir = project_dir / "segments" / episode
    if not seg_dir.exists():
        # Try common variants
        for suffix in ["_presentation", "_presentation_hd"]:
            alt = project_dir / "segments" / f"{episode}{suffix}"
            if alt.exists():
                seg_dir = alt
                break
    if not seg_dir.exists():
        return {"images": 0, "audio": 0, "video": 0}

    images = len(list(seg_dir.glob("scene_*.png"))) + len(list(seg_dir.glob("speaker_*.png")))
    audio = len(
        [
            f
            for f in seg_dir.glob("[0-9][0-9][0-9]_*.wav")
            if "padded" not in f.name and "voice_ref" not in f.name
        ]
    )
    video = len(list(seg_dir.glob("*_ltx*.mp4")))
    return {"images": images, "audio": audio, "video": video}


def _get_completion(tracking: dict, episode: str) -> dict:
    """Calculate completion stats for an episode."""
    ep = tracking.get("episodes", {}).get(episode, {})
    lines = ep.get("lines", {})
    total = len(lines)
    approved = 0
    for line_data in lines.values():
        if any(v == "approved" for k, v in line_data.items() if k.startswith("verdict_")):
            approved += 1
    pct = round(approved / total * 100, 1) if total > 0 else 0
    return {"total_lines": total, "approved": approved, "pct": pct}


def _get_pending_fixes(tracking: dict, episode: str = "") -> list:
    """Get pending fixes from tracking."""
    fixes = []
    episodes = tracking.get("episodes", {})
    if episode:
        episodes = {episode: episodes[episode]} if episode in episodes else {}

    for ep_id, ep_data in episodes.items():
        for line_key, line_data in ep_data.get("lines", {}).items():
            for key, value in line_data.items():
                if key.endswith("_fix_status") and value == "pending":
                    base = key.replace("_fix_status", "")
                    parts = base.split("_")
                    if len(parts) >= 3:
                        fixes.append(
                            {
                                "episode": ep_id,
                                "line": int(line_key),
                                "variant": parts[1],
                                "asset_type": "_".join(parts[2:]),
                                "notes": line_data.get(f"{base}_notes", ""),
                                "fix_action": line_data.get(f"{base}_fix_action", ""),
                            }
                        )
    return sorted(fixes, key=lambda f: (f["episode"], f["line"]))


def _count_locked_voices(tracking: dict) -> int:
    return sum(1 for v in tracking.get("voices", {}).values() if v.get("status") == "locked")


def _scan_output(project_dir: Path) -> list:
    """List final output files."""
    output_dir = project_dir / "output"
    if not output_dir.exists():
        return []
    return sorted(
        [
            {"name": f.name, "size_mb": round(f.stat().st_size / 1e6, 1)}
            for f in output_dir.glob("*.mp4")
        ],
        key=lambda x: x["name"],
    )


def get_global_state() -> dict:
    """Scan all projects and return complete state.

    Returns: {project_id: {title, episodes: {ep_id: {...}}, asset_stats, voices_locked, outputs}}
    """
    state = {}
    for pdir in sorted(PROJECTS_DIR.iterdir()):
        if not pdir.is_dir() or not (pdir / "config.json").exists():
            continue

        project_id = pdir.name
        config = _load_config(pdir)
        tracking = _load_tracking(pdir)
        registry_stats = _load_registry_stats(pdir)

        episodes = {}
        for ep_id, ep_data in tracking.get("episodes", {}).items():
            completion = _get_completion(tracking, ep_id)
            pending = _get_pending_fixes(tracking, ep_id)
            segments = _count_segments(pdir, ep_id)
            episodes[ep_id] = {
                "title": ep_data.get("title", ""),
                "status": ep_data.get("global_status", "unknown"),
                "completion": completion,
                "segments": segments,
                "pending_fixes": len(pending),
                "fixes": pending,
            }

        # Also check for scripts without tracking entries
        scripts_dir = pdir / "scripts"
        if scripts_dir.exists():
            for sf in scripts_dir.glob("script_*.json"):
                ep_name = sf.stem.replace("script_", "")
                if ep_name not in episodes and "option" not in ep_name:
                    segments = _count_segments(pdir, ep_name)
                    episodes[ep_name] = {
                        "title": "",
                        "status": "untracked",
                        "completion": {"total_lines": 0, "approved": 0, "pct": 0},
                        "segments": segments,
                        "pending_fixes": 0,
                        "fixes": [],
                    }

        state[project_id] = {
            "title": config.get("title", project_id),
            "episodes": episodes,
            "asset_stats": registry_stats,
            "voices_locked": _count_locked_voices(tracking),
            "outputs": _scan_output(pdir),
        }

    return state


def print_global_state():
    """Print a human-readable summary of all projects."""
    state = get_global_state()

    if not state:
        print("No projects found.")
        return

    total_assets = 0
    total_size = 0

    for pid, pdata in state.items():
        print(f"\n{'=' * 60}")
        print(f"  {pdata['title']} ({pid})")
        print(
            f"  Assets: {pdata['asset_stats']['total_assets']} "
            f"({pdata['asset_stats']['total_size_mb']} MB) "
            f"| Voices locked: {pdata['voices_locked']}"
        )
        total_assets += pdata["asset_stats"]["total_assets"]
        total_size += pdata["asset_stats"]["total_size_mb"]

        for eid, edata in sorted(pdata["episodes"].items()):
            c = edata["completion"]
            seg = edata["segments"]
            status_icon = {
                "in_progress": "~",
                "completed": "+",
                "untracked": "?",
                "unknown": "?",
            }.get(edata["status"], "?")
            fixes = f" | {edata['pending_fixes']} fixes" if edata["pending_fixes"] else ""
            print(
                f"  [{status_icon}] {eid}: {c['pct']}% "
                f"({c['approved']}/{c['total_lines']} approved) "
                f"| img:{seg['images']} aud:{seg['audio']} vid:{seg['video']}"
                f"{fixes}"
            )
            for fix in edata.get("fixes", []):
                print(
                    f"      -> L{fix['line']} {fix['variant']}/{fix['asset_type']}: "
                    f"{fix['notes'][:55]}"
                )

        if pdata["outputs"]:
            print(
                f"  Outputs: {len(pdata['outputs'])} files "
                f"({sum(o['size_mb'] for o in pdata['outputs']):.0f} MB)"
            )

    print(f"\n{'=' * 60}")
    print(f"  TOTAL: {total_assets} assets, {total_size:.0f} MB")


if __name__ == "__main__":
    print_global_state()

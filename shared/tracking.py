"""
shared/tracking.py
──────────────────
Project tracking: voices, images, videos, selections, verdicts, completion %.

Each project has a `tracking.json` that stores:
- Voice configurations (model, instruct, seed, status)
- Per-scene asset status (image A/B/C, TTS, video A/B/C)
- User verdicts (approved/rejected per variant)
- Global completion percentage

Usage:
    from shared.tracking import load_tracking, save_tracking, update_verdict, get_completion

    tracking = load_tracking("fraise_vs_avocat")
    update_verdict(tracking, "s01e01", line=0, variant="A", verdict="approved")
    save_tracking("fraise_vs_avocat", tracking)
    pct = get_completion(tracking, "s01e01")
"""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"


def _tracking_path(project_id: str) -> Path:
    return PROJECTS_DIR / project_id / "tracking.json"


def load_tracking(project_id: str) -> dict:
    """Load or create tracking.json for a project."""
    path = _tracking_path(project_id)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "project_id": project_id,
        "last_updated": datetime.now().isoformat(),
        "voices": {},
        "episodes": {},
    }


def save_tracking(project_id: str, tracking: dict):
    """Save tracking.json."""
    tracking["last_updated"] = datetime.now().isoformat()
    path = _tracking_path(project_id)
    path.write_text(json.dumps(tracking, indent=2, ensure_ascii=False), encoding="utf-8")


def ensure_episode(tracking: dict, episode: str, title: str = "") -> dict:
    """Ensure an episode entry exists in tracking."""
    if episode not in tracking.get("episodes", {}):
        if "episodes" not in tracking:
            tracking["episodes"] = {}
        tracking["episodes"][episode] = {
            "title": title,
            "lines": {},
            "global_status": "in_progress",
        }
    return tracking["episodes"][episode]


def update_verdict(
    tracking: dict,
    episode: str,
    line: int,
    variant: str,
    verdict: str,
    asset_type: str = "image",
) -> dict:
    """Update user verdict for a specific line+variant+asset_type.

    verdict: "approved" | "rejected" | null (to clear)
    asset_type: "image" | "video"
    """
    ep = ensure_episode(tracking, episode)
    line_key = str(line)
    if line_key not in ep["lines"]:
        ep["lines"][line_key] = {}

    line_data = ep["lines"][line_key]
    verdict_key = f"verdict_{variant}_{asset_type}"

    # Clear other approvals for this line+asset_type if approving (only 1 approved per type)
    if verdict == "approved":
        for key in list(line_data.keys()):
            if key.endswith(f"_{asset_type}") and key.startswith("verdict_") and line_data[key] == "approved":
                line_data[key] = None

    if verdict:
        line_data[verdict_key] = verdict
    else:
        line_data.pop(verdict_key, None)

    # Update selection based on verdict
    if verdict == "approved":
        line_data[f"selected_{asset_type}"] = variant

    return tracking


def get_verdict(tracking: dict, episode: str, line: int, variant: str,
                asset_type: str = "image") -> str:
    """Get verdict for a specific line+variant+asset_type. Returns "approved", "rejected", or ""."""
    ep = tracking.get("episodes", {}).get(episode, {})
    line_data = ep.get("lines", {}).get(str(line), {})
    return line_data.get(f"verdict_{variant}_{asset_type}", "") or ""


def get_selected_variant(tracking: dict, episode: str, line: int,
                         asset_type: str = "image") -> str:
    """Get selected variant for a line. Returns "A", "B", "C", or ""."""
    ep = tracking.get("episodes", {}).get(episode, {})
    line_data = ep.get("lines", {}).get(str(line), {})
    return line_data.get(f"selected_{asset_type}", "")


def get_completion(tracking: dict, episode: str) -> dict:
    """Calculate completion stats for an episode.

    Returns: {"total_lines": N, "approved": N, "rejected": N, "pending": N, "pct": float}
    """
    ep = tracking.get("episodes", {}).get(episode, {})
    lines = ep.get("lines", {})

    total = len(lines) if lines else 0
    approved = 0
    rejected_all = 0

    for line_key, line_data in lines.items():
        has_approved = any(
            v == "approved" for k, v in line_data.items() if k.startswith("verdict_")
        )
        all_rejected = all(
            v == "rejected" for k, v in line_data.items()
            if k.startswith("verdict_") and v
        ) and any(k.startswith("verdict_") for k in line_data)

        if has_approved:
            approved += 1
        elif all_rejected:
            rejected_all += 1

    pending = total - approved - rejected_all
    pct = round(approved / total * 100, 1) if total > 0 else 0

    return {
        "total_lines": total,
        "approved": approved,
        "rejected_all": rejected_all,
        "pending": pending,
        "pct": pct,
    }

"""
shared/tracking.py
──────────────────
Project tracking: voices, images, videos, selections, verdicts, completion %.

Each project has a `tracking.json` that stores:
- Voice configurations (model, instruct, seed, status)
- Per-scene asset status (image A/B/C, TTS, video A/B/C)
- User verdicts (approved/rejected per variant) with timestamps and notes
- Fix queue: rejected assets with notes and fix actions
- Global completion percentage

Usage:
    from shared.tracking import (
        load_tracking, save_tracking, update_verdict, get_completion,
        reject_with_notes, get_pending_fixes, mark_fix_done,
    )

    tracking = load_tracking("fraise_vs_avocat")
    update_verdict(tracking, "s01e01", line=0, variant="A", verdict="approved")

    # Reject with feedback
    reject_with_notes(tracking, "s01e01", line=3, variant="A", asset_type="image",
        notes="Luna pas au premier plan", fix_action="Nouveau prompt: Luna IN THE FOREGROUND")

    # Query pending fixes
    fixes = get_pending_fixes(tracking, "s01e01")

    save_tracking("fraise_vs_avocat", tracking)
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

    INDEXING CONVENTION (critical):
      - `line` param is 0-INDEXED (JS/API contract). It's computed as
        `parseInt(panel.dataset.shot) - 1` in the viewer's JS.
      - Disk files use 1-INDEXED naming: `line_001_speaker_*.png`
        corresponds to scene 1 in the script (== displayed shot 1
        == tracking line ID "0").
      - Translation rule:
          tracking_line_id N  ↔  displayed_shot (N+1)  ↔  disk line_{N+1:03d}
      - A convenience field `displayed_shot` (1-indexed) is added to each
        line_data entry so tracking.json is self-explanatory when read
        by humans or tools (avoids the off-by-one trap).

    verdict: "approved" | "rejected" | null (to clear)
    asset_type: "image" | "video"
    """
    ep = ensure_episode(tracking, episode)
    line_key = str(line)
    if line_key not in ep["lines"]:
        ep["lines"][line_key] = {}

    line_data = ep["lines"][line_key]
    verdict_key = f"verdict_{variant}_{asset_type}"

    # Always set the displayed_shot convenience field (1-indexed)
    line_data["displayed_shot"] = line + 1

    # Clear other approvals/passables for this line+asset_type if selecting (only 1 selected per type)
    if verdict in ("approved", "passable"):
        for key in list(line_data.keys()):
            if (
                key.endswith(f"_{asset_type}")
                and key.startswith("verdict_")
                and line_data[key] in ("approved", "passable")
            ):
                line_data[key] = None

    if verdict:
        line_data[verdict_key] = verdict
        line_data[f"{verdict_key}_timestamp"] = datetime.now().isoformat()
    else:
        line_data.pop(verdict_key, None)
        line_data.pop(f"{verdict_key}_timestamp", None)

    # Update selection based on verdict (approved or passable both select the variant)
    if verdict in ("approved", "passable"):
        line_data[f"selected_{asset_type}"] = variant

    return tracking


def get_verdict(
    tracking: dict, episode: str, line: int, variant: str, asset_type: str = "image"
) -> str:
    """Get verdict for a specific line+variant+asset_type. Returns "approved", "rejected", or ""."""
    ep = tracking.get("episodes", {}).get(episode, {})
    line_data = ep.get("lines", {}).get(str(line), {})
    return line_data.get(f"verdict_{variant}_{asset_type}", "") or ""


def get_selected_variant(tracking: dict, episode: str, line: int, asset_type: str = "image") -> str:
    """Get selected variant for a line. Returns "A", "B", "C", or ""."""
    ep = tracking.get("episodes", {}).get(episode, {})
    line_data = ep.get("lines", {}).get(str(line), {})
    return line_data.get(f"selected_{asset_type}", "")


def get_completion(tracking: dict, episode: str) -> dict:
    """Calculate completion stats for an episode.

    Returns dict with keys :
      - total_lines : total lines in episode
      - approved    : lines with at least one verdict_X == "approved"
      - passable    : lines with no "approved" but at least one "passable"
      - selected    : approved + passable (user has picked SOMETHING)
      - rejected_all: lines where every set verdict_X is "rejected" (need regen)
      - pending     : remaining (unreviewed)
      - pct         : 100 * selected / total_lines

    Note : verdict_*_timestamp keys are excluded from the verdict scan
    (they end in _timestamp, but their values are ISO strings that would
    fail value matches anyway — explicit suffix filter for clarity).
    Empty line_data (no verdicts at all) → counted as "pending".
    """
    ep = tracking.get("episodes", {}).get(episode, {})
    lines = ep.get("lines", {})

    total = len(lines) if lines else 0
    approved = 0
    passable = 0
    rejected_all = 0

    def _is_verdict_key(k: str) -> bool:
        # Verdict keys look like 'verdict_F_image' / 'verdict_F_video'.
        # We exclude 'verdict_F_image_timestamp' / 'verdict_F_image_file'
        # (metadata, not verdict values).
        if not k.startswith("verdict_"):
            return False
        return k.endswith("_image") or k.endswith("_video")

    for line_key, line_data in lines.items():
        verdict_values = [v for k, v in line_data.items()
                          if _is_verdict_key(k) and v]
        if not verdict_values:
            continue  # pending (no verdicts at all)
        if "approved" in verdict_values:
            approved += 1
        elif "passable" in verdict_values:
            passable += 1
        elif all(v == "rejected" for v in verdict_values):
            rejected_all += 1
        # else : mix of unknown verdict strings → treat as pending

    selected = approved + passable
    pending = total - selected - rejected_all
    pct = round(selected / total * 100, 1) if total > 0 else 0

    return {
        "total_lines": total,
        "approved": approved,
        "passable": passable,
        "selected": selected,
        "rejected_all": rejected_all,
        "pending": pending,
        "pct": pct,
    }


def reject_with_notes(
    tracking: dict,
    episode: str,
    line: int,
    variant: str,
    asset_type: str = "image",
    notes: str = "",
    fix_action: str = "",
) -> dict:
    """Reject an asset variant with notes explaining why and what fix is needed.

    notes: user feedback (e.g. "Luna pas au premier plan")
    fix_action: what to do (e.g. "Nouveau prompt: Luna IN THE FOREGROUND")
    """
    update_verdict(tracking, episode, line, variant, "rejected", asset_type)

    ep = tracking["episodes"][episode]
    line_data = ep["lines"][str(line)]
    verdict_key = f"verdict_{variant}_{asset_type}"
    line_data[f"{verdict_key}_notes"] = notes
    if fix_action:
        line_data[f"{verdict_key}_fix_action"] = fix_action
        line_data[f"{verdict_key}_fix_status"] = "pending"

    return tracking


def get_pending_fixes(tracking: dict, episode: str = "") -> list:
    """Get all pending fixes across episodes (or for a specific episode).

    Returns list of dicts: {episode, line, variant, asset_type, notes, fix_action}
    """
    fixes = []
    episodes = tracking.get("episodes", {})
    if episode:
        episodes = {episode: episodes[episode]} if episode in episodes else {}

    for ep_id, ep_data in episodes.items():
        for line_key, line_data in ep_data.get("lines", {}).items():
            for key, value in line_data.items():
                if key.endswith("_fix_status") and value == "pending":
                    # Parse key: verdict_{variant}_{asset_type}_fix_status
                    base = key.replace("_fix_status", "")  # verdict_A_image
                    parts = base.split("_")  # ["verdict", "A", "image"]
                    if len(parts) >= 3:
                        variant = parts[1]
                        asset_type = "_".join(parts[2:])
                        fixes.append(
                            {
                                "episode": ep_id,
                                "line": int(line_key),
                                "variant": variant,
                                "asset_type": asset_type,
                                "notes": line_data.get(f"{base}_notes", ""),
                                "fix_action": line_data.get(f"{base}_fix_action", ""),
                            }
                        )

    return sorted(fixes, key=lambda f: (f["episode"], f["line"]))


def get_line_data(tracking: dict, episode: str, line: int) -> dict:
    """Get the full line data dict for a line."""
    ep = tracking.get("episodes", {}).get(episode, {})
    return ep.get("lines", {}).get(str(line), {})


def mark_fix_done(
    tracking: dict,
    episode: str,
    line: int,
    variant: str,
    asset_type: str = "image",
) -> dict:
    """Mark a pending fix as done."""
    ep = tracking.get("episodes", {}).get(episode, {})
    line_data = ep.get("lines", {}).get(str(line), {})
    fix_key = f"verdict_{variant}_{asset_type}_fix_status"
    if fix_key in line_data:
        line_data[fix_key] = "done"
        line_data[f"verdict_{variant}_{asset_type}_fix_done_at"] = datetime.now().isoformat()
    return tracking

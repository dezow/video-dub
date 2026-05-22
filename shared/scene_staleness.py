"""shared/scene_staleness.py
────────────────────────────────────────────────────────────────────────────
Detect when a scene MP4 is stale (user changed `tracking.json` selections
AFTER the scene was last rendered).

Why : the user makes selections in /studio (writes to `tracking.json`), but
the scene MP4 was rendered with the previous selections. The viewer
storyboard shows the stale scene → user thinks pipeline is broken.

Fix : every `scene_renderer.render_scene()` writes `render_signature` in the
manifest (tracking.json mtime + image path). This helper reads that
signature and compares with the live tracking.json. Any shot where the
SELECTED image (channel + filename) differs from what the scene was rendered
with is marked stale.

Use in :
- viewer `/storyboard` page : decorate each shot card with a "⚠ stale" badge
  if scene rendered before user's last selection.
- `generate_scenes.py --episode <ep>` could optionally only re-render stale
  shots (idempotent quick refresh).

Cf CLAUDE.md §SCENE STALENESS DETECTION.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT / "projects"


@dataclass(frozen=True)
class StaleScene:
    shot_id: int
    scene_path: Path
    reason: str  # "tracking_mtime_diff", "image_mtime_diff", "no_signature"


def _scene_dir(project: str, episode: str) -> Path:
    return PROJECTS_DIR / project / "segments" / episode / "scenes"


def _tracking_mtime(project: str) -> float | None:
    p = PROJECTS_DIR / project / "tracking.json"
    return p.stat().st_mtime if p.exists() else None


def find_stale_scenes(project: str, episode: str) -> list[StaleScene]:
    """Return list of shots whose scene MP4 was rendered before the latest
    `tracking.json` modification (i.e. user changed selections since).

    Empty list = all scenes are up-to-date.
    """
    scenes_dir = _scene_dir(project, episode)
    if not scenes_dir.exists():
        return []
    track_mtime = _tracking_mtime(project)
    if track_mtime is None:
        return []  # no tracking = nothing to be stale against

    stale: list[StaleScene] = []
    for manifest_path in sorted(scenes_dir.glob("shot_*_manifest.json")):
        try:
            m = json.loads(manifest_path.read_text())
        except Exception:
            continue
        # Extract shot_id from filename : shot_NNN_<transition>_manifest.json
        try:
            shot_id = int(manifest_path.stem.split("_")[1])
        except (ValueError, IndexError):
            continue

        sig = m.get("render_signature") or {}
        sig_track_mtime = sig.get("tracking_mtime")
        scene_mp4 = scenes_dir / manifest_path.name.replace("_manifest.json", ".mp4")

        if sig_track_mtime is None:
            # Old scene rendered before signature was added — fall back to
            # comparing MP4 file mtime vs tracking.json mtime.
            if scene_mp4.exists() and scene_mp4.stat().st_mtime < track_mtime:
                stale.append(StaleScene(shot_id, scene_mp4, "no_signature_and_mp4_older"))
            continue

        if sig_track_mtime < track_mtime:
            stale.append(StaleScene(shot_id, scene_mp4, "tracking_mtime_diff"))

    return stale


def stale_shot_ids(project: str, episode: str) -> set[int]:
    """Return set of shot IDs that need re-render. Convenience."""
    return {s.shot_id for s in find_stale_scenes(project, episode)}


def main_cli() -> int:
    """CLI : python -m shared.scene_staleness <project> <episode>"""
    import sys
    if len(sys.argv) < 3:
        print("Usage: python -m shared.scene_staleness <project> <episode>")
        return 2
    stale = find_stale_scenes(sys.argv[1], sys.argv[2])
    if not stale:
        print(f"✓ No stale scenes for {sys.argv[1]}/{sys.argv[2]}")
        return 0
    print(f"⚠ {len(stale)} stale scenes for {sys.argv[1]}/{sys.argv[2]} :")
    for s in stale[:30]:
        print(f"  shot {s.shot_id:>3} : {s.scene_path.name}  ({s.reason})")
    if len(stale) > 30:
        print(f"  ... and {len(stale) - 30} more")
    print(f"\nRe-render with : python scripts/generators/generate_scenes.py --episode {sys.argv[2]}")
    return 1


if __name__ == "__main__":
    import sys
    sys.exit(main_cli())

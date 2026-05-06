"""
shared/script_schema.py
───────────────────────
Normalizes all script formats into a flat list of Shot dataclasses.

Supported formats:
  - scenes[].lines[] (bebe_animaux, fraise_vs_avocat)
  - lines[] (flat, legacy)
  - segments[] (linkedin)
  - shots[] (microlearning)

Usage:
    from shared.script_schema import Shot, normalize_script
    shots = normalize_script(script_dict)
"""

from dataclasses import dataclass


@dataclass
class Shot:
    """A single narration unit — the atomic element of any video."""

    id: int
    text: str
    speaker: str = ""
    section: str = ""
    image_prompt: str = ""
    duration_est: float = 0
    scene_id: int = 0
    scene_desc: str = ""


def normalize_script(script: dict) -> list[Shot]:
    """Convert any script format to a flat list of Shot objects.

    Detection order:
    1. shots[] — microlearning (already flat, 1:1 mapping)
    2. scenes[].lines[] — episode-based (flatten scenes)
    3. segments[] — linkedin (text blocks, may have per-segment images)
    4. lines[] — legacy flat format
    """
    if script.get("shots"):
        return [
            Shot(
                id=s.get("id", i + 1),
                text=s.get("text", ""),
                speaker=s.get("speaker", "narrator"),
                section=s.get("section", ""),
                image_prompt=s.get("image_prompt", ""),
                duration_est=s.get("duration_est", 0),
                scene_id=s.get("id", i + 1),
                scene_desc=s.get("section", ""),
            )
            for i, s in enumerate(script["shots"])
        ]

    if script.get("scenes"):
        shots = []
        idx = 0
        for sc in script["scenes"]:
            for ln in sc.get("lines", []):
                idx += 1
                shots.append(
                    Shot(
                        id=idx,
                        text=ln.get("text", ""),
                        speaker=ln.get("speaker", ""),
                        section=f"scene_{sc.get('scene_id', 0)}",
                        image_prompt=sc.get("image_prompt", ""),
                        duration_est=ln.get("duration_est", 0),
                        scene_id=sc.get("scene_id", 0),
                        scene_desc=sc.get("description", ""),
                    )
                )
        return shots

    if script.get("segments"):
        return [
            Shot(
                id=i + 1,
                text=seg.get("text", ""),
                speaker=script.get("author", ""),
                section="segment",
                image_prompt="",
                duration_est=seg.get("est_duration", seg.get("duration", 0)),
                scene_id=i + 1,
                scene_desc=seg.get("emotion", ""),
            )
            for i, seg in enumerate(script["segments"])
        ]

    if script.get("lines"):
        return [
            Shot(
                id=i + 1,
                text=ln.get("text", ""),
                speaker=ln.get("speaker", ""),
                section="",
                image_prompt=ln.get("image_prompt", ""),
                duration_est=ln.get("duration_est", 0),
            )
            for i, ln in enumerate(script["lines"])
        ]

    return []


def detect_format(script: dict) -> str:
    """Return the format name of a script dict."""
    if script.get("shots"):
        return "shots"
    if script.get("scenes"):
        return "scenes"
    if script.get("segments"):
        return "segments"
    if script.get("lines"):
        return "lines"
    return "unknown"

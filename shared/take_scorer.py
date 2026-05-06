"""
shared/take_scorer.py
─────────────────────
Automatic quality scoring for video take variants (A/B/C).

Scores each variant on multiple criteria to help select the best take per scene.
Used by the storyboard viewer to display scores and by generate_project.py
for auto-selection.

Usage:
    from shared.take_scorer import score_take, score_all_takes

    # Score a single take
    score = score_take(video_path, expected_duration=8.5)
    # Returns: {"duration_match": 0.95, "file_size": 0.8, "motion": 0.7, "total": 0.82}

    # Score all A/B/C variants for a scene
    scores = score_all_takes(scene_dir, line_index=0, speaker="luna", expected_duration=8.5)
"""

import subprocess
from pathlib import Path


def _get_duration(video_path: Path) -> float:
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(video_path),
        ],
        capture_output=True,
        text=True,
    )
    return float(probe.stdout.strip()) if probe.returncode == 0 else 0


def _get_file_size_mb(path: Path) -> float:
    return path.stat().st_size / 1e6 if path.exists() else 0


def score_take(
    video_path: Path,
    expected_duration: float = 0,
) -> dict:
    """Score a single video take on multiple quality criteria.

    Returns dict with scores 0.0-1.0 for each criterion + total.
    """
    if not video_path.exists():
        return {"duration_match": 0, "file_size": 0, "total": 0, "exists": False}

    duration = _get_duration(video_path)
    size_mb = _get_file_size_mb(video_path)

    # Criterion 1: Duration match (how close to expected)
    if expected_duration > 0 and duration > 0:
        ratio = min(duration, expected_duration) / max(duration, expected_duration)
        duration_score = ratio  # 1.0 = perfect match
    else:
        duration_score = 0.5  # unknown

    # Criterion 2: File size (larger = more visual content/motion)
    # Normalize: assume good takes are 0.5-2.0 MB per second
    if duration > 0:
        mb_per_sec = size_mb / duration
        # 0.1 MB/s = static, 0.5 MB/s = good motion, 1.0+ = lots of detail
        size_score = min(1.0, mb_per_sec / 0.5)
    else:
        size_score = 0

    # Total (weighted average)
    total = duration_score * 0.6 + size_score * 0.4

    return {
        "duration_match": round(duration_score, 2),
        "file_size": round(size_score, 2),
        "total": round(total, 2),
        "duration_s": round(duration, 1),
        "size_mb": round(size_mb, 1),
        "exists": True,
    }


def score_all_takes(
    base_dir: Path,
    optionB_dir: Path = None,
    optionC_dir: Path = None,
    line_index: int = 0,
    speaker: str = "",
    expected_duration: float = 0,
) -> dict:
    """Score A/B/C variants for a specific line.

    Returns: {"A": {scores}, "B": {scores}, "C": {scores}, "best": "A"|"B"|"C"}
    """
    results = {}

    # Option A: look in base_dir
    for suffix in ["_ltx_hd.mp4", "_ltx.mp4", ".mp4"]:
        a_path = base_dir / f"{line_index:03d}_{speaker}{suffix}"
        if a_path.exists():
            results["A"] = score_take(a_path, expected_duration)
            break
    if "A" not in results:
        results["A"] = {"total": 0, "exists": False}

    # Option B: look in optionB dir (scene index = line_index + 1)
    if optionB_dir and optionB_dir.exists():
        for suffix in ["_ltx_hd.mp4", "_ltx.mp4", ".mp4"]:
            b_path = optionB_dir / f"{line_index:03d}_{speaker}{suffix}"
            if b_path.exists():
                results["B"] = score_take(b_path, expected_duration)
                break
    if "B" not in results:
        results["B"] = {"total": 0, "exists": False}

    # Option C
    if optionC_dir and optionC_dir.exists():
        for suffix in ["_ltx_hd.mp4", "_ltx.mp4", ".mp4"]:
            c_path = optionC_dir / f"{line_index:03d}_{speaker}{suffix}"
            if c_path.exists():
                results["C"] = score_take(c_path, expected_duration)
                break
    if "C" not in results:
        results["C"] = {"total": 0, "exists": False}

    # Determine best
    best = max(results, key=lambda k: results[k].get("total", 0))
    results["best"] = best

    return results

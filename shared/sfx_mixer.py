"""
shared/sfx_mixer.py
───────────────────
Sound effect placement and mixing for video episodes.

Auto-detects moments for SFX (scene changes, punchlines, exclamations)
and mixes them into the video audio track.

Usage:
    from shared.sfx_mixer import detect_sfx_moments, mix_sfx

    # Detect where to place SFX from a script
    moments = detect_sfx_moments(script_data)
    # Returns: [{"time": 12.5, "type": "transition", "sfx": "whoosh"}, ...]

    # Mix SFX into a video
    mix_sfx(video, moments, output)
"""

import random
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SFX_DIR = ROOT / "workspace" / "sfx"

# SFX categories and their triggers
SFX_CATEGORIES = {
    "transition": ["whoosh", "swipe", "slide"],
    "reaction": ["ding", "pop", "sparkle"],
    "dramatic": ["tension", "reveal", "impact"],
    "ambient": ["crowd", "studio"],
}


def list_available_sfx(category: str = "") -> list:
    """List available SFX files, optionally by category."""
    sfx = []
    if category:
        cat_dir = SFX_DIR / category
        if cat_dir.exists():
            sfx = sorted(cat_dir.glob("*.mp3")) + sorted(cat_dir.glob("*.wav"))
    else:
        for cat in SFX_CATEGORIES:
            cat_dir = SFX_DIR / cat
            if cat_dir.exists():
                sfx += sorted(cat_dir.glob("*.mp3")) + sorted(cat_dir.glob("*.wav"))
    return sfx


def detect_sfx_moments(
    script: dict,
    segment_durations: list = None,
) -> list:
    """Detect moments where SFX should be placed based on script content.

    script: script JSON with "scenes" key
    segment_durations: list of (start_s, end_s) per line

    Returns list of {"time": float, "type": str, "category": str}
    """
    moments = []
    scenes = script.get("scenes", [])
    cumulative_time = 0

    for sc_idx, sc in enumerate(scenes):
        lines = sc.get("lines", [])

        # Scene change → transition SFX
        if sc_idx > 0:
            moments.append(
                {
                    "time": cumulative_time,
                    "type": "scene_change",
                    "category": "transition",
                }
            )

        for ln_idx, ln in enumerate(lines):
            text = ln.get("text", "")
            est_duration = len(text) / 15  # ~15 chars/sec FR

            # Exclamation → reaction SFX
            if "!" in text and "?" not in text:
                moments.append(
                    {
                        "time": cumulative_time + est_duration * 0.8,  # near end of line
                        "type": "exclamation",
                        "category": "reaction",
                    }
                )

            # Question mark → subtle ding
            if "?" in text:
                moments.append(
                    {
                        "time": cumulative_time + est_duration * 0.9,
                        "type": "question",
                        "category": "reaction",
                    }
                )

            cumulative_time += est_duration

    # Deduplicate (min 2s gap between SFX)
    if moments:
        deduped = [moments[0]]
        for m in moments[1:]:
            if m["time"] - deduped[-1]["time"] >= 2.0:
                deduped.append(m)
        moments = deduped

    return moments


def select_sfx(category: str, seed: int = -1) -> Path:
    """Select a random SFX from a category."""
    sfx = list_available_sfx(category)
    if not sfx:
        return None
    if seed >= 0:
        random.seed(seed)
    return random.choice(sfx)


def mix_sfx(
    video_path: Path,
    moments: list,
    output_path: Path,
    sfx_volume: float = 0.3,
) -> Path:
    """Mix sound effects into a video at specified moments.

    moments: list of {"time": float, "category": str}
    """
    if not moments:
        import shutil

        shutil.copy2(str(video_path), str(output_path))
        return output_path

    # Collect SFX files and their timestamps
    sfx_inputs = []
    for m in moments:
        sfx_file = select_sfx(m["category"])
        if sfx_file:
            sfx_inputs.append((m["time"], sfx_file))

    if not sfx_inputs:
        import shutil

        shutil.copy2(str(video_path), str(output_path))
        return output_path

    # Build FFmpeg command with multiple audio inputs + adelay
    cmd = ["ffmpeg", "-y", "-i", str(video_path)]
    for _, sfx_path in sfx_inputs:
        cmd.extend(["-i", str(sfx_path)])

    # Build filter: delay each SFX to its timestamp, mix all together
    filter_parts = []
    mix_inputs = ["[0:a]"]

    for i, (time_s, _) in enumerate(sfx_inputs):
        delay_ms = int(time_s * 1000)
        label = f"[sfx{i}]"
        filter_parts.append(f"[{i + 1}:a]volume={sfx_volume},adelay={delay_ms}|{delay_ms}{label}")
        mix_inputs.append(label)

    # Mix all audio streams
    mix_input_str = "".join(mix_inputs)
    filter_parts.append(
        f"{mix_input_str}amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2[aout]"
    )

    filter_complex = ";".join(filter_parts)

    cmd.extend(
        [
            "-filter_complex",
            filter_complex,
            "-map",
            "0:v",
            "-map",
            "[aout]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            str(output_path),
        ]
    )

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"SFX mix failed: {result.stderr[-500:]}")

    return output_path

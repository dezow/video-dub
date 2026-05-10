#!/usr/bin/env python3
"""Batch-generate scenes for an episode (or 1 sample for smoke testing).

Each scene = 1 shot of the script, composed with image + text on a fixed
white background, with SMM-style fade-slide transitions.

Default behaviour : iterate every shot of the episode, pick a layout
(rotating between text_below / image_below / text_right / text_left so the
final video doesn't feel monotonous), use the corresponding image variant
from the existing F-channel renders, and the shot's audio duration as
scene duration (read from voice_timings JSON).

Usage::

    # Smoke test : 5 shots of v02 in mixed layouts
    python scripts/generators/generate_scenes.py --episode v02_dopamine --limit 5

    # All shots of v02
    python scripts/generators/generate_scenes.py --episode v02_dopamine

    # 1 specific shot, override layout
    python scripts/generators/generate_scenes.py --episode v02_dopamine \\
        --shots 39 --layout text_left
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.scene_renderer import SceneSpec, render_scene

PROJECT_DIR = ROOT / "projects" / "microlearning_youtube"
SCRIPTS_DIR = PROJECT_DIR / "scripts"
SEGMENTS_DIR = PROJECT_DIR / "segments"

# Layout rotation : every Nth shot uses the next layout in the cycle.
# This avoids visual monotony while keeping a coherent rhythm. Tweaked
# to match SMM's editing rhythm : full_image is the most common (anchor),
# text_below adds info clarity, text_left / text_right add side variety.
DEFAULT_LAYOUT_CYCLE = [
    "text_below",        # most common (image hero + caption)
    "text_below",
    "text_right",
    "text_below",
    "text_left",
    "text_below",
    "full_image",
    "text_below",
]

# Transition rotation : alternate enter/exit pairs across consecutive shots
# so the video doesn't feel mechanical (always the same fade-slide-up).
# Each entry is (enter_transition, exit_transition).
# Pattern : the dominant fade_slide_up is anchor, punctuated with variations.
DEFAULT_TRANSITION_CYCLE = [
    ("fade_slide_up",   "fade_slide_up"),    # SMM signature (50% of shots)
    ("fade_slide_up",   "fade_slide_up"),
    ("fade",            "fade"),             # pure fade for emphasis
    ("fade_slide_up",   "fade_slide_up"),
    ("scale",           "fade"),             # zoom-in entry, fade-out exit
    ("fade_slide_up",   "fade_slide_up"),
    ("slide_left",      "slide_right"),      # horizontal punctuation
    ("fade_slide_down", "fade_slide_up"),    # rare reverse direction
]


def _pick_image(seg_dir: Path, shot_id: int) -> Path | None:
    """Find the best available image variant for this shot.
    Priority : approved channel from tracking → F → E → D → A → B → C.
    For now we just take F (most common) and fallback to E.
    """
    for channel in ("F", "E", "D", "A", "B", "C"):
        for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_{channel}*.png"):
            if "v2" not in f.stem and "_z" not in f.stem:
                return f
        # Match without underscore suffix
        candidate = seg_dir / f"shot_{shot_id:02d}_flux_{channel}.png"
        if candidate.exists():
            return candidate
    return None


def _shot_duration_s(timings_path: Path, shot_id: int) -> float:
    """Read voice_timings JSON to get the audio duration of this shot."""
    if not timings_path.exists():
        return 3.0
    try:
        data = json.loads(timings_path.read_text())
        for s in data.get("shots", []):
            if s.get("id") == shot_id:
                start = s.get("start", 0.0)
                end = s.get("end", start + 3.0)
                return max(1.5, end - start)
    except Exception:
        pass
    return 3.0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--episode", required=True, help="Episode id, e.g. v02_dopamine")
    p.add_argument("--shots", help="Comma-separated shot ids (default = all)")
    p.add_argument("--limit", type=int, default=0,
                   help="Render only the first N shots (0 = all)")
    p.add_argument("--layout", default=None,
                   help="Force one layout (default = cycle through preset)")
    p.add_argument("--enter-transition", default=None,
                   help="Force enter transition (default = cycle through preset)")
    p.add_argument("--exit-transition", default=None,
                   help="Force exit transition (default = cycle through preset)")
    p.add_argument("--bg", default="#FFFFFF")
    p.add_argument("--text-color", default="#0F0F0F")
    p.add_argument("--accent", default="#FF6A00")
    p.add_argument("--size", default="1920x1080")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--voice", default="youtube500",
                   help="Voice for timings JSON (default youtube500)")
    p.add_argument("--output-subdir", default="scenes",
                   help="Output dir name under segments/<ep>/ (default 'scenes')")
    args = p.parse_args()

    w, h = (int(x) for x in args.size.split("x"))
    script_path = SCRIPTS_DIR / f"script_{args.episode}.json"
    if not script_path.exists():
        sys.exit(f"Script not found: {script_path}")

    seg_dir = SEGMENTS_DIR / args.episode
    timings_path = seg_dir / f"voice_timings_{args.voice}.json"
    out_dir = seg_dir / args.output_subdir
    out_dir.mkdir(parents=True, exist_ok=True)

    script = json.loads(script_path.read_text())
    shots = script.get("shots", [])

    # Filter shots
    if args.shots:
        wanted = {int(x) for x in args.shots.split(",")}
        shots = [s for s in shots if s.get("id") in wanted]
    if args.limit:
        shots = shots[:args.limit]

    print(f"Output → {out_dir}")
    print(f"Shots  : {len(shots)}")

    n_done = 0
    for i, shot in enumerate(shots):
        sid = shot.get("id")
        text = (shot.get("text") or "").strip()
        if not text:
            continue
        img_path = _pick_image(seg_dir, sid)
        if not img_path:
            print(f"  ⚠ shot {sid}: no image found, skipping")
            continue
        layout = args.layout or DEFAULT_LAYOUT_CYCLE[i % len(DEFAULT_LAYOUT_CYCLE)]
        if args.enter_transition or args.exit_transition:
            enter_t = args.enter_transition or "fade_slide_up"
            exit_t = args.exit_transition or "fade_slide_up"
        else:
            enter_t, exit_t = DEFAULT_TRANSITION_CYCLE[i % len(DEFAULT_TRANSITION_CYCLE)]
        duration = _shot_duration_s(timings_path, sid)
        spec = SceneSpec(
            text=text, image_path=str(img_path), layout=layout,
            duration_s=duration, fps=args.fps, size=(w, h),
            bg_color=args.bg, text_color=args.text_color,
            accent_color=args.accent,
            enter_transition=enter_t,
            exit_transition=exit_t,
        )
        name = f"shot_{sid:03d}_{layout}_{enter_t}"
        paths = render_scene(spec, out_dir, name=name)
        n_done += 1
        print(f"  ✓ shot {sid:>3}  {layout:<22}  {duration:.1f}s  "
              f"{paths['video'].stat().st_size//1024}K")

    print(f"\nDone : {n_done} scenes written to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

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

from shared.asset_discovery import AssetDiscovery
from shared.scene_renderer import SceneSpec, render_scene

PROJECT_ID = "microlearning_youtube"
# Verdicts that select a variant (the user picked it as best/usable).
# `passable` = "acceptable not great" — still selecting (per shared/tracking.py).
_SELECTING_VERDICTS = ("approved", "passable")


def _strip_trailing_period_for_subtitle(text: str) -> str:
    """Drop the final lone period from displayed subtitle text.

    Rules :
      - "Hello."     → "Hello"      (single trailing `.` stripped)
      - "Hello..."   → "Hello..."   (ellipsis kept — 3 dots = pause)
      - "Hello!"     → "Hello!"     (kept)
      - "Hello?"     → "Hello?"     (kept)
      - "Tu... rien." → "Tu... rien" (mid `...` stays, final `.` stripped)
      - "Hello.."    → "Hello.."    (preserved — unusual, treat as intentional)

    The script's `text` field is never mutated — this only normalises the
    subtitle layer of the scene render, so TTS lineage (full_text_chars)
    stays valid.
    """
    s = text.rstrip()
    if not s:
        return s
    # Strip a single bare period at the end. A `..` or `...` doesn't match
    # because the second-to-last char is also `.`.
    if s[-1] == "." and (len(s) < 2 or s[-2] != "."):
        return s[:-1].rstrip()
    return s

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
# so the video doesn't feel mechanical. Each entry is (enter, exit).
#
# IMPORTANT — motion coherence rule :
# A "slide" transition in our convention is named after the DIRECTION OF
# MOTION (e.g. fade_slide_up = the layer moves UPWARD, both enter and exit).
# Therefore enter and exit MUST share the same direction so the layer
# flows through the frame coherently. Mixing fade_slide_down enter with
# fade_slide_up exit makes the layer "come from above and leave above" —
# visually broken (user-reported bug 2026-05-10).
#
# Use *paired* directions in this cycle.
DEFAULT_TRANSITION_CYCLE = [
    ("fade_slide_up",   "fade_slide_up"),    # UP-flow (signature SMM, ≈ 50% of shots)
    ("fade_slide_up",   "fade_slide_up"),
    ("fade",            "fade"),             # pure fade for emphasis
    ("fade_slide_up",   "fade_slide_up"),
    ("scale",           "scale"),            # zoom in & out (same axis)
    ("fade_slide_up",   "fade_slide_up"),
    ("slide_left",      "slide_left"),       # LEFT-flow (continuous leftward motion)
    ("fade_slide_down", "fade_slide_down"),  # DOWN-flow (continuous downward motion)
]


def _pick_image(disco: AssetDiscovery, shot_id: int,
                line_data: dict) -> Path | None:
    """Find the best available image variant for this shot.

    Verdict cascade (mirrors assemble_microlearning._resolve_shot_image so
    scenes and assembly agree on the same source image) :

      1. `selected_image=X` + `verdict_X_image ∈ {approved, passable}` →
         honor `verdict_X_image_file` if pinned (versioned PNG), else the
         latest X-channel asset from AssetDiscovery.
      2. Scan F→E→D→C→B→A, pick the first channel whose verdict is a
         selecting verdict and whose canonical/versioned file exists.
      3. Last resort (unreviewed shot) : latest variant for any channel
         that exists, F first.

    Returns the absolute path to the chosen PNG, or None if no image
    exists for this shot (caller should `skip` then).

    Note : W (word-image) is handled upstream by
    `_selected_word_image_for_shot()` → SceneSpec.word_image_text, so
    this function never returns a W path even if `selected_image="W"`.

    `passable` is treated as a selecting verdict because
    `shared.tracking.update_verdict` writes it whenever the user marks a
    shot "passable" (acceptable not great) — same selecting semantics as
    "approved" except for the UI badge.
    """
    images = disco.get_images(shot_id)  # {channel_letter: [ImageAsset, ...]}

    def _approved_file_for(channel: str) -> Path | None:
        # Honor the verdict's pinned file (e.g. `_v2.png`) if specified
        rel = line_data.get(f"verdict_{channel}_image_file") or ""
        if rel:
            p = ROOT / rel
            if p.exists():
                return p
        assets = images.get(channel, [])
        if assets and assets[0].path:
            p = Path(assets[0].path)
            return p if p.exists() else None
        return None

    sel = line_data.get("selected_image")
    if (sel and sel != "W"
            and line_data.get(f"verdict_{sel}_image") in _SELECTING_VERDICTS):
        f = _approved_file_for(sel)
        if f:
            return f

    for ch in "FEDCBA":
        if line_data.get(f"verdict_{ch}_image") in _SELECTING_VERDICTS:
            f = _approved_file_for(ch)
            if f:
                return f

    for ch in "FEDCBA":
        f = _approved_file_for(ch)
        if f:
            return f
    return None


def _selected_word_image_for_shot(project: str, episode: str, shot_id: int) -> str | None:
    """If tracking has `selected_image=W` for this shot, return the word
    embedded in the corresponding word-image PNG manifest.

    Lookup order :
      1. tracking.json[episodes][ep][lines][shot_id - 1]
      2. selected_image_file or verdict_W_image_file → resolve next to it
         the matching `*.manifest.json` and read its `word` key
      3. fallback : glob `shot_NN_word_*.manifest.json` and pick the most
         recently approved one (mtime)

    Returns the word string (to feed to SceneSpec.word_image_text) or
    None if the shot has no approved W word-image.
    """
    import json as _json
    tracking_p = ROOT / "projects" / project / "tracking.json"
    if not tracking_p.exists():
        return None
    try:
        tracking = _json.loads(tracking_p.read_text())
    except Exception:
        return None
    line_key = str(shot_id - 1)  # tracking uses 0-indexed line ids
    line = (tracking.get("episodes", {}).get(episode, {})
            .get("lines", {}).get(line_key, {}))
    if line.get("selected_image") != "W":
        return None
    # Resolve the manifest path for the W PNG
    rel = line.get("selected_image_file") or line.get("verdict_W_image_file") or ""
    manifest_path = None
    if rel:
        p = ROOT / rel
        if p.exists():
            manifest_path = p.with_suffix(".manifest.json")
    # Fallback : glob the segments dir for any matching word-image manifest
    if not manifest_path or not manifest_path.exists():
        seg = ROOT / "projects" / project / "segments" / episode
        manifests = sorted(seg.glob(f"shot_{shot_id:02d}_word_*.manifest.json"),
                           key=lambda x: x.stat().st_mtime, reverse=True)
        if manifests:
            manifest_path = manifests[0]
    if not manifest_path or not manifest_path.exists():
        return None
    try:
        m = _json.loads(manifest_path.read_text())
        return m.get("word") or m.get("spec", {}).get("word_image_text")
    except Exception:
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
    p.add_argument("--word-image", action="append", default=[],
                   help="Override a shot to render as word-image. Format: "
                        "'<shot_id>:<WORD>' (repeatable). "
                        "Example: --word-image 5:DOPAMINE --word-image 12:BOOM")
    args = p.parse_args()

    # Parse --word-image overrides into a dict {shot_id: word}
    word_image_overrides: dict[int, str] = {}
    for entry in args.word_image:
        if ":" not in entry:
            sys.exit(f"--word-image expects '<id>:<WORD>', got: {entry!r}")
        sid_str, word = entry.split(":", 1)
        word_image_overrides[int(sid_str)] = word.strip()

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

    # AssetDiscovery + tracking are loaded once and reused per shot in
    # `_pick_image()` so the verdict cascade honors `selected_image=X` and
    # `verdict_X_image_file=...` per shot (T1 fix 2026-05-11).
    disco = AssetDiscovery(PROJECT_ID, args.episode)
    tracking_path = ROOT / "projects" / PROJECT_ID / "tracking.json"
    tracking = {}
    if tracking_path.exists():
        try:
            tracking = json.loads(tracking_path.read_text())
        except Exception as e:
            print(f"  ⚠ tracking.json parse error: {e} — proceeding without verdicts")
    ep_lines = tracking.get("episodes", {}).get(args.episode, {}).get("lines", {})
    # Surface the staleness moment so a regen launched while user edits
    # verdicts in the viewer doesn't silently miss them.
    print(f"Tracking : {len(ep_lines)} lines snapshotted from {tracking_path}")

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
        # `text_display` (optional) carries `**markdown**` highlights for the
        # scene renderer; falls back to `text` (the canonical TTS input).
        # We separate the two so adding highlights NEVER mutates the TTS
        # lineage (voice_manifest.full_text_chars stays valid).
        # Then strip the trailing lone period — a writer-vs-screen rule :
        # the script keeps "." for TTS diction, the subtitle drops it for
        # cleaner visual punctuation. `?`, `!`, and `...` are preserved.
        text_render = (shot.get("text_display") or shot.get("text") or "").strip()
        text_render = _strip_trailing_period_for_subtitle(text_render)
        text = text_render
        if not text:
            continue
        # Word-image mode : overrides image lookup. Source priority:
        #   1. --word-image CLI override
        #   2. shot.word_image_text in the script JSON
        #   3. tracking.json says selected_image=W (user picked the
        #      word-image variant in the viewer) → read word from manifest
        word_image_text = (
            word_image_overrides.get(sid)
            or shot.get("word_image_text")
            or _selected_word_image_for_shot(PROJECT_ID, args.episode, sid)
        )
        img_path = None
        if not word_image_text:
            line_data = ep_lines.get(str(sid - 1), {})
            img_path = _pick_image(disco, sid, line_data)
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
            text=text, image_path=str(img_path) if img_path else None,
            layout=layout,
            duration_s=duration, fps=args.fps, size=(w, h),
            bg_color=args.bg, text_color=args.text_color,
            accent_color=args.accent,
            enter_transition=enter_t,
            exit_transition=exit_t,
            word_image_text=word_image_text,
        )
        if word_image_text:
            name = f"shot_{sid:03d}_word_image_{enter_t}"
        else:
            name = f"shot_{sid:03d}_{layout}_{enter_t}"
        paths = render_scene(spec, out_dir, name=name)
        n_done += 1
        tag = f"WORD:{word_image_text}" if word_image_text else layout
        print(f"  ✓ shot {sid:>3}  {tag:<22}  {duration:.1f}s  "
              f"{paths['video'].stat().st_size//1024}K")

    print(f"\nDone : {n_done} scenes written to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

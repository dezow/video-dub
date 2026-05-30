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
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.asset_discovery import AssetDiscovery
from shared.scene_renderer import SceneSpec, render_scene

PROJECT_ID = "microlearning_youtube"
# `_SELECTING_VERDICTS` was previously declared here for the local
# verdict cascade. Cascade now lives in AssetDiscovery — kept module-
# private only if any downstream code in this file needs it
# (currently none).


# Subtitle text normalisation lives in shared/subtitle_normalize.py so the
# viewer preview applies the same rules as production scene rendering.
from shared.subtitle_normalize import strip_em_dashes as _strip_em_dashes_for_subtitle  # noqa: E402
from shared.subtitle_normalize import strip_trailing_period as _strip_trailing_period_for_subtitle  # noqa: E402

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


_SVG_RASTER_CACHE = ROOT / "workspace" / ".cache" / "svg_rasters"


def _archive_prior_scene_variants(out_dir: Path, shot_id: int, *, keep_name: str) -> None:
    """Move every `shot_NNN_*.{mp4,png,json}` already present in `out_dir`
    to `out_dir/_archive/` so the directory ends up with EXACTLY ONE scene
    per shot — the freshly-rendered one. Stale variants are kept (lineage
    rule "never delete generated assets") but prefixed with the archival
    timestamp so they don't collide if archived again later.

    `keep_name` is the basename we're about to write (without extension) —
    files with that exact base are LEFT IN PLACE so the soon-to-overwrite
    render finds them and replaces atomically. Everything else moves.
    """
    archive = out_dir / "_archive"
    archive.mkdir(parents=True, exist_ok=True)
    # T-11 audit 2026-05-18 : matcher EXACT name (mp4 / _poster.png /
    # _manifest.json) au lieu de `stem.startswith(keep_name + "_")` qui
    # gardait par erreur n'importe quel layout dont le stem commence par le
    # keep_name (ex : `text_below_fade` est préfixe de
    # `text_below_fade_slide_up`, donc le stale slide_up échappait à _archive
    # et restait servi via le mtime tiebreaker downstream).
    # On glob 2-digit ET 3-digit en parallèle pour couvrir legacy 1-99 +
    # nouveau 100+ (Python `:02d` produit "01" pour 1 et "100" pour 100).
    prefix2 = f"shot_{shot_id:02d}_"
    prefix3 = f"shot_{shot_id:03d}_"
    ts = time.strftime("%Y%m%d_%H%M%S")
    keep_basenames = {
        f"{keep_name}.mp4",
        f"{keep_name}.png",
        f"{keep_name}_poster.png",
        f"{keep_name}_manifest.json",
    }
    candidates = []
    candidates.extend(out_dir.glob(f"{prefix2}*"))
    if prefix3 != prefix2:
        candidates.extend(out_dir.glob(f"{prefix3}*"))
    for f in candidates:
        if f.is_dir():
            continue
        # The exact 3-4 files about to be overwritten by render_scene
        # don't need archiving — overwrite is atomic on POSIX.
        if f.name in keep_basenames:
            continue
        target = archive / f"{ts}_{f.name}"
        f.rename(target)


def _rasterize_if_svg(path: Path | None) -> Path | None:
    """Stock G/H/I selections may resolve to .svg files (lucide, undraw,
    phosphor, fluent_emoji, etc.). PIL cannot open SVG directly — so we
    rasterize to PNG once and cache the result (keyed by SVG mtime so
    edits invalidate the cache).
    Returns the PNG path (cached or freshly rendered), or the original
    path if it's already a raster. None passes through.
    """
    if path is None:
        return None
    if path.suffix.lower() != ".svg":
        return path
    try:
        import cairosvg  # noqa: PLC0415
    except ImportError:
        # No rasterizer available — return as-is and let downstream fail loud
        return path
    _SVG_RASTER_CACHE.mkdir(parents=True, exist_ok=True)
    mtime = int(path.stat().st_mtime)
    cache_name = f"{path.stem}_{abs(hash(str(path))) % 10**8}_m{mtime}.png"
    cached = _SVG_RASTER_CACHE / cache_name
    if cached.exists() and cached.stat().st_size > 0:
        return cached
    cairosvg.svg2png(url=str(path), write_to=str(cached),
                     output_width=1200, output_height=1200)
    return cached


def _pick_image(disco: AssetDiscovery, shot_id: int) -> Path | None:
    """Find the best available image variant for this shot.

    Thin wrapper around `AssetDiscovery.selected_image_for_shot()` —
    the cascade logic lives in shared/asset_discovery.py so generate_scenes
    and assemble_microlearning stay in lockstep (T14 2026-05-11). W
    channel is excluded ; word-images are handled separately by
    `_selected_word_image_for_shot()` → SceneSpec.word_image_text.
    SVG outputs from stock channels are auto-rasterized to PNG.
    """
    path, _channel = disco.selected_image_for_shot(shot_id)
    return _rasterize_if_svg(path)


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
    # Fallback : glob the segments dir for any matching word-image manifest.
    # Drift #8 fix (2026-05-18) : accept BOTH legacy 2-digit (v02-v09
    # production) and new 3-digit (post-fix epoch) naming schemes.
    if not manifest_path or not manifest_path.exists():
        seg = ROOT / "projects" / project / "segments" / episode
        candidates = list(seg.glob(f"shot_{shot_id:02d}_word_*.manifest.json"))
        candidates += list(seg.glob(f"shot_{shot_id:03d}_word_*.manifest.json"))
        manifests = sorted(candidates, key=lambda x: x.stat().st_mtime, reverse=True)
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
    """Anchor scene duration on the NEXT shot's start (not this shot's end).

    voice_timings often overlap each shot by ~50 ms (Whisper word-level
    alignment quirk). Using `end - start` adds those 50 ms to every scene,
    accumulating into multi-second drift (~1 shot late by 2 min for v04).
    Using `next.start - current.start` guarantees `sum(scene_durs[0..N-1]) ==
    voice_timings.shots[N].start` exactly. For the last shot, fall back to
    `end - start` since no successor exists.
    """
    if not timings_path.exists():
        return 3.0
    try:
        data = json.loads(timings_path.read_text())
        shots = data.get("shots", [])
        for i, s in enumerate(shots):
            if s.get("id") == shot_id:
                start = s.get("start", 0.0)
                if i + 1 < len(shots):
                    next_start = shots[i + 1].get("start", start + 3.0)
                    return max(0.1, next_start - start)
                end = s.get("end", start + 3.0)
                return max(0.1, end - start)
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

    # Read calibration.json (produced by the Studio Calibrage tab). Any param
    # present here overrides the SceneSpec defaults. Only `image_size_pct` and
    # the few text/transition knobs the calibration UI exposes are propagated —
    # other SceneSpec fields stay under CLI / layout-cycle control so the
    # calibration file never silently swallows DA changes made in code.
    calibration_path = PROJECT_DIR / "calibration.json"
    calibration: dict = {}
    if calibration_path.exists():
        try:
            calibration = json.loads(calibration_path.read_text())
            print(f"Calibration overrides → {calibration_path.relative_to(ROOT)}")
            for k in sorted(calibration):
                print(f"  {k} = {calibration[k]!r}")
        except Exception as e:
            print(f"⚠ calibration.json unreadable ({e!r}) — using defaults")

    def _cal_f(key: str, default: float) -> float:
        try:
            return float(calibration.get(key, default))
        except Exception:
            return default

    def _cal_i(key: str, default: int) -> int:
        try:
            return int(float(calibration.get(key, default)))
        except Exception:
            return default

    script = json.loads(script_path.read_text())
    shots = script.get("shots", [])

    # AssetDiscovery handles tracking loading + verdict cascade (T14).
    # We just need the disco instance ; staleness moment is surfaced via
    # disco's first cache-populating call.
    disco = AssetDiscovery(PROJECT_ID, args.episode)
    print(f"Tracking : snapshot from {disco.pdir / 'tracking.json'}")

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
        text_render = _strip_em_dashes_for_subtitle(text_render)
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
            img_path = _pick_image(disco, sid)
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
        # CLI flags > calibration.json > SceneSpec defaults.
        # (calibration UI does not touch bg/text/accent — those stay CLI-only.)
        spec_bg = calibration.get("bg_color", args.bg)
        spec_text_color = calibration.get("text_color", args.text_color)
        spec_accent = calibration.get("accent_color", args.accent)
        spec = SceneSpec(
            text=text, image_path=str(img_path) if img_path else None,
            layout=layout,
            duration_s=duration, fps=args.fps, size=(w, h),
            bg_color=spec_bg, text_color=spec_text_color,
            accent_color=spec_accent,
            enter_transition=enter_t,
            exit_transition=exit_t,
            word_image_text=word_image_text,
            # Voice → render_signature.voice_timings_mtime → staleness check
            voice=args.voice,
            # ── calibration-driven knobs (default = SceneSpec defaults) ──
            image_size_pct=_cal_f("image_scale_pct", 100.0),
            text_padding_px=_cal_i("text_padding_px", 32),
            text_max_lines=_cal_i("text_max_lines", 4),
            enter_duration_s=_cal_f("enter_duration_s", 0.5),
            exit_duration_s=_cal_f("exit_duration_s", 0.35),
            image_enter_offset_s=_cal_f("image_enter_offset_s", 0.0),
            text_enter_offset_s=_cal_f("text_enter_offset_s", 0.10),
            slide_distance_px=_cal_i("slide_distance_px", 80),
        )
        if word_image_text:
            name = f"shot_{sid:03d}_word_image_{enter_t}"
        else:
            name = f"shot_{sid:03d}_{layout}_{enter_t}"
        # ── ARCHIVE ALL prior variants for this shot before rendering ──
        # Without this, every layout/transition change leaves orphan MP4 +
        # poster + manifest files in scenes/, and the assembler picks one
        # of them by mtime — works by luck, breaks lineage. Authoritative
        # state = ONE variant per shot. Stale files move to scenes/_archive/
        # with a timestamp prefix so they're recoverable but not picked up
        # by the assembler's `glob shot_NNN_*.mp4`.
        _archive_prior_scene_variants(out_dir, sid, keep_name=name)
        paths = render_scene(spec, out_dir, name=name)
        n_done += 1
        tag = f"WORD:{word_image_text}" if word_image_text else layout
        print(f"  ✓ shot {sid:>3}  {tag:<22}  {duration:.1f}s  "
              f"{paths['video'].stat().st_size//1024}K")

    print(f"\nDone : {n_done} scenes written to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

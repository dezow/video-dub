"""Scene renderer — composite shots with image + text layers and SMM-style
fade-slide transitions on a fixed white background.

Concept (after observing SimpleMindMap)
---------------------------------------
The video isn't a slideshow — it's a layered composition that stays on a
constant white canvas, where image + text layers **fade and slide** in & out
on their own schedules. SMM's most-used effect is::

    enter : opacity 0 → 1   AND   translateY +60px → 0    (image rises from below)
    hold  : full visibility, no movement
    exit  : opacity 1 → 0   AND   translateY 0 → −60px    (image drifts upward, fades)

Easing makes it organic :
- enter = ease-out cubic (fast at start, settles softly)
- exit  = ease-in cubic  (smooth release, accelerates as it goes)

This module re-implements that pipeline frame-by-frame with PIL.

Public API
----------
::

    from shared.scene_renderer import SceneSpec, render_scene

    spec = SceneSpec(
        text="Tu te réveilles. T'as pas envie.",
        image_path="path/to/shot_01_flux_F.png",
        layout="text_below",
        duration_s=3.2,        # full scene (matches the audio segment)
        size=(1920, 1080),
    )
    render_scene(spec, output_dir, name="shot_01")
    # → produces shot_01_poster.png + shot_01.mp4 + shot_01_manifest.json

Layouts
-------
- ``text_below``         : image top, text bottom (default)
- ``image_below``        : text top, image bottom
- ``text_left``          : text left, image right
- ``text_right``         : image left, text right
- ``full_image``         : image fills the canvas (no text)
- ``text_overlay_bottom``: image full-bleed, text band overlayed bottom
- ``text_overlay_top``   : image full-bleed, text band overlayed top

Transitions
-----------
Per-element (each can have its own enter/exit) :
``fade_slide_up`` (default), ``fade_slide_down``, ``fade``, ``scale``,
``slide_left``, ``slide_right``, ``none``.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, asdict, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from shared.scene_timing import (
    LayerTiming,
    LayerTimingRequest,
    Phase,
    SceneTimingPlan,
)

ROOT = Path(__file__).resolve().parent.parent


# ── Helpers ──────────────────────────────────────────────────────────────────


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


def _ease_out_cubic(t: float) -> float:
    return 1.0 - (1.0 - t) ** 3


def _ease_in_cubic(t: float) -> float:
    return t ** 3


def _ease_in_out_cubic(t: float) -> float:
    return 4 * t ** 3 if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


_EASINGS = {
    "ease_out":     _ease_out_cubic,
    "ease_in":      _ease_in_cubic,
    "ease_in_out":  _ease_in_out_cubic,
    "linear":       lambda t: t,
}


# ── Spec ─────────────────────────────────────────────────────────────────────


@dataclass
class SceneSpec:
    """All parameters for one scene. Persists 1:1 in the manifest."""
    text: str = ""
    image_path: str | None = None
    layout: str = "text_below"
    # Voice name (e.g. "youtube500") — used by render_scene's signature
    # to embed `voice_timings_mtime` so `scene_staleness.find_stale_scenes()`
    # can detect when the TTS was re-segmented after this render. Optional
    # for back-compat with existing call sites; None → voice_timings drift
    # check skipped.
    voice: str | None = None

    duration_s: float = 3.0          # total scene duration (audio length usually)
    fps: int = 30
    size: tuple[int, int] = (1920, 1080)

    bg_color: str = "#FFFFFF"
    text_color: str = "#0F0F0F"
    accent_color: str = "#FF6A00"
    text_font_path: str | None = None

    # Transitions — each layer gets its own enter / exit
    enter_transition: str = "fade_slide_up"
    exit_transition: str = "fade_slide_up"
    enter_duration_s: float = 0.5
    exit_duration_s: float = 0.35
    enter_easing: str = "ease_out"
    exit_easing: str = "ease_in"
    slide_distance_px: int = 80      # how far the slide goes

    # Per-layer time offsets : optional. By default, image + text enter
    # together. Set image_enter_offset_s = 0.15 to make the text appear
    # slightly later than the image (SMM does this often for emphasis).
    image_enter_offset_s: float = 0.0
    text_enter_offset_s: float = 0.10

    # Text styling
    text_max_lines: int = 4
    text_padding_px: int = 32
    text_align: str = "center"       # "left" | "center" | "right"
    text_weight: int = 700
    text_letter_spacing_pct: float = 0.0

    # Word-image mode : when set, the "image" layer is replaced by a solid
    # accent-colour rectangle (full canvas) and the "text" layer renders this
    # word HUGE in white in the centre. The image_path is ignored.
    # Used to substitute unsatisfying GenAI images and inject visual variety.
    # Background and text have separate timings (bg fades fast, text follows).
    word_image_text: str | None = None
    word_image_bg_fade_s: float = 0.30  # fast bg fade-in for the orange rect
    word_image_text_offset_s: float = 0.18  # text appears AFTER bg is mostly there

    # Layout calibration : scales the image slot around its centre by this
    # multiplier (100 = default). The text slot is recomputed to fit the
    # remaining space (vertical layouts: text takes leftover height ;
    # horizontal layouts: text takes leftover width). No effect on layouts
    # where image is full-bleed (full_image, text_overlay_*).
    image_size_pct: float = 100.0

    @property
    def n_frames(self) -> int:
        return max(1, int(round(self.duration_s * self.fps)))


# ── Layout slots ─────────────────────────────────────────────────────────────


_GAP_BETWEEN_SLOTS_PX = 24  # vertical/horizontal gap when image grows into text zone


def _layout_slots(layout: str, size: tuple[int, int],
                  image_size_pct: float = 100.0) -> dict:
    """Return {'image': (x,y,w,h), 'text': (x,y,w,h)} for the given layout.

    Coordinates are clamped to a 5% safe-area inset on each side. Some
    layouts (full_image / text_overlay_*) place layers full-bleed.

    When `image_size_pct != 100`, the image slot is scaled around its centre
    by that factor and the text slot is recomputed from the remaining space
    (text never overlaps the image). For full_image / text_overlay_* the
    parameter is ignored (image is full-bleed by design).
    """
    W, H = size
    if layout == "full_image":
        return {
            "image": (int(W * 0.04), int(H * 0.04), int(W * 0.92), int(H * 0.92)),
        }
    if layout == "text_overlay_bottom":
        return {
            "image": (0, 0, W, H),
            "text":  (int(W * 0.08), int(H * 0.74), int(W * 0.84), int(H * 0.20)),
        }
    if layout == "text_overlay_top":
        return {
            "image": (0, 0, W, H),
            "text":  (int(W * 0.08), int(H * 0.06), int(W * 0.84), int(H * 0.20)),
        }

    # ── Cohabit layouts (image + text adjacent) ──
    # Default slot dimensions match the original hardcoded geometry exactly so
    # `image_size_pct=100` is bit-for-bit backwards-compatible.
    if layout == "text_below":
        img_x, img_y = int(W * 0.10), int(H * 0.06)
        img_w, img_h = int(W * 0.80), int(H * 0.56)
        default_text = (int(W * 0.08), int(H * 0.66), int(W * 0.84), int(H * 0.28))
        text_outer = (int(W * 0.08), int(H * 0.06),
                      int(W * 0.84), int(H * 0.88))  # safe area for recompute
        orientation = "vertical"
        text_position = "after"
    elif layout == "image_below":
        img_x, img_y = int(W * 0.10), int(H * 0.38)
        img_w, img_h = int(W * 0.80), int(H * 0.56)
        default_text = (int(W * 0.08), int(H * 0.06), int(W * 0.84), int(H * 0.28))
        text_outer = (int(W * 0.08), int(H * 0.06),
                      int(W * 0.84), int(H * 0.88))
        orientation = "vertical"
        text_position = "before"
    elif layout == "text_right":
        img_x, img_y = int(W * 0.05), int(H * 0.10)
        img_w, img_h = int(W * 0.45), int(H * 0.80)
        default_text = (int(W * 0.55), int(H * 0.20), int(W * 0.40), int(H * 0.60))
        text_outer = (int(W * 0.05), int(H * 0.10),
                      int(W * 0.90), int(H * 0.80))
        orientation = "horizontal"
        text_position = "after"
    elif layout == "text_left":
        img_x, img_y = int(W * 0.50), int(H * 0.10)
        img_w, img_h = int(W * 0.45), int(H * 0.80)
        default_text = (int(W * 0.05), int(H * 0.20), int(W * 0.40), int(H * 0.60))
        text_outer = (int(W * 0.05), int(H * 0.10),
                      int(W * 0.90), int(H * 0.80))
        orientation = "horizontal"
        text_position = "before"
    else:
        raise ValueError(f"Unknown layout: {layout}")

    # Apply image_size_pct around the image slot centre, clamped to the safe
    # area of the canvas (4% margin like full_image).
    k = max(0.4, min(1.6, image_size_pct / 100.0))
    if abs(k - 1.0) <= 0.005:
        # No scaling : return the exact original geometry (zero regression).
        return {"image": (img_x, img_y, img_w, img_h), "text": default_text}
    if abs(k - 1.0) > 0.005:
        cx = img_x + img_w / 2
        cy = img_y + img_h / 2
        new_w = max(64, int(img_w * k))
        new_h = max(64, int(img_h * k))
        new_x = int(cx - new_w / 2)
        new_y = int(cy - new_h / 2)
        # Clamp to safe area (4% canvas margin)
        safe_left, safe_top = int(W * 0.04), int(H * 0.04)
        safe_right, safe_bottom = W - safe_left, H - safe_top
        if new_x < safe_left:
            new_x = safe_left
        if new_y < safe_top:
            new_y = safe_top
        if new_x + new_w > safe_right:
            new_w = safe_right - new_x
        if new_y + new_h > safe_bottom:
            new_h = safe_bottom - new_y
        img_x, img_y, img_w, img_h = new_x, new_y, new_w, new_h

    # Recompute text slot from leftover space relative to the image.
    tx, ty, tw, th = text_outer
    if orientation == "vertical":
        if text_position == "after":  # text_below
            text_top = img_y + img_h + _GAP_BETWEEN_SLOTS_PX
            text_height = max(60, ty + th - text_top)
            text_slot = (tx, text_top, tw, text_height)
        else:  # text_position == "before" → image_below
            text_height = max(60, img_y - _GAP_BETWEEN_SLOTS_PX - ty)
            text_slot = (tx, ty, tw, text_height)
    else:  # horizontal
        if text_position == "after":  # text_right
            text_left = img_x + img_w + _GAP_BETWEEN_SLOTS_PX
            text_width = max(120, tx + tw - text_left)
            text_slot = (text_left, ty, text_width, th)
        else:  # text_position == "before" → text_left
            text_width = max(120, img_x - _GAP_BETWEEN_SLOTS_PX - tx)
            text_slot = (tx, ty, text_width, th)

    return {
        "image": (img_x, img_y, img_w, img_h),
        "text":  text_slot,
    }


def layout_supports_image_size(layout: str) -> bool:
    """True iff `image_size_pct` has an effect on this layout."""
    return layout in {"text_below", "image_below", "text_left", "text_right"}


# ── Transition state ─────────────────────────────────────────────────────────


@dataclass
class _LayerState:
    opacity: float = 1.0
    dx: int = 0
    dy: int = 0
    scale: float = 1.0
    visible: bool = True


def _apply_transition(transition: str, progress: float,
                      slide_distance: int, *, exiting: bool) -> _LayerState:
    """Compute (opacity, dx, dy, scale) at a given progress 0..1.

    `exiting=False` → enter phase (progress 0→1 = invisible→visible).
    `exiting=True`  → exit phase (progress 0→1 = visible→invisible).
    """
    p = max(0.0, min(1.0, progress))
    # When exiting, opacity goes 1→0, we want progress 0→1 to mean "just started exiting".
    if exiting:
        opacity = 1.0 - p
    else:
        opacity = p

    state = _LayerState(opacity=opacity)

    if transition == "fade":
        return state
    if transition == "none":
        # No animation : opaque if entering, invisible if exiting
        state.opacity = 0.0 if (exiting and p > 0) else 1.0
        return state
    if transition == "scale":
        scale = 0.92 + 0.08 * (1 - p) if exiting else 0.92 + 0.08 * p
        state.scale = scale
        return state

    # Slide transitions : compute offset
    # During enter : starts at +distance (or chosen direction), ends at 0
    # During exit  : starts at 0, ends at +distance
    distance_now = slide_distance * (p if exiting else (1 - p))
    if transition == "fade_slide_up":
        state.dy = int(distance_now if not exiting else -distance_now)
    elif transition == "fade_slide_down":
        state.dy = int(-distance_now if not exiting else distance_now)
    elif transition == "slide_left":
        state.dx = int(distance_now if not exiting else -distance_now)
    elif transition == "slide_right":
        state.dx = int(-distance_now if not exiting else distance_now)
    return state


def _build_timing_plan(spec: SceneSpec) -> SceneTimingPlan:
    """Construct the SceneTimingPlan from the spec — single source of truth.

    Word-image mode overrides the image layer's enter duration to a faster
    `word_image_bg_fade_s` so the orange background pops in quickly, then the
    text layer follows after `word_image_text_offset_s`.
    """
    is_word_image = spec.word_image_text is not None
    image_enter = (spec.word_image_bg_fade_s
                   if is_word_image else spec.enter_duration_s)
    text_enter_offset = (spec.word_image_text_offset_s
                         if is_word_image else spec.text_enter_offset_s)
    image_enter_offset = 0.0 if is_word_image else spec.image_enter_offset_s
    return SceneTimingPlan.compute(
        duration_s=spec.duration_s,
        layers={
            "image": LayerTimingRequest(
                enter_offset_s=image_enter_offset,
                enter_duration_s=image_enter,
                exit_duration_s=spec.exit_duration_s,
            ),
            "text": LayerTimingRequest(
                enter_offset_s=text_enter_offset,
                enter_duration_s=spec.enter_duration_s,
                exit_duration_s=spec.exit_duration_s,
            ),
        },
    )


def _layer_state_at(spec: SceneSpec, plan: SceneTimingPlan,
                    t: float, layer: str) -> _LayerState:
    """Compute (opacity, dx, dy, scale) at time t — delegates to the plan."""
    phase, progress = plan.state_at(layer, t)
    if phase in (Phase.BEFORE, Phase.AFTER):
        return _LayerState(opacity=0.0, visible=False)
    if phase == Phase.HOLD:
        return _LayerState()

    enter_easing_fn = _EASINGS.get(spec.enter_easing, _ease_out_cubic)
    exit_easing_fn = _EASINGS.get(spec.exit_easing, _ease_in_cubic)

    if phase == Phase.ENTER:
        eased = enter_easing_fn(progress)
        return _apply_transition(spec.enter_transition, eased,
                                 spec.slide_distance_px, exiting=False)
    # phase == Phase.EXIT
    eased = exit_easing_fn(progress)
    return _apply_transition(spec.exit_transition, eased,
                             spec.slide_distance_px, exiting=True)


# ── Image layer rendering ────────────────────────────────────────────────────


def _fit_image_to_slot(image: Image.Image, slot: tuple[int, int, int, int]) -> Image.Image:
    """Resize image to fit inside slot (preserve aspect ratio, contain)."""
    sx, sy, sw, sh = slot
    iw, ih = image.size
    scale = min(sw / iw, sh / ih)
    new_size = (max(1, int(iw * scale)), max(1, int(ih * scale)))
    return image.resize(new_size, Image.LANCZOS)


# Pillow image modes considered grayscale (no chroma) → always Mode A.
_GRAYSCALE_MODES = ("L", "1", "LA", "I", "I;16", "I;16B", "I;16L", "F")


def _is_grayscale_image(image: Image.Image, sample_size: int = 96,
                        max_chroma: int = 8,
                        chroma_pixel_pct: float = 1.0) -> bool:
    """Detect whether `image` is effectively grayscale (B&W line-art).

    Decision rule :
      1. If `image.mode` is in `_GRAYSCALE_MODES`, return True immediately
         (LA = grayscale+alpha, I/F = integer/float single-channel, etc.).
      2. Otherwise downscale to `sample_size × N` and check the per-pixel
         R/G/B spread (max - min). A pixel is "chromatic" if spread
         exceeds `max_chroma`. Returns False (= color image) only when at
         least `chroma_pixel_pct` % of sampled pixels are chromatic.

    Why the percentile veto (vs the older any() veto) : a single tinted
    pixel from PNG noise or Klein prompt drift would previously flip a
    line-art image into "color mode" → preserved off-white background →
    halo visible. The percentile threshold means a stray pixel never
    derails the classification while a true photo (where every pixel
    has chroma) still scores well above the percent threshold.

    Thresholds tuned 2026-05-29 (user incident shot 35 v05 yellow eaten) :
      - sample_size 32→96 : 32 was too aggressive a downscale — small
        coloured regions blended with white and lost their chroma signal.
        96² gives ~9× more pixels and preserves modest colour aplats.
      - max_chroma stays at 8 : confirmed by pixel audit — pure doodles
        score 0–0.1 % above 8 (clean rejection) while shot 35 v05 yellow
        scores 2.9 %. Raising max_chroma higher made yellow invisible.
      - chroma_pixel_pct 5.0→1.0 : critical fix. Shot 35 v1's yellow
        lightbulb only reached 1.08 % above max_chroma — the v2 was
        more saturated (2.9 %) but the canonical v1 was the one the
        user reviewed. Bar lowered to 1.0 % catches v1 and v2 both.
        Pure doodles still safely below (0–0.1 % above max_chroma).

    Safety : if pixel iteration fails (corrupted PNG raises in
    `image.load()` or `resize()`), the caller catches it via the
    `_ink_to_alpha` wrapper and falls back to Mode A.
    """
    if image.mode in _GRAYSCALE_MODES:
        return True
    if image.mode != "RGB":
        image = image.convert("RGB")

    # Tier 1 — sparse sample of the ORIGINAL image (no downscale-blend).
    # Klein doodle pages with a small coloured element (yellow bulb on
    # white) lose all their chroma signal under bilinear downsampling
    # because the colour pixels average with surrounding white. We need
    # to look at raw pixels. We sample every 8th pixel (≈ 9k samples on
    # a 1024×576 image — same scale as the 96px tile but without the
    # blend). If we find ≥ COUNT_THRESHOLD tinted pixels (chroma >
    # SAT_THRESHOLD), it's a colour image and we skip the percentile
    # fallback. Tuned for shot 35 v05 (subtle yellow bulb) : sparse
    # sample at SAT > 20 finds 11 tinted pixels — well above the bar.
    # Pure doodles have 0 because they're black-on-white only.
    px_orig = image.load()
    iw, ih = image.size
    step = 8
    saturated = 0
    SAT_THRESHOLD = 20
    COUNT_THRESHOLD = 10
    for y in range(0, ih, step):
        for x in range(0, iw, step):
            r, g, b = px_orig[x, y]
            if max(r, g, b) - min(r, g, b) > SAT_THRESHOLD:
                saturated += 1
                if saturated >= COUNT_THRESHOLD:
                    return False  # confirmed colour, skip tier 2

    # Tier 2 — downscale + percentile fallback (catches images with many
    # mildly tinted pixels that don't individually reach SAT_THRESHOLD).
    if iw <= sample_size or ih <= sample_size:
        small = image
    else:
        ratio = sample_size / iw
        small = image.resize(
            (sample_size, max(1, int(ih * ratio))), Image.BILINEAR
        )
    px = small.load()
    sw, sh = small.size
    n_total = sw * sh
    if n_total == 0:
        return True  # degenerate empty image → safest default
    chromatic = 0
    for y in range(sh):
        for x in range(sw):
            r, g, b = px[x, y]
            if max(r, g, b) - min(r, g, b) > max_chroma:
                chromatic += 1
    return (100.0 * chromatic / n_total) < chroma_pixel_pct


def _has_white_dominant_bg(image: Image.Image, threshold: int = 240,
                            sample_band: int = 8) -> bool:
    """True if the image's perimeter is mostly white (i.e. the subject sits
    on a white background — Klein / Flux doodle with optional colour
    elements). False if the background is coloured (e.g. word-image with
    orange backdrop).

    Why this matters : after the white-bg detection in `_is_grayscale_image`
    correctly flags a Klein PNG with a yellow lightbulb as "colour", the
    render pipeline must still treat the white background as transparent
    (otherwise the opaque white covers the subtitle below). This helper
    lets us call `_ink_to_alpha` for ANY image whose background is white,
    regardless of whether the foreground content is monochrome or coloured.

    Heuristic : sample a band `sample_band` pixels wide around the perimeter
    and check the fraction of near-white pixels (R, G, B all ≥ threshold).
    A real white-bg image scores ≥ 90 %. A word-image with orange
    backdrop scores near 0 %.
    """
    if image.mode != "RGB":
        try:
            img = image.convert("RGB")
        except Exception:
            return False
    else:
        img = image
    iw, ih = img.size
    if iw < sample_band * 2 or ih < sample_band * 2:
        return False
    px = img.load()
    near_white = 0
    total = 0
    # Top + bottom bands
    for y in list(range(sample_band)) + list(range(ih - sample_band, ih)):
        for x in range(iw):
            r, g, b = px[x, y]
            if r >= threshold and g >= threshold and b >= threshold:
                near_white += 1
            total += 1
    # Left + right bands (excluding corners already counted)
    for x in list(range(sample_band)) + list(range(iw - sample_band, iw)):
        for y in range(sample_band, ih - sample_band):
            r, g, b = px[x, y]
            if r >= threshold and g >= threshold and b >= threshold:
                near_white += 1
            total += 1
    return total > 0 and (near_white / total) >= 0.70


def _has_real_alpha(image: Image.Image, sample_size: int = 64) -> bool:
    """True if the RGBA image has actual transparency variations (some pixels
    fully transparent, others fully opaque). False if all alpha = 255 (i.e.
    image has an alpha channel by accident but is effectively opaque — e.g.
    legacy Klein PNGs that are RGB-on-white re-saved as RGBA).

    A real transparent illustration (Storyset, unDraw SVG, etc.) has many
    alpha=0 pixels around the character. A solid-white-bg image has all
    alpha=255 even if RGBA mode.
    """
    if image.mode != "RGBA":
        return False
    try:
        small = image.copy()
        small.thumbnail((sample_size, sample_size))
        alpha = small.split()[3]
        mn, mx = alpha.getextrema()
        # Real alpha = at least some pixels are transparent (alpha < 240)
        # AND it's not just a tiny corner artefact (range > 50)
        return mn < 200 and (mx - mn) > 50
    except Exception:
        return False


def _ink_to_alpha(image: Image.Image) -> Image.Image:
    """Convert a white-bg ink-art PNG to transparent-bg RGBA.

    Klein 4B / Flux 2 outputs are nominally "white background, black ink"
    but the white is imperfect (253-254 RGB at edges, slight noise inside).
    Pasting such an image on any canvas leaves a visible rectangular halo
    where the off-white meets the canvas.

    This helper produces a clean transparent-background image suitable for
    compositing on any color :

    Mode A — **grayscale input (B&W line-art)** :
      - RGB forced to pure black (no gray leakage on AA edges)
      - alpha = 255 - luminance (white→0 transparent, black→255 opaque)
      - Edge gray pixels blend cleanly on any canvas color.

    Mode B — **color input (photo, painted illustration)** :
      - Original RGB preserved
      - alpha = 255 - luminance (white-ish pixels become transparent,
        dark pixels stay opaque, mid-tones get proportional alpha)
      - Color information is NOT destroyed. Useful for compositing
        colored stickers, logos, photos with light backgrounds on
        canvases of any color.

    Detection : `_is_grayscale_image()` samples a 32-wide thumbnail and
    checks per-pixel R/G/B spread ≤ 8. Conservative threshold so a
    slightly-tinted Klein output still routes to Mode A.

    Side-effects : 0. The source PNG on disk is untouched (this operates
    on a Pillow Image in memory at composite time).

    Safety : if image decoding/conversion fails (corrupt PNG, exotic
    mode, missing palette), falls back to Mode A on a black canvas of
    the original dimensions. This keeps the scene render going rather
    than crashing the whole pipeline.
    """
    from PIL import ImageOps as _ImageOps
    try:
        is_gray = _is_grayscale_image(image)
        if image.mode != "RGB":
            image_rgb = image.convert("RGB")
        else:
            image_rgb = image
    except (OSError, ValueError) as e:
        import warnings as _warnings
        _warnings.warn(
            f"_ink_to_alpha: image decode/convert failed ({e!r}) — "
            f"falling back to fully-transparent canvas",
            stacklevel=2,
        )
        return Image.new("RGBA", image.size, (0, 0, 0, 0))

    if is_gray:
        # Mode A : B&W line-art — force RGB to pure black for clean AA.
        # alpha = inverse luminance gives smooth black-ink ramps to
        # transparent on AA edges, which is what we want for fine
        # pen strokes.
        luma = image_rgb.convert("L")
        alpha = _ImageOps.invert(luma)  # white→0, black→255
        out = Image.new("RGBA", image.size, (0, 0, 0, 0))
        out.putalpha(alpha)
        return out

    # Mode B : colour image with a white background. Preserve RGB and
    # build a near-binary alpha mask : only pixels whose darkest channel
    # is near-white (min(R,G,B) ≥ 240) become transparent. Everything
    # else stays fully opaque so coloured content (yellow / orange /
    # blue) renders at full saturation. Without this, alpha = 255-luma
    # made yellows (luma ~190) render at ~25 % opacity → user reported
    # "tout transparent" on shot 35 v05 yellow bulb 2026-05-29.
    import numpy as _np
    arr = _np.array(image_rgb)
    min_channel = arr.min(axis=2)
    # Smooth ramp 240→255 from full-opaque to full-transparent so AA
    # edges where the ink touches the white background don't show a
    # hard rectangular silhouette. 15-pixel wide ramp = imperceptible
    # but kills sharp aliasing.
    alpha_arr = _np.clip((255 - min_channel.astype(_np.int16)) * 17, 0, 255).astype(_np.uint8)
    alpha = Image.fromarray(alpha_arr, mode="L")
    out = image_rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def _paste_with_opacity(canvas: Image.Image, layer: Image.Image,
                        position: tuple[int, int], opacity: float) -> None:
    """Paste an RGB(A) layer onto canvas at given position with given opacity."""
    if opacity >= 0.999:
        canvas.paste(layer, position, layer if layer.mode == "RGBA" else None)
        return
    if opacity <= 0.001:
        return
    layer_rgba = layer.convert("RGBA") if layer.mode != "RGBA" else layer.copy()
    # Multiply the alpha channel by opacity
    r, g, b, a = layer_rgba.split()
    a = a.point(lambda p: int(p * opacity))
    layer_rgba.putalpha(a)
    canvas.paste(layer_rgba, position, layer_rgba)


# ── Text layer rendering ─────────────────────────────────────────────────────


def _resolve_font(spec: SceneSpec) -> Path:
    if spec.text_font_path:
        return Path(spec.text_font_path)
    candidates = [
        ROOT / "projects" / "microlearning_youtube" / "youtube_preview" / "_shared" / "fonts" / "Poppins-Bold.ttf",
        ROOT / "projects" / "microlearning_youtube" / "youtube_preview" / "_shared" / "fonts" / "Quicksand-Variable.ttf",
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError("No font found in youtube_preview/_shared/fonts/")


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Greedy word-wrap that never breaks words."""
    words = text.split()
    if not words:
        return []
    lines = []
    current = words[0]
    for w in words[1:]:
        test = current + " " + w
        if (font.getbbox(test)[2] - font.getbbox(test)[0]) <= max_w:
            current = test
        else:
            lines.append(current)
            current = w
    lines.append(current)
    return lines


# ── Markdown-style highlight parsing ─────────────────────────────────────────
# Convention : wrap key words/phrases in `**...**` inside SceneSpec.text to
# render them in `accent_color` (DA orange) instead of `text_color`. Use
# sparingly — 1-3 highlighted spans per scene maximum. The effect must
# punch ; spamming kills the impact.

_HIGHLIGHT_RE = re.compile(r"\*\*(.+?)\*\*", flags=re.DOTALL)


@dataclass
class _Token:
    text: str
    highlighted: bool = False


def _tokenize_highlights(text: str) -> list[_Token]:
    """Split `text` into word-level tokens, marking spans wrapped in `**…**`.

    Punctuation stays attached to its adjacent word — so `"**pas envie**."`
    yields `[("T'as",F), ("pas",T), ("envie.",T)]`, NOT `[…, ("envie",T),
    (".",F)]` (which would render with a stray space before the period).

    Rule for cross-segment glue : if the segment boundary has no whitespace
    on either side, the first word of the new segment is glued to the last
    token (inheriting its highlight flag). Trailing punctuation that
    follows a closing `**` is therefore absorbed by the last highlighted
    word, which is the intuitive visual outcome.
    """
    tokens: list[_Token] = []
    last_seg_trailing_space = True  # treat start-of-string as if preceded by space

    def _emit(segment: str, highlighted: bool) -> None:
        nonlocal last_seg_trailing_space
        if not segment:
            return
        leading_space = segment[0].isspace()
        glue_first = (not last_seg_trailing_space
                      and not leading_space
                      and bool(tokens))
        words = segment.split()
        if words:
            if glue_first:
                prev = tokens[-1]
                # OR-merge so the highlight flag propagates in BOTH directions :
                #   - "...**word**." → "." glues into "word", inherits highlight ✓
                #   - "t'**word**"   → "**word**" glues onto "t'", and the merged
                #                       token still gets the highlight (the user's
                #                       emphasis can't be silently dropped just
                #                       because there's no space before `**`).
                # Pre-fix : the merged token unconditionally took prev's flag, so
                # `t'**adorais**` rendered fully plain — the orange was invisible
                # (shot 6 v02 incident 2026-05-12 nuit).
                merged_hl = prev.highlighted or highlighted
                tokens[-1] = _Token(prev.text + words[0], merged_hl)
                words = words[1:]
            for w in words:
                tokens.append(_Token(w, highlighted))
        last_seg_trailing_space = segment[-1].isspace()

    pos = 0
    for m in _HIGHLIGHT_RE.finditer(text):
        _emit(text[pos:m.start()], False)
        _emit(m.group(1), True)
        pos = m.end()
    _emit(text[pos:], False)
    return tokens


def _strip_highlights(text: str) -> str:
    """Return `text` with `**` markers removed (for the wrap-fit pass)."""
    return _HIGHLIGHT_RE.sub(r"\1", text)


def _wrap_tokens(tokens: list[_Token], font: ImageFont.FreeTypeFont,
                 max_w: int) -> list[list[_Token]]:
    """Greedy word-wrap on a token list. Returns lines as token lists."""
    if not tokens:
        return []
    space_w = font.getlength(" ")
    lines: list[list[_Token]] = []
    current: list[_Token] = []
    current_w = 0.0
    for tok in tokens:
        tok_w = font.getlength(tok.text)
        added_w = (space_w + tok_w) if current else tok_w
        if current_w + added_w <= max_w or not current:
            current.append(tok)
            current_w += added_w
        else:
            lines.append(current)
            current = [tok]
            current_w = tok_w
    if current:
        lines.append(current)
    return lines


def _fit_text_in_slot(text: str, slot: tuple[int, int, int, int],
                      font_path: Path, max_lines: int,
                      padding: int) -> tuple[ImageFont.FreeTypeFont, list[list[_Token]]]:
    """Pick the largest font size where the text fits the slot.

    Returns (font, lines) where each line is a list of `_Token` (with
    highlight flag preserved). The text may contain `**...**` markdown for
    highlights ; markers are parsed away and the highlighted-flag is set
    on the relevant tokens.
    """
    sx, sy, sw, sh = slot
    inner_w = sw - 2 * padding
    inner_h = sh - 2 * padding

    tokens = _tokenize_highlights(text)
    if not tokens:
        return (ImageFont.truetype(str(font_path), 18), [])

    lo, hi = 18, 240
    best: tuple[ImageFont.FreeTypeFont, list[list[_Token]]] = (
        ImageFont.truetype(str(font_path), lo), [tokens]
    )
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        lines = _wrap_tokens(tokens, f, inner_w)
        if len(lines) > max_lines:
            hi = mid - 1
            continue
        # Approximate line height using ascent+descent (more stable than bbox)
        ascent, descent = f.getmetrics()
        line_h = ascent + descent
        gap = int(line_h * 0.18)
        total_h = line_h * len(lines) + gap * max(0, len(lines) - 1)
        space_w = f.getlength(" ")
        widths = [
            sum(f.getlength(t.text) for t in line) + space_w * max(0, len(line) - 1)
            for line in lines
        ] or [0]
        if max(widths) <= inner_w and total_h <= inner_h:
            best = (f, lines)
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _render_text_layer(text: str, slot: tuple[int, int, int, int],
                       font_path: Path, color: tuple[int, int, int],
                       align: str = "center", padding: int = 32,
                       max_lines: int = 4, transparent_bg: bool = True,
                       accent_color: tuple[int, int, int] | None = None,
                       ) -> Image.Image:
    """Render `text` onto a slot-sized RGBA buffer.

    `text` may include `**word**` markdown to colour the wrapped words in
    `accent_color` (the DA orange). Words without markers use `color`.
    """
    sx, sy, sw, sh = slot
    bg_color = (0, 0, 0, 0) if transparent_bg else (255, 255, 255, 255)
    layer = Image.new("RGBA", (sw, sh), bg_color)
    draw = ImageDraw.Draw(layer)

    font, lines = _fit_text_in_slot(text, slot, font_path, max_lines, padding)
    if not lines:
        return layer

    ascent, descent = font.getmetrics()
    line_h = ascent + descent
    gap = int(line_h * 0.18)
    total_h = line_h * len(lines) + gap * (len(lines) - 1)
    space_w = font.getlength(" ")

    # Vertical centering inside slot
    y = (sh - total_h) // 2
    accent_rgb = accent_color if accent_color is not None else color
    for line_tokens in lines:
        widths = [font.getlength(t.text) for t in line_tokens]
        line_w = sum(widths) + space_w * max(0, len(line_tokens) - 1)
        if align == "left":
            x = padding
        elif align == "right":
            x = sw - padding - line_w
        else:
            x = (sw - line_w) / 2
        for tok, tw in zip(line_tokens, widths):
            tok_color = accent_rgb if tok.highlighted else color
            # Use ascent so words with descenders/ascenders share a common baseline
            draw.text((x, y), tok.text, font=font, fill=tok_color + (255,))
            x += tw + space_w
        y += line_h + gap
    return layer


# ── Frame builder ────────────────────────────────────────────────────────────


def _render_frame(spec: SceneSpec, frame_idx: int,
                  plan: SceneTimingPlan | None = None,
                  cached_image: Image.Image | None = None) -> Image.Image:
    """Render one frame at frame_idx (0..n_frames-1).

    Each layer is rendered into a slot-sized RGBA buffer; the layer's
    transform (dx/dy/scale) is applied **inside** that buffer so the
    output is **clipped to the slot rect** by construction. There is no
    way for the image to bleed into the text zone (or vice-versa) even
    if slide_distance_px is larger than the gap between slots.

    Word-image mode (spec.word_image_text != None) replaces the image with a
    full-canvas accent rectangle and renders the word HUGE in white over it.
    """
    if spec.word_image_text:
        return _render_word_image_frame(spec, frame_idx, plan)

    t = frame_idx / spec.fps
    canvas = Image.new("RGB", spec.size, _hex(spec.bg_color))
    slots = _layout_slots(spec.layout, spec.size, image_size_pct=spec.image_size_pct)
    if plan is None:
        plan = _build_timing_plan(spec)

    # ── Image layer (clipped to image slot) ──
    if "image" in slots and spec.image_path:
        img_state = _layer_state_at(spec, plan, t, "image")
        if img_state.opacity > 0.001:
            sx, sy, sw, sh = slots["image"]
            base = cached_image
            if base is None and Path(spec.image_path).exists():
                # Keep RGBA so transparent SVG/PNG don't render with black bg
                _src = Image.open(spec.image_path)
                base = _src.convert("RGBA") if "A" in _src.mode or _src.mode == "P" else _src.convert("RGB")
            if base is not None:
                # 1. Fit image to slot, optionally scale
                fitted = _fit_image_to_slot(base, slots["image"])
                if img_state.scale != 1.0:
                    fw, fh = fitted.size
                    new_size = (max(1, int(fw * img_state.scale)),
                                max(1, int(fh * img_state.scale)))
                    fitted = fitted.resize(new_size, Image.LANCZOS)

                # 1.5. Decide whether to apply `_ink_to_alpha` :
                #
                #   Mode A (legacy Klein/Flux ink art on white background) →
                #     convert white-bg to transparent-bg via _ink_to_alpha
                #     so AA edges blend cleanly on any canvas color.
                #     Internally _ink_to_alpha picks between pure-black-ink
                #     (grayscale) vs colour-preserving alpha (RGB kept) based
                #     on _is_grayscale_image. Both paths produce alpha =
                #     255 - luminance so white → transparent uniformly.
                #
                #   Mode B (SVG/PNG with real transparency) → keep as-is.
                #
                #   Mode C (colored bitmap WITHOUT a white background — e.g.
                #     word-image with orange backdrop) → keep as-is. Calling
                #     _ink_to_alpha would over-flatten the orange backdrop.
                #
                # Triage 2026-05-29 : the decision used to hinge on
                # `_is_grayscale_image`, which incorrectly routed colour
                # images sitting on white (Klein with yellow lightbulb)
                # into Mode C → their opaque white background covered the
                # subtitle below in the preview. The new gate is
                # `_has_white_dominant_bg` : ANY image with a near-white
                # perimeter goes through _ink_to_alpha (handles both pure
                # doodles and color-element-on-white). Word-images with
                # coloured backdrops stay in Mode C.
                if fitted.mode == "RGBA" and _has_real_alpha(fitted):
                    fitted_rgba = fitted  # already has good alpha, don't touch it
                elif _has_white_dominant_bg(fitted):
                    fitted_rgba = _ink_to_alpha(fitted)
                else:
                    # Coloured bitmap without alpha and without a white
                    # backdrop → promote to RGBA opaque. Word-image
                    # (orange bg + white text) lands here.
                    fitted_rgba = fitted.convert("RGBA") if fitted.mode != "RGBA" else fitted

                # 2. Build slot-sized buffer; centre image in it + apply offset
                buf = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                fw, fh = fitted_rgba.size
                px = (sw - fw) // 2 + img_state.dx
                py = (sh - fh) // 2 + img_state.dy
                buf.paste(fitted_rgba, (px, py), fitted_rgba)
                # 3. Composite onto canvas at slot origin, with opacity
                _paste_with_opacity(canvas, buf, (sx, sy), img_state.opacity)

    # ── Text layer (clipped to text slot) ──
    if "text" in slots and spec.text:
        txt_state = _layer_state_at(spec, plan, t, "text")
        if txt_state.opacity > 0.001:
            sx, sy, sw, sh = slots["text"]
            text_layer = _render_text_layer(
                spec.text, slots["text"], _resolve_font(spec),
                _hex(spec.text_color), spec.text_align,
                spec.text_padding_px, spec.text_max_lines,
                transparent_bg=True,
                accent_color=_hex(spec.accent_color),
            )
            # Apply transform by drawing the text into a fresh slot-sized
            # buffer at offset (dx, dy) — clips automatically
            buf = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            buf.paste(text_layer, (txt_state.dx, txt_state.dy), text_layer)
            _paste_with_opacity(canvas, buf, (sx, sy), txt_state.opacity)

    return canvas


# ── Word-image (fond orange + mot blanc) ─────────────────────────────────────


def _render_word_image_frame(spec: SceneSpec, frame_idx: int,
                              plan: SceneTimingPlan | None = None
                              ) -> Image.Image:
    """Render one frame in word-image mode.

    Two independent layers, each driven by the timing plan :
      - image layer = orange rectangle full-canvas, fast fade-in (no slide).
      - text layer  = the word HUGE in white centred, normal enter transition.

    The bg layer ignores `enter_transition` and uses pure fade. The text
    layer keeps the spec's enter/exit transitions for variety (slide_up,
    slide_down, scale, fade...). After exit, both fade back to bg_color.
    """
    t = frame_idx / spec.fps
    if plan is None:
        plan = _build_timing_plan(spec)
    canvas = Image.new("RGB", spec.size, _hex(spec.bg_color))
    W, H = spec.size

    # ── Background : orange rect, full canvas, FAST fade-in / fade-out ──
    bg_phase, bg_progress = plan.state_at("image", t)
    if bg_phase == Phase.HOLD:
        bg_opacity = 1.0
    elif bg_phase == Phase.ENTER:
        bg_opacity = _ease_out_cubic(bg_progress)
    elif bg_phase == Phase.EXIT:
        bg_opacity = 1.0 - _ease_in_cubic(bg_progress)
    else:
        bg_opacity = 0.0
    if bg_opacity > 0.001:
        rect = Image.new("RGBA", (W, H), _hex(spec.accent_color) + (255,))
        _paste_with_opacity(canvas, rect, (0, 0), bg_opacity)

    # ── Word : huge, white, centred, with the spec's enter transition ──
    if spec.word_image_text:
        txt_state = _layer_state_at(spec, plan, t, "text")
        if txt_state.opacity > 0.001:
            slot_w = int(W * 0.84)
            slot_h = int(H * 0.50)
            sx = (W - slot_w) // 2
            sy = (H - slot_h) // 2
            # Use a single line, very large — max_lines=1 forces big font
            text_layer = _render_text_layer(
                spec.word_image_text,
                (sx, sy, slot_w, slot_h),
                _resolve_font(spec),
                color=(255, 255, 255),
                align="center",
                padding=spec.text_padding_px,
                max_lines=2,                  # allow a 2-line wrap if very long
                transparent_bg=True,
                accent_color=(255, 255, 255), # no markdown highlight in word-image
            )
            # Apply transform offset (dx, dy) inside a fresh buffer → clips
            buf = Image.new("RGBA", (slot_w, slot_h), (0, 0, 0, 0))
            buf.paste(text_layer, (txt_state.dx, txt_state.dy), text_layer)
            _paste_with_opacity(canvas, buf, (sx, sy), txt_state.opacity)

    return canvas


# ── Public API ───────────────────────────────────────────────────────────────


def render_poster(spec: SceneSpec, output_path: Path,
                  poster_frame: int | None = None) -> Path:
    """Render one frame as a static PNG poster (default = mid-hold)."""
    if poster_frame is None:
        # Pick a frame in the middle of the hold phase
        hold_start = int((spec.enter_duration_s + max(spec.image_enter_offset_s,
                          spec.text_enter_offset_s)) * spec.fps)
        hold_end = int((spec.duration_s - spec.exit_duration_s) * spec.fps)
        poster_frame = (hold_start + hold_end) // 2 if hold_end > hold_start else 0
    img = _render_frame(spec, poster_frame)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG", optimize=True)
    return output_path


def render_video(spec: SceneSpec, output_path: Path,
                 keep_frames: bool = False) -> Path:
    """Render the full scene as MP4 via ffmpeg."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cached_image = None
    if spec.image_path and Path(spec.image_path).exists():
        # Preserve alpha for transparent SVG/PNG (else transparent → black bg)
        _src = Image.open(spec.image_path)
        cached_image = _src.convert("RGBA") if "A" in _src.mode or _src.mode == "P" else _src.convert("RGB")

    # Build the timing plan once (avoids redoing the validation per-frame)
    plan = _build_timing_plan(spec)

    with tempfile.TemporaryDirectory(prefix="scene_") as tmp:
        tmp_path = Path(tmp)
        for i in range(spec.n_frames):
            img = _render_frame(spec, i, plan=plan, cached_image=cached_image)
            img.save(tmp_path / f"f_{i:04d}.png")

        # Prefer NVIDIA NVENC GPU encoder when available — ~5-10× faster than libx264.
        # Falls back to libx264 if NVENC fails (e.g. all GPU encoder slots busy).
        nvenc_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(spec.fps),
            "-i", str(tmp_path / "f_%04d.png"),
            "-c:v", "h264_nvenc", "-preset", "p4", "-tune", "hq",
            "-rc", "vbr", "-cq", "20", "-b:v", "0",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(output_path),
        ]
        x264_cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(spec.fps),
            "-i", str(tmp_path / "f_%04d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "18", "-preset", "veryfast",
            "-movflags", "+faststart",
            str(output_path),
        ]
        result = subprocess.run(nvenc_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            # NVENC unavailable / busy → fall back to CPU libx264
            result = subprocess.run(x264_cmd, capture_output=True, text=True)
            if result.returncode != 0:
                raise RuntimeError(f"ffmpeg failed (both encoders): {result.stderr}")

        if keep_frames:
            frames_dir = output_path.parent / f"{output_path.stem}_frames"
            frames_dir.mkdir(exist_ok=True)
            for f in tmp_path.glob("f_*.png"):
                shutil.copy2(f, frames_dir / f.name)

    return output_path


def render_scene(spec: SceneSpec, output_dir: Path, name: str,
                 keep_frames: bool = False) -> dict:
    """Render the trio (poster PNG + animated MP4 + manifest JSON)."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    poster_path = output_dir / f"{name}_poster.png"
    video_path = output_dir / f"{name}.mp4"
    manifest_path = output_dir / f"{name}_manifest.json"

    render_poster(spec, poster_path)
    render_video(spec, video_path, keep_frames=keep_frames)

    plan = _build_timing_plan(spec)
    manifest = {
        "name": name,
        "spec": asdict(spec),
        "timing_plan": plan.to_dict(),
        "outputs": {"poster": poster_path.name, "video": video_path.name},
        "renderer_version": 2,
    }
    # ── Tracking signature (CLAUDE.md §SCENE STALENESS DETECTION) ────────────
    # Embed the resolved image path used for this render + tracking.json mtime
    # so consumers (viewer, audits) can detect if user changed selections
    # AFTER this scene was rendered (mtime mismatch → scene is stale).
    try:
        manifest["render_signature"] = {
            "image_path": str(spec.image_path) if getattr(spec, "image_path", None) else None,
            "image_mtime": _image_mtime(spec),
            "tracking_mtime": _tracking_mtime_for_scene(output_dir),
            # voice_timings mtime added 2026-05-29 (v05 facetime drift
            # incident). When the TTS is re-segmented, voice_timings.json
            # mtime changes → all scenes derived from it become stale.
            # `shared.scene_staleness.find_stale_scenes()` checks this
            # field too.
            "voice_timings_mtime": _voice_timings_mtime_for_scene(
                output_dir, getattr(spec, "voice", None)),
        }
    except Exception:
        # never fail render because signature failed — but log it
        manifest["render_signature"] = {"error": "could not compute signature"}
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return {"poster": poster_path, "video": video_path, "manifest": manifest_path}


def _image_mtime(spec) -> float | None:
    """Best-effort image mtime so consumers know if the source image moved."""
    try:
        p = Path(spec.image_path) if getattr(spec, "image_path", None) else None
        return p.stat().st_mtime if p and p.exists() else None
    except Exception:
        return None


def _tracking_mtime_for_scene(scenes_dir: Path) -> float | None:
    """Resolve tracking.json mtime from the scenes/ dir position.

    scenes/ is `projects/<project>/segments/<episode>/scenes/`. The
    tracking.json is at `projects/<project>/tracking.json` (2 levels up).
    """
    try:
        # scenes_dir = .../projects/<P>/segments/<ep>/scenes
        project_dir = scenes_dir.parent.parent.parent  # /projects/<P>/
        tp = project_dir / "tracking.json"
        return tp.stat().st_mtime if tp.exists() else None
    except Exception:
        return None


def _voice_timings_mtime_for_scene(scenes_dir: Path,
                                    voice: str | None) -> float | None:
    """Resolve `voice_timings_<voice>.json` mtime from the scenes/ dir.

    scenes_dir = `projects/<P>/segments/<ep>/scenes/` → voice_timings is
    in the parent (`<ep>/voice_timings_<voice>.json`).

    Returns None when voice is unknown or the file is missing — staleness
    check skips gracefully.
    """
    if not voice:
        return None
    try:
        ep_dir = scenes_dir.parent  # .../segments/<ep>/
        vt = ep_dir / f"voice_timings_{voice}.json"
        return vt.stat().st_mtime if vt.exists() else None
    except Exception:
        return None

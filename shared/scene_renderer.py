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

    @property
    def n_frames(self) -> int:
        return max(1, int(round(self.duration_s * self.fps)))


# ── Layout slots ─────────────────────────────────────────────────────────────


def _layout_slots(layout: str, size: tuple[int, int]) -> dict:
    """Return {'image': (x,y,w,h), 'text': (x,y,w,h)} for the given layout.

    Coordinates are clamped to a 5% safe-area inset on each side. Some
    layouts (full_image / text_overlay_*) place layers full-bleed.
    """
    W, H = size
    if layout == "text_below":
        return {
            "image": (int(W * 0.10), int(H * 0.06), int(W * 0.80), int(H * 0.56)),
            "text":  (int(W * 0.08), int(H * 0.66), int(W * 0.84), int(H * 0.28)),
        }
    if layout == "image_below":
        return {
            "text":  (int(W * 0.08), int(H * 0.06), int(W * 0.84), int(H * 0.28)),
            "image": (int(W * 0.10), int(H * 0.38), int(W * 0.80), int(H * 0.56)),
        }
    if layout == "text_right":
        return {
            "image": (int(W * 0.05), int(H * 0.10), int(W * 0.45), int(H * 0.80)),
            "text":  (int(W * 0.55), int(H * 0.20), int(W * 0.40), int(H * 0.60)),
        }
    if layout == "text_left":
        return {
            "text":  (int(W * 0.05), int(H * 0.20), int(W * 0.40), int(H * 0.60)),
            "image": (int(W * 0.50), int(H * 0.10), int(W * 0.45), int(H * 0.80)),
        }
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
    raise ValueError(f"Unknown layout: {layout}")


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
    """Construct the SceneTimingPlan from the spec — single source of truth."""
    return SceneTimingPlan.compute(
        duration_s=spec.duration_s,
        layers={
            "image": LayerTimingRequest(
                enter_offset_s=spec.image_enter_offset_s,
                enter_duration_s=spec.enter_duration_s,
                exit_duration_s=spec.exit_duration_s,
            ),
            "text": LayerTimingRequest(
                enter_offset_s=spec.text_enter_offset_s,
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


def _fit_text_in_slot(text: str, slot: tuple[int, int, int, int],
                      font_path: Path, max_lines: int,
                      padding: int) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """Pick the largest font size where the text fits the slot."""
    sx, sy, sw, sh = slot
    inner_w = sw - 2 * padding
    inner_h = sh - 2 * padding

    lo, hi = 18, 240
    best = (ImageFont.truetype(str(font_path), lo), [text])
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        lines = _wrap_text(text, f, inner_w)
        if len(lines) > max_lines:
            hi = mid - 1
            continue
        line_h = max(f.getbbox(line)[3] - f.getbbox(line)[1] for line in lines) if lines else 0
        gap = int(line_h * 0.18)
        total_h = line_h * len(lines) + gap * max(0, len(lines) - 1)
        widths = [f.getbbox(line)[2] - f.getbbox(line)[0] for line in lines] or [0]
        if max(widths) <= inner_w and total_h <= inner_h:
            best = (f, lines)
            lo = mid + 1
        else:
            hi = mid - 1
    return best


def _render_text_layer(text: str, slot: tuple[int, int, int, int],
                       font_path: Path, color: tuple[int, int, int],
                       align: str = "center", padding: int = 32,
                       max_lines: int = 4, transparent_bg: bool = True
                       ) -> Image.Image:
    sx, sy, sw, sh = slot
    bg_color = (0, 0, 0, 0) if transparent_bg else (255, 255, 255, 255)
    layer = Image.new("RGBA", (sw, sh), bg_color)
    draw = ImageDraw.Draw(layer)

    font, lines = _fit_text_in_slot(text, slot, font_path, max_lines, padding)
    if not lines:
        return layer

    line_h = max(font.getbbox(line)[3] - font.getbbox(line)[1] for line in lines)
    gap = int(line_h * 0.18)
    total_h = line_h * len(lines) + gap * (len(lines) - 1)

    # Vertical centering inside slot
    y = (sh - total_h) // 2
    for line in lines:
        bbox = font.getbbox(line)
        line_w = bbox[2] - bbox[0]
        if align == "left":
            x = padding
        elif align == "right":
            x = sw - padding - line_w
        else:
            x = (sw - line_w) // 2
        draw.text((x - bbox[0], y - bbox[1]), line, font=font, fill=color + (255,))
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
    """
    t = frame_idx / spec.fps
    canvas = Image.new("RGB", spec.size, _hex(spec.bg_color))
    slots = _layout_slots(spec.layout, spec.size)
    if plan is None:
        plan = _build_timing_plan(spec)

    # ── Image layer (clipped to image slot) ──
    if "image" in slots and spec.image_path:
        img_state = _layer_state_at(spec, plan, t, "image")
        if img_state.opacity > 0.001:
            sx, sy, sw, sh = slots["image"]
            base = cached_image
            if base is None and Path(spec.image_path).exists():
                base = Image.open(spec.image_path).convert("RGB")
            if base is not None:
                # 1. Fit image to slot, optionally scale
                fitted = _fit_image_to_slot(base, slots["image"])
                if img_state.scale != 1.0:
                    fw, fh = fitted.size
                    new_size = (max(1, int(fw * img_state.scale)),
                                max(1, int(fh * img_state.scale)))
                    fitted = fitted.resize(new_size, Image.LANCZOS)

                # 2. Build slot-sized buffer; centre image in it + apply offset
                buf = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
                fw, fh = fitted.size
                px = (sw - fw) // 2 + img_state.dx
                py = (sh - fh) // 2 + img_state.dy
                buf.paste(fitted.convert("RGBA"), (px, py),
                          fitted.convert("RGBA"))
                # 3. Composite onto canvas at slot origin, with opacity
                _paste_with_opacity(canvas, buf, (sx, sy), img_state.opacity)

    # ── Text layer (clipped to text slot) ──
    if "text" in slots and spec.text:
        txt_state = _layer_state_at(spec, plan, t, "text")
        if txt_state.opacity > 0.001:
            sx, sy, sw, sh = slots["text"]
            # _render_text_layer already returns a slot-sized RGBA buffer
            text_layer = _render_text_layer(
                spec.text, slots["text"], _resolve_font(spec),
                _hex(spec.text_color), spec.text_align,
                spec.text_padding_px, spec.text_max_lines,
                transparent_bg=True,
            )
            # Apply transform by drawing the text into a fresh slot-sized
            # buffer at offset (dx, dy) — clips automatically
            buf = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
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
        cached_image = Image.open(spec.image_path).convert("RGB")

    # Build the timing plan once (avoids redoing the validation per-frame)
    plan = _build_timing_plan(spec)

    with tempfile.TemporaryDirectory(prefix="scene_") as tmp:
        tmp_path = Path(tmp)
        for i in range(spec.n_frames):
            img = _render_frame(spec, i, plan=plan, cached_image=cached_image)
            img.save(tmp_path / f"f_{i:04d}.png")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(spec.fps),
            "-i", str(tmp_path / "f_%04d.png"),
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "18", "-preset", "veryfast",
            "-movflags", "+faststart",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg failed: {result.stderr}")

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
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    return {"poster": poster_path, "video": video_path, "manifest": manifest_path}

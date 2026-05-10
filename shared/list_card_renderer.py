"""Animated list-card renderer — section transitions in the SimpleMindMap style.

A "list card" is a full-screen panel that introduces one item in a numbered list
(e.g. "1. They Overanalyze Simple Things") with three layers :

  ┌──────────────────────────────────────────────────────┐
  │   ▒░▒░▒░▒░  pattern background  ░▒░▒░▒░▒░▒░         │  ← layer 1
  │   ░▒░▒                                                │
  │           ┌──────────────────────────┐               │
  │           │ 1. They Overanalyze    │  ←  highlighted │  ← layer 2 (text
  │           │      Simple Things       │      bands    │       overlay)
  │           └──────────────────────────┘               │
  └──────────────────────────────────────────────────────┘

The pattern (layer 1) is animated by translating it across the canvas — over N
frames the offset slides linearly back to its starting position so the loop
seams seamlessly. Layer 2 stays fixed.

Output formats
--------------
- ``.png``  : a single static "poster" frame
- ``.mp4``  : the full animation (default 60 frames @ 30fps = 2 s, loops)
- ``.json`` : manifest with every parameter (reproducibility)

Patterns supported
------------------
- ``grid``      : square grid (matches SMM)
- ``dots``      : polka dots
- ``diagonal``  : diagonal stripes
- ``hexagons``  : honeycomb
- ``waves``     : sinusoidal horizontal lines
- ``crosses``   : small + signs scattered

All pattern functions are pure : (frame_idx, total_frames, params) → PIL.Image.
Adding a new pattern = adding a function to ``PATTERNS``.

Usage
-----
::

    from shared.list_card_renderer import render_list_card_video, ListCardSpec

    spec = ListCardSpec(
        text="1. They Overanalyze Simple Things",
        pattern="grid",
        accent_color="#FF6A00",
        bg_color="#131312",
        line_color="#262626",
        text_color="#FFFFFF",
        size=(1920, 1080),
    )
    render_list_card_video(spec, output_dir, name="v02_technique_1")
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field, asdict
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent


# ── Color helpers ────────────────────────────────────────────────────────────


def _hex(s: str) -> tuple[int, int, int]:
    s = s.lstrip("#")
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


# ── Spec ─────────────────────────────────────────────────────────────────────


@dataclass
class ListCardSpec:
    """All parameters for one list card. Persists 1:1 in the manifest."""

    text: str
    pattern: str = "grid"
    accent_color: str = "#FF6A00"
    bg_color: str = "#131312"
    line_color: str = "#262626"
    text_color: str = "#FFFFFF"
    size: tuple[int, int] = (1920, 1080)
    fps: int = 30
    duration_s: float = 2.0
    pattern_period_px: int = 80          # one tile of the pattern in px
    pattern_speed_px_per_loop: int = 80  # how far the pattern slides over the loop
    pattern_angle_deg: float = 0.0       # 0 = right, 90 = down, etc.
    text_font_path: str | None = None    # path or None → fallback to Poppins-Bold
    text_max_width_pct: float = 0.78     # text bbox width as % of canvas
    text_max_height_pct: float = 0.45    # text bbox height as % of canvas
    text_padding_px: tuple[int, int] = (28, 14)
    text_band_radius_px: int = 12
    text_letter_spacing_pct: float = 0.0
    line_gap_pct: float = 0.18           # gap between text lines as % of line height
    seed: int = 0                        # for randomness in scatter patterns

    @property
    def n_frames(self) -> int:
        return max(1, int(round(self.duration_s * self.fps)))


# ── Pattern generators ───────────────────────────────────────────────────────


def _draw_grid(draw: ImageDraw.ImageDraw, size: tuple[int, int],
               period: int, line_color: tuple[int, int, int],
               offset_x: float, offset_y: float, line_width: int = 4) -> None:
    W, H = size
    # Vertical lines
    x = -period + (offset_x % period)
    while x < W + period:
        draw.line([(int(x), 0), (int(x), H)], fill=line_color, width=line_width)
        x += period
    # Horizontal lines
    y = -period + (offset_y % period)
    while y < H + period:
        draw.line([(0, int(y)), (W, int(y))], fill=line_color, width=line_width)
        y += period


def _draw_dots(draw: ImageDraw.ImageDraw, size: tuple[int, int],
               period: int, line_color: tuple[int, int, int],
               offset_x: float, offset_y: float, dot_radius: int = 8) -> None:
    W, H = size
    y = -period + (offset_y % period)
    while y < H + period:
        x = -period + (offset_x % period)
        while x < W + period:
            draw.ellipse(
                (int(x) - dot_radius, int(y) - dot_radius,
                 int(x) + dot_radius, int(y) + dot_radius),
                fill=line_color,
            )
            x += period
        y += period


def _draw_diagonal(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                   period: int, line_color: tuple[int, int, int],
                   offset_x: float, offset_y: float, line_width: int = 4) -> None:
    W, H = size
    # Diagonals go from top-left to bottom-right ; sliding shifts them sideways
    diag_period = period * math.sqrt(2)
    # We draw lines y = x + c for many c values
    c_min = -W - H
    c_max = W + H
    c = c_min + (offset_x + offset_y) % diag_period
    while c < c_max:
        # line y = x + c → from (0, c) to (W, c+W) clipped to canvas
        p1 = (0, int(c))
        p2 = (W, int(c + W))
        draw.line([p1, p2], fill=line_color, width=line_width)
        c += diag_period


def _draw_hexagons(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                   period: int, line_color: tuple[int, int, int],
                   offset_x: float, offset_y: float, line_width: int = 4) -> None:
    """Honeycomb pattern. period = side length × 2 roughly."""
    W, H = size
    side = period / 2
    hh = side * math.sqrt(3) / 2     # row height for tight packing
    row_step = hh
    col_step = side * 1.5
    for row in range(-2, int(H / row_step) + 3):
        y_center = row * row_step + (offset_y % row_step)
        x_off = (col_step * 2 / 2) if (row % 2) else 0
        for col in range(-2, int(W / col_step) + 3):
            cx = col * col_step + x_off + (offset_x % col_step)
            cy = y_center
            # Draw a hexagon edge — connect 6 vertices
            verts = [
                (cx + side * math.cos(math.radians(60 * k)),
                 cy + side * math.sin(math.radians(60 * k)))
                for k in range(6)
            ]
            for i in range(6):
                a, b = verts[i], verts[(i + 1) % 6]
                draw.line([(int(a[0]), int(a[1])), (int(b[0]), int(b[1]))],
                          fill=line_color, width=line_width)


def _draw_waves(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                period: int, line_color: tuple[int, int, int],
                offset_x: float, offset_y: float, line_width: int = 4) -> None:
    W, H = size
    amplitude = period / 4
    wavelen = period * 2
    spacing = period
    y0 = -spacing + (offset_y % spacing)
    while y0 < H + spacing:
        pts = []
        for x in range(0, W + 4, 4):
            y = y0 + amplitude * math.sin(2 * math.pi * (x + offset_x) / wavelen)
            pts.append((x, int(y)))
        draw.line(pts, fill=line_color, width=line_width, joint="curve")
        y0 += spacing


def _draw_crosses(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                  period: int, line_color: tuple[int, int, int],
                  offset_x: float, offset_y: float, arm_len: int = 14,
                  line_width: int = 4) -> None:
    W, H = size
    y = -period + (offset_y % period)
    while y < H + period:
        x = -period + (offset_x % period)
        while x < W + period:
            cx, cy = int(x), int(y)
            draw.line([(cx - arm_len, cy), (cx + arm_len, cy)],
                      fill=line_color, width=line_width)
            draw.line([(cx, cy - arm_len), (cx, cy + arm_len)],
                      fill=line_color, width=line_width)
            x += period
        y += period


# ── Original sober patterns (5 nouveaux) ─────────────────────────────────────


def _draw_drift_dots(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                     period: int, line_color: tuple[int, int, int],
                     offset_x: float, offset_y: float, dot_radius: int = 10) -> None:
    """Sparse large dots — gives a sky-like calm. Period = spacing between dots.
    Sliding the whole field along the configured angle creates a gentle drift.
    """
    W, H = size
    # Use jittered grid so it doesn't look like a regular grid : seed is fixed
    # (deterministic across frames), positions don't change with offset.
    import random
    rng = random.Random(42)
    jitter = period * 0.30
    y = -period + (offset_y % period)
    while y < H + period:
        x = -period + (offset_x % period)
        while x < W + period:
            jx = (rng.random() - 0.5) * jitter * 2
            jy = (rng.random() - 0.5) * jitter * 2
            cx, cy = int(x + jx), int(y + jy)
            draw.ellipse(
                (cx - dot_radius, cy - dot_radius,
                 cx + dot_radius, cy + dot_radius),
                fill=line_color,
            )
            x += period
        y += period
    # Re-seed for next call so all frames share the same jitter pattern
    rng.seed(42)


def _draw_concentric_rings(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                           period: int, line_color: tuple[int, int, int],
                           offset_x: float, offset_y: float,
                           line_width: int = 4) -> None:
    """Concentric outline rings expanding outward from the centre. Animation =
    each ring grows linearly over the loop, then a new ring spawns at r=0.
    Seamless because at frame n_frames the outer ring exits & a new inner ring
    is born at r=0 — visually identical to frame 0.
    """
    W, H = size
    cx, cy = W // 2, H // 2
    max_r = int(math.hypot(W, H) / 2 + period)
    # offset_x is the shared travel; we use only its magnitude for radius growth
    travel = math.hypot(offset_x, offset_y)
    # Phase = 0..1 = how far we are along the loop
    phase = (travel / period) % 1.0
    r = phase * period
    while r < max_r:
        bbox = (cx - r, cy - r, cx + r, cy + r)
        draw.ellipse(bbox, outline=line_color, width=line_width)
        r += period


def _draw_constellation(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                        period: int, line_color: tuple[int, int, int],
                        offset_x: float, offset_y: float,
                        line_width: int = 3, dot_radius: int = 7) -> None:
    """Low-poly mesh : random points + edges between near-neighbours. Animation =
    very gentle Lissajous oscillation of every point (each one cycles within a
    small radius), creating a slow breathing effect. Seamless if the cycle is
    one period of the Lissajous : we use offset_x as the phase.
    """
    import random
    rng = random.Random(123)
    W, H = size
    # Generate ~30-40 anchor points on an oversized canvas
    n_pts = max(20, (W * H) // (period * period * 4))
    n_pts = min(n_pts, 60)
    base_pts = []
    for _ in range(n_pts):
        bx = rng.uniform(-period, W + period)
        by = rng.uniform(-period, H + period)
        # Each point has a tiny phase offset and amplitude
        ax = rng.uniform(period * 0.05, period * 0.20)
        ay = rng.uniform(period * 0.05, period * 0.20)
        ph = rng.uniform(0, 2 * math.pi)
        base_pts.append((bx, by, ax, ay, ph))

    # Phase derived from offset_x (loops every full pattern_speed)
    phase = 2 * math.pi * (offset_x / max(1, period))

    # Compute current point positions
    pts = []
    for bx, by, ax, ay, ph in base_pts:
        x = bx + math.cos(phase + ph) * ax
        y = by + math.sin(phase + ph * 1.3) * ay
        pts.append((x, y))

    # Connect each point to its 2 nearest neighbours
    threshold = period * 1.6
    for i, (x1, y1) in enumerate(pts):
        # Find neighbours within threshold
        for j in range(i + 1, len(pts)):
            x2, y2 = pts[j]
            d = math.hypot(x2 - x1, y2 - y1)
            if d < threshold:
                draw.line([(int(x1), int(y1)), (int(x2), int(y2))],
                          fill=line_color, width=line_width)
    # Draw points on top
    for x, y in pts:
        cx, cy = int(x), int(y)
        draw.ellipse(
            (cx - dot_radius, cy - dot_radius,
             cx + dot_radius, cy + dot_radius),
            fill=line_color,
        )


def _draw_topo_contours(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                        period: int, line_color: tuple[int, int, int],
                        offset_x: float, offset_y: float,
                        line_width: int = 4) -> None:
    """Topographic-style contour curves stacked vertically. Each curve is a
    sinusoid with the same wavelength but shifted phase — animation = phase
    sliding horizontally. Sober and elegant.
    """
    W, H = size
    spacing = max(20, period // 2)
    wavelen = period * 4
    amplitude = period * 0.35
    # Phase shift moves with offset_x
    base_phase = (offset_x / wavelen) * 2 * math.pi
    # Each row gets its own phase offset that depends on its y position so
    # consecutive rows don't move in lockstep
    y0 = -spacing
    while y0 < H + spacing:
        row_phase = base_phase + (y0 / spacing) * 0.18
        pts = []
        for x in range(0, W + 4, 4):
            y = y0 + amplitude * math.sin(2 * math.pi * x / wavelen + row_phase)
            pts.append((x, int(y)))
        draw.line(pts, fill=line_color, width=line_width, joint="curve")
        y0 += spacing


def _draw_soft_grid_dots(draw: ImageDraw.ImageDraw, size: tuple[int, int],
                         period: int, line_color: tuple[int, int, int],
                         offset_x: float, offset_y: float,
                         dot_radius: int = 6) -> None:
    """Sparse refined grid of small dots at intersections (no lines). Slides
    diagonally. The sober alternative to a full grid — much less visual weight.
    """
    W, H = size
    y = -period + (offset_y % period)
    while y < H + period:
        x = -period + (offset_x % period)
        while x < W + period:
            cx, cy = int(x), int(y)
            draw.ellipse(
                (cx - dot_radius, cy - dot_radius,
                 cx + dot_radius, cy + dot_radius),
                fill=line_color,
            )
            x += period
        y += period


PATTERNS = {
    # Sober originals (recommended defaults for Petit Malin)
    "drift_dots":       _draw_drift_dots,
    "concentric_rings": _draw_concentric_rings,
    "constellation":    _draw_constellation,
    "topo_contours":    _draw_topo_contours,
    "soft_grid_dots":   _draw_soft_grid_dots,
    # SMM-style legacy patterns (kept for back-compat / ad-hoc)
    "grid":     _draw_grid,
    "dots":     _draw_dots,
    "diagonal": _draw_diagonal,
    "hexagons": _draw_hexagons,
    "waves":    _draw_waves,
    "crosses":  _draw_crosses,
}


# ── Text wrapping ────────────────────────────────────────────────────────────


def _wrap_text(text: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    """Greedy word wrap : never breaks words, fits each line in max_w pixels."""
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


def _resolve_font(spec: ListCardSpec) -> Path:
    """Resolve the text font for the list card.

    Defaults to Poppins-Medium (regular-weight, not bold) per user feedback :
    list-card titles read better when not over-emphasised. Falls back to
    Bold then Quicksand-Variable if Medium is missing.
    """
    if spec.text_font_path:
        return Path(spec.text_font_path)
    candidates = [
        ROOT / "projects" / "microlearning_youtube" / "youtube_preview" / "_shared" / "fonts" / "Poppins-Medium.ttf",
        ROOT / "projects" / "microlearning_youtube" / "youtube_preview" / "_shared" / "fonts" / "Poppins-Bold.ttf",
        ROOT / "projects" / "microlearning_youtube" / "youtube_preview" / "_shared" / "fonts" / "Quicksand-Variable.ttf",
    ]
    for c in candidates:
        if c.exists():
            return c
    raise FileNotFoundError("No Poppins-Medium.ttf, Poppins-Bold.ttf, or Quicksand-Variable.ttf found")


def _fit_font(text_lines: list[str], font_path: Path,
              max_w: int, max_h: int, line_gap_pct: float) -> ImageFont.FreeTypeFont:
    """Binary-search the largest font size where all wrapped lines fit."""
    lo, hi = 24, 400
    best = ImageFont.truetype(str(font_path), lo)
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        line_h = max(f.getbbox(line)[3] - f.getbbox(line)[1] for line in text_lines)
        gap = int(line_h * line_gap_pct)
        total_h = line_h * len(text_lines) + gap * (len(text_lines) - 1)
        widths = [f.getbbox(line)[2] - f.getbbox(line)[0] for line in text_lines]
        if max(widths) <= max_w and total_h <= max_h:
            best = f
            lo = mid + 1
        else:
            hi = mid - 1
    return best


# ── Frame builder ────────────────────────────────────────────────────────────


def _render_frame(spec: ListCardSpec, frame_idx: int) -> Image.Image:
    """Render one frame (frame_idx in [0, n_frames)). Pattern slides linearly
    over the loop; offset returns to start at frame n_frames so loop is seamless.
    """
    W, H = spec.size
    bg = _hex(spec.bg_color)
    line = _hex(spec.line_color)
    accent = _hex(spec.accent_color)
    text_color = _hex(spec.text_color)

    img = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(img)

    # Pattern offset : 0 → pattern_speed_px_per_loop over n_frames
    progress = frame_idx / max(1, spec.n_frames)
    travel = spec.pattern_speed_px_per_loop * progress
    angle = math.radians(spec.pattern_angle_deg)
    offset_x = math.cos(angle) * travel
    offset_y = math.sin(angle) * travel

    pattern_fn = PATTERNS.get(spec.pattern, _draw_grid)
    pattern_fn(draw, (W, H), spec.pattern_period_px, line, offset_x, offset_y)

    # Text overlay : wrapped lines, each with a coloured band background
    font_path = _resolve_font(spec)
    max_text_w = int(W * spec.text_max_width_pct)
    max_text_h = int(H * spec.text_max_height_pct)

    # First wrap with a generous size, then size down as needed to fit max_h
    # We need to wrap-then-fit iteratively. Simpler : start at huge size, wrap,
    # then shrink until it fits.
    # Iterate : try size, wrap, check height. Binary search.
    lo, hi = 24, 400
    best_font = ImageFont.truetype(str(font_path), lo)
    best_lines = [spec.text]
    while lo <= hi:
        mid = (lo + hi) // 2
        f = ImageFont.truetype(str(font_path), mid)
        lines = _wrap_text(spec.text, f, max_text_w)
        line_h = max(f.getbbox(line)[3] - f.getbbox(line)[1] for line in lines)
        gap = int(line_h * spec.line_gap_pct)
        total_h = line_h * len(lines) + gap * (len(lines) - 1)
        widths = [f.getbbox(line)[2] - f.getbbox(line)[0] for line in lines]
        # We add 2× horizontal padding to the widest line for the band
        widest_with_pad = max(widths) + 2 * spec.text_padding_px[0]
        if widest_with_pad <= max_text_w * 1.05 and total_h <= max_text_h:
            best_font = f
            best_lines = lines
            lo = mid + 1
        else:
            hi = mid - 1

    line_h = max(best_font.getbbox(line)[3] - best_font.getbbox(line)[1]
                 for line in best_lines)
    gap = int(line_h * spec.line_gap_pct)
    total_h = line_h * len(best_lines) + gap * (len(best_lines) - 1)

    # Vertical centre
    y = (H - total_h) // 2

    pad_x, pad_y = spec.text_padding_px
    radius = spec.text_band_radius_px

    for line in best_lines:
        bbox = best_font.getbbox(line)
        text_w = bbox[2] - bbox[0]
        # Horizontal centre
        x = (W - text_w) // 2
        # Highlight band (rounded rectangle behind text)
        band_box = (
            x - pad_x,
            y - pad_y,
            x + text_w + pad_x,
            y + line_h + pad_y,
        )
        draw.rounded_rectangle(band_box, radius=radius, fill=accent)
        # Text on top of band, centered within the line height
        # Subtract bbox top (font ascender padding) so text sits visually on the band
        draw.text((x - bbox[0], y - bbox[1]), line, font=best_font, fill=text_color)
        y += line_h + gap

    return img


# ── Public API ───────────────────────────────────────────────────────────────


def render_poster(spec: ListCardSpec, output_path: Path,
                  poster_frame: int = 0) -> Path:
    """Render one static frame to PNG (the "poster" — by default the very first
    frame; pass poster_frame=spec.n_frames//2 for a mid-loop snapshot)."""
    img = _render_frame(spec, poster_frame)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG", optimize=True)
    return output_path


def render_video(spec: ListCardSpec, output_path: Path,
                 keep_frames: bool = False) -> Path:
    """Render the full N-frame loop to MP4 via ffmpeg.

    Returns the MP4 path. If keep_frames=True, also leaves the PNG sequence
    next to the MP4 (in a `_frames/` subdir).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="listcard_") as tmp:
        tmp_path = Path(tmp)
        for i in range(spec.n_frames):
            img = _render_frame(spec, i)
            img.save(tmp_path / f"f_{i:04d}.png")
        # Encode H.264 yuv420p for max compat
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-framerate", str(spec.fps),
            "-i", str(tmp_path / "f_%04d.png"),
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "veryfast",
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


def render_list_card(spec: ListCardSpec, output_dir: Path, name: str,
                     keep_frames: bool = False) -> dict:
    """Render the trio (poster PNG, animated MP4, manifest JSON).

    Returns a dict with the paths produced. Manifest contains every spec
    parameter so the same card can be regenerated bit-for-bit.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    poster_path = output_dir / f"{name}_poster.png"
    video_path = output_dir / f"{name}.mp4"
    manifest_path = output_dir / f"{name}_manifest.json"

    render_poster(spec, poster_path, poster_frame=spec.n_frames // 4)
    render_video(spec, video_path, keep_frames=keep_frames)

    manifest = {
        "name": name,
        "spec": asdict(spec),
        "outputs": {
            "poster": poster_path.name,
            "video": video_path.name,
        },
        "renderer_version": 1,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False))

    return {
        "poster": poster_path,
        "video": video_path,
        "manifest": manifest_path,
    }

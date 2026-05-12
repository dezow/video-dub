"""Regression tests for shared.scene_renderer layout slots + ink_to_alpha gating.

Two invariants this suite locks down:

  1. **Backwards-compat at image_size_pct=100**. Every cohabit layout MUST
     return slots bit-for-bit identical to the pre-refactor hardcoded
     geometry. If this breaks, all already-rendered MP4s of v02-v08 would
     drift visually on the next re-render.

  2. **image_size_pct effect**. At 80% and 130%, the image slot must scale
     around its centre and the text slot must shrink/grow accordingly.
     Full-bleed layouts must ignore the parameter entirely.

  3. **_ink_to_alpha gating**. Only grayscale ink-on-white triggers the
     luminance→alpha conversion. Colored bitmaps (word-images, colored
     illustrations) must keep their colors. Without this gate, word-images
     rendered "negative/inverted" — the 2026-05-11 bug.

Run with: `.venv/bin/python -m pytest tests/test_scene_renderer_layout.py -v`
"""
from __future__ import annotations

from PIL import Image, ImageDraw

from shared.scene_renderer import (
    _has_real_alpha,
    _is_grayscale_image,
    _layout_slots,
)


# ── 1. Backwards-compat at 100% ────────────────────────────────────────────


def _expected_slots_at_100(layout, W=1920, H=1080):
    """The exact pre-refactor slots, hand-extracted from scene_renderer's
    original hardcoded coefficients. Any drift here = production regression.
    """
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
    raise ValueError(f"unknown layout: {layout}")


def test_backwards_compat_text_below():
    s = _layout_slots("text_below", (1920, 1080), 100)
    e = _expected_slots_at_100("text_below")
    assert s["image"] == e["image"], f"image regression: {s['image']} != {e['image']}"
    assert s["text"] == e["text"], f"text regression: {s['text']} != {e['text']}"


def test_backwards_compat_image_below():
    s = _layout_slots("image_below", (1920, 1080), 100)
    e = _expected_slots_at_100("image_below")
    assert s["image"] == e["image"]
    assert s["text"] == e["text"]


def test_backwards_compat_text_right():
    s = _layout_slots("text_right", (1920, 1080), 100)
    e = _expected_slots_at_100("text_right")
    assert s["image"] == e["image"]
    assert s["text"] == e["text"]


def test_backwards_compat_text_left():
    s = _layout_slots("text_left", (1920, 1080), 100)
    e = _expected_slots_at_100("text_left")
    assert s["image"] == e["image"]
    assert s["text"] == e["text"]


def test_full_image_ignores_size_pct():
    """full_image and overlay layouts must ignore image_size_pct."""
    for layout in ("full_image", "text_overlay_bottom", "text_overlay_top"):
        s100 = _layout_slots(layout, (1920, 1080), 100)
        s150 = _layout_slots(layout, (1920, 1080), 150)
        assert s100 == s150, f"{layout} drifted at 150%: {s150}"


# ── 2. Scaling actually works at != 100 ────────────────────────────────────


def test_text_below_at_120_pct_image_grows():
    """At 120%, the image slot must grow and text slot must shrink."""
    s100 = _layout_slots("text_below", (1920, 1080), 100)
    s120 = _layout_slots("text_below", (1920, 1080), 120)
    assert s120["image"][2] > s100["image"][2], "image width should grow"
    assert s120["image"][3] > s100["image"][3], "image height should grow"
    assert s120["text"][3] < s100["text"][3], "text height should shrink"


def test_text_below_at_80_pct_image_shrinks():
    s100 = _layout_slots("text_below", (1920, 1080), 100)
    s80 = _layout_slots("text_below", (1920, 1080), 80)
    assert s80["image"][2] < s100["image"][2], "image width should shrink"
    assert s80["image"][3] < s100["image"][3], "image height should shrink"
    assert s80["text"][3] > s100["text"][3], "text height should grow"


def test_text_right_at_130_pct_horizontal():
    """For horizontal cohabit layouts, image WIDTH grows + text WIDTH shrinks."""
    s100 = _layout_slots("text_right", (1920, 1080), 100)
    s130 = _layout_slots("text_right", (1920, 1080), 130)
    assert s130["image"][2] > s100["image"][2]
    assert s130["text"][2] < s100["text"][2]


def test_image_size_pct_clamped():
    """Values outside [60, 150] are clamped by the SceneSpec calibration
    loader. _layout_slots internally clamps to [0.4, 1.6] = [40, 160].
    Confirm extreme values don't crash.
    """
    s_low = _layout_slots("text_below", (1920, 1080), 30)
    s_hi = _layout_slots("text_below", (1920, 1080), 200)
    # Just verify they produce valid non-negative slots within canvas.
    for s in (s_low, s_hi):
        ix, iy, iw, ih = s["image"]
        assert 0 <= ix and iw > 0 and 0 <= iy and ih > 0


# ── 3. _ink_to_alpha gating helpers ─────────────────────────────────────────


def test_is_grayscale_detects_white_with_black_ink():
    """A B&W ink-on-white image → True."""
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.line([(0, 0), (200, 200)], fill=(0, 0, 0), width=8)
    d.text((50, 50), "test", fill=(0, 0, 0))
    assert _is_grayscale_image(img) is True


def test_is_grayscale_detects_word_image_as_NOT_grayscale():
    """A word-image (orange bg + white text) → False (it's colored).
    This is the gate that prevents the "negative/inverted" bug.
    """
    img = Image.new("RGB", (200, 200), (255, 106, 0))  # #FF6A00 orange
    d = ImageDraw.Draw(img)
    d.text((50, 80), "PAS ENVIE", fill=(255, 255, 255))
    assert _is_grayscale_image(img) is False


def test_is_grayscale_detects_colored_illustration_as_NOT_grayscale():
    """A colored undraw-style illustration → False."""
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rectangle([(40, 40), (160, 160)], fill=(50, 150, 220))  # blue square
    d.ellipse([(60, 60), (140, 140)], fill=(255, 200, 80))    # yellow circle
    assert _is_grayscale_image(img) is False


def test_has_real_alpha_detects_transparent_svg():
    """An RGBA image with varied alpha (true transparency) → True."""
    img = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([(20, 20), (80, 80)], fill=(255, 0, 0, 255))
    assert _has_real_alpha(img) is True


def test_has_real_alpha_returns_false_on_RGB():
    img = Image.new("RGB", (100, 100), (255, 0, 0))
    assert _has_real_alpha(img) is False


def test_has_real_alpha_returns_false_on_RGBA_flat_alpha():
    """RGBA but alpha is uniform 255 → False (not a real transparency channel)."""
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
    assert _has_real_alpha(img) is False

"""shared/image_bg_normalize.py
────────────────────────────────────────────────────────────────────────────
Background pure-white normalization for GenAI images used in composites.

Why : Klein 4B and Flux 2 outputs commonly have a slightly-off-white
background (cream / pale gray due to JPEG-like compression and VAE rounding,
typically R,G,B ≈ 240-254 instead of 255,255,255). When such an image is
pasted next to a pure-white panel in a composite (e.g. thumbnail left-half
title block on #FFFFFF), the seam is visible as a soft gray rectangle.

The fix is trivial : push any near-white pixel (R,G,B ≥ threshold) to pure
(255,255,255). Done.

⚠️ The user has flagged this multiple times. The helper has existed for
months in `petitmalin_auto/pipeline/klein_images.py` and `tools/klein_tuning_variants.py`
and `workspace/.cache/thumb_right_images.py`, but each compositor reinvents
it (or forgets to call it). This module is the SINGLE canonical home.

Usage:
    from shared.image_bg_normalize import normalize_to_pure_white, normalize_image

    # In-place (modifies file on disk) — for generated assets at write time:
    normalize_to_pure_white(out_path, threshold=235)

    # Pure-function (returns a new PIL.Image, doesn't touch the source) —
    # for compositors that paste pre-existing PNGs:
    normalized_img = normalize_image(pil_image, threshold=235)
    canvas.paste(normalized_img, (x, y))

⚠️ CLAUDE.md §IMAGE BG NORMALIZE forbids skipping this step in any
composite where a GenAI image touches a pure-white panel.
"""
from __future__ import annotations

from pathlib import Path
from typing import Union

import numpy as np
from PIL import Image


def normalize_image(img: Image.Image, threshold: int = 235) -> Image.Image:
    """Return a NEW PIL.Image with all near-white pixels pushed to pure (255,255,255).

    Args:
        img: source PIL Image (any mode — converted to RGB internally if needed).
        threshold: pixel value (per channel) at or above which a pixel is
                   considered "near white" and snapped to pure 255,255,255.
                   235 is the canon default (matches Klein/Flux distribution).

    Returns:
        New RGB Image with normalized background. Original is untouched.
    """
    if img.mode != "RGB":
        img = img.convert("RGB")
    arr = np.asarray(img)
    near_white = (arr >= threshold).all(axis=-1)
    out = arr.copy()
    out[near_white] = [255, 255, 255]
    return Image.fromarray(out, "RGB")


def normalize_to_pure_white(path: Union[str, Path], threshold: int = 235) -> None:
    """In-place : load PNG, normalize, overwrite. For asset generation pipelines.

    Args:
        path: file path to a PNG (will be overwritten in place).
        threshold: see `normalize_image`.

    Use this in image generation scripts (klein_images, flux gen, etc.)
    immediately after saving the raw output, so all consumers downstream
    receive a pure-white-background asset.
    """
    p = Path(path)
    img = Image.open(p)
    norm = normalize_image(img, threshold=threshold)
    norm.save(p)


def is_pure_white_bg(img: Image.Image, sample_corners: bool = True) -> bool:
    """Quick check : returns True iff the image background is pure white.

    Samples 4 corner regions (top-left, top-right, bottom-left, bottom-right)
    of size 20×20 and verifies each contains a majority of (255,255,255) pixels.
    Use as a post-condition assert in compositors.
    """
    if img.mode != "RGB":
        img = img.convert("RGB")
    w, h = img.size
    s = 20  # corner sample size
    corners = [(0, 0), (w - s, 0), (0, h - s), (w - s, h - s)]
    for x, y in corners:
        region = np.asarray(img.crop((x, y, x + s, y + s)))
        pure_white = (region == [255, 255, 255]).all(axis=-1).sum()
        total = s * s
        if pure_white / total < 0.95:  # 95% of corner must be pure white
            return False
    return True


def assert_pure_white_bg(img_or_path) -> None:
    """Raise if background is not pure white. For pipeline guards."""
    img = Image.open(img_or_path) if isinstance(img_or_path, (str, Path)) else img_or_path
    if not is_pure_white_bg(img):
        raise ValueError(
            f"Image background is not pure white (cream/gray detected in corners). "
            f"Run `normalize_to_pure_white()` first. Path: {img_or_path if isinstance(img_or_path, (str, Path)) else '<in-memory>'}"
        )

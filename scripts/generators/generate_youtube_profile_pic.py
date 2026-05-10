#!/usr/bin/env python3
"""Generate the YouTube profile picture — square 800x800, brain centred.

Reuses the brain glyph from generate_youtube_banner.py. The picture is
rendered as a square; YouTube renders it as a circle in the channel header
(~98 px on desktop). The brain stays inside the circular safe zone.

Usage::

    python scripts/generators/generate_youtube_profile_pic.py \\
        --variant v1_doodle_minimal --bg "#FF6A00" --fg "#000000"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from scripts.generators.generate_youtube_banner import _draw_brain, _hex

PROJECT = "microlearning_youtube"
PREVIEW = ROOT / "projects" / PROJECT / "youtube_preview"

SIZE = 800


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--variant", default="v1_doodle_minimal")
    p.add_argument("--bg", default="#FF6A00")
    p.add_argument("--fg", default="#000000")
    args = p.parse_args()

    bg, fg = _hex(args.bg), _hex(args.fg)
    img = Image.new("RGB", (SIZE, SIZE), bg)
    draw = ImageDraw.Draw(img)

    # Brain takes ~70% of the size, centred. Inside YouTube's circular crop
    # the visible diameter is `SIZE`, so brain ≤ 0.7*SIZE keeps margin.
    brain_size = int(SIZE * 0.72)
    _draw_brain(draw, SIZE // 2, SIZE // 2, brain_size, fg, bg_color=bg)

    out = PREVIEW / "variants" / args.variant / "assets" / "profile_pic.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "PNG", optimize=True)
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB, {SIZE}x{SIZE})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

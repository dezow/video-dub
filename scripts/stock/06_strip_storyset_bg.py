"""Strip the <g id="background-complete">...</g> group from Storyset SVGs.

2252/2253 of Storyset pana SVGs have this wrapper for the background.
Removing it leaves the character/illustration on a transparent canvas.

Output : workspace/.cache/stock/S/storyset_pana_clean/{slug}-{id}.svg
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
SRC = ROOT / "workspace" / ".cache" / "stock" / "S" / "storyset" / "pana"
DST = ROOT / "workspace" / ".cache" / "stock" / "S" / "storyset_pana_clean"
DST.mkdir(parents=True, exist_ok=True)

# Strip any <g id="background-*">...</g> group (Storyset has -complete + -simple)
_BG_RE = re.compile(r'<g id="background-[a-z-]+">.*?</g>(?=\s*<g|\s*</svg>)', re.DOTALL)


def strip_one(src_path: Path, dst_path: Path) -> bool:
    try:
        text = src_path.read_text(encoding="utf-8")
        new = _BG_RE.sub("", text)
        dst_path.write_text(new, encoding="utf-8")
        return new != text
    except Exception as e:
        print(f"  err {src_path.name}: {e}", flush=True)
        return False


def main():
    svgs = sorted(SRC.glob("*.svg"))
    print(f"Stripping bg from {len(svgs)} Storyset pana SVGs…", flush=True)
    n_stripped = 0
    for s in svgs:
        if strip_one(s, DST / s.name):
            n_stripped += 1
    print(f"Done : {n_stripped} bg-stripped / {len(svgs)} total. Output → {DST}", flush=True)


if __name__ == "__main__":
    main()

"""Extract <svg>...</svg> from React TSX components → real SVG files on disk.

Targets:
  - workspace/.cache/stock/S/_raw_clones/open_doodles_react/src/components/*.tsx → 33 SVGs
  - workspace/.cache/stock/S/_raw_clones/open-peeps/lib/**/*.tsx → 173 part-SVGs

Substitutes the {ink} / {accent} / {DEFAULT_INK} / {DEFAULT_ACCENT} placeholders
with literal hex colors so the resulting SVGs render standalone.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

STOCK = Path("/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/stock/S/_raw_clones")
OUT_DOODLES = STOCK / "open_doodles_extracted"
OUT_PEEPS = STOCK / "open_peeps_extracted"

INK = "#1F1F1F"
ACCENT = "#FFB85C"

# Quote-aware replacements: handle {color}, {DEFAULT_*}, "accent"/"ink", color={...}
SUBSTS = [
    ("{ink}", INK),
    ("{accent}", ACCENT),
    ("{DEFAULT_INK}", INK),
    ("{DEFAULT_ACCENT}", ACCENT),
    ("DEFAULT_INK", f'"{INK}"'),
    ("DEFAULT_ACCENT", f'"{ACCENT}"'),
    ('fill={accent}', f'fill="{ACCENT}"'),
    ('fill={ink}', f'fill="{INK}"'),
    ('stroke={accent}', f'stroke="{ACCENT}"'),
    ('stroke={ink}', f'stroke="{INK}"'),
    ('fillRule="evenodd"', 'fill-rule="evenodd"'),
    ('strokeWidth="1"', 'stroke-width="1"'),
    ('strokeLinecap="round"', 'stroke-linecap="round"'),
    ('strokeLinejoin="round"', 'stroke-linejoin="round"'),
    ('xmlnsXlink', 'xmlns:xlink'),
    ('clipRule="evenodd"', 'clip-rule="evenodd"'),
    ('clipPath="url', 'clip-path="url'),
    ('strokeDasharray', 'stroke-dasharray'),
    ('vectorEffect', 'vector-effect'),
]


SVG_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.DOTALL)


def _sanitize_svg(svg: str) -> str:
    for old, new in SUBSTS:
        svg = svg.replace(old, new)
    # Strip any remaining {variableName} expressions defensively
    svg = re.sub(r"\{[a-zA-Z_][a-zA-Z0-9_.]*\}", '""', svg)
    return svg


def extract_from(tsx_path: Path, out_dir: Path, slug_prefix: str = "") -> Path | None:
    src = tsx_path.read_text(encoding="utf-8", errors="ignore")
    m = SVG_RE.search(src)
    if not m:
        return None
    svg = _sanitize_svg(m.group(0))
    # Ensure xmlns is present
    if 'xmlns=' not in svg.split('>', 1)[0]:
        svg = svg.replace('<svg', '<svg xmlns="http://www.w3.org/2000/svg"', 1)
    stem = tsx_path.stem
    out_name = f"{slug_prefix}{stem}.svg" if slug_prefix else f"{stem}.svg"
    out_path = out_dir / out_name
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")
    return out_path


def main():
    # ── Open Doodles ──
    doodles_src = STOCK / "open_doodles_react" / "src" / "components"
    n_doodles = 0
    if doodles_src.exists():
        for tsx in doodles_src.glob("*.tsx"):
            if tsx.name in ("utils.tsx", "index.tsx"):
                continue
            if extract_from(tsx, OUT_DOODLES):
                n_doodles += 1
    print(f"Open Doodles : extracted {n_doodles} SVGs → {OUT_DOODLES}")

    # ── Open Peeps (parts) ──
    peeps_lib = STOCK / "open-peeps" / "lib"
    n_peeps = 0
    if peeps_lib.exists():
        for tsx in peeps_lib.rglob("*.tsx"):
            if tsx.name in ("Effigy.tsx", "utils.tsx", "index.tsx"):
                continue
            # Group dir prefix into slug (head/face/body/etc.)
            try:
                category = tsx.relative_to(peeps_lib).parts[0]
            except Exception:
                category = ""
            prefix = f"{category}_" if category else ""
            if extract_from(tsx, OUT_PEEPS, slug_prefix=prefix):
                n_peeps += 1
    print(f"Open Peeps   : extracted {n_peeps} SVGs → {OUT_PEEPS}")


if __name__ == "__main__":
    main()

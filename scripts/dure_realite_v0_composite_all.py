"""Compose all bg images in the manifest into a Dure Réalité composite PNG.

For each entry in `_image_manifest.json`, render a composite using the
canonical `shorts_001_5_verites_naivete.json` script. Output stored as
`composite_<id>.png` next to the bg image.

Also generates a 4×N grid comparison PNG per method for fast user scan.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts._image_manifest import list_all  # noqa: E402
from shared.shorts.composite_card_renderer import render_composite  # noqa: E402

PROJECT_DIR = ROOT / "projects/dure_realite"
STRAT_DIR = PROJECT_DIR / "_strategies/B_flux2"
DA = json.loads((PROJECT_DIR / "config.json").read_text())["da"]


def _load_script(path: Path) -> dict:
    return json.loads(path.read_text())


def compose_all(figure_dependent_attribution: bool = True) -> dict[str, list[Path]]:
    """Render a composite for every image in the manifest. Returns
    {method: [composite_paths]}."""
    base_script = _load_script(
        PROJECT_DIR / "scripts/shorts_001_5_verites_naivete.json"
    )
    entries = list_all(STRAT_DIR)
    by_method: dict[str, list[Path]] = {}
    for entry in entries:
        if entry.get("verdict") == "rejected":
            continue
        bg_path = STRAT_DIR / entry["file"]
        if not bg_path.exists():
            print(f"  ⚠ skip {entry['id']} (file missing: {bg_path})")
            continue
        # Build per-image script
        script = dict(base_script)
        script["focus"] = "right"
        script["mirror_bg"] = False
        if figure_dependent_attribution and entry.get("subject"):
            # Use the subject name in the conclusion
            subject = entry["subject"]
            # Extract first proper name (e.g. "Lao Tzu, ...")
            short_name = subject.split(",")[0].split("(")[0].strip()
            script["conclusion"] = f"— {short_name}"
        out = STRAT_DIR / f"composite_{entry['id']}.png"
        try:
            render_composite(bg_path, script, DA, out, PROJECT_DIR)
            by_method.setdefault(entry.get("method", "?"), []).append(out)
            print(f"  ✓ {entry['id']:<35} → composite_{entry['id']}.png")
        except Exception as e:
            print(f"  ✗ {entry['id']}: {e}")
    return by_method


def build_grids(by_method: dict[str, list[Path]]) -> dict[str, Path]:
    """Build one comparison grid PNG per method (1 row × N cols)."""
    out_paths = {}
    for method, paths in by_method.items():
        if not paths:
            continue
        # Resize each composite to 540×960 (half size) for grid
        thumbs = []
        for p in paths:
            im = Image.open(p).convert("RGB")
            im = im.resize((360, 640), Image.LANCZOS)
            thumbs.append(im)
        N = len(thumbs)
        grid_w = N * 360 + (N - 1) * 16
        grid = Image.new("RGB", (grid_w, 640), (10, 10, 10))
        x = 0
        for thumb in thumbs:
            grid.paste(thumb, (x, 0))
            x += 360 + 16
        out = STRAT_DIR / f"_grid_{method}.png"
        grid.save(out, "PNG", optimize=True)
        print(f"  ✓ grid {method:<25} ({N} thumbs) → {out.name}")
        out_paths[method] = out
    return out_paths


def main():
    print(f"=== Compose all from _image_manifest.json ===")
    by_method = compose_all()
    print(f"\n=== Build comparison grids per method ===")
    grids = build_grids(by_method)
    print(f"\n=== Done ===")
    print(f"  Methods: {list(by_method)}")
    print(f"  Total composites: {sum(len(v) for v in by_method.values())}")
    print(f"  Grids: {len(grids)}")


if __name__ == "__main__":
    main()

"""Re-rasterize existing 224×224 thumb PNGs as RGBA (preserve SVG transparency).

Previous pass saved as RGB (`convert("RGB")`) which flattened alpha → black bg.
This script re-renders ALL assets currently in catalog as RGBA PNG.

Run :
    .venv/bin/python scripts/stock/08_rerasterize_thumbs_rgba.py
"""
from __future__ import annotations

import io
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
THUMB_CACHE = ROOT / "workspace" / ".cache" / "stock_thumbs"


def rasterize_rgba(args: tuple[int, str, str]) -> tuple[int, bool]:
    asset_id, local_path, file_format = args
    out = THUMB_CACHE / f"{asset_id}.png"
    src = ROOT / local_path
    if not src.exists():
        return (asset_id, False)
    try:
        if file_format == "svg":
            import cairosvg
            png_bytes = cairosvg.svg2png(url=str(src), output_width=224, output_height=224)
            with Image.open(io.BytesIO(png_bytes)) as im:
                im = im.convert("RGBA")
                im.save(out, "PNG", optimize=True)
        else:
            with Image.open(src) as im:
                im = im.convert("RGBA")
                im.thumbnail((224, 224))
                bg = Image.new("RGBA", (224, 224), (255, 255, 255, 0))
                bg.paste(im, ((224 - im.width) // 2, (224 - im.height) // 2), im)
                bg.save(out, "PNG", optimize=True)
        return (asset_id, True)
    except Exception:
        return (asset_id, False)


def main():
    from shared.stock.catalog import db
    with db() as conn:
        rows = conn.execute("SELECT id, local_path, file_format FROM assets ORDER BY id").fetchall()
    total = len(rows)
    print(f"Re-rasterizing {total} thumbs as RGBA...", flush=True)

    args_list = [(r["id"], r["local_path"], r["file_format"]) for r in rows]
    n_ok = 0
    n_err = 0
    t0 = time.time()

    with ProcessPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(rasterize_rgba, a) for a in args_list]
        done = 0
        for fut in as_completed(futures):
            aid, ok = fut.result()
            done += 1
            if ok:
                n_ok += 1
            else:
                n_err += 1
            if done % 500 == 0:
                elapsed = time.time() - t0
                rate = done / max(1, elapsed)
                eta = (total - done) / max(1, rate)
                print(f"  {done}/{total} · {rate:.0f}/sec · ETA {eta/60:.1f} min", flush=True)
    elapsed = time.time() - t0
    print(f"\nDONE : {n_ok} ok, {n_err} err in {elapsed:.0f}s ({n_ok/elapsed:.0f}/sec)", flush=True)


if __name__ == "__main__":
    main()

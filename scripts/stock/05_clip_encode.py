"""CLIP encode all catalog assets.

Pipeline :
1. For each asset (SVG or PNG), rasterize to 224×224 PNG cache in
   workspace/.cache/stock_thumbs/{id}.png
2. Batch-encode the PNGs via OpenCLIP ViT-L-14
3. Store 768-dim embedding as BLOB in assets.clip_embedding

Usage :
    .venv/bin/python scripts/stock/05_clip_encode.py [--limit N]
"""
from __future__ import annotations

import argparse
import io
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
THUMB_CACHE = ROOT / "workspace" / ".cache" / "stock_thumbs"
THUMB_CACHE.mkdir(parents=True, exist_ok=True)


def rasterize_one(asset_id: int, local_path: str, file_format: str) -> tuple[int, str | None]:
    """Rasterize asset → 224×224 RGBA PNG (preserves transparency for SVGs).

    Returns (asset_id, png_path or None).
    """
    out = THUMB_CACHE / f"{asset_id}.png"
    if out.exists() and out.stat().st_size > 100:
        return (asset_id, str(out))
    src = ROOT / local_path
    if not src.exists():
        return (asset_id, None)
    try:
        if file_format == "svg":
            import cairosvg
            png_bytes = cairosvg.svg2png(url=str(src), output_width=224, output_height=224)
            # Keep RGBA so transparent SVGs display correctly in the gallery.
            with Image.open(io.BytesIO(png_bytes)) as im:
                im = im.convert("RGBA")
                im.save(out, "PNG", optimize=True)
        else:
            with Image.open(src) as im:
                im = im.convert("RGBA")
                im.thumbnail((224, 224))
                # Pad to 224x224 with transparent bg
                bg = Image.new("RGBA", (224, 224), (255, 255, 255, 0))
                bg.paste(im, ((224 - im.width) // 2, (224 - im.height) // 2), im)
                bg.save(out, "PNG", optimize=True)
        return (asset_id, str(out))
    except Exception:
        return (asset_id, None)


def rasterize_batch(rows: list[tuple[int, str, str]], workers: int = 8) -> dict[int, str]:
    """Rasterize a batch of assets in parallel."""
    paths: dict[int, str] = {}
    n = len(rows)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(rasterize_one, *r) for r in rows]
        done = 0
        for fut in as_completed(futures):
            aid, p = fut.result()
            if p:
                paths[aid] = p
            done += 1
            if done % 500 == 0:
                print(f"  rasterized {done}/{n}", flush=True)
    return paths


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--batch-size", type=int, default=128)
    p.add_argument("--model", default="ViT-L-14")
    p.add_argument("--pretrained", default="laion2b_s32b_b82k")
    p.add_argument("--gpu", type=int, default=0)
    args = p.parse_args()

    from shared.stock.catalog import db
    import open_clip

    device = f"cuda:{args.gpu}" if torch.cuda.is_available() else "cpu"
    print(f"Device : {device}")
    print(f"Loading {args.model} / {args.pretrained}…", flush=True)
    model, _, preprocess = open_clip.create_model_and_transforms(args.model, pretrained=args.pretrained, device=device)
    model.eval()
    print("Model loaded.", flush=True)

    # Fetch assets without embedding
    with db() as conn:
        sql = "SELECT id, local_path, file_format FROM assets WHERE clip_embedding IS NULL ORDER BY id"
        if args.limit:
            sql += f" LIMIT {args.limit}"
        rows = conn.execute(sql).fetchall()
    total = len(rows)
    print(f"To encode : {total} assets", flush=True)
    if not total:
        print("Nothing to do.")
        return

    # Process in chunks to balance rasterize+encode pipelining
    chunk_size = 500
    bs = args.batch_size
    encoded = 0
    t0 = time.time()
    for chunk_start in range(0, total, chunk_size):
        chunk = rows[chunk_start:chunk_start + chunk_size]
        rast_rows = [(r["id"], r["local_path"], r["file_format"]) for r in chunk]
        paths = rasterize_batch(rast_rows, workers=8)
        if not paths:
            continue

        # Batch CLIP encode
        ids_with_paths = [(aid, p) for aid, p in paths.items()]
        for i in range(0, len(ids_with_paths), bs):
            batch = ids_with_paths[i:i + bs]
            imgs = []
            for _aid, p in batch:
                try:
                    im = Image.open(p).convert("RGB")
                    imgs.append(preprocess(im).unsqueeze(0))
                except Exception:
                    imgs.append(None)
            valid = [(aid, t) for (aid, _), t in zip(batch, imgs) if t is not None]
            if not valid:
                continue
            ids_v = [aid for aid, _ in valid]
            tensors = torch.cat([t for _, t in valid], dim=0).to(device)
            with torch.no_grad():
                feats = model.encode_image(tensors)
                feats = feats / feats.norm(dim=-1, keepdim=True)
            feats_np = feats.cpu().numpy().astype(np.float32)

            # Save to sqlite
            with db() as conn:
                for aid, emb in zip(ids_v, feats_np):
                    conn.execute(
                        "UPDATE assets SET clip_embedding = ? WHERE id = ?",
                        (emb.tobytes(), aid),
                    )

            encoded += len(valid)

        elapsed = time.time() - t0
        rate = encoded / max(1, elapsed)
        eta = (total - encoded) / max(1, rate)
        print(f"Chunk {chunk_start}-{chunk_start + chunk_size} · encoded {encoded}/{total} · {rate:.1f}/sec · ETA {eta / 60:.1f} min", flush=True)

    print(f"\n=== DONE : {encoded}/{total} embeddings stored in {(time.time() - t0)/60:.1f} min ===", flush=True)


if __name__ == "__main__":
    main()

"""Generate Mode A vs B vs C variants of the SAME concept for side-by-side
visual comparison. Output goes to a dedicated compare folder + HTML index.

USAGE ::

    python scripts/mode_compare.py \\
        --episode v09_intelligence \\
        --concepts /tmp/mode_compare_input.json \\
        --out-dir projects/microlearning_youtube/output/v09_intelligence/_mode_compare

Input JSON shape (per shot, 3 variants) ::

    {
      "2": {
        "shot_text": "Pourquoi je sur-analyse tout ?",
        "A": {"subject": "...", "orange_element": "..."},
        "B": {"noun_phrase": "..."},
        "C": {"metaphor_scene": "...", "orange_accent": "..."}
      },
      ...
    }

Writes :
  - <out>/shot_NN_A.png, _B.png, _C.png
  - <out>/_manifest.json with prompts + params
  - <out>/compare.html (side-by-side grid)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_pool import ComfyUIPool, default_urls  # noqa: E402
from shared.klein_prompt_recipe import (  # noqa: E402
    Mode, build_mode_a, build_mode_b, build_mode_c,
    MODEL_PARAMS_PRODUCTION, validate,
)
from shared.workflow_builder import Klein4BPromptBuilder  # noqa: E402


def build_for_mode(mode_letter: str, kwargs: dict) -> str:
    if mode_letter == "A":
        return build_mode_a(**kwargs)
    if mode_letter == "B":
        return build_mode_b(**kwargs)
    if mode_letter == "C":
        return build_mode_c(**kwargs)
    raise ValueError(mode_letter)


def gen_one(pool, prompt, out_path, params):
    t0 = time.time()
    wf = Klein4BPromptBuilder.image(
        text=prompt,
        width=params["width"],
        height=params["height"],
        seed=params["seed"],
        steps=params["steps"],
        cfg=params["cfg"],
        filename_prefix=f"mode_compare_{out_path.stem}",
    )
    result = pool.queue(wf)
    pool._clients[0].extract_image(result, "8", out_path)
    return out_path, time.time() - t0


def write_html(out_dir: Path, manifest: list[dict]) -> Path:
    rows = []
    for entry in manifest:
        sid = entry["shot_id"]
        text = entry["shot_text"]
        cells = []
        for mode in ("A", "B", "C"):
            png = entry.get(mode, {}).get("file")
            prompt = entry.get(mode, {}).get("prompt", "")
            if png:
                cells.append(
                    f'<div class="cell"><img src="{png}" alt="{mode}">'
                    f'<div class="prompt">{prompt}</div></div>'
                )
            else:
                cells.append(f'<div class="cell empty">— no {mode} —</div>')
        rows.append(
            f"""<div class="row">
  <div class="meta"><strong>shot {sid}</strong><br><span>{text}</span></div>
  <div class="modes">{''.join(cells)}</div>
</div>"""
        )

    html = f"""<!DOCTYPE html>
<html lang="fr"><head>
<meta charset="utf-8">
<title>v09 — Mode A / B / C compare</title>
<style>
  :root {{ color-scheme: light dark; }}
  body {{ font-family: -apple-system, system-ui, sans-serif; margin: 0;
         background: #1a1a1a; color: #eee; padding: 16px; }}
  h1 {{ margin: 0 0 4px 0; }}
  .sub {{ color: #888; font-size: 13px; margin-bottom: 24px; }}
  .row {{ display: grid; grid-template-columns: 240px 1fr;
         gap: 16px; padding: 16px 0;
         border-bottom: 1px solid #333; }}
  .meta {{ font-size: 13px; }}
  .meta span {{ color: #aaa; }}
  .modes {{ display: grid; grid-template-columns: repeat(3, 1fr);
           gap: 12px; }}
  .cell {{ background: #222; border-radius: 8px; overflow: hidden; }}
  .cell img {{ width: 100%; display: block; background: white; }}
  .cell .prompt {{ font-size: 10px; color: #888; padding: 6px 8px;
                  line-height: 1.4; max-height: 90px; overflow: auto; }}
  .cell.empty {{ display: flex; align-items: center; justify-content: center;
                color: #555; height: 200px; font-style: italic; }}
  .header-row {{ display: grid; grid-template-columns: 240px 1fr;
                gap: 16px; position: sticky; top: 0; background: #1a1a1a;
                padding: 8px 0; border-bottom: 2px solid #ff6a00;
                z-index: 5; }}
  .header-row .meta {{ font-weight: bold; }}
  .header-row .modes {{ display: grid; grid-template-columns: repeat(3, 1fr);
                       gap: 12px; font-weight: bold; text-align: center;
                       color: #ff6a00; }}
</style>
</head><body>
<h1>v09 — Mode A vs B vs C side-by-side</h1>
<div class="sub">
  Same shot text, 3 different recipe modes (Klein 4B, channel Z).
  Pick which mode wins per shot to derive the default mode preference order.
</div>
<div class="header-row">
  <div class="meta">Shot / text</div>
  <div class="modes">
    <div>Mode A (Hero)</div>
    <div>Mode B (Icon)</div>
    <div>Mode C (Metaphor)</div>
  </div>
</div>
{''.join(rows)}
</body></html>"""
    path = out_dir / "compare.html"
    path.write_text(html, encoding="utf-8")
    return path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--project", default="microlearning_youtube")
    ap.add_argument("--concepts", type=Path, required=True,
                    help="JSON {shot_id: {shot_text, A:{...}?, B:{...}?, C:{...}?}}")
    ap.add_argument("--out-dir", type=Path, required=True)
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    concepts = json.loads(args.concepts.read_text(encoding="utf-8"))

    pool = ComfyUIPool(default_urls())
    if not pool.running_urls():
        sys.exit("ComfyUI not running")
    pool.free_memory()
    params = MODEL_PARAMS_PRODUCTION

    jobs = []
    for sid_str, entry in concepts.items():
        sid = int(sid_str)
        for mode in ("A", "B", "C"):
            if mode not in entry:
                continue
            try:
                prompt = build_for_mode(mode, entry[mode])
                issues = validate(prompt)
                if issues:
                    print(f"  ✗ s{sid:>3} mode {mode} — anti-pattern : {issues}")
                    continue
            except Exception as e:
                print(f"  ✗ s{sid:>3} mode {mode} — build fail : {e}")
                continue
            out_path = args.out_dir / f"shot_{sid:02d}_{mode}.png"
            jobs.append((sid, mode, prompt, out_path))

    print(f"Generating {len(jobs)} images via Klein 4B (channel Z params)...")

    results = {}
    with ThreadPoolExecutor(max_workers=pool.size,
                            thread_name_prefix="modecmp") as ex:
        futs = {ex.submit(gen_one, pool, prompt, out_path, params): (sid, mode, prompt)
                for sid, mode, prompt, out_path in jobs}
        for fut in as_completed(futs):
            sid, mode, prompt = futs[fut]
            try:
                out_path, dt = fut.result()
                size_kb = out_path.stat().st_size // 1024
                print(f"  ✓ s{sid:>3} mode {mode}  {dt:>4.1f}s  {size_kb} KB")
                results.setdefault(sid, {"shot_id": sid})
                results[sid][mode] = {"file": out_path.name, "prompt": prompt}
            except Exception as e:
                print(f"  ✗ s{sid:>3} mode {mode} : {e}")

    # Backfill shot_text
    for sid_str, entry in concepts.items():
        sid = int(sid_str)
        if sid in results:
            results[sid]["shot_text"] = entry.get("shot_text", "")

    manifest = sorted(results.values(), key=lambda r: r["shot_id"])
    (args.out_dir / "_manifest.json").write_text(
        json.dumps({
            "generated_at": datetime.now().isoformat(),
            "model_params": params,
            "entries": manifest,
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    html = write_html(args.out_dir, manifest)
    print(f"\nManifest + compare.html written : {args.out_dir}")
    try:
        rel = html.resolve().relative_to(ROOT)
        url = f"http://127.0.0.1:8765/{rel}"
    except Exception:
        url = f"file://{html.resolve()}"
    # Healthcheck — viewer-first rule
    try:
        import urllib.request as _u
        with _u.urlopen(url.replace("file://", "http://127.0.0.1:8765/"), timeout=2):
            print(f"\nBrowse : {url}")
    except Exception:
        print(f"\nBrowse : {url}   (viewer might not be running)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

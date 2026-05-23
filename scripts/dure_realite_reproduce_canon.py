"""Reproductibilité canon Dure Réalité.

Lit `_image_manifest.json`, filtre verdict='approved', et re-génère chaque
image avec le PROMPT EXACT + SEED EXACT stockés. Output dans
`projects/dure_realite/_strategies/B_flux2/reproduced/`.

Permet de :
- Valider qu'un même prompt + seed produit le même output (régression test)
- Re-générer un canon perdu / écrasé
- Détecter qu'une mise à jour ComfyUI ou Flux 2 a cassé le rendu

Usage :
    .venv/bin/python scripts/dure_realite_reproduce_canon.py [--method A_seamless]

Le script saute les entries où le file existe déjà dans le dossier
reproduced/. Pour forcer le re-render :
    .venv/bin/python scripts/dure_realite_reproduce_canon.py --force
"""
from __future__ import annotations

import argparse
import hashlib
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient  # noqa: E402
from shared.shorts._image_manifest import list_approved  # noqa: E402
from shared.workflow_builder import Flux2PromptBuilder  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"
REPRO_DIR = STRAT_DIR / "reproduced"


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()[:16]


def reproduce_one(entry: dict, force: bool = False) -> dict:
    """Re-generate the image from the manifest entry.

    Returns a result dict with at least `id`, `status`, and optionally
    `hash_original`, `hash_reproduced`, `match`.
    """
    out_path = REPRO_DIR / entry["file"]
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if out_path.exists() and not force:
        return {"id": entry["id"], "status": "skipped (exists)", "path": str(out_path)}

    wf = Flux2PromptBuilder.image(
        text=entry["prompt"],
        width=entry.get("width", 1024),
        height=entry.get("height", 1792),
        seed=entry["seed"],
        steps=entry.get("steps", 18),
        cfg=entry.get("cfg", 4.5),
        filename_prefix=f"reproduced_{entry['id']}",
    )

    client = ComfyUIClient(api_url=entry["endpoint"])
    print(f"  [{entry['id']}] → {entry['endpoint']} (seed {entry['seed']})")
    try:
        result = client.queue(wf, timeout=600)
        client.extract_image(result, "8", out_path)
    except Exception as e:
        return {"id": entry["id"], "status": f"failed: {e}"}

    # Hash compare with original (if exists)
    original = STRAT_DIR / entry["file"]
    res = {"id": entry["id"], "status": "ok", "path": str(out_path)}
    if original.exists():
        h_orig = _file_hash(original)
        h_repro = _file_hash(out_path)
        res["hash_original"] = h_orig
        res["hash_reproduced"] = h_repro
        res["match"] = (h_orig == h_repro)
    return res


def reproduce_all(method: str | None = None, force: bool = False) -> list[dict]:
    """Reproduce all approved entries (optionally filtered by method)."""
    approved = list_approved(STRAT_DIR, method=method)
    if not approved:
        print(f"No approved entries in manifest (method={method!r})")
        return []

    print(f"=== Reproduce {len(approved)} approved canon entries ===")
    for e in approved:
        print(f"  - {e['id']:<35} {e.get('method','?')}")
    print()

    # Dispatch parallel 2-by-2 (one per endpoint at a time)
    results = [None] * len(approved)

    def _run(idx, entry):
        results[idx] = reproduce_one(entry, force=force)

    # Sort by endpoint then group pairs
    by_ep = {}
    for i, e in enumerate(approved):
        by_ep.setdefault(e["endpoint"], []).append((i, e))

    # Round-robin pull from each endpoint's queue
    queues = {ep: list(items) for ep, items in by_ep.items()}
    while any(queues.values()):
        threads = []
        for ep in list(queues):
            if queues[ep]:
                idx, entry = queues[ep].pop(0)
                t = threading.Thread(target=_run, args=(idx, entry))
                t.start()
                threads.append(t)
        for t in threads:
            t.join()

    # Report
    print("\n=== Results ===")
    ok = sum(1 for r in results if r and r["status"] == "ok")
    matched = sum(1 for r in results if r and r.get("match") is True)
    skipped = sum(1 for r in results if r and r["status"].startswith("skipped"))
    failed = sum(1 for r in results if r and "fail" in r.get("status", ""))
    for r in results:
        if r is None:
            continue
        if r.get("match") is True:
            tag = "✓ MATCH"
        elif r.get("match") is False:
            tag = "⚠ DIFF "
        elif r["status"] == "ok":
            tag = "✓ OK   "
        elif r["status"].startswith("skipped"):
            tag = "⤳ SKIP "
        else:
            tag = "✗ FAIL "
        print(f"  {tag} {r['id']}")
    print(f"\n  ok={ok}, matched={matched}, skipped={skipped}, failed={failed}")
    return results


def main():
    ap = argparse.ArgumentParser(description="Reproduce Dure Réalité canon images")
    ap.add_argument("--method", default=None,
                    help="Filter by method (A_seamless / B_split_franc / C_torn_parchment / D_parchment_dominant)")
    ap.add_argument("--force", action="store_true",
                    help="Re-generate even if reproduced file exists")
    args = ap.parse_args()
    reproduce_all(method=args.method, force=args.force)


if __name__ == "__main__":
    main()

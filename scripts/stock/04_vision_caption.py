"""Phase 4 — Vision captioning via Ollama (Gemma 3 12B multimodal).

For each asset without `vision_caption`, send the cached 224×224 thumb
to Ollama gemma3:12b vision model and extract a structured JSON:

  {
    "caption": "<one sentence, max 20 words>",
    "subjects": [<2-5 lowercase EN nouns>],
    "actions": [<0-3 EN verbs in -ing form>],
    "emotions": [<0-3 EN emotion words>],
    "setting": "<context phrase or 'abstract'>",
    "lexical_field_en": [<8-15 related EN keywords>],
    "lexical_field_fr": [<8-15 related FR keywords>],
  }

Storage:
  vision_caption       = full JSON string (preserves all fields for debug)
  subjects/actions/emotions/setting = JSON arrays/strings
  caption_embedding    = CLIP-encoded `caption + lexical_field_en` (768-d float32)

WHY two fields :
- `subjects/actions/emotions/setting` used by the keyword matcher
  (token overlap on shot text).
- `caption_embedding` used by clip_search for a SECOND cosine
  (image_text_embedding ↔ shot_text_embedding) in addition to the
  visual-image cosine.

USAGE:
    .venv/bin/python scripts/stock/04_vision_caption.py [--limit N] [--workers 4] [--skip-emojis]
    .venv/bin/python scripts/stock/04_vision_caption.py --pilot 200  # sample test

Skip emoji sources by default — their slugs are already semantic
(e.g. `smiling-face-with-heart-eyes`) and don't benefit from captioning.

Speed: ~2.2s/img with 4 parallel Ollama workers on local server.
"""
from __future__ import annotations

import argparse
import base64
import itertools
import json
import os
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, "/media/adam/ssd1to/ClaudeCode_video-dub")

from shared.stock.catalog import db

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
THUMB_CACHE = ROOT / "workspace" / ".cache" / "stock_thumbs"

# Multi-endpoint Ollama support — dual-GPU since 2026-05-07.
# Env override : OLLAMA_HOSTS="127.0.0.1:11434,127.0.0.1:11435"
# Each endpoint is one Ollama instance pinned to a separate GPU via
# CUDA_VISIBLE_DEVICES when spawned. The script round-robins requests
# across them for true data-parallel inference on both GPUs.
_DEFAULT_HOSTS = os.environ.get("OLLAMA_HOSTS", "127.0.0.1:11434")
OLLAMA_HOSTS = [h.strip() for h in _DEFAULT_HOSTS.split(",") if h.strip()]
OLLAMA_URLS = [f"http://{h}/api/generate" for h in OLLAMA_HOSTS]

# Thread-safe round-robin cycle across endpoints
_url_cycle = itertools.cycle(OLLAMA_URLS)
_url_lock = threading.Lock()

def _next_url() -> str:
    with _url_lock:
        return next(_url_cycle)

# Sources whose slugs are already semantic — skip captioning by default
EMOJI_SOURCES = {
    "twemoji", "noto-emoji", "openmoji-color",
    "fluent-color", "fluent-flat", "fluent-animated-png",
}

# Compact prompt — minimize output tokens for speed
PROMPT = """Analyze this image. Return ONLY valid JSON, no preamble:
{"caption":"<one sentence, max 20 words>","subjects":[<2-5 nouns en>],"actions":[<0-3 verbs en>],"emotions":[<0-3 emotions en>],"setting":"<context or 'abstract'>","lexical_field_en":[<8-15 related keywords en>],"lexical_field_fr":[<8-15 related keywords fr>]}"""


# ── Real-time thermal gate ────────────────────────────────────────────────────
# The ThermalLogger in `shared/gpu_thermal_log.py` is sample-and-log only — it
# can't pause an in-flight ThreadPoolExecutor queue, so previously a hot GPU
# would log the abort but workers kept submitting and the temp blew through
# the 83°C ceiling.
#
# This gate is consulted at the START of every caption_one() call. If any GPU
# is at/above THROTTLE temp, the worker sleeps until ALL GPUs are below
# COOLDOWN. Result : workers pre-emptively stall instead of cooking the cards.
# nvidia-smi calls are cached 2s to avoid hammering it from N parallel workers.
_THERMAL_CACHE: dict[str, float | list] = {"ts": 0.0, "temps": []}
_THERMAL_LOCK = threading.Lock()


def _read_gpu_temps_cached(ttl_s: float = 2.0) -> list[float]:
    """Return [gpu0_temp_c, gpu1_temp_c, ...], cached `ttl_s` seconds."""
    now = time.time()
    with _THERMAL_LOCK:
        if now - _THERMAL_CACHE["ts"] < ttl_s and _THERMAL_CACHE["temps"]:
            return _THERMAL_CACHE["temps"]  # type: ignore
        try:
            from shared.gpu_config import available_gpus  # noqa: PLC0415
            temps = [g.temperature_c for g in available_gpus()]
        except Exception:
            temps = []
        _THERMAL_CACHE["ts"] = now
        _THERMAL_CACHE["temps"] = temps
        return temps


def _wait_if_hot(throttle_c: float, cooldown_c: float, max_wait_s: float = 120.0) -> None:
    """Block this worker until ALL GPUs are below `cooldown_c`.
    Pauses if ANY GPU is at/above `throttle_c`. Caps total wait at max_wait_s
    so a stuck thermal probe can't deadlock the whole batch.
    """
    temps = _read_gpu_temps_cached()
    if not temps or max(temps) < throttle_c:
        return
    start = time.time()
    while time.time() - start < max_wait_s:
        temps = _read_gpu_temps_cached(ttl_s=0.5)  # poll faster when hot
        if not temps:
            return
        if max(temps) < cooldown_c:
            return
        time.sleep(2.0)


def caption_one(asset_id: int, thumb_path: str) -> tuple[int, dict | None, float]:
    """Caption a single thumb. Returns (asset_id, parsed_json or None, elapsed)."""
    # HARD thermal gate — block worker BEFORE submitting to Ollama if any GPU
    # is hot. Pulls thresholds from shared.gpu_config (single source of truth).
    from shared.gpu_config import GPU_TEMP_THROTTLE, GPU_TEMP_COOLDOWN  # noqa: PLC0415
    _wait_if_hot(GPU_TEMP_THROTTLE, GPU_TEMP_COOLDOWN)

    t0 = time.time()
    try:
        with open(thumb_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
    except Exception:
        return (asset_id, None, 0.0)

    req = {
        "model": "gemma3:12b",
        "prompt": PROMPT,
        "images": [b64],
        "stream": False,
        "format": "json",
        "options": {
            "temperature": 0.1,
            "num_ctx": 1024,
            "num_predict": 350,
            # num_gpu=49 forces all layers on GPU (sinon GPU 1 PCIe x4 offload 1
            # layer CPU → 25s/req au lieu de 2-4s). Sans ce param, le dual est
            # 4× plus lent que single. Voir benchmark 2026-05-13.
            "num_gpu": 49,
        },
    }
    # Try up to 2 endpoints — skip dead ones quickly via 30s timeout
    last_exc = None
    for attempt in range(len(OLLAMA_URLS)):
        url = _next_url()
        try:
            r = urllib.request.urlopen(
                url,
                data=json.dumps(req).encode(),
                timeout=30,  # was 120 — too long, blocks worker on wedged endpoint
            )
            data = json.loads(r.read().decode())
            resp_text = data.get("response", "")
            parsed = json.loads(resp_text)
            if not isinstance(parsed.get("caption"), str):
                return (asset_id, None, time.time() - t0)
            return (asset_id, parsed, time.time() - t0)
        except Exception as e:
            last_exc = e
            # try the next endpoint in the cycle
            continue
    return (asset_id, None, time.time() - t0)


def _encode_caption_payload(parsed: dict) -> bytes | None:
    """Build the CLIP text embedding for caption + lexical_field_en (P11c fix
    2026-05-18). The matcher uses this as a second cosine signal in addition
    to the visual `clip_embedding`. Returns the float32 little-endian blob
    suitable for sqlite, or None if CLIP isn't available (no GPU/no torch).

    Why caption + lexical_field_en : the caption is one sentence (canonical
    description), the lexical field is 8-15 synonyms/related terms — combined
    they form a richer text signal than caption alone. We don't include
    lexical_field_fr because the matcher queries are EN-normalised at the
    `query_gen.py` step.
    """
    try:
        from shared.stock.clip_search import encode_text  # lazy : avoid CLIP load if save_results never called
    except Exception as e:
        print(f"  CLIP unavailable, skipping caption_embedding: {e}", flush=True)
        return None
    caption = parsed.get("caption", "") or ""
    lex_en = parsed.get("lexical_field_en", []) or []
    if not isinstance(lex_en, list):
        lex_en = []
    payload = caption + (" " + " ".join(str(w) for w in lex_en) if lex_en else "")
    if not payload.strip():
        return None
    try:
        emb = encode_text(payload)  # (768,) float32, L2-normalised
        return emb.tobytes()
    except Exception as e:
        print(f"  encode_text failed: {e}", flush=True)
        return None


def save_results(results: list[tuple[int, dict]]) -> int:
    """Write captions to sqlite. Returns count written.

    P11c fix (2026-05-18) : ALSO compute caption_embedding (CLIP text encoding
    of caption + lexical_field_en) and persist it. Without this, the matcher
    can't use captions as a similarity signal — the column was previously NULL
    for every captioned asset, making the captioning job effectively write-only.
    """
    if not results:
        return 0
    with db() as conn:
        for aid, parsed in results:
            try:
                # vision_caption = full JSON string (preserves everything)
                vc = json.dumps(parsed, ensure_ascii=False)
                # Individual fields for matcher
                subjects = json.dumps(parsed.get("subjects", []), ensure_ascii=False)
                actions = json.dumps(parsed.get("actions", []), ensure_ascii=False)
                emotions = json.dumps(parsed.get("emotions", []), ensure_ascii=False)
                setting = parsed.get("setting", "") or ""
                # P11c : compute CLIP embedding of caption text (may return None
                # if CLIP unavailable — we still save the JSON fields).
                cap_emb_blob = _encode_caption_payload(parsed)
                if cap_emb_blob is not None:
                    conn.execute(
                        "UPDATE assets SET vision_caption=?, subjects=?, actions=?, "
                        "emotions=?, setting=?, caption_embedding=? WHERE id=?",
                        (vc, subjects, actions, emotions, setting, cap_emb_blob, aid),
                    )
                else:
                    conn.execute(
                        "UPDATE assets SET vision_caption=?, subjects=?, actions=?, "
                        "emotions=?, setting=? WHERE id=?",
                        (vc, subjects, actions, emotions, setting, aid),
                    )
            except Exception as e:
                print(f"  save error asset {aid}: {e}", flush=True)
    return len(results)


def backfill_caption_embeddings(batch_size: int = 100) -> int:
    """One-shot pass : compute caption_embedding for every asset that has
    vision_caption but NULL caption_embedding (i.e. assets captioned before
    the P11c fix). Returns count written.

    Run via : `python scripts/stock/04_vision_caption.py --backfill-embeddings`
    """
    n_done = 0
    with db() as conn:
        rows = conn.execute(
            "SELECT id, vision_caption FROM assets "
            "WHERE vision_caption IS NOT NULL "
            "AND vision_caption != '' "
            "AND caption_embedding IS NULL"
        ).fetchall()
    if not rows:
        print("No assets to backfill — caption_embedding fully populated.", flush=True)
        return 0
    print(f"Backfilling caption_embedding for {len(rows)} assets…", flush=True)
    pending: list[tuple[bytes, int]] = []
    for r in rows:
        try:
            parsed = json.loads(r["vision_caption"])
        except (TypeError, json.JSONDecodeError):
            continue
        blob = _encode_caption_payload(parsed)
        if blob is None:
            continue
        pending.append((blob, r["id"]))
        if len(pending) >= batch_size:
            with db() as conn:
                conn.executemany("UPDATE assets SET caption_embedding=? WHERE id=?", pending)
            n_done += len(pending)
            pending = []
            if n_done % 500 == 0:
                print(f"  backfilled {n_done}/{len(rows)}", flush=True)
    if pending:
        with db() as conn:
            conn.executemany("UPDATE assets SET caption_embedding=? WHERE id=?", pending)
        n_done += len(pending)
    print(f"Backfilled {n_done} caption_embedding values.", flush=True)
    return n_done


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--limit", type=int, default=None,
                   help="Process only N assets (debug)")
    p.add_argument("--pilot", type=int, default=None,
                   help="Pilot mode: process N assets without persistence")
    p.add_argument("--workers", type=int, default=4,
                   help="Parallel Ollama HTTP workers (default 4)")
    p.add_argument("--skip-emojis", action="store_true", default=True,
                   help="Skip emoji sources (their slugs are semantic) — DEFAULT")
    p.add_argument("--include-emojis", action="store_true",
                   help="Process emoji sources too (overrides --skip-emojis)")
    p.add_argument("--save-every", type=int, default=50,
                   help="Commit batch every N captions (default 50)")
    p.add_argument("--backfill-embeddings", action="store_true",
                   help="Skip the captioning loop ; just compute caption_embedding "
                        "for assets that already have vision_caption (P11c fix retro).")
    args = p.parse_args()

    # P11c retro-fix path : assets captioned before the embedding step was wired.
    if args.backfill_embeddings:
        backfill_caption_embeddings()
        return

    skip_emojis = args.skip_emojis and not args.include_emojis

    # Fetch assets needing captioning
    with db() as conn:
        sql = "SELECT id, source, slug FROM assets WHERE vision_caption IS NULL AND clip_embedding IS NOT NULL"
        if skip_emojis:
            placeholders = ",".join("?" * len(EMOJI_SOURCES))
            sql += f" AND source NOT IN ({placeholders})"
            rows = conn.execute(sql, list(EMOJI_SOURCES)).fetchall()
        else:
            rows = conn.execute(sql).fetchall()

    if args.pilot:
        # Stratified sample for pilot
        import random
        random.seed(42)
        rows = random.sample(list(rows), min(args.pilot, len(rows)))
        print(f"PILOT MODE: {len(rows)} assets randomly sampled (NO PERSISTENCE in pilot)", flush=True)
    elif args.limit:
        rows = rows[:args.limit]

    total = len(rows)
    print(f"To caption : {total} assets (skip_emojis={skip_emojis}, workers={args.workers})", flush=True)
    if not total:
        print("Nothing to do.")
        return

    # Sanity: ensure ALL configured Ollama endpoints have gemma3:12b loaded
    print(f"Ollama endpoints configured : {len(OLLAMA_HOSTS)} × {OLLAMA_HOSTS}", flush=True)
    for host in OLLAMA_HOSTS:
        try:
            r = urllib.request.urlopen(f"http://{host}/api/tags", timeout=5)
            tags = json.loads(r.read().decode())
            models = [m["name"] for m in tags.get("models", [])]
            if not any("gemma3:12b" in m for m in models):
                print(f"ERROR: gemma3:12b not in {host} models: {models}")
                sys.exit(1)
            print(f"  {host} OK ({len(models)} models)", flush=True)
        except Exception as e:
            print(f"ERROR: {host} not reachable: {e}")
            sys.exit(1)

    # Build work queue
    work = []
    for r in rows:
        aid = r["id"]
        thumb = THUMB_CACHE / f"{aid}.png"
        if not thumb.exists():
            continue
        work.append((aid, str(thumb)))

    print(f"Thumbs available: {len(work)}/{total}", flush=True)
    if not work:
        return

    # Process in parallel with periodic save + GPU thermal watchdog.
    # The dual-3090 GPU 1 idles +13°C above GPU 0 (sandwich position).
    # ThermalLogger samples nvidia-smi every 10s, writes CSV, and raises
    # GPUSelectionError if any GPU crosses GPU_TEMP_ABORT (default 83°C since
    # 2026-05-12 — 3090 ageing + sandwich position, see gen_rules.md §3).
    # If aborted mid-run, the inner ThreadPoolExecutor finishes its in-flight
    # work then the context exit re-raises, allowing graceful tail save.
    from shared.gpu_thermal_log import ThermalLogger
    from shared.gpu_config import GPU_TEMP_ABORT

    thermal_csv = ROOT / "workspace" / "logs" / f"thermal_captioning_{time.strftime('%Y%m%d_%H%M%S')}.csv"
    thermal_csv.parent.mkdir(parents=True, exist_ok=True)

    batch_results: list[tuple[int, dict]] = []
    succeeded = 0
    failed = 0
    t_start = time.time()
    last_save_time = t_start

    print(f"Thermal watchdog ON : log={thermal_csv.relative_to(ROOT)} · abort={GPU_TEMP_ABORT:.0f}°C", flush=True)
    with ThermalLogger(str(thermal_csv), interval_s=10), \
         ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = {ex.submit(caption_one, aid, p): aid for aid, p in work}
        for fut in as_completed(futures):
            try:
                aid, parsed, dt = fut.result()
            except Exception as e:
                failed += 1
                continue

            if parsed is None:
                failed += 1
            else:
                succeeded += 1
                if not args.pilot:
                    batch_results.append((aid, parsed))

                # Periodic save (every N or every 60s, whichever first)
                if len(batch_results) >= args.save_every or (time.time() - last_save_time) > 60:
                    if batch_results:
                        n = save_results(batch_results)
                        batch_results = []
                        last_save_time = time.time()

            done = succeeded + failed
            if done % 25 == 0 or done == len(work):
                elapsed = time.time() - t_start
                rate = done / max(0.1, elapsed)
                eta_sec = (len(work) - done) / max(0.1, rate)
                pct_fail = 100 * failed / max(1, done)
                print(
                    f"  {done}/{len(work)} · {rate:.2f}/s · ETA {eta_sec/60:.1f}min · "
                    f"OK={succeeded} FAIL={failed} ({pct_fail:.1f}%)",
                    flush=True,
                )

    # Final flush
    if batch_results:
        save_results(batch_results)

    elapsed = time.time() - t_start
    print(
        f"\n=== DONE === {succeeded}/{len(work)} captioned ({failed} failed) "
        f"in {elapsed/60:.1f} min · avg {elapsed/max(1,succeeded):.2f}s/asset",
        flush=True,
    )

    if args.pilot:
        # Print sample captions for inspection
        print("\n=== PILOT SAMPLES (5) ===")
        # Re-fetch for the pilot
        with db() as conn:
            slugs = {r["id"]: (r["source"], r["slug"]) for r in conn.execute(
                f"SELECT id, source, slug FROM assets WHERE id IN ({','.join(str(aid) for aid,_ in work[:5])})"
            ).fetchall()}
        # Re-caption first 5 to show output (pilot didn't persist)
        for aid, thumb in work[:5]:
            src, slug = slugs.get(aid, ("?", "?"))
            _, parsed, _ = caption_one(aid, thumb)
            if parsed:
                print(f"\n  Asset {aid} [{src}/{slug}]:")
                print(f"    caption: {parsed.get('caption','')}")
                print(f"    subjects: {parsed.get('subjects',[])}")
                print(f"    emotions: {parsed.get('emotions',[])}")
                print(f"    lexical_en: {parsed.get('lexical_field_en',[])[:8]}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
storyboard_viewer.py — Unified storyboard/preview viewer for all project types.

Uses shared/asset_discovery.py and shared/script_schema.py for all asset
discovery and script normalization. A single generate_page_html() renders
any project type (episode, linkedin, microlearning, A/B test).

Usage:
  python storyboard_viewer.py --port 8765
  # -> http://localhost:8765 — index of all projects
"""

import html
import json
import os
import re
import sys
from datetime import datetime
from http.server import HTTPServer, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
PROJECTS_DIR = ROOT / "projects"


# T-09 audit 2026-05-18 : sanitize project/episode names avant filesystem op.
# Toutes les API endpoints qui lisent ces valeurs depuis request body doivent
# passer par cette helper. Le bind 127.0.0.1 (L5489) mitige remote, mais un
# tab browser local peut faire R/W arbitrary path sans ce guard.
_SAFE_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_\-]*$")


def _safe_id(value: object, *, field: str = "project/episode") -> str:
    """Return value as str if it matches `[a-zA-Z0-9_\\-]+` (no path
    traversal). Raise ValueError otherwise — caller should 400 the request."""
    if not isinstance(value, str) or not _SAFE_ID_RE.match(value):
        raise ValueError(
            f"invalid {field}: must match [a-zA-Z0-9_-]+ (got {value!r})"
        )
    return value


def _load_calibration(project: str) -> dict:
    """Read projects/<p>/calibration.json (saved by the Studio Calibrage tab).

    Returns an empty dict if missing/unreadable. Centralised here so every
    SceneSpec built by the viewer (preview_render, calibrate_preview,
    word_image_render) applies the same calibration as production runs of
    `generate_scenes.py`.
    """
    p = PROJECTS_DIR / project / "calibration.json"
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text())
    except Exception:
        return {}


def _spec_kwargs_from_calibration(cal: dict) -> dict:
    """Translate a calibration dict into SceneSpec kwargs.

    Centralised so adding a new calibration knob requires touching one
    function instead of three SceneSpec call sites.
    """
    def f(k, default):
        try:
            return float(cal.get(k, default))
        except Exception:
            return default

    def i(k, default):
        try:
            return int(float(cal.get(k, default)))
        except Exception:
            return default

    return {
        "image_size_pct": f("image_scale_pct", 100.0),
        "text_padding_px": i("text_padding_px", 32),
        "text_max_lines": i("text_max_lines", 4),
        "enter_duration_s": f("enter_duration_s", 0.5),
        "exit_duration_s": f("exit_duration_s", 0.35),
        "image_enter_offset_s": f("image_enter_offset_s", 0.0),
        "text_enter_offset_s": f("text_enter_offset_s", 0.10),
        "slide_distance_px": i("slide_distance_px", 80),
    }

# ── Lazy imports (avoid circular / heavy deps at import time) ───────────

_soundfile = None


def _sf():
    global _soundfile
    if _soundfile is None:
        import soundfile

        _soundfile = soundfile
    return _soundfile


# ═══════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════
#  UI assets (CSS + JS) extracted to viewer/ui/ in 2026-05-06 split.
# ═══════════════════════════════════════════════════════════════════════
from viewer.ui.css import _css  # noqa: F401, E402  — re-exported for in-file callers
from viewer.ui.js import _js  # noqa: F401, E402

def _html_verdict_buttons() -> str:
    """Verdict buttons: approve, passable, reject."""
    return (
        '<div class="variant-actions">'
        '<button class="variant-btn variant-btn-approve" title="Approuver">&#10003;</button>'
        '<button class="variant-btn variant-btn-passable" title="Passable">~</button>'
        '<button class="variant-btn variant-btn-reject" title="Rejeter">&#10007;</button>'
        "</div>"
    )


# ── Stock channels (G=Drawings, H=Pictogrammes, I=Emojis) ──────────────
# Source categorisation (kept in sync with viewer/pages/studio.py).
_STOCK_CHANNEL_OF_SOURCE = {
    # G — Drawings (illustrations / scenes / colored sketches)
    "manypixels-flatline": "G", "manypixels-monochrome": "G",
    "manypixels-outline":  "G", "manypixels-two-color":  "G",
    "manypixels-isometric": "G",
    "undraw": "G", "storyset-pana": "G", "ira-design": "G",
    "lukasz-adam": "G", "flowbite-3d": "G", "mega-doodles": "G",
    "open-doodles": "G", "open-doodles-stanley": "G",
    "healthicons-filled": "G",
    # H — Pictogrammes (line / solid icons)
    "phosphor-fill": "H", "phosphor-bold": "H", "phosphor-duotone": "H",
    "tabler-filled": "H", "heroicons-solid": "H",
    "carbon-pictograms": "H", "lukasz-adam-icons": "H",
    "public-domain": "H",
    # I — Emojis
    "twemoji": "I", "noto-emoji": "I",
    "fluent-flat": "I", "fluent-color": "I",
    "fluent-animated-png": "I", "openmoji-color": "I",
}


def _stock_top_per_channel(project_id: str, episode: str, shot_id: int,
                            top_n: int = 50) -> dict:
    """For one shot, return {'G': [cands…], 'H': [cands…], 'I': [cands…]}
    sorted by score descending, top `top_n` per channel.

    Reads stock_matches.json once per (project, episode, shot). Heavy
    callers should cache at the page-render level (already done via the
    _read_json mtime cache in viewer/pages/studio.py — here we read the
    file once per page render too).
    """
    p = (PROJECTS_DIR / project_id / "segments" / episode / "stock_matches.json")
    if not p.exists():
        return {"G": [], "H": [], "I": []}
    try:
        m = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"G": [], "H": [], "I": []}
    shot = m.get("shots", {}).get(str(shot_id), {})

    by_ch: dict[str, list[dict]] = {"G": [], "H": [], "I": []}
    # Pool I + S (and P when populated) — they're already pre-sorted by score
    # within each channel. We re-bucket by source-mapping into G/H/I.
    seen_ids: set = set()
    pool: list[dict] = []
    for src_ch in ("I", "S", "P"):
        for c in shot.get(src_ch, []):
            aid = c.get("id")
            if aid in seen_ids:
                continue
            seen_ids.add(aid)
            pool.append(c)
    pool.sort(key=lambda c: -c.get("score", 0))

    for c in pool:
        target = _STOCK_CHANNEL_OF_SOURCE.get(c.get("source"))
        if target is None:
            continue
        if len(by_ch[target]) < top_n:
            by_ch[target].append(c)
    return by_ch


def _html_stock_variant_card(channel: str, candidates: list[dict],
                              selected_path: str = "") -> str:
    """Render one /storyboard cell for the G/H/I stock channels.

    - Top score shown by default (rank 0).
    - Mousewheel cycles through up to 50 next-scoring candidates client-side.
    - Click promotes the current rank to the global preview pane (handled
      by existing JS via .variant-card click handler).
    - All 50 candidates embedded as data-candidates JSON for instant
      cycling (avg ~30 chars × 50 = 1.5 KB per cell × 3 cells × 140 shots
      = ~630 KB extra HTML — acceptable for a page that already weights
      ~1 MB).
    """
    if not candidates:
        return (
            f'<div class="variant-card stock-channel stock-empty" '
            f'data-variant="{channel}">'
            f'<div class="variant-label">{channel}</div>'
            f'<div class="variant-no-asset">no match</div>'
            f'</div>'
        )
    # Pre-select : if the user already validated this stock channel for
    # this shot, find that rank as the initial display.
    init_rank = 0
    if selected_path:
        for i, c in enumerate(candidates):
            if c.get("local_path") == selected_path:
                init_rank = i
                break
    top = candidates[init_rank]
    rel_path = top.get("local_path", "")
    score = top.get("score", 0)
    src = top.get("source", "?")

    # Minimal JSON payload : asset id + path + score per candidate
    payload = json.dumps([
        {"id": c.get("id"), "lp": c.get("local_path"),
         "sc": round(float(c.get("score", 0)), 3),
         "src": c.get("source")}
        for c in candidates
    ], separators=(",", ":"))

    # Image tag — for SVG, browser renders inline ; thumbs are 224×224 PNG
    # at /workspace/.cache/stock_thumbs/{id}.png (already generated by
    # CLIP encode pipeline). Fallback to raw SVG path if thumb missing.
    asset_id = top.get("id")
    img_src = f"/workspace/.cache/stock_thumbs/{asset_id}.png"
    fallback = "/" + rel_path if rel_path else ""

    # If the user has selected this exact image (e.g. via /studio), mark
    # the card as approved so the legacy viewer paints the green border —
    # symmetry with the A-F channels' `data-initial-verdict` mechanism.
    # The wheel-cycle JS toggles the class on/off as the user scrolls
    # away from the selected rank (see `_swapStockTo` in viewer/ui/js.py).
    is_selected = bool(selected_path) and selected_path == rel_path
    verdict_attr = ' data-initial-verdict="approved"' if is_selected else ""
    sel_attr = f' data-stock-selected-path="{html.escape(selected_path, quote=True)}"' if selected_path else ""

    return (
        f'<div class="variant-card stock-channel" data-variant="{channel}" '
        f'data-stock-rank="{init_rank}" data-stock-candidates="{html.escape(payload, quote=True)}"'
        f'{verdict_attr}{sel_attr}>'
        f'<div class="variant-label">{channel}</div>'
        f'<span class="stock-rank-badge">{init_rank + 1}/{len(candidates)}</span>'
        f'<span class="stock-score-badge">{score:.2f}</span>'
        f'<img class="stock-img" src="{img_src}" '
        f'data-rel-path="{rel_path}" data-asset-id="{asset_id}" '
        f'data-source="{src}" '
        f'loading="lazy" onerror="this.onerror=null;this.src=\'{fallback}\';">'
        f'<div class="stock-source-label">{src}</div>'
        f'</div>'
    )


def _html_variant_card(
    rel_path: str,
    variant_letter: str,
    verdict: str = "",
    is_video: bool = False,
    versions: list = None,
    active_ver_idx: int = 0,
    video_src: str = "",
    extra_css: str = "",
    zoom_level: float = 1.0,
    is_new: bool = False,
) -> str:
    """One variant card: image/video + label + version selector + verdict buttons.

    If is_new=True (image mtime > last verdict timestamp), the verdict is
    treated as stale: the card shows variant-new (gold border) instead of
    approved/rejected color, and no data-initial-verdict is emitted so the
    client-side init doesn't re-apply the old class.
    """
    # Initial verdict data attribute — suppressed when stale (user must re-review)
    verdict_attr = f' data-initial-verdict="{verdict}"' if (verdict and not is_new) else ""
    video_attr = f' data-video-src="{video_src}"' if video_src else ""

    # Zoom data attributes
    zoom_attr = f' data-zoom-level="{zoom_level:.2f}" data-locked-zoom="{zoom_level:.2f}"'
    zoom_css = " has-locked-zoom" if zoom_level > 1.0 else ""
    zoom_style = f' style="transform: scale({zoom_level:.2f})"' if zoom_level > 1.0 else ""
    zoom_badge_text = f"{zoom_level:.1f}x" if zoom_level > 1.0 else "1.0x"

    # Asset tag (cache-buster via file mtime to prevent stale browser cache)
    if rel_path:
        try:
            _mtime = int(os.path.getmtime(ROOT / rel_path))
        except OSError:
            _mtime = 0
        if is_video:
            asset_tag = f'<video src="/{rel_path}?t={_mtime}" muted loop playsinline></video>'
        else:
            asset_tag = f'<img src="/{rel_path}?t={_mtime}" loading="lazy"{zoom_style}>'
    else:
        asset_tag = f'<div class="variant-no-asset">{variant_letter}</div>'

    # Version selector
    ver_html = ""
    if versions and len(versions) > 1:
        btns = []
        for j, (lbl, vrel) in enumerate(versions):
            active = " active" if j == active_ver_idx else ""
            if is_video:
                btns.append(f'<button class="ver-btn{active}" data-src="{vrel}">{lbl}</button>')
            else:
                btns.append(
                    f'<button class="ver-btn img-ver-btn{active}" data-img-src="{vrel}">{lbl}</button>'
                )
        ver_html = '<div class="version-selector">' + "".join(btns) + "</div>"
    else:
        ver_html = "<div></div>"

    new_badge = (
        '<span class="new-badge" title="Regenerated after last verdict">NEW</span>'
        if is_new
        else ""
    )
    new_css = " variant-new" if is_new else ""
    card_css = f"variant-card {extra_css}{zoom_css}{new_css}".strip()

    return (
        f'<div class="{card_css}" data-variant="{variant_letter}"{verdict_attr}{video_attr}{zoom_attr}>'
        f'<div class="variant-label">{variant_letter}</div>'
        f"{new_badge}"
        f'<span class="zoom-badge">{zoom_badge_text}</span>'
        f"{asset_tag}"
        f'<div class="variant-toolbar">{ver_html}{_html_verdict_buttons()}</div>'
        f"</div>"
    )


def _audio_dur(path) -> str:
    try:
        return f"{_sf().info(str(path)).duration:.1f}s"
    except Exception:
        return "?"


def _file_date(path) -> str:
    try:
        from datetime import datetime

        return datetime.fromtimestamp(path.stat().st_mtime).strftime("%d/%m %H:%M")
    except Exception:
        return ""


def _channel_checkboxes():
    """Generate channel filter checkboxes HTML."""
    channels = ["W", "A", "B", "C", "D", "E", "F"]
    parts = []
    for ch in channels:
        sq = "'"
        parts.append(
            f'<label style="font-size:0.75em;cursor:pointer;">'
            f'<input type="checkbox" id="ch_{ch}" checked '
            f'onchange="toggleChannel({sq}{ch}{sq},this.checked)"> {ch}</label>'
        )
    return "".join(parts)


def _episode_thumbnails(project_id: str, episode: str) -> list[dict]:
    """Return the thumbnail candidates available for `episode` across all
    variants AND suffix-matches (e.g. `<ep>_haut_qi.png`), with the winner
    (as written by /thumbnails/compare Pick → output_manifest.episodes[ep]
    .thumbnail_winner) prepended and marked is_winner=True.

    Fix 2026-05-29 : previously this only matched bare-stem files via
    `_thumbs_for_variant().get(ep)`, so a suffix-picked winner like
    `v05_procrastination_haut_qi.png` never surfaced in /storyboard, even
    though it was the canonical winner in the manifest.
    """
    try:
        from viewer.pages.thumbnails_compare import _list_variants
    except Exception:
        return []

    winner_url = _thumbnail_winner_path(project_id, episode)

    candidates: list[dict] = []
    seen: set[str] = set()
    for v in _list_variants(project_id):
        base = (
            ROOT / "projects" / project_id / "youtube_preview" / "variants"
            / v / "assets" / "thumbnails"
        )
        if not base.exists():
            continue
        for png in sorted(base.glob(f"{episode}*.png")):
            stem = png.stem
            # Reject false-positive prefix matches (e.g. ep="v05" matching
            # v05_procrastination*) — require either exact stem or `<ep>_<suffix>`.
            if stem != episode and not stem.startswith(episode + "_"):
                continue
            url = "/" + png.relative_to(ROOT).as_posix()
            if url in seen:
                continue
            seen.add(url)
            suffix = stem[len(episode):].lstrip("_")
            label = f"{v} · {suffix}" if suffix else v
            candidates.append({
                "variant": label,
                "url": url,
                "is_winner": (url == winner_url),
            })

    # Safety net : if winner_url is set in manifest but didn't surface in scan
    # (variant missing channel.json, file outside known variants), prepend it
    # anyway so the user's choice is honored.
    if winner_url and winner_url not in seen:
        winner_abs = ROOT / winner_url.lstrip("/")
        if winner_abs.exists():
            candidates.insert(0, {
                "variant": "★ winner (manifest)",
                "url": winner_url,
                "is_winner": True,
            })

    # Sort : winner first, then alphabetical by variant label
    candidates.sort(key=lambda c: (0 if c["is_winner"] else 1, c["variant"]))
    return candidates


def _top_frame_html(*, project_id: str, script_name: str, title: str,
                    script_title: str, n_shots: int, n_speakers: int,
                    total_dur: float, is_microlearning: bool) -> str:
    """Refactored top frame for storyboard pages : brand + title + stats +
    nav row. Thumbnail variants live in a dedicated section block below
    (`#section-thumbnails`) — no inline dropdown here.
    """
    nav_links = (
        f'<a href="/" class="tf-nav-item">📋 Index</a>'
        f'<a href="/scenes?project={project_id}" class="tf-nav-item">🎬 scenes</a>'
        f'<a href="/list_cards?project={project_id}" class="tf-nav-item">🃏 list-cards</a>'
        f'<a href="/thumbnails/compare?project={project_id}" class="tf-nav-item">🖼️ thumbs</a>'
        f'<a href="/youtube?project={project_id}" class="tf-nav-item">📺 chaîne</a>'
        f'<a href="/studio?project={project_id}" class="tf-nav-item">🎛️ studio</a>'
    )

    return (
        f'<div class="tf-frame">'
        f'  <div class="tf-row tf-row-main">'
        f'    <span class="tf-brand">▶ Storyboard</span>'
        f'    <span class="tf-divider">·</span>'
        f'    <h1 class="tf-title">{title}</h1>'
        f'    <span class="tf-script">{script_title}</span>'
        f'    <span class="tf-stats">{n_shots} shots · {n_speakers} speakers · ~{round(total_dur)}s</span>'
        f'    <span class="tf-nav">{nav_links}</span>'
        f'  </div>'
        f'</div>'
    )


def _pipeline_overview_html(*, project_id: str, episode: str,
                             n_shots: int, total_dur: float) -> str:
    """Pipeline-ordered overview : asset-type sections that summarise what
    exists for this episode and let the user jump to the relevant block.

    Order : SCRIPT → VOICE → IMAGES → SCENES → LIST-CARDS → FINAL.
    """
    pdir = ROOT / "projects" / project_id
    seg_dir = pdir / "segments" / episode
    out_dir = pdir / "output"

    # Counts
    script_path = pdir / "scripts" / f"script_{episode}.json"
    script_chars = 0
    n_text_display = 0
    if script_path.exists():
        try:
            sd = json.loads(script_path.read_text())
            script_chars = sum(len((s.get("text") or "")) for s in sd.get("shots", []))
            n_text_display = sum(1 for s in sd.get("shots", []) if s.get("text_display"))
        except Exception:
            pass

    n_flux = len(list(seg_dir.glob("shot_*_flux_*.png"))) if seg_dir.exists() else 0
    n_word_image = len(list(seg_dir.glob("shot_*_word_*.png"))) if seg_dir.exists() else 0
    n_scenes = len(list((seg_dir/"scenes").glob("*.mp4"))) if (seg_dir/"scenes").exists() else 0
    n_listcards = len(list((seg_dir/"list_cards").glob("technique_*.mp4"))) \
                  if (seg_dir/"list_cards").exists() else 0

    # Final output
    # Lookup order :
    #   1. output_manifest.episodes[ep].selected (explicit user pick, may be
    #      a versioned subpath like "v02_dopamine/final_2026-05-12.mp4")
    #   2. fallback to legacy `<episode>_<voice>.mp4` at output/ root
    # This lets us version final builds without overwriting prior ones
    # (rule "never delete validated outputs"). Set `selected` via
    # output_manifest.json after assembly to surface the new build.
    selected_voice = _resolve_default_voice(project_id, episode) or "youtube500"
    mf, _ = _read_output_manifest(project_id)
    sel_rel = (mf.get("episodes", {}).get(episode, {}) or {}).get("selected") or ""
    if sel_rel:
        final_mp4 = out_dir / sel_rel
    else:
        final_mp4 = out_dir / f"{episode}_{selected_voice}.mp4"
    final_status = "missing"
    final_url = ""
    final_size_mb = 0
    if final_mp4.exists():
        final_url = "/" + final_mp4.relative_to(ROOT).as_posix()
        final_size_mb = final_mp4.stat().st_size // 1024 // 1024
        # Stale check : compare MP4 mtime to the latest input that would
        # legitimately invalidate it. Inputs :
        #   - script.json mtime (text or prompts changed)
        #   - full_voice_<voice>.wav mtime (audio re-rendered)
        #   - voice_timings_<voice>.json mtime (timing alignment changed)
        #   - latest verdict_*_timestamp for THIS episode in tracking.json
        #     (NOT the whole file's mtime, which changes for any verdict
        #     across any episode — false-positive stale otherwise)
        thresholds = []
        for p in (script_path,
                  seg_dir/f"full_voice_{selected_voice}.wav",
                  seg_dir/f"voice_timings_{selected_voice}.json"):
            if p.exists():
                thresholds.append(p.stat().st_mtime)
        # Per-episode verdict timestamp (from tracking.json content, not file mtime)
        try:
            import json as _json
            from datetime import datetime as _dt
            _tracking = _json.loads((pdir/"tracking.json").read_text())
            _ep_lines = _tracking.get("episodes", {}).get(episode, {}).get("lines", {})
            _latest = 0.0
            for _line in _ep_lines.values():
                for _k, _v in _line.items():
                    if _k.endswith("_timestamp") and isinstance(_v, str):
                        try:
                            _latest = max(_latest, _dt.fromisoformat(_v).timestamp())
                        except ValueError:
                            pass
            if _latest > 0:
                thresholds.append(_latest)
        except Exception:
            pass
        mp4_mtime = final_mp4.stat().st_mtime
        final_status = "stale" if any(mp4_mtime + 1 < t for t in thresholds) else "ready"

    # Scene gallery — lazy : show poster image at load, swap to <video>
    # only when user hovers/focuses a tile. Was 60 <video preload="metadata">
    # = 60 metadata fetches on page load (lag).
    scene_items = ""
    if n_scenes:
        scene_dir = seg_dir / "scenes"
        for mp4 in sorted(scene_dir.glob("shot_*.mp4"))[:60]:
            poster = mp4.with_name(mp4.stem + "_poster.png")
            poster_url = f"/{poster.relative_to(ROOT).as_posix()}" if poster.exists() else ""
            mp4_url = f"/{mp4.relative_to(ROOT).as_posix()}"
            scene_items += (
                f'<a class="po-tile" title="{mp4.stem}" data-mp4="{mp4_url}" '
                f'onmouseenter="poTileHover(this)" onmouseleave="poTileLeave(this)">'
                f'<img src="{poster_url}" loading="lazy" alt="{mp4.stem}">'
                f'<span class="po-tile-label">{mp4.stem.split("_")[1]}</span>'
                f'</a>'
            )

    # List-card gallery — same lazy strategy
    lc_items = ""
    if n_listcards:
        for mp4 in sorted((seg_dir/"list_cards").glob("technique_*.mp4")):
            if "_poster" in mp4.stem:
                continue
            poster = mp4.with_name(mp4.stem + "_poster.png")
            poster_url = f"/{poster.relative_to(ROOT).as_posix()}" if poster.exists() else ""
            mp4_url = f"/{mp4.relative_to(ROOT).as_posix()}"
            n = mp4.stem.replace("technique_", "").split("_")[0]
            lc_items += (
                f'<a class="po-tile po-tile-lc" title="{mp4.stem}" data-mp4="{mp4_url}" '
                f'onmouseenter="poTileHover(this)" onmouseleave="poTileLeave(this)">'
                f'<img src="{poster_url}" loading="lazy" alt="{mp4.stem}">'
                f'<span class="po-tile-label">tech {n}</span>'
                f'</a>'
            )

    # Build the THUMBNAILS section (A/B side-by-side, not dropdown)
    thumbs = _episode_thumbnails(project_id, episode)
    thumbs_block = ""
    if thumbs:
        items = "".join(
            f'<a class="po-thumb-tile{" is-winner" if t.get("is_winner") else ""}" '
            f'href="{t["url"]}" target="_blank" '
            f'title="{t["variant"]} — clic = ouvrir taille réelle">'
            f'<img src="{t["url"]}" alt="{t["variant"]}">'
            f'<span class="po-thumb-label">'
            f'{"★ winner · " if t.get("is_winner") else ""}{t["variant"]}'
            f'</span>'
            f"</a>"
            for t in thumbs
        )
        n_winner = sum(1 for t in thumbs if t.get("is_winner"))
        meta_label = (
            f'{len(thumbs)} candidat{"s" if len(thumbs) > 1 else ""} · '
            f'{"★ winner picked" if n_winner else "aucun winner"}'
        )
        thumbs_block = (
            f'<details class="po-block" id="section-thumbnails" open>'
            f'<summary class="po-block-title">🖼️ THUMBNAILS — '
            f'<span class="po-block-meta">{meta_label}</span> '
            f'<a class="po-block-link" href="/thumbnails/compare?project={project_id}" '
            f'onclick="event.stopPropagation()">tout voir ↗</a>'
            f'</summary>'
            f'<div class="po-thumb-row">{items}</div>'
            f"</details>"
        )

    # Build the PREVIEW section (voice player on left + video on right).
    # Auto-collapse when final MP4 EXISTS (ready or stale) — user focuses
    # on the FINAL output.
    full_voice_path = ROOT / f"projects/{project_id}/segments/{episode}/full_voice_{selected_voice}.wav"
    preview_open = "" if final_status != "missing" else "open"
    if full_voice_path.exists():
        full_voice_url = "/" + full_voice_path.relative_to(ROOT).as_posix()
        preview_block = (
            f'<details class="po-block" id="section-preview" {preview_open}>'
            f'<summary class="po-block-title">▶️ PREVIEW — '
            f'<span class="po-block-meta">voice {selected_voice} + scènes/list-cards synchronisées</span>'
            f'</summary>'
            f'<div class="po-preview">'
            f'<div class="po-preview-left">'
            f'<div class="po-preview-section-label">🎙️ VOICE</div>'
            f'<audio class="po-preview-audio" id="poVoiceAudio" controls preload="metadata" '
            f'src="{full_voice_url}" data-project="{project_id}" data-episode="{episode}" '
            f'data-voice="{selected_voice}"></audio>'
            f'<div class="po-preview-controls">'
            f'<button class="po-btn po-btn-primary" onclick="poStartPreview()">▶ Démarrer preview</button>'
            f'<button class="po-btn" onclick="poPrevShot()">⏮ Prev shot</button>'
            f'<button class="po-btn" onclick="poNextShot()">Next shot ⏭</button>'
            f'<button class="po-btn po-btn-ghost" onclick="poStopPreview()">⏹ Stop</button>'
            f'</div>'
            f'<div class="po-preview-status" id="poPreviewStatus">'
            f'<span class="po-preview-shot-id">—</span>'
            f'<span class="po-preview-shot-text">cliquer ▶ Démarrer pour lancer la preview synchronisée</span>'
            f'</div>'
            f'</div>'
            f'<div class="po-preview-right">'
            f'<div class="po-preview-section-label">🎬 VIDEO (scene + transition + sub-titre)</div>'
            f'<div class="po-preview-stage">'
            f'<video class="po-preview-video" id="poPreviewVideo" muted loop playsinline></video>'
            f'<img class="po-preview-image" id="poPreviewImage" alt="" '
            f'style="display:none">'
            f'</div>'
            f'<div class="po-preview-asset-tag" id="poPreviewAssetTag">—</div>'
            f'</div>'
            f'</div>'
            f"</details>"
        )
    else:
        preview_block = (
            f'<details class="po-block">'
            f'<summary class="po-block-title">▶️ PREVIEW — '
            f'<span class="po-block-meta">voice manquante : {selected_voice}</span>'
            f'</summary>'
            f'<div class="po-preview"><em class="po-empty">'
            f'aucun full_voice_{selected_voice}.wav — lance la TTS d\'abord'
            f'</em></div>'
            f"</details>"
        )

    overview_summary = thumbs_block + preview_block

    scenes_empty = (
        f'<em class="po-empty">aucun scene MP4 — lance '
        f'<code>generate_scenes.py --episode {episode}</code></em>'
    )
    lc_empty = (
        f'<em class="po-empty">aucun list-card — lance '
        f'<code>generate_list_cards.py --episode {episode}</code></em>'
    )
    final_empty = '<em class="po-empty">aucun MP4 final — lance assemble_microlearning.py</em>'
    final_stale_note = (
        ' · <span style="color:#fbbf24">⚠ stale (script ou audio plus récent)</span>'
        if final_status == "stale" else ""
    )
    # Cache-bust the final URL with mtime so browser fetches latest build
    # after re-render/re-assembly (CLAUDE.md §VIEWER FIRST + §SCENE STALENESS).
    cache_busted_final = final_url
    if final_url and final_mp4.exists():
        cache_busted_final = f"{final_url}?t={int(final_mp4.stat().st_mtime)}"

    # Thumbnail winner (from /thumbnails/compare Pick button) — shown next to
    # the final.mp4 player so the user sees the publish-ready bundle.
    thumb_winner_path = _thumbnail_winner_path(project_id, episode)
    thumb_block = ""
    if thumb_winner_path:
        abs_thumb = ROOT / thumb_winner_path.lstrip("/")
        if abs_thumb.exists():
            thumb_busted = f"{thumb_winner_path}?t={int(abs_thumb.stat().st_mtime)}"
            thumb_name = abs_thumb.name
            thumb_block = (
                f'<div style="margin-top:12px">'
                f'<div class="po-final-meta">🏆 Thumbnail picked: <code>{thumb_name}</code></div>'
                f'<img src="{thumb_busted}" alt="thumbnail winner" '
                f'style="max-width:480px;width:100%;border-radius:8px;border:2px solid #FF6A00;display:block;margin-top:4px"/>'
                f'</div>'
            )

    final_player = (
        f'<video src="{cache_busted_final}" controls preload="metadata" '
        f'style="max-width:720px;width:100%;border-radius:8px;background:#000;"></video>'
        f'<div class="po-final-meta">{final_size_mb}M · {episode}_{selected_voice}.mp4'
        f'{final_stale_note}</div>'
        f'{thumb_block}'
    ) if final_url else final_empty
    # Collapse logic : when a final MP4 EXISTS (ready OR stale), the user
    # mainly wants to SEE THE FINAL → collapse PREVIEW/SCENES/LIST-CARDS,
    # expand FINAL. When final is missing, working sections stay open so
    # the user can debug/iterate on the upstream assets.
    final_exists = (final_status != "missing")
    open_attr_scenes = "" if final_exists else ("open" if n_scenes else "")
    open_attr_lc = "" if final_exists else ("open" if n_listcards else "")
    open_attr_final = "open" if final_exists else ""

    # ── DESCRIPTION panel ──
    # Reads projects/<p>/output/<episode>/UPLOAD_<episode>.md if present.
    # That file holds title + YouTube description + tags + thumbnail picks +
    # upload settings — produced by the assistant at publication time.
    # Render as a styled <pre> to preserve markdown tables + lists exactly.
    upload_md = out_dir / episode / f"UPLOAD_{episode}.md"
    if upload_md.exists():
        try:
            md_content = upload_md.read_text(encoding="utf-8")
            md_size = upload_md.stat().st_size // 1024
            from html import escape as _h_esc
            description_body = (
                f'<div class="po-description-meta">'
                f'  source : <code>{_h_esc(str(upload_md.relative_to(ROOT)))}</code> · {md_size}K · '
                f'  <a href="/{upload_md.relative_to(ROOT).as_posix()}" target="_blank">raw</a>'
                f'</div>'
                f'<pre class="po-description-md">{_h_esc(md_content)}</pre>'
            )
        except Exception as e:
            description_body = f'<em class="po-empty">erreur lecture : {e}</em>'
    else:
        description_body = (
            f'<em class="po-empty">pas de pack publication trouvé — créer '
            f'<code>output/{episode}/UPLOAD_{episode}.md</code> (titre + description '
            f'YouTube + tags + settings) avant upload.</em>'
        )
    open_attr_description = "open" if final_exists else ""

    blocks = (
        f'<details class="po-block" id="section-scenes" {open_attr_scenes}>'
        f'<summary class="po-block-title">🎬 SCENES — '
        f'<span class="po-block-meta">{n_scenes}/{n_shots} shots avec MP4 (image + sub-titre + transition)</span>'
        f'</summary>'
        f'<div class="po-row">{scene_items or scenes_empty}</div>'
        f'</details>'
        f'<details class="po-block" id="section-listcards" {open_attr_lc}>'
        f'<summary class="po-block-title">🃏 LIST-CARDS — '
        f'<span class="po-block-meta">{n_listcards} sections (Technique numéro N intros)</span>'
        f'</summary>'
        f'<div class="po-row">{lc_items or lc_empty}</div>'
        f'</details>'
        f'<details class="po-block" id="section-final" {open_attr_final}>'
        f'<summary class="po-block-title">🎦 FINAL OUTPUT — '
        f'<span class="po-block-meta">{episode}_{selected_voice}.mp4 · {final_status}</span>'
        f'</summary>'
        f'<div class="po-final">{final_player}</div>'
        f'</details>'
        f'<details class="po-block" id="section-description" {open_attr_description}>'
        f'<summary class="po-block-title">📝 DESCRIPTION — '
        f'<span class="po-block-meta">titre + description YouTube + tags + settings publication</span>'
        f'</summary>'
        f'<div class="po-description">{description_body}</div>'
        f'</details>'
    )
    return overview_summary + blocks


def _read_output_manifest(project_id: str) -> tuple[dict, Path]:
    """Read `projects/<p>/output/output_manifest.json` (creating an empty
    skeleton if missing). Returns (data, path) so callers can save back."""
    mf_path = ROOT / f"projects/{project_id}/output/output_manifest.json"
    if mf_path.exists():
        try:
            return json.loads(mf_path.read_text()), mf_path
        except Exception:
            pass
    return {"project": project_id, "episodes": {}}, mf_path


def _thumbnail_candidates(project_id: str, episode: str) -> list[int]:
    """Return list of shot_ids selected as thumbnail candidates for this ep."""
    mf, _ = _read_output_manifest(project_id)
    ep = mf.get("episodes", {}).get(episode, {})
    return list(ep.get("thumbnail_candidates", []))


def _thumbnail_winner(project_id: str, episode: str) -> int | None:
    """Return shot_id picked as thumbnail winner (or None).

    Backward-compat : `thumbnail_winner` may be EITHER an int (legacy
    shot_id) OR a string path (modern `/projects/.../variants/<V>/...png`
    written by /thumbnails/compare Pick button). We only return shot_id
    here (callers that decorate shot cards). For the full path, use
    `_thumbnail_winner_path` instead.
    """
    mf, _ = _read_output_manifest(project_id)
    ep = mf.get("episodes", {}).get(episode, {})
    w = ep.get("thumbnail_winner")
    if w is None:
        return None
    if isinstance(w, int):
        return w
    # If it's a string but looks like an int, parse
    try:
        return int(w)
    except (ValueError, TypeError):
        # It's a path string from /thumbnails/compare Pick — no shot_id
        # (the winner is a composed thumbnail, not a per-shot image).
        return None


def _thumbnail_winner_path(project_id: str, episode: str) -> str | None:
    """Return the full URL/path of the thumbnail winner, regardless of format.

    Modern format (from /thumbnails/compare Pick) : returns the full path
    like `/projects/.../variants/v6_postaudit/assets/thumbnails/v06_sommeil_elite_05_minorite_lucide_v3.png`.

    Legacy format (int shot_id) : returns None (caller should fall back to
    per-shot image resolution via AssetDiscovery).
    """
    mf, _ = _read_output_manifest(project_id)
    ep = mf.get("episodes", {}).get(episode, {})
    w = ep.get("thumbnail_winner")
    if w is None or isinstance(w, int):
        return None
    s = str(w)
    if s.startswith("/") and s.endswith((".png", ".jpg", ".jpeg")):
        return s
    return None


def _resolve_default_voice(project_id: str, episode: str) -> str | None:
    """Resolve the default voice for `episode` from `output/output_manifest.json`.

    Priority :
      1. `episodes[ep].selected_voice` (user-blessed canonical for this ep)
      2. youtube500 if available + not rejected (channel canonical default)
      3. deep600 if available + not rejected
      4. deep800 if available + not rejected
      5. None
    """
    mf_path = ROOT / f"projects/{project_id}/output/output_manifest.json"
    if not mf_path.exists():
        return None
    try:
        mf = json.loads(mf_path.read_text())
    except Exception:
        return None
    rejected = {v for v, s in mf.get("voice_status", {}).items()
                if str(s).startswith("rejected")}
    ep_entry = mf.get("episodes", {}).get(episode, {})
    sel = ep_entry.get("selected_voice")
    if sel and sel not in rejected:
        return sel
    candidates = ep_entry.get("candidates", [])
    # Iterate by VOICE preference (youtube500 first = channel canon),
    # not by candidates list order. The candidates list is alphabetically
    # ordered in the manifest which puts deep600 first — but our canonical
    # preferred voice is youtube500.
    for v in ("youtube500", "deep600", "deep800"):
        if v in rejected:
            continue
        if any(v in cand for cand in candidates):
            return v
    return None


def _microlearning_shot_audio_html(disco, shot_id: int) -> str | None:
    """Per-shot audio playback for microlearning, where audio is stored as
    one big `full_voice_<voice>.wav` + a `voice_timings_<voice>.json` with
    Whisper-aligned start/end per shot — NOT as individual `line_NNN.wav`
    files. So `disco.get_audio()` (which expects per-shot wavs) returns None
    and the viewer used to show "audio missing" — misleading, the audio IS
    available, just bundled.

    Voice selection : honours `output/output_manifest.json::episodes[ep].
    selected_voice` (the canonical, user-blessed default per episode).
    Falls back to the freshest non-rejected voice_timings file.

    Returns None if no `voice_timings_*.json` exists yet (truly missing).
    """
    seg_dir = disco.assets_dir
    # 1. Try the manifest-blessed default voice first
    default_voice = _resolve_default_voice(disco.project_id, disco.script_name)
    timings_path = None
    if default_voice:
        candidate = seg_dir / f"voice_timings_{default_voice}.json"
        if candidate.exists():
            timings_path = candidate

    # 2. Fallback : freshest canonical voice_timings JSON
    if timings_path is None:
        timings_files = sorted(
            seg_dir.glob("voice_timings_*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        canonical = [p for p in timings_files
                     if not any(s in p.stem for s in ("_cropped", "_pretrim", "_v1", "_v2", "_v3"))]
        timings_files = canonical or timings_files
        if not timings_files:
            return None
        timings_path = timings_files[0]

    voice_name = timings_path.stem.replace("voice_timings_", "")
    full_voice = seg_dir / f"full_voice_{voice_name}.wav"
    if not full_voice.exists():
        return None
    try:
        timings = json.loads(timings_path.read_text())
    except Exception:
        return None
    shot_entry = next((s for s in timings.get("shots", []) if s.get("id") == shot_id), None)
    if not shot_entry:
        return None

    start = float(shot_entry.get("start", 0))
    end = float(shot_entry.get("end", start))
    dur = max(0.0, end - start)
    if dur <= 0:
        return None

    # No inline <audio> here — we target the shared `#poVoiceAudio` from the
    # PREVIEW section via JS. Was 109 redundant <audio> tags pointing at the
    # same 14 MB WAV (each triggering a HEAD/byte-range request) which lagged
    # page load badly.
    return (
        f'<div class="shot-audio-inline shot-audio-seg" '
        f'data-start="{start:.3f}" data-end="{end:.3f}" '
        f'data-voice="{voice_name}">'
        f'<button class="seg-play" onclick="playShotSegment(this)" '
        f'title="Play shot segment {start:.2f}s → {end:.2f}s">▶</button>'
        f'<div class="audio-meta">'
        f'<span class="audio-badge">🎙️ shot segment</span> '
        f'<span class="audio-dur">{dur:.2f}s</span> '
        f'<span class="audio-file">{voice_name} · {start:.2f}s→{end:.2f}s</span>'
        f"</div></div>"
    )


def _list_card_panel_html(project_id: str, episode: str, intro: dict) -> str:
    """Render the list-card preview block in place of the Flux variants.

    `intro` is a dict from `shared.list_card_intro_detect` :
      {shot_id, n, idx, text, section, short_label}

    Looks up the actual file pattern on disk because list cards may have a
    pattern suffix (`technique_2_grid.mp4`) or none (`technique_2.mp4`).
    Falls back to a "missing list-card" placeholder if no asset exists yet.
    """
    n = intro["n"]
    seg_dir = ROOT / "projects" / project_id / "segments" / episode / "list_cards"
    base = f"technique_{n}"

    # Find any matching MP4 (with or without pattern suffix)
    mp4_path = seg_dir / f"{base}.mp4"
    poster_path = seg_dir / f"{base}_poster.png"
    if not mp4_path.exists():
        candidates = sorted(seg_dir.glob(f"{base}_*.mp4"))
        if candidates:
            mp4_path = candidates[0]
            poster_path = mp4_path.with_name(mp4_path.stem + "_poster.png")

    rel_mp4 = (
        f"projects/{project_id}/segments/{episode}/list_cards/{mp4_path.name}"
        if mp4_path.exists() else None
    )
    rel_poster = (
        f"projects/{project_id}/segments/{episode}/list_cards/{poster_path.name}"
        if poster_path.exists() else None
    )
    label = intro["short_label"]

    if not rel_mp4:
        return (
            f'<div class="list-card-panel missing">'
            f'<span class="lcp-tag">🃏 LIST-CARD #{n}</span>'
            f'<span class="lcp-label">{label}</span>'
            f'<span class="lcp-warn">⚠ asset manquant — '
            f'<code>generate_list_cards.py --episode {episode}</code></span>'
            f"</div>"
        )

    poster_attr = f' poster="/{rel_poster}"' if rel_poster else ""
    return (
        f'<div class="list-card-panel">'
        f'<div class="lcp-head">'
        f'<span class="lcp-tag">🃏 LIST-CARD #{n}</span>'
        f'<span class="lcp-label">{label}</span>'
        f'<span class="lcp-note">remplace l\'image GenAI sur shot intro de section</span>'
        f"</div>"
        f'<video class="lcp-video" src="/{rel_mp4}"{poster_attr} '
        f'controls preload="metadata" muted loop></video>'
        f"</div>"
    )


def _thumbnail_candidate_control_html(project_id: str, episode: str,
                                      shot_id: int,
                                      is_candidate: bool) -> str:
    """Per-shot inline checkbox to mark a shot as thumbnail candidate.

    State persisted in `output/output_manifest.json::episodes[ep].
    thumbnail_candidates` via POST /api/thumbnail_candidate_toggle.
    The checked state propagates to `generate_youtube_thumbnails.py
    --use-candidates` which produces 1 thumbnail per (candidate × variant).
    """
    checked = "checked" if is_candidate else ""
    cls = "tc-cand-active" if is_candidate else ""
    return (
        f'<div class="thumb-cand-ctrl {cls}" data-shot="{shot_id}" '
        f'data-project="{project_id}" data-episode="{episode}">'
        f'<label class="tc-cand-toggle" '
        f'title="Mark this shot as a thumbnail candidate for A/B test in '
        f'/thumbnails/compare">'
        f'<input type="checkbox" {checked} '
        f'onchange="thumbCandToggle(this)"> '
        f'<span class="tc-cand-icon">🖼️</span> '
        f'<span class="tc-cand-label">Use as thumbnail</span>'
        f'</label>'
        f'</div>'
    )


def _word_image_control_html(project_id: str, episode: str, shot_id: int) -> str:
    """Per-shot inline UI : checkbox + word input + button to generate a
    word-image PNG (orange bg + white word) used to substitute an
    unsatisfying GenAI image. Saved as `shot_{NN}_word_{slug}.png` in the
    segments dir (auto-discovered by AssetDiscovery on next refresh).
    """
    sid = f"{shot_id:02d}"
    return (
        f'<div class="word-image-ctrl" data-shot="{shot_id}">'
        f'<label class="wic-toggle">'
        f'<input type="checkbox" class="wic-cb" '
        f'onchange="toggleWordImage(this)"> '
        f'<span class="wic-icon">🟧</span> Image-mot</label>'
        f'<input type="text" class="wic-input" placeholder="ex: DOPAMINE" '
        f'maxlength="32" disabled '
        f'data-project="{project_id}" data-episode="{episode}" '
        f'data-shot="{shot_id}">'
        f'<button class="wic-go" disabled '
        f'onclick="generateWordImage(this)">Générer</button>'
        f'<span class="wic-status" id="wic-status-{sid}"></span>'
        f"</div>"
    )


# ═══════════════════════════════════════════════════════════════════════
#  generate_page_html — SINGLE entry point for all project types
# ═══════════════════════════════════════════════════════════════════════


def generate_page_html(project_id: str, script_name: str) -> str:
    """Render a unified viewer page for any project/script combo."""
    sys.path.insert(0, str(ROOT))
    from shared.asset_discovery import AssetDiscovery
    from shared.tracking import load_tracking

    disco = AssetDiscovery(project_id, script_name, strict=False)
    shots = disco.get_shots()

    if not shots and not disco.script:
        return f"<h1>Script not found: {project_id}/{script_name}</h1>"

    tracking = load_tracking(project_id)
    ep_match = re.match(r"(s\d+e\d+)", script_name)
    tracking_episode = ep_match.group(1) if ep_match else script_name

    # Feature detection
    voice_refs = disco.get_voice_refs()
    voices = disco.get_voices()
    cut_segments = disco.get_cut_segments()
    nav_scripts = disco.list_scripts()
    has_any_video = any(disco.get_videos(s.id) for s in shots[:3]) if shots else False
    is_linkedin = disco.format == "segments"
    is_microlearning = project_id == "microlearning_youtube"

    config = disco.config
    title = config.get("title", project_id)
    script_title = disco.script.get("title", disco.script.get("author", script_name))

    # ── Stats ────────────────────────────────────────────────────────
    total_dur = 0
    for shot in shots:
        audio = disco.get_audio(shot.id)
        if audio:
            try:
                total_dur += _sf().info(str(audio.path)).duration
            except Exception:
                pass
    if total_dur == 0:
        total_dur = sum(len(s.text) for s in shots) / 15
    n_speakers = len(set(s.speaker for s in shots if s.speaker))

    # ── Sidebar nav (grouped by episode) ────────────────────────────
    nav_html = ""
    # Group scripts by episode prefix (v02_, v03_, etc.)
    import re as _re

    ep_groups = {}
    for ns in nav_scripts:
        m = _re.match(r"(v\d+)_", ns["name"])
        ep_key = m.group(1) if m else "other"
        ep_groups.setdefault(ep_key, []).append(ns)

    for ep_key in sorted(ep_groups.keys()):
        group = ep_groups[ep_key]
        # Episode header from the first script's title
        ep_label = ep_key.upper()
        # Find the "main" script (shortest name = no suffix like _24shots)
        main = sorted(group, key=lambda x: len(x["name"]))[0]
        topic = main.get("title", main["name"]).split("(")[0].split("—")[0].strip()
        if len(topic) > 30:
            topic = topic[:27] + "..."
        nav_html += f'<h3 style="margin-top:8px">{ep_label} — {topic}</h3>'
        for ns in sorted(group, key=lambda x: len(x["name"])):
            active = " active" if ns["active"] else ""
            # Show shot count if available
            shots_info = ""
            try:
                _s = json.loads(
                    (
                        PROJECTS_DIR / project_id / "scripts" / f"script_{ns['name']}.json"
                    ).read_text()
                )
                shots_info = f" ({len(_s['shots'])})"
            except Exception:
                pass
            label = ns["name"].replace(ep_key + "_", "") + shots_info
            nav_html += f'<a href="/storyboard?project={project_id}&script={ns["name"]}" class="snav-item{active}">{label}</a>'

    # ── Voice refs bar ───────────────────────────────────────────────
    vref_bar = ""
    if voice_refs:
        items = ""
        for vr in voice_refs:
            char_display = vr.character.replace("_", " ").title()
            try:
                dur = f"{_sf().info(str(vr.path)).duration:.1f}s"
            except Exception:
                dur = ""
            items += (
                f'<div class="vref-item">'
                f'<span class="vref-name" style="color:{vr.color}">{char_display}</span>'
                f'<audio controls preload="none" src="/{vr.rel}"></audio>'
                f'<span class="vref-dur">{dur}</span>'
                f"</div>"
            )
        vref_bar = (
            f'<div class="vref-bar"><div class="vref-title">Voice References</div>{items}</div>'
        )

    # ── Voice selector (microlearning) ───────────────────────────────
    voice_sel = ""
    # Read output_manifest.json — single source of truth for per-episode
    # voice selection : `episodes[ep].selected_voice` and project-wide
    # `voice_status` (rejected_stylistic voices are hidden).
    manifest_path = ROOT / f"projects/{project_id}/output/output_manifest.json"
    selected_voice = None
    rejected_voices = set()
    if manifest_path.exists():
        try:
            mf = json.loads(manifest_path.read_text())
            for vname, status in mf.get("voice_status", {}).items():
                if str(status).startswith("rejected"):
                    rejected_voices.add(vname)
            ep_entry = mf.get("episodes", {}).get(script_name, {})
            selected_voice = ep_entry.get("selected_voice")
        except Exception:
            pass
    # Show voices that have a full_voice WAV, exclude deprecated + rejected
    _deprecated_voices = {"youtube300", "podcast100", "podcast200", "docu150"}
    active_voices = []
    for v in voices:
        if v.name in _deprecated_voices or v.name in rejected_voices:
            continue
        fa = disco.assets_dir / f"full_voice_{v.name}.wav"
        if fa.exists():
            active_voices.append(v)
    if active_voices:
        opts = ""
        # Default order : output_manifest selected_voice → first available
        default_idx = 0
        if selected_voice:
            for i, v in enumerate(active_voices):
                if v.name == selected_voice:
                    default_idx = i
                    break
        # Build full audio URLs + final-video URLs for each voice.
        # A MP4 is exposed only if mtime(mp4) >= max(mtime(audio), tracking, script).
        # Older MP4 = stale (audio regen / verdict change / script edit since assembly).
        full_audio_urls = {}
        final_video_urls = {}
        stale_voices = []
        output_dir = ROOT / f"projects/{project_id}/output"
        script_path = ROOT / f"projects/{project_id}/scripts/script_{script_name}.json"
        tracking_path = ROOT / f"projects/{project_id}/tracking.json"
        shared_thresholds = []
        if script_path.exists():
            shared_thresholds.append(script_path.stat().st_mtime)
        # Use per-episode verdict timestamps from tracking.json content
        # (NOT the file mtime — that changes for any episode's verdict).
        try:
            import json as _json
            from datetime import datetime as _dt
            _tracking = _json.loads(tracking_path.read_text()) if tracking_path.exists() else {}
            _ep_lines = _tracking.get("episodes", {}).get(script_name, {}).get("lines", {})
            _latest_verdict = 0.0
            for _line in _ep_lines.values():
                for _k, _v in _line.items():
                    if _k.endswith("_timestamp") and isinstance(_v, str):
                        try:
                            _latest_verdict = max(_latest_verdict, _dt.fromisoformat(_v).timestamp())
                        except ValueError:
                            pass
            if _latest_verdict > 0:
                shared_thresholds.append(_latest_verdict)
        except Exception:
            pass
        for v in active_voices:
            fa = disco.assets_dir / f"full_voice_{v.name}.wav"
            if fa.exists():
                full_audio_urls[v.name] = "/" + os.path.relpath(fa, ROOT)
            mp4 = output_dir / f"{script_name}_{v.name}.mp4"
            if not mp4.exists():
                continue
            mp4_mtime = mp4.stat().st_mtime
            thresholds = list(shared_thresholds)
            if fa.exists():
                thresholds.append(fa.stat().st_mtime)
            timings = disco.assets_dir / f"voice_timings_{v.name}.json"
            if timings.exists():
                thresholds.append(timings.stat().st_mtime)
            # 1s tolerance for filesystem-rounded mtimes
            if all(mp4_mtime + 1 >= t for t in thresholds):
                final_video_urls[v.name] = "/" + os.path.relpath(mp4, ROOT)
            else:
                stale_voices.append(v.name)
        full_audio_json = json.dumps(full_audio_urls).replace('"', "&quot;")
        final_video_json = json.dumps(final_video_urls).replace('"', "&quot;")
        has_any_final = bool(final_video_urls)

        for i, v in enumerate(active_voices):
            checked = "checked" if i == default_idx else ""
            full_url = full_audio_urls.get(v.name, "")
            opts += (
                f'<label class="vsel-opt">'
                f'<input type="radio" name="voice" value="{full_url}" '
                f'data-voicename="{v.name}" {checked}>{v.display}'
                f"</label>"
            )

        if has_any_final:
            final_btn = (
                f'<button id="finalVideoBtn" class="vsel-btn final" '
                f'onclick="playFinalVideo()" data-final-urls="{final_video_json}" '
                f'title="Lit le MP4 assemblé output/{script_name}_{{voice}}.mp4">'
                f"Final video</button>"
            )
        elif stale_voices:
            final_btn = (
                f'<button class="vsel-btn final" disabled '
                f'title="MP4 stale ({", ".join(stale_voices)}) — antérieur à audio/tracking/script. '
                f'Relance assemble_microlearning.py.">Final video (stale)</button>'
            )
        else:
            final_btn = (
                '<button class="vsel-btn final" disabled '
                'title="Aucun MP4 assemblé dans output/">Final video</button>'
            )

        voice_sel = (
            f'<div class="vsel-bar">'
            f'  <div class="vsel-group">'
            f'    <span class="vsel-label">Voix</span>{opts}'
            f"  </div>"
            f'  <div class="vsel-divider"></div>'
            f'  <div class="vsel-group actions">'
            f'    <button id="playFullBtn" class="vsel-btn play" onclick="playFullAudio()" '
            f'      data-full-urls="{full_audio_json}" '
            f'      title="Lit l\'audio complet de la voix sélectionnée">Play</button>'
            f'    <button class="vsel-btn preview" onclick="startPreview()" '
            f'      title="Reconstitue la vidéo (images + audio synchro) — utile avant assemblage">'
            f"      Preview</button>"
            f"    {final_btn}"
            f"  </div>"
            f'  <div class="vsel-divider"></div>'
            f'  <div class="vsel-group vsel-player">'
            f'    <audio id="voicePlayer" preload="none" controls '
            f'      data-full-urls="{full_audio_json}"></audio>'
            f'    <span id="nowPlaying" style="font-size:0.65em;color:#6e7681;"></span>'
            f"  </div>"
            f"</div>"
        )

    # ── LinkedIn-specific: selfies + segments text + cut segments ────
    linkedin_html = ""
    if is_linkedin:
        linkedin_html = _build_linkedin_section(disco, tracking, script_name)

    # ── Mode toggle (only for episode projects with videos) ──────────
    mode_toggle = ""
    if has_any_video and not is_linkedin:
        mode_toggle = (
            '<div class="mode-toggle">'
            '<button class="mode-btn active" onclick="setMode(\'skeleton\')">Prompts</button>'
            '<button class="mode-btn" onclick="setMode(\'preview_images\')">Images</button>'
            '<button class="mode-btn" onclick="setMode(\'preview_videos\')">Videos</button>'
            "</div>"
        )

    # ── Build shot panels ────────────────────────────────────────────
    panels_html = ""
    if not is_linkedin:
        panels_html = _build_shot_panels(
            disco,
            shots,
            tracking,
            tracking_episode,
            has_any_video,
            project_id,
            script_name,
        )

    # ── Assemble page ────────────────────────────────────────────────
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8">
<title>{title} — {script_title}</title>
<style>{_css()}</style>
</head><body class="{"microlearning" if is_microlearning else "episode"}">
{_top_frame_html(project_id=project_id, script_name=script_name, title=title,
                 script_title=script_title, n_shots=len(shots),
                 n_speakers=n_speakers, total_dur=total_dur,
                 is_microlearning=is_microlearning)}
{voice_sel}
{vref_bar}
{_pipeline_overview_html(project_id=project_id, episode=script_name, n_shots=len(shots), total_dur=total_dur) if is_microlearning else ""}
{mode_toggle}
<div class="layout" style="position:relative;">
  <div class="sidebar" id="sidebar">
    <h3>Scripts</h3>
    {nav_html}
  </div>
  <button class="sidebar-toggle" id="sidebarToggle" onclick="const s=document.getElementById('sidebar');s.classList.toggle('collapsed');this.textContent=s.classList.contains('collapsed')?'\u25b6':'\u25c0';this.style.left=s.classList.contains('collapsed')?'0':'220px';">\u25c0</button>
  <div class="main">
    {linkedin_html}
    <div id="channelFilter" style="padding:8px 0;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
      <span style="font-size:0.7em;color:#6e7681;">Channels:</span>
      <script>
        function toggleChannel(ch, checked) {{
          document.querySelectorAll('.variant-card[data-variant="'+ch+'"]').forEach(c => {{
            c.style.display = checked ? '' : 'none';
          }});
          localStorage.setItem('channel_'+ch, checked ? '1' : '0');
        }}
        function initChannelFilters() {{
          ['A','B','C','D','E','F'].forEach(ch => {{
            const cb = document.getElementById('ch_'+ch);
            if (cb) {{
              const saved = localStorage.getItem('channel_'+ch);
              if (saved === '0') {{ cb.checked = false; toggleChannel(ch, false); }}
            }}
          }});
        }}
      </script>
      {_channel_checkboxes()}
      <span style="margin-left:16px;font-size:0.7em;color:#6e7681;">|</span>
      <label style="font-size:0.75em;cursor:pointer;margin-left:8px;">
        <input type="checkbox" id="filterUnvalidated" onchange="toggleUnvalidated(this.checked)"> Non validés uniquement
      </label>
      <script>
        function toggleUnvalidated(checked) {{
          document.querySelectorAll('.shot-panel').forEach(panel => {{
            if (checked) {{
              const hasApproved = panel.querySelector('.variant-approved');
              panel.style.display = hasApproved ? 'none' : '';
            }} else {{
              panel.style.display = '';
            }}
          }});
          localStorage.setItem('filter_unvalidated', checked ? '1' : '0');
        }}
        // Restore on load
        if (localStorage.getItem('filter_unvalidated') === '1') {{
          const cb = document.getElementById('filterUnvalidated');
          if (cb) {{ cb.checked = true; setTimeout(() => toggleUnvalidated(true), 100); }}
        }}
      </script>
    </div>
    {panels_html}
  </div>
</div>
<script>initChannelFilters();</script>
<div class="now-playing" id="np"></div>
<div class="lightbox" id="lightbox">
  <img id="lightboxImg">
  <div class="lightbox-close">X</div>
</div>
<div id="finalVideoOverlay">
  <div class="fv-header">
    <span id="fvLabel" class="fv-title">Final video</span>
    <button class="fv-close" onclick="closeFinalVideo()">X</button>
  </div>
  <video id="finalVideoEl" controls preload="none"></video>
</div>
<div id="previewOverlay">
  <div class="pv-header">
    <button class="pv-close" onclick="closePreview()">X</button>
    <span id="pvCounter" class="pv-counter">Shot 1 / 146</span>
  </div>
  <img id="pvImage" class="pv-img" src="">
  <video id="pvVideo" class="pv-img" style="display:none" muted loop playsinline></video>
  <div id="pvText" class="pv-text"></div>
  <div class="pv-verdicts">
    <button class="pv-verdict-approve" onclick="pvVerdict('approved')">Approve</button>
    <button class="pv-verdict-passable" onclick="pvVerdict('passable')">Passable</button>
    <button class="pv-verdict-reject" onclick="pvVerdict('rejected')">Reject</button>
    <span id="pvVerdictDisplay" style="margin-left:12px;font-size:0.85em;"></span>
  </div>
  <div class="pv-controls">
    <div class="pv-timeline" id="pvTimeline">
      <div class="pv-progress" id="pvProgress"></div>
    </div>
    <div class="pv-bar">
      <button onclick="{{const vp=document.getElementById('voicePlayer');if(pvIdx>0)vp.currentTime=pvData.shots[pvIdx-1].start;}}">Prev</button>
      <span id="pvTime">0:00 / 0:00</span>
      <button onclick="{{const vp=document.getElementById('voicePlayer');if(pvIdx<pvData.shots.length-1)vp.currentTime=pvData.shots[pvIdx+1].start;}}">Next</button>
    </div>
  </div>
</div>
<script>{_js(project_id, script_name)}</script>
</body></html>"""


# ═══════════════════════════════════════════════════════════════════════
#  Panel builders (called by generate_page_html)
# ═══════════════════════════════════════════════════════════════════════


def _build_shot_panels(
    disco, shots, tracking, tracking_episode, has_any_video, project_id, script_name
) -> str:
    """Build the HTML for all shot panels."""
    from shared.tracking import get_line_data, get_verdict

    is_microlearning = project_id == "microlearning_youtube"
    speakers = disco.speakers

    # ── List-card intro detection (microlearning only) ─────────────────────
    # For shots whose text starts with "Technique numéro X" / "Étape Y" /
    # "Règle Z", we replace the regular Flux variants with a preview of the
    # list-card poster + MP4 (the assembled section transition). Detection
    # is strict text-match — no false positives on filler shots.
    list_card_intros: dict[int, dict] = {}
    thumb_candidates: set[int] = set()
    if is_microlearning:
        from shared.list_card_intro_detect import list_card_intros_by_shot_id
        list_card_intros = list_card_intros_by_shot_id(disco.script)
        # Persistent thumbnail-candidate marks (per-episode in output_manifest)
        thumb_candidates = set(_thumbnail_candidates(project_id, script_name))
    colors_list = ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a78bfa", "#f97316", "#06b6d4"]
    speaker_colors = {sid: colors_list[i % len(colors_list)] for i, sid in enumerate(speakers)}

    # Image style prefix/suffix from script (for full prompt display)
    img_prefix = disco.script.get("image_style_prefix", "")
    img_suffix = disco.script.get("image_style_suffix", "")

    # Build prompt lookups from script shots for all channels
    flux_prompts = {}
    flux_prompts_B = {}
    flux_prompts_C = {}
    flux_prompts_E = {}
    klein_prompts_F = {}
    for s in disco.script.get("shots", []):
        sid = s.get("id", 0)
        if s.get("flux_prompt"):
            flux_prompts[sid] = s["flux_prompt"]
        if s.get("flux_prompt_B"):
            flux_prompts_B[sid] = s["flux_prompt_B"]
        if s.get("flux_prompt_C"):
            flux_prompts_C[sid] = s["flux_prompt_C"]
        if s.get("flux_prompt_E"):
            flux_prompts_E[sid] = s["flux_prompt_E"]
        if s.get("klein_prompt"):
            klein_prompts_F[sid] = s["klein_prompt"]

    html = ""
    prev_section = None

    for shot in shots:
        sid = shot.speaker
        color = speaker_colors.get(sid, "#888")
        sp_name = (
            speakers.get(sid, {}).get("name", sid) if isinstance(speakers.get(sid), dict) else sid
        )

        # Section divider
        if shot.section and shot.section != prev_section:
            label = shot.section.upper().replace("_", " ")
            # Only append scene_desc if it's different from section name
            if shot.scene_desc and shot.scene_desc.lower().replace(
                "_", " "
            ) != shot.section.lower().replace("_", " "):
                label += f" — {shot.scene_desc}"
            html += f'<div class="section-divider"><span>{label}</span></div>'
            prev_section = shot.section

        line_idx = shot.id - 1
        line_trk = get_line_data(tracking, tracking_episode, line_idx)

        # Get assets
        images = disco.get_images(shot.id)
        videos = disco.get_videos(shot.id) if has_any_video else {}
        audio = disco.get_audio(shot.id)
        audio_rel = audio.rel if audio else ""

        # Per-shot audio map (for voice selector)
        shot_audio_map = {}
        for v in disco.get_voices():
            a = disco.get_audio(shot.id, v.name)
            if a:
                shot_audio_map[v.name] = "/" + a.rel
        shot_audio_json = (
            json.dumps(shot_audio_map).replace('"', "&quot;") if shot_audio_map else ""
        )

        # Build verdict map for JS version switching
        verdict_map = {}
        for vrt in sorted(set(list(images.keys()) + list(videos.keys()) + ["A"])):
            for atype in ("image", "video"):
                v = get_verdict(tracking, tracking_episode, line_idx, vrt, atype)
                vrd_ver = line_trk.get(f"verdict_{vrt}_{atype}_version", "")
                if v:
                    verdict_map[f"{vrt}_{atype}"] = {"verdict": v, "version": vrd_ver}
        verdict_json = json.dumps(verdict_map).replace('"', "&quot;") if verdict_map else ""

        # Badges
        badges = ""
        if audio:
            badges += '<span class="badge badge-ok">Audio</span>'
        if images:
            badges += '<span class="badge badge-ok">Image</span>'
        if videos:
            badges += '<span class="badge badge-ok">Video</span>'

        # ── Image variant cards ──────────────────────────────────────
        # Channel display order : W (word-image override, user-generated)
        # appears FIRST so it's visually prioritised. Then A-F alphabetical.
        def _channel_sort_key(letter: str) -> tuple[int, str]:
            return (0, letter) if letter == "W" else (1, letter)
        img_cards = ""
        for letter in sorted(images.keys(), key=_channel_sort_key):
            assets = images[letter]
            if not assets:
                continue
            # Build version list
            versions = [(a.version or a.style or a.seed or "v1", a.rel) for a in assets]
            # Active version: prefer verdict version for this channel, then selected, then newest
            verdict_ver = line_trk.get(f"verdict_{letter}_image_version", "")
            saved_ver = (
                line_trk.get("selected_image_version", "")
                if line_trk.get("selected_image") == letter
                else ""
            )
            target_ver = verdict_ver or saved_ver
            active_idx = 0
            if target_ver:
                for idx, (lbl, _) in enumerate(versions):
                    if lbl == target_ver:
                        active_idx = idx
                        break
            # Verdict display — show if verdict exists (version already matched by active_idx)
            v = get_verdict(tracking, tracking_episode, line_idx, letter, "image")
            initial_verdict = v if v else ""

            # Stale detection: image regenerated after last verdict → mark as NEW
            is_new = False
            if v and versions:
                verdict_ts_str = line_trk.get(f"verdict_{letter}_image_timestamp", "")
                if verdict_ts_str:
                    try:
                        from datetime import datetime as _dt_cmp

                        v_ts = _dt_cmp.fromisoformat(verdict_ts_str).timestamp()
                        img_mtime = os.path.getmtime(ROOT / versions[active_idx][1])
                        if img_mtime > v_ts + 1.0:  # 1s margin to avoid races
                            is_new = True
                    except (ValueError, OSError):
                        pass

            extra_css = "episode-card" if has_any_video else ""
            saved_zoom = float(line_trk.get(f"zoom_{letter}_image", 1.0))
            img_cards += _html_variant_card(
                rel_path=versions[active_idx][1] if versions else "",
                variant_letter=letter,
                verdict=initial_verdict,
                is_video=False,
                versions=versions,
                active_ver_idx=active_idx,
                extra_css=extra_css,
                zoom_level=saved_zoom,
                is_new=is_new,
            )

        # ── Stock channels G/H/I (semantic-search categories) ────────────
        # Top-scoring stock candidate per category, with mousewheel
        # cycling client-side through up to 50 ranked candidates.
        # Inserted AFTER A-F so the user keeps the familiar Klein/Flux
        # variants first and the new semantic suggestions to the right.
        _stock_by_ch = _stock_top_per_channel(project_id, script_name, shot.id, top_n=50)
        # If the user has already validated a stock channel for this shot,
        # honour it as the initial rank pre-selection.
        _stock_sel_path = ""
        _stock_sel_ch = line_trk.get("selected_image")
        if _stock_sel_ch in ("G", "H", "I"):
            _stock_sel_path = line_trk.get("selected_image_file") or ""
        for ch in ("G", "H", "I"):
            img_cards += _html_stock_variant_card(
                ch, _stock_by_ch.get(ch, []),
                selected_path=_stock_sel_path if _stock_sel_ch == ch else "",
            )

        # ── Video variant cards ──────────────────────────────────────
        vid_cards = ""
        for letter in sorted(videos.keys()):
            assets = videos[letter]
            if not assets:
                continue
            versions = [(a.version, a.rel) for a in assets]
            saved_ver = line_trk.get("selected_video_version", "")
            active_idx = 0
            if saved_ver:
                for idx, (lbl, _) in enumerate(versions):
                    if lbl == saved_ver:
                        active_idx = idx
                        break
            displayed_ver = versions[active_idx][0] if versions else ""
            v = get_verdict(tracking, tracking_episode, line_idx, letter, "video")
            verdict_ver = line_trk.get(f"verdict_{letter}_video_version", "")

            # Show verdict if: no version tracking (old entries), or version matches displayed
            # Normalize: v5c == v5_clean == v5 (same base version)
            def _ver_base(ver):
                return re.sub(r"_?clean$|c$", "", ver) if ver else ""

            ver_match = (
                (not verdict_ver)
                or (not displayed_ver)
                or (_ver_base(verdict_ver) == _ver_base(displayed_ver))
            )
            initial_verdict = v if (v and ver_match) else ""

            vid_cards += _html_variant_card(
                rel_path=versions[active_idx][1] if versions else "",
                variant_letter=letter,
                verdict=initial_verdict,
                is_video=True,
                versions=versions,
                active_ver_idx=active_idx,
                video_src=versions[active_idx][1] if versions else "",
                extra_css="episode-card",
            )

        # Build per-shot inline audio preview (LTX input) ────────────
        if audio:
            audio_fname = os.path.basename(audio.rel)
            shot_audio_inline_html = (
                f'<div class="shot-audio-inline">'
                f'<audio controls preload="none" src="/{audio.rel}"></audio>'
                f'<div class="audio-meta">'
                f'<span class="audio-badge">🎙️ LTX input</span> '
                f'<span class="audio-dur">{audio.duration:.2f}s</span> '
                f'<span class="audio-file">{audio_fname}</span>'
                f"</div></div>"
            )
        else:
            # Microlearning fallback : audio is `full_voice_X.wav` +
            # `voice_timings_X.json` (Whisper-aligned), not per-shot wavs.
            ml_audio = (_microlearning_shot_audio_html(disco, shot.id)
                        if is_microlearning else None)
            if ml_audio:
                shot_audio_inline_html = ml_audio
            else:
                shot_audio_inline_html = (
                    f'<div class="shot-audio-inline missing">'
                    f'<div class="audio-meta">'
                    f'<span class="audio-badge">⚠️ audio missing</span> '
                    f'<span class="audio-file">expected: line_{shot.id:03d}_{shot.speaker}.wav</span>'
                    f"</div></div>"
                )

        # ── Build shot panel ─────────────────────────────────────────
        # For episode projects with videos: skeleton + images + videos modes
        if has_any_video:
            # Prompts mode
            scene = shot
            img_prompt = scene.image_prompt or ""
            skeleton = (
                f'<div data-mode="skeleton">'
                f'<div class="prompt-section"><div class="prompt-value dialogue">&laquo; {shot.text} &raquo;</div></div>'
                f'<div class="prompt-section"><div class="prompt-label">Image</div><div class="prompt-value prompt-text">{img_prompt[:200]}</div></div>'
                f"</div>"
            )
            images_mode = f'<div data-mode="preview_images" style="display:none"><div class="variants-row">{img_cards}</div><div class="shot-text">&laquo; {shot.text} &raquo;</div></div>'
            videos_mode = f'<div data-mode="preview_videos" style="display:none"><div class="variants-row">{vid_cards}</div><div class="shot-text">&laquo; {shot.text} &raquo;</div></div>'

            html += f"""
            <div class="shot-panel" data-shot="{shot.id}" data-line="{line_idx}"
                 data-audio="{audio_rel}" data-shot-audio="{shot_audio_json}"
                 data-verdict-map="{verdict_json}">
              <div class="shot-header" style="background: {color}20">
                <span class="shot-speaker" style="color: {color}">{sp_name}</span>
                <span class="shot-num">#{shot.id}</span>
                {badges}
                <button class="reject-all-btn" data-shot="{shot.id}" title="Rejeter tout">&#10007; tout</button>
              </div>
              {shot_audio_inline_html}
              {skeleton}
              {images_mode}
              {videos_mode}
            </div>"""
        else:
            # Simple mode: images only (microlearning / flat)
            html += f"""
            <div class="shot-panel" data-shot="{shot.id}" data-line="{line_idx}"
                 data-audio="{audio_rel}" data-shot-audio="{shot_audio_json}"
                 data-verdict-map="{verdict_json}">
              <div class="shot-header">
                <span class="shot-num">#{shot.id}</span>
                {'<span class="shot-dur">' + str(shot.duration_est) + "s</span>" if shot.duration_est else ""}
                {f'<span class="shot-speaker" style="color:{color}">{sp_name}</span>' if sp_name else ""}
                {badges}
                <button class="reject-all-btn" data-shot="{shot.id}" title="Rejeter tout">&#10007; tout</button>
              </div>
              {shot_audio_inline_html}
              <div class="shot-text">{shot.text}</div>
              {'<div class="shot-prompt"><span class="prompt-prefix">' + img_prefix + "</span>" + shot.image_prompt + '<span class="prompt-suffix">' + img_suffix + "</span></div>" if shot.image_prompt else ""}
              {'<div class="shot-prompt flux-prompt"><span class="prompt-label-flux">FLUX A:</span> ' + flux_prompts.get(shot.id, "").replace(chr(34), "&quot;").replace("<", "&lt;") + "</div>" if flux_prompts.get(shot.id) else ""}
              {'<div class="shot-prompt flux-prompt"><span class="prompt-label-flux">FLUX B:</span> ' + flux_prompts_B.get(shot.id, "").replace(chr(34), "&quot;").replace("<", "&lt;") + "</div>" if flux_prompts_B.get(shot.id) else ""}
              {'<div class="shot-prompt flux-prompt"><span class="prompt-label-flux">FLUX C:</span> ' + flux_prompts_C.get(shot.id, "").replace(chr(34), "&quot;").replace("<", "&lt;") + "</div>" if flux_prompts_C.get(shot.id) else ""}
              {'<div class="shot-prompt flux-prompt"><span class="prompt-label-flux" style="color:#22c55e;">E (Flux):</span> ' + flux_prompts_E.get(shot.id, "").replace(chr(34), "&quot;").replace("<", "&lt;") + "</div>" if flux_prompts_E.get(shot.id) else ""}
              {'<div class="shot-prompt flux-prompt"><span class="prompt-label-flux" style="color:#f59e0b;">F (Klein):</span> ' + klein_prompts_F.get(shot.id, "").replace(chr(34), "&quot;").replace("<", "&lt;") + "</div>" if klein_prompts_F.get(shot.id) else ""}
              {_list_card_panel_html(project_id, script_name, list_card_intros[shot.id]) if shot.id in list_card_intros else f'<div class="variants-row">{img_cards}</div>'}
              {_thumbnail_candidate_control_html(project_id, script_name, shot.id, shot.id in thumb_candidates) if is_microlearning and shot.id not in list_card_intros else ""}
              {_word_image_control_html(project_id, script_name, shot.id) if is_microlearning and shot.id not in list_card_intros else ""}
            </div>"""

    # ── Free / Archive sidebar (fixed right panel) ──────────────────────
    # Collect all scene_* and _archive/*.png images
    archive_files = sorted(disco.assets_dir.glob("scene_*_*.png"))
    archive_dir = disco.assets_dir / "_archive"
    if archive_dir.exists():
        archive_files += sorted(archive_dir.glob("*.png"))

    # Exclude images currently used by ANY shot (via get_images)
    used_files = set()
    for si, shot in enumerate(shots):
        shot_images = disco.get_images(si + 1)
        for ch_imgs in shot_images.values():
            for img_asset in ch_imgs:
                used_files.add(img_asset.path.name)
    # Also exclude explicitly assigned free images
    _ep_trk = tracking.get("episodes", {}).get(tracking_episode, {})
    for line_key, line_data in _ep_trk.get("lines", {}).items():
        assigned = line_data.get("assigned_free_image", "")
        if assigned:
            used_files.add(Path(assigned).name)
    # Check deprecated images (stored at EPISODE level, not line level)
    deprecated_files = set()
    for d in _ep_trk.get("deprecated_images", []):
        deprecated_files.add(Path(d).name)

    free_files = [
        f for f in archive_files if f.name not in used_files and f.name not in deprecated_files
    ]
    # Deprecated files: match by name in archive_files, OR resolve full paths from tracking
    dep_files = [f for f in archive_files if f.name in deprecated_files]
    # Also add deprecated files referenced in tracking that aren't in archive_files
    for dep_rel in _ep_trk.get("deprecated_images", []):
        dep_path = ROOT / dep_rel
        if dep_path.exists() and dep_path.name not in {f.name for f in dep_files}:
            dep_files.append(dep_path)

    # Always compute groups (sidebar shows cross-episode images even when free_files is empty)
    char_groups = {}
    if free_files:
        for f in free_files:
            # Try to detect character from filename or path
            fname = f.name.lower()
            detected = "Autres"
            for char_name in ["grenadine", "fraise", "avocat", "mangue", "citron", "cerise"]:
                if char_name in fname:
                    detected = char_name.capitalize()
                    break
            if detected == "Autres" and "scene_" in fname:
                # Detect character from image_prompt content (character card keywords)
                import re as _re

                m = _re.search(r"scene_(\d+)", fname)
                if m:
                    scene_num = int(m.group(1))
                    script_path = disco.pdir / f"script_{disco.script_name}.json"
                    if script_path.exists():
                        try:
                            _scr = json.loads(script_path.read_text(encoding="utf-8"))
                            for sc in _scr.get("scenes", []):
                                if sc["scene_id"] == scene_num:
                                    prompt = sc.get("image_prompt", "").lower()
                                    # Detect from character card keywords in prompt
                                    char_markers = {
                                        "Grenadine": "pomegranate",
                                        "Fraise": "strawberry",
                                        "Avocat": "avocado",
                                        "Mangue": "mango",
                                        "Citron": "lemon",
                                        "Cerise": "cherry",
                                    }
                                    for cname, marker in char_markers.items():
                                        if marker in prompt:
                                            detected = cname
                                            break
                                    break
                        except Exception:
                            pass
            if detected not in char_groups:
                char_groups[detected] = []
            char_groups[detected].append(f)

    # Collect images from OTHER episodes for same characters (always, not just when free_files)
    other_ep_images = {}  # char_name -> [files from other eps]
    ep_match = re.match(r"(s\d+e\d+)", disco.script_name)
    current_ep = ep_match.group(1) if ep_match else disco.script_name
    # Load tracking for other episodes to check which images are "free" (rejected/replaced)
    _full_tracking = tracking  # already loaded
    for ep_dir in sorted(disco.pdir.glob("segments/s01e*")):
        ep_name = ep_dir.name
        if ep_name == current_ep or ep_name.endswith("_vB") or "_option" in ep_name:
            continue
        # Only include images that have been REJECTED or where another variant was SELECTED
        _other_ep_trk = _full_tracking.get("episodes", {}).get(ep_name, {}).get("lines", {})
        for img_file in sorted(ep_dir.glob("scene_*_*.png")):
            # Check if this image's scene has a rejected verdict or another selection
            _m = re.search(r"scene_(\d+)_([A-C])", img_file.name)
            if _m:
                _scene_num = int(_m.group(1))
                _channel = _m.group(2)
                # Find the line index for this scene (approximate: scene_id - 1)
                _line_key = str(_scene_num - 1)
                _line_trk = _other_ep_trk.get(_line_key, {})
                _verdict = _line_trk.get(f"verdict_{_channel}_image", "")
                _selected = _line_trk.get("selected_image", "")
                # Only show as free if: rejected, OR another channel was selected (this one is spare)
                if not _verdict and not _selected:
                    continue  # No verdict = not yet reviewed = not available
                if _verdict == "approved" and _selected == _channel:
                    continue  # This is the active approved image = not free
            fname = img_file.name.lower()
            detected_char = "Autres"
            # Detect character from image_prompt content
            other_script = disco.pdir / f"script_{ep_name}.json"
            if other_script.exists():
                try:
                    _osc = json.loads(other_script.read_text(encoding="utf-8"))
                    m = re.search(r"scene_(\d+)", fname)
                    if m:
                        scene_num = int(m.group(1))
                        _char_markers = {
                            "Grenadine": "pomegranate",
                            "Fraise": "strawberry",
                            "Avocat": "avocado",
                            "Mangue": "mango",
                            "Citron": "lemon",
                            "Cerise": "cherry",
                        }
                        for sc in _osc.get("scenes", []):
                            if sc["scene_id"] == scene_num:
                                _prompt = sc.get("image_prompt", "").lower()
                                for _cn, _mk in _char_markers.items():
                                    if _mk in _prompt:
                                        detected_char = _cn
                                        break
                                break
                except Exception:
                    pass
            if detected_char not in other_ep_images:
                other_ep_images[detected_char] = []
            other_ep_images[detected_char].append(img_file)

    has_sidebar_content = bool(free_files) or any(other_ep_images.values()) or bool(dep_files)
    sidebar_html = (
        '<div id="free-sidebar"><h3>&#128230; Free / Archives</h3><div id="free-sidebar-inner">'
        if has_sidebar_content
        else ""
    )
    char_colors = {
        "Grenadine": "#8b0000",
        "Fraise": "#ff6b6b",
        "Avocat": "#4ecdc4",
        "Mangue": "#f59e0b",
        "Citron": "#ffe66d",
        "Cerise": "#a78bfa",
        "Autres": "#6e7681",
    }

    def _img_tag(f, extra_class=""):
        rel = os.path.relpath(f, ROOT)
        try:
            _mt = int(os.path.getmtime(f))
        except OSError:
            _mt = 0
        return (
            f'<img class="free-img {extra_class}" src="/{rel}?t={_mt}" draggable="true" '
            f'data-rel="{rel}" data-name="{f.name}" loading="lazy" title="{f.name}">'
        )

    for char_name in ["Grenadine", "Fraise", "Avocat", "Mangue", "Citron", "Cerise", "Autres"]:
        current_files = char_groups.get(char_name, [])
        other_files = other_ep_images.get(char_name, [])
        if not current_files and not other_files:
            continue
        color = char_colors.get(char_name, "#6e7681")
        total = len(current_files) + len(other_files)
        sidebar_html += f'<div class="char-group"><span class="char-group-title" style="border-left:3px solid {color};color:{color};">{char_name} ({total})</span>'
        sidebar_html += '<div class="char-content">'
        # Current episode column
        if current_files:
            sidebar_html += '<div class="char-col char-col-current">'
            sidebar_html += f'<div class="char-col-label">Cet épisode ({len(current_files)})</div>'
            for f in current_files:
                sidebar_html += _img_tag(f)
            sidebar_html += "</div>"
        # Other episodes column
        if other_files:
            sidebar_html += '<div class="char-col char-col-other">'
            sidebar_html += (
                f'<div class="char-col-label">Autres épisodes ({len(other_files)})</div>'
            )
            for f in other_files:
                sidebar_html += _img_tag(f)
            sidebar_html += "</div>"
        sidebar_html += "</div></div>"

    if has_sidebar_content:
        sidebar_html += "</div>"  # close inner

        # Trash zone (fixed at bottom)
        sidebar_html += '<div id="free-trash">&#128465; Glisser ici pour déprécier'
        for f in dep_files:
            sidebar_html += _img_tag(f)
        sidebar_html += "</div>"
        sidebar_html += "</div>"  # close sidebar
        html += sidebar_html
        html += '<script>document.body.classList.add("has-free-sidebar");</script>'

        # ── Sidebar JS: complete image state management ──────────────────
        _js_project = project_id.replace("'", "\\'")
        _js_episode = script_name.replace("'", "\\'")
        html += f"""<script>
(function() {{
  let selectedFreeImg = null;
  const PROJECT = '{_js_project}';
  const EPISODE = '{_js_episode}';

  function apiCall(endpoint, data) {{
    return fetch('/api/' + endpoint, {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify(Object.assign({{project: PROJECT, episode: EPISODE}}, data))
    }}).then(r => r.json());
  }}

  function deselectFree() {{
    if (selectedFreeImg) {{ selectedFreeImg.style.outline = ''; selectedFreeImg = null; }}
  }}

  // ── FREE SIDEBAR: click-to-select free images ──
  document.querySelectorAll('#free-sidebar .free-img').forEach(img => {{
    img.addEventListener('click', e => {{
      e.stopPropagation();
      deselectFree();
      if (selectedFreeImg === img) return;
      selectedFreeImg = img;
      img.style.outline = '3px solid #58a6ff';
    }});
    img.setAttribute('draggable', 'true');
    img.addEventListener('dragstart', e => {{
      e.dataTransfer.setData('text/plain', img.dataset.rel);
      e.dataTransfer.setData('source', 'free');
    }});
  }});

  // ── SHOT PANELS: assign/unassign ──
  document.querySelectorAll('.shot-panel').forEach(panel => {{
    const line = panel.dataset.line;

    // Click to assign selected free image
    panel.addEventListener('click', e => {{
      if (!selectedFreeImg) return;
      if (e.target.closest('.variant-btn, .reject-all-btn, button, select')) return;
      const rel = selectedFreeImg.dataset.rel;
      // Auto-assign without confirm dialog
      apiCall('assign-free-image', {{line: line, image_rel: rel}}).then(d => {{
        if (d.ok) location.reload();
      }});
    }});

    // Drop to assign
    panel.addEventListener('dragover', e => {{ e.preventDefault(); panel.classList.add('drop-target'); }});
    panel.addEventListener('dragleave', () => panel.classList.remove('drop-target'));
    panel.addEventListener('drop', e => {{
      e.preventDefault();
      panel.classList.remove('drop-target');
      const rel = e.dataTransfer.getData('text/plain');
      if (!rel) return;
      // Prevent drop on self (image already in this shot)
      const existing = panel.querySelectorAll('.variant-card img');
      for (const ex of existing) {{
        if (ex.src.includes(rel.replace(/.*\//, ''))) return;
      }}
      // Auto-assign without confirm dialog
      apiCall('assign-free-image', {{line: line, image_rel: rel}}).then(d => {{
        if (d.ok) location.reload();
      }});
    }});

    // Make canal F images in shots draggable BACK to sidebar (unassign)
    panel.querySelectorAll('.variant-card[data-variant="F"] img').forEach(fImg => {{
      fImg.setAttribute('draggable', 'true');
      fImg.addEventListener('dragstart', e => {{
        e.dataTransfer.setData('text/plain', fImg.closest('.variant-card').querySelector('img').src);
        e.dataTransfer.setData('source', 'shot');
        e.dataTransfer.setData('line', line);
      }});
    }});
  }});

  // ── SIDEBAR: accept drops back from shots (unassign) ──
  const sidebar = document.getElementById('free-sidebar-inner');
  if (sidebar) {{
    sidebar.addEventListener('dragover', e => {{ e.preventDefault(); sidebar.style.background = '#1c2333'; }});
    sidebar.addEventListener('dragleave', () => sidebar.style.background = '');
    sidebar.addEventListener('drop', e => {{
      e.preventDefault();
      sidebar.style.background = '';
      const source = e.dataTransfer.getData('source');
      const line = e.dataTransfer.getData('line');
      if (source === 'shot' && line) {{
        apiCall('unassign-image', {{line: line}}).then(d => {{
          if (d.ok) location.reload();
        }});
      }}
    }});
  }}

  // ── COLLAPSE character groups ──
  document.querySelectorAll('#free-sidebar .char-group-title').forEach(t => {{
    t.addEventListener('click', () => t.parentElement.classList.toggle('collapsed'));
  }});
  document.querySelectorAll('#free-sidebar .char-group-title').forEach(t => {{
    if (t.textContent.includes('Autres')) t.parentElement.classList.add('collapsed');
  }});

  // ── TRASH ZONE ──
  const trash = document.getElementById('free-trash');
  if (trash) {{
    trash.addEventListener('dragover', e => {{ e.preventDefault(); trash.classList.add('drag-over'); }});
    trash.addEventListener('dragleave', () => trash.classList.remove('drag-over'));
    trash.addEventListener('drop', e => {{
      e.preventDefault();
      trash.classList.remove('drag-over');
      const rel = e.dataTransfer.getData('text/plain');
      if (!rel) return;
      apiCall('deprecate-image', {{image_rel: rel}}).then(d => {{
        if (d.ok) location.reload();
      }});
    }});
    // Click trash with selected image
    trash.addEventListener('click', () => {{
      if (!selectedFreeImg) return;
      const rel = selectedFreeImg.dataset.rel;
      apiCall('deprecate-image', {{image_rel: rel}}).then(d => {{
        if (d.ok) location.reload();
      }});
    }});
  }}

  // ── Deselect on Escape ──
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') deselectFree(); }});
}})();
</script>"""

    # ── Orphan images (images on disk with no matching shot in script) ──
    shot_ids = {s.id for s in shots}
    orphan_files = []
    for f in sorted(disco.assets_dir.glob("shot_*_flux_*.png")):
        try:
            fid = int(f.name.split("_")[1])
            if fid not in shot_ids:
                orphan_files.append(f)
        except (ValueError, IndexError):
            pass
    if orphan_files:
        html += '<div style="margin-top:30px;padding:20px;border-top:2px solid #30363d;">'
        html += '<h2 style="color:#f0883e;font-size:1em;margin-bottom:12px;">Images orphelines</h2>'
        html += '<p style="font-size:0.7em;color:#6e7681;margin-bottom:10px;">Images sur disque sans shot correspondant dans le script actuel. Réassignables.</p>'
        html += '<div class="variants-row" style="flex-wrap:wrap;">'
        for f in orphan_files:
            rel = os.path.relpath(f, ROOT)
            try:
                _mtime = int(os.path.getmtime(f))
            except OSError:
                _mtime = 0
            html += (
                f'<div class="variant-card" style="max-width:180px;">'
                f'<img src="/{rel}?t={_mtime}" loading="lazy" style="max-width:100%">'
                f'<div style="font-size:0.6em;color:#8b949e;text-align:center;">{f.name}</div>'
                f"</div>"
            )
        html += "</div></div>"

    return html


def _build_linkedin_section(disco, tracking, script_name) -> str:
    """Build LinkedIn-specific header, segments, and cut segments."""

    script = disco.script
    author = script.get("author", script_name.replace("_", " ").title())
    source_url = script.get("source_url", "")
    segments = script.get("segments", [])
    ltx_prompt = script.get("ltx_prompt", disco.config.get("ltx_prompt_default", ""))

    # Selfie images
    selfie_html = ""
    images_shot1 = disco.get_images(1) if disco.get_shots() else {}
    for letter in sorted(images_shot1.keys()):
        for asset in images_shot1[letter]:
            selfie_html += f'<img src="/{asset.rel}" class="li-selfie" title="{letter}">'

    # Segment text
    text_html = ""
    for si, seg in enumerate(segments):
        emotion = seg.get("emotion", "")
        em_badge = f' <span class="li-emotion">{emotion}</span>' if emotion else ""
        text_html += f'<div class="li-segment"><span class="li-seg-num">S{si + 1}</span> {seg["text"]}{em_badge}</div>'

    # Voice refs
    voiceref_html = ""
    for vr in disco.get_voice_refs():
        voiceref_html += (
            f'<div class="li-asset-row">'
            f'<span class="li-asset-name">{vr.path.name}</span>'
            f'<audio controls preload="none" src="/{vr.rel}"></audio>'
            f'<span class="li-dur">{_audio_dur(vr.path)}</span>'
            f'<span class="li-date">{_file_date(vr.path)}</span>'
            f"</div>"
        )

    # Cut segments (lineage-based runs from asset_registry)
    cut_html = _build_linkedin_lineage_runs(disco, script_name)
    cut_data = disco.get_cut_segments()

    # Final outputs — current + archived
    final_html = ""
    output_dir = disco.pdir / "output"
    if output_dir.exists():
        current = sorted(
            output_dir.glob(f"{script_name}*.*"), key=lambda p: p.stat().st_mtime, reverse=True
        )
        current = [
            f for f in current if f.suffix in (".mp4", ".wav") and not f.name.startswith("_")
        ]
        archive_subdir = output_dir / "_archive"
        archived = []
        if archive_subdir.is_dir():
            archived = sorted(
                archive_subdir.glob(f"{script_name}*.mp4"),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
        for ff, badge in [(f, "") for f in current] + [
            (f, ' <span style="color:#d29922;font-size:0.7em;">(archived)</span>') for f in archived
        ]:
            sz = ff.stat().st_size / (1024 * 1024)
            mtime = _file_date(ff) if "_file_date" in dir() else ""
            if ff.suffix == ".mp4":
                final_html += (
                    f'<div class="li-asset-row li-video-row">'
                    f'<span class="li-asset-name">{ff.name} ({sz:.1f} MB){badge}</span>'
                    f'<video controls preload="none" src="/{os.path.relpath(ff, ROOT)}" class="li-video-inline"></video>'
                    f"</div>"
                )

    # Archived versions (global snapshots) — scan cut_segments/_archive/*/
    archive_html = _build_linkedin_archives_section(disco)

    # Assemble
    result = f"""
    <div class="li-header">
      <div class="li-selfies">{selfie_html}</div>
      <div class="li-info">
        <div class="li-author">{author}</div>
        {'<a class="li-source" href="' + source_url + '" target="_blank">' + source_url[:80] + "...</a>" if source_url else ""}
        <div style="margin-top:10px">{text_html}</div>
        <div class="li-prompt">LTX: {ltx_prompt[:200]}</div>
      </div>
    </div>
    {'<div class="li-section"><div class="li-section-title">Voice Reference</div>' + voiceref_html + "</div>" if voiceref_html else ""}
    {'<div class="li-section"><div class="li-section-title">Cut Segments (' + str(len(cut_data)) + ")</div>" + cut_html + "</div>" if cut_html else ""}
    {'<div class="li-section"><div class="li-section-title">Final Output</div>' + final_html + "</div>" if final_html else ""}
    {archive_html}
    """
    return result


def _build_linkedin_lineage_runs(disco, script_name: str) -> str:
    """Render LinkedIn runs grouped by asset_registry timestamp clusters.

    For each run cluster (assets generated within the same hour):
      - Group by asset_type (tts_audio, padded_audio, ltx_video, depadded_video, final_video)
      - Show lineage: sources → derived asset
      - Render playable media + metadata (prompt, seed, params, timestamp)
    """
    from collections import defaultdict

    # Load registry
    registry_path = disco.pdir / "asset_registry.json"
    if not registry_path.exists():
        return '<div class="li-section"><div class="li-section-title">Lineage</div><div style="padding:16px;color:#6e7681;">Pas de asset_registry.json</div></div>'

    try:
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
    except Exception as e:
        return f'<div class="li-section">Registry error: {e}</div>'

    all_assets = registry.get("assets", [])
    # Filter assets for this speaker
    speaker_assets = [a for a in all_assets if script_name in a.get("file_path", "")]
    if not speaker_assets:
        return (
            '<div class="li-section"><div class="li-section-title">Lineage</div><div style="padding:16px;color:#6e7681;">Aucun asset registré pour '
            + script_name
            + "</div></div>"
        )

    # Group by hour bucket (YYYY-MM-DDTHH) = one "run"
    runs = defaultdict(list)
    for a in speaker_assets:
        ts = a.get("timestamp", "")[:13]
        if ts:
            runs[ts].append(a)

    # Also scan filesystem for assets not in registry (source TTS, selfie refs)
    # Build path → latest_asset map for quick lookup
    path_to_asset = {}
    for a in speaker_assets:
        p = a.get("file_path", "")
        if p and (
            p not in path_to_asset or a.get("timestamp", "") > path_to_asset[p].get("timestamp", "")
        ):
            path_to_asset[p] = a

    TYPE_LABELS = {
        "tts_audio": "🎙️ TTS raw",
        "tts": "🎙️ TTS raw",
        "padded_audio": "🔉 Padded audio (LTX input)",
        "ltx_video": "🎬 LTX video (raw)",
        "depadded_video": "✂️ Depadded + clean audio",
        "final_video": "🏁 Final Output",
        "concat": "🔗 Concat",
        "source_image": "🖼️ Input image (LTX)",
    }
    TYPE_ORDER = [
        "tts_audio",
        "padded_audio",
        "ltx_video",
        "depadded_video",
        "final_video",
        "concat",
    ]

    def _resolve(rel_path: str) -> tuple[str, bool]:
        """Try several bases for a registry-stored path. Returns (ROOT-relative, is_archived).

        asset_registry stores paths relative to the PROJECT dir (e.g.
        `segments/<speaker>/cut_segments/tts_000.wav`). Legacy callers may pass
        ROOT-relative paths. Sources in the registry may also use
        speaker-relative names (e.g. `selfie_ltx.png`, `ltx_000_lastframe.png`).
        Try all three, then search `_archive/*/` siblings.
        """
        if not rel_path:
            return "", False
        candidates = [
            disco.pdir / rel_path,  # project-relative (asset_registry convention)
            ROOT / rel_path,  # ROOT-relative (legacy)
            disco.assets_dir / rel_path,  # speaker-relative (selfie_ltx.png)
            disco.assets_dir
            / "cut_segments"
            / rel_path,  # cut_segments-relative (ltx_NNN_lastframe.png)
        ]
        for c in candidates:
            if c.exists():
                try:
                    return str(c.resolve().relative_to(ROOT.resolve())), False
                except ValueError:
                    return str(c), False
        for c in candidates:
            archive_root = c.parent / "_archive"
            if archive_root.is_dir():
                for sub in archive_root.iterdir():
                    if sub.is_dir():
                        cand = sub / c.name
                        if cand.exists():
                            try:
                                return str(cand.resolve().relative_to(ROOT.resolve())), True
                            except ValueError:
                                return str(cand), True
        return rel_path, False

    def _media_html(rel_path: str, asset_type: str = "", extra: str = "") -> str:
        """Render a playable/viewable media tag. Missing fallback shown inline."""
        resolved, archived = _resolve(rel_path)
        abs_p = ROOT / resolved
        if not abs_p.exists():
            return f'<div class="li-seg-asset-missing">❌ {rel_path} (missing)</div>'
        badge = '<span class="li-seg-asset-archived-badge">archived</span>' if archived else ""
        if resolved.endswith((".wav", ".mp3")):
            return f'<audio controls preload="none" src="/{resolved}"></audio>{badge}'
        if resolved.endswith(".mp4"):
            return f'<video controls preload="none" src="/{resolved}"></video>{badge}'
        if resolved.endswith((".png", ".jpg", ".jpeg")):
            return f'<img src="/{resolved}" loading="lazy">{badge}'
        return f'<a href="/{resolved}" target="_blank" style="color:#58a6ff;">{os.path.basename(resolved)}</a>{badge}'

    def _asset_card(label: str, rel_path: str, asset_type: str = "") -> str:
        """Render a single labeled asset card."""
        name = os.path.basename(rel_path) if rel_path else "—"
        return (
            f'<div class="li-seg-asset">'
            f'<div class="li-seg-asset-label">{label}</div>'
            f"{_media_html(rel_path, asset_type)}"
            f'<div class="li-seg-asset-name">{name}</div>'
            f"</div>"
        )

    html_parts: list[str] = []
    for run_ts in sorted(runs.keys(), reverse=True):
        assets = runs[run_ts]
        # Group by asset_type
        by_type = defaultdict(list)
        for a in assets:
            by_type[a.get("asset_type", "?")].append(a)

        # Find the final video for this run (if any) → headline
        final_videos = [a for a in assets if a.get("asset_type") == "final_video"]
        finals_tag = ""
        for fv in final_videos:
            fp = fv.get("file_path", "")
            abs_fv = ROOT / fp
            if abs_fv.exists():
                sz_mb = abs_fv.stat().st_size / 1e6
                dur = fv.get("params", {}).get("duration", 0)
                finals_tag += (
                    f'<div class="li-asset-row li-video-row" style="background:#161b22;border-radius:6px;padding:8px;margin:6px 0;">'
                    f'<span class="li-asset-name" style="color:#7ee787;font-weight:600;">🏁 {os.path.basename(fp)} ({sz_mb:.1f} MB, {dur:.1f}s)</span>'
                    f"{_media_html(fp, 'final_video')}"
                    f"</div>"
                )

        # Count per-type
        type_counts = " • ".join(
            f"{TYPE_LABELS.get(t, t)}: {len(by_type[t])}" for t in TYPE_ORDER if t in by_type
        )

        # Per-segment rows
        # Group by segment_index
        by_seg = defaultdict(dict)
        for a in assets:
            sidx = a.get("params", {}).get("segment_index", -1)
            atype = a.get("asset_type", "?")
            # Keep latest per (seg, type) in case of duplicates within run
            existing = by_seg[sidx].get(atype)
            if not existing or a.get("timestamp", "") > existing.get("timestamp", ""):
                by_seg[sidx][atype] = a

        # Load segments.json once for text context
        seg_texts: dict[int, str] = {}
        segjson = disco.assets_dir / "cut_segments" / "segments.json"
        if segjson.exists():
            try:
                segs = json.loads(segjson.read_text())
                for i, s in enumerate(segs):
                    seg_texts[i] = s.get("text", "")
            except Exception:
                pass

        # Detect 1-pass run (any asset has params.mode == "1-pass")
        is_onepass = any(a.get("params", {}).get("mode") == "1-pass" for a in assets)
        full_text_concat = (
            " ".join(seg_texts[i] for i in sorted(seg_texts.keys())) if seg_texts else ""
        )

        seg_rows_html = ""
        for sidx in sorted(by_seg.keys()):
            if sidx < 0:
                continue
            seg_assets = by_seg[sidx]
            # For 1-pass runs: show full concatenated text (LTX saw it all at once)
            # and relabel the card as "1-pass (full)" instead of "Seg 1".
            if is_onepass:
                seg_text = full_text_concat or seg_texts.get(sidx, "")
                seg_label = "1-pass (full)"
            else:
                seg_text = seg_texts.get(sidx, "")
                seg_label = f"Seg {sidx + 1}"

            # Resolve the input (source) image for this segment's LTX.
            # Registry LTX sources[0] is `selfie_ltx.png` (seg 0) or `ltx_{N-1}_lastframe.png` (seg N>=1).
            src_img_rel = ""
            ltx_entry = seg_assets.get("ltx_video")
            if ltx_entry:
                for s in ltx_entry.get("sources", []):
                    if s.endswith((".png", ".jpg", ".jpeg")):
                        src_img_rel = s
                        break
            # Fallback: seg 0 → selfie_ltx.png, seg N → ltx_{N-1}_lastframe.png
            if not src_img_rel:
                src_img_rel = "selfie_ltx.png" if sidx == 0 else f"ltx_{sidx - 1:03d}_lastframe.png"

            # Build the 5 asset cards: source image, TTS, padded, LTX, depadded
            cards = []
            cards.append(_asset_card("🖼️ Input image (LTX)", src_img_rel, "source_image"))

            for t, label in [
                ("tts_audio", "🎙️ TTS raw"),
                ("tts", "🎙️ TTS raw"),
                ("padded_audio", "🔉 Padded (LTX input)"),
                ("ltx_video", "🎬 LTX (raw)"),
                ("depadded_video", "✂️ Depadded + clean audio"),
            ]:
                if t in seg_assets and (t != "tts" or "tts_audio" not in seg_assets):
                    a = seg_assets[t]
                    fp = a.get("file_path", "")
                    cards.append(_asset_card(label, fp, t))

            # LTX params meta (collapsed)
            meta_parts = []
            if ltx_entry:
                params = ltx_entry.get("params", {})
                prompt = ltx_entry.get("prompt", "")
                if params:
                    meta_parts.append(f"LTX params: {json.dumps(params)}")
                if prompt:
                    meta_parts.append(f"LTX prompt: {prompt}")
            for t in ["tts_audio", "tts", "padded_audio", "depadded_video"]:
                a = seg_assets.get(t)
                if a:
                    ts = a.get("timestamp", "")[:19]
                    meta_parts.append(f"{TYPE_LABELS.get(t, t)} @ {ts}")
            meta_body = "\n".join(meta_parts) if meta_parts else "(no metadata)"

            seg_text_preview = seg_text[:240] + ("…" if len(seg_text) > 240 else "")
            seg_rows_html += (
                f'<div class="li-seg-card">'
                f'<div class="li-seg-head">'
                f'<div class="li-seg-head-num">{seg_label}</div>'
                f'<div class="li-seg-head-text">{seg_text_preview or "(no text)"}</div>'
                f"</div>"
                f'<div class="li-seg-assets">{"".join(cards)}</div>'
                f'<details class="li-seg-meta"><summary>Paramètres &amp; timestamps</summary>'
                f'<div class="li-seg-meta-body">{meta_body}</div>'
                f"</details>"
                f"</div>"
            )

        # Extract a representative LTX prompt (from any ltx_video in this run)
        ltx_prompt_sample = ""
        for a in assets:
            if a.get("asset_type") == "ltx_video":
                ltx_prompt_sample = a.get("prompt", "")[:350]
                break

        counts_block = f'<div style="background:#161b22;border-radius:4px;padding:6px 10px;margin:6px 0;font-size:0.7em;color:#79c0ff;">{type_counts}</div>'
        prompt_block = ""
        if ltx_prompt_sample:
            prompt_block = f'<div style="background:#161b22;border-radius:4px;padding:8px 12px;margin:6px 0;font-size:0.7em;color:#a5d6ff;font-style:italic;"><strong>LTX prompt:</strong> {ltx_prompt_sample}…</div>'

        html_parts.append(
            f'<details class="li-run" open style="margin:12px 0;padding:14px;background:#0d1117;border:2px solid #30363d;border-radius:8px;">'
            f'<summary style="cursor:pointer;">'
            f'<strong style="color:#f0883e;font-size:1em;">📦 Run {run_ts}:00</strong>'
            f'<span style="color:#8b949e;font-size:0.75em;margin-left:8px;">{len(assets)} assets</span>'
            f"</summary>"
            f'<div style="margin-top:10px;">'
            f"{finals_tag}"
            f"{counts_block}"
            f"{prompt_block}"
            f'<div style="margin-top:10px;"><strong style="color:#d2a8ff;font-size:0.85em;">Segments &amp; Lineage chains:</strong>{seg_rows_html}</div>'
            f"</div>"
            f"</details>"
        )

    return (
        f'<div class="li-section">'
        f'<div class="li-section-title">🔗 Runs &amp; Lineage ({len(runs)} runs, {len(speaker_assets)} assets)</div>'
        + "".join(html_parts)
        + "</div>"
    )


def _build_linkedin_archives_section(disco) -> str:
    """Render archived LinkedIn project snapshots.

    Convention (LinkedIn-specific, global per-version):
      - `<speaker>/cut_segments/_archive/<label>/` = snapshot d'une version entière
        (tts_*.wav + ltx_*.mp4 + depadded_*.mp4 + lastframes + segments.json)
      - Un fichier plat `_archive/segments_YYYYMMDD.json` = snapshot segmentation seule
      - Un fichier plat `_archive/<asset>_pre_vN.<ext>` = asset pré-version N

    Contrairement au versioning fruit (per-asset A/B/C), ici chaque snapshot est
    GLOBAL : tous les assets liés à cette version vont ensemble (segment count
    peut différer entre versions → pas comparable asset-par-asset).
    """
    archive_root = disco.assets_dir / "cut_segments" / "_archive"
    if not archive_root.exists():
        return ""

    blocks: list[str] = []

    # Subdirs = full version snapshots
    subdirs = sorted([d for d in archive_root.iterdir() if d.is_dir()])
    for vdir in subdirs:
        label = vdir.name
        files = sorted(vdir.iterdir())
        n_tts = sum(
            1
            for f in files
            if f.name.startswith("tts_") and f.suffix == ".wav" and "padded" not in f.name
        )
        n_ltx = sum(1 for f in files if f.name.startswith("ltx_") and f.suffix == ".mp4")
        n_depad = sum(1 for f in files if f.name.startswith("depadded_") and f.suffix == ".mp4")
        segs_json = vdir / "segments.json"
        segs_rel = os.path.relpath(segs_json, ROOT) if segs_json.exists() else ""

        # One row per main MP4 for playback
        mp4s = [f for f in files if f.suffix == ".mp4"]
        mp4_rows = ""
        for mp in mp4s[:8]:
            rel = os.path.relpath(mp, ROOT)
            mp4_rows += (
                f'<div class="li-asset-row li-video-row">'
                f'<span class="li-asset-name">{mp.name}</span>'
                f'<video controls preload="none" src="/{rel}" class="li-video-inline"></video>'
                f'<span class="li-date">{_file_date(mp)}</span>'
                f"</div>"
            )

        segs_preview = ""
        if segs_json.exists():
            try:
                segs_data = json.loads(segs_json.read_text(encoding="utf-8"))
                segs_preview = f'<div class="li-archive-segs"><a href="/{segs_rel}" target="_blank">segments.json</a> ({len(segs_data)} segments)</div>'
            except Exception:
                pass

        blocks.append(f"""
        <details class="li-archive-version" style="margin:8px 0;padding:10px;background:#0d1117;border:1px solid #30363d;border-radius:6px;">
          <summary style="cursor:pointer;color:#8b949e;font-size:0.85em;">
            📦 <strong>{label}</strong> — {n_tts} TTS, {n_ltx} LTX, {n_depad} depadded, {len(files)} files total
          </summary>
          <div style="margin-top:8px;">
            {segs_preview}
            {mp4_rows if mp4_rows else '<div style="color:#6e7681;font-size:0.75em;padding:4px 0;">Aucun MP4 lisible dans ce snapshot</div>'}
          </div>
        </details>""")

    # Flat files = partial archives
    flat_files = sorted([f for f in archive_root.iterdir() if f.is_file()])
    if flat_files:
        flat_rows = ""
        for f in flat_files:
            rel = os.path.relpath(f, ROOT)
            flat_rows += (
                f'<div class="li-asset-row" style="font-size:0.75em;">'
                f'<a href="/{rel}" target="_blank">{f.name}</a> '
                f'<span class="li-dur">{f.stat().st_size // 1024} KB</span> '
                f'<span class="li-date">{_file_date(f)}</span>'
                f"</div>"
            )
        blocks.append(f"""
        <details class="li-archive-version" style="margin:8px 0;padding:10px;background:#0d1117;border:1px solid #30363d;border-radius:6px;">
          <summary style="cursor:pointer;color:#8b949e;font-size:0.85em;">
            🗂️ Fichiers archivés plats ({len(flat_files)} files)
          </summary>
          <div style="margin-top:8px;">{flat_rows}</div>
        </details>""")

    if not blocks:
        return ""

    return (
        '<div class="li-section">'
        '<div class="li-section-title">Versions archivées (snapshots globaux)</div>'
        + "".join(blocks)
        + "</div>"
    )


# ═══════════════════════════════════════════════════════════════════════
#  Index page (kept as-is, not refactored)
# ═══════════════════════════════════════════════════════════════════════


def _microlearning_completion(seg_dir, output_dir, ep_key: str, script_mtime: float) -> dict:
    """Lineage-driven completion state for a microlearning episode.

    An episode is considered complete when the 3 voice MP4s exist in `output/`
    AND each MP4 is newer than every relevant upstream input:
      - the script JSON
      - all `shot_*.png` in the segment dir
      - the matching `full_voice_{voice}.wav` and `voice_timings_{voice}.json`

    No tracking field is consulted; the state derives from filesystem mtimes
    only, so any regen of an upstream asset flips the state to "stale" until
    the MP4 is rebuilt.
    """
    voices = ["deep600", "deep800", "youtube500"]

    common_mtimes = [script_mtime]
    if seg_dir.exists():
        for p in seg_dir.glob("shot_*.png"):
            try:
                common_mtimes.append(p.stat().st_mtime)
            except OSError:
                pass
    common_max = max(common_mtimes) if common_mtimes else 0.0

    n_ready = 0
    n_stale = 0
    last_mp4_mtime = 0.0
    stale_reasons = []

    for v in voices:
        voice_inputs = [common_max]
        for fname in (f"full_voice_{v}.wav", f"voice_timings_{v}.json"):
            fp = seg_dir / fname
            if fp.exists():
                voice_inputs.append(fp.stat().st_mtime)
        latest_input = max(voice_inputs)

        candidates = list(output_dir.glob(f"{ep_key}*_{v}.mp4")) if output_dir.exists() else []
        if not candidates:
            continue
        mp4 = max(candidates, key=lambda p: p.stat().st_mtime)
        mt = mp4.stat().st_mtime
        if mt + 1.0 >= latest_input:
            n_ready += 1
        else:
            n_stale += 1
            from datetime import datetime as _dt

            stale_reasons.append(
                f"{v}: MP4 {_dt.fromtimestamp(mt).strftime('%d/%m %H:%M')} < "
                f"input {_dt.fromtimestamp(latest_input).strftime('%d/%m %H:%M')}"
            )
        last_mp4_mtime = max(last_mp4_mtime, mt)

    n_total = len(voices)
    if n_ready == n_total:
        state = "complete"
    elif n_ready > 0 and n_stale == 0:
        state = "partial"
    elif n_stale > 0:
        state = "stale"
    else:
        state = "none"

    from datetime import datetime

    last_str = (
        datetime.fromtimestamp(last_mp4_mtime).strftime("%d/%m %H:%M") if last_mp4_mtime else ""
    )

    return {
        "state": state,
        "n_ready": n_ready,
        "n_stale": n_stale,
        "n_total": n_total,
        "last_mp4_date": last_str,
        "stale_reasons": stale_reasons,
    }


def _linkedin_completion(output_dir, speaker_key: str, script_mtime: float, seg_dir) -> dict:
    """Lineage-driven completion state for a LinkedIn speaker.

    Source of truth: `output/output_manifest.json`. A speaker's output is
    "complete" when at least one entry for that speaker has `"selected": true`,
    the corresponding file exists on disk, AND its mtime is newer than every
    upstream input (script JSON + all files under `segments/{speaker}/`).

    Possible states:
      - "complete"         : ≥1 selected file, all selected files fresh & present
      - "stale"            : selected file(s) exist but older than upstream inputs
      - "selected_missing" : selected:true in manifest but file gone from disk
      - "pending"          : outputs exist for this speaker but none selected
      - "none"             : no manifest entry at all for this speaker
    """
    manifest_path = output_dir / "output_manifest.json"
    if not manifest_path.exists():
        return {"state": "none"}
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception:
        return {"state": "none"}

    outputs = manifest.get("outputs", {}) or {}
    speaker_entries = {
        fn: meta for fn, meta in outputs.items() if meta.get("speaker") == speaker_key
    }

    if not speaker_entries:
        return {"state": "none", "n_outputs": 0}

    selected_files = [fn for fn, meta in speaker_entries.items() if meta.get("selected") is True]

    input_mtimes = [script_mtime] if script_mtime else []
    if seg_dir.exists():
        canonical_input_globs = [
            "voice_reference.wav",
            "selfie.jpeg",
            "selfie.jpg",
            "selfie.png",
            "tts_qwen3_full.wav",
        ]
        for pattern in canonical_input_globs:
            for p in seg_dir.glob(pattern):
                try:
                    if p.is_file():
                        input_mtimes.append(p.stat().st_mtime)
                except OSError:
                    pass
    latest_input = max(input_mtimes) if input_mtimes else 0.0

    if not selected_files:
        return {
            "state": "pending",
            "n_outputs": len(speaker_entries),
            "n_selected": 0,
        }

    n_complete = 0
    n_stale = 0
    n_missing = 0
    last_mp4_mtime = 0.0
    selected_label = None
    for fn in selected_files:
        fp = output_dir / fn
        if not fp.exists():
            n_missing += 1
            continue
        mt = fp.stat().st_mtime
        if mt + 1.0 >= latest_input:
            n_complete += 1
            if selected_label is None:
                selected_label = fn
        else:
            n_stale += 1
        last_mp4_mtime = max(last_mp4_mtime, mt)

    if n_missing > 0 and n_complete == 0 and n_stale == 0:
        state = "selected_missing"
    elif n_stale > 0:
        state = "stale"
    elif n_complete >= 1:
        state = "complete"
    else:
        state = "pending"

    from datetime import datetime

    last_str = (
        datetime.fromtimestamp(last_mp4_mtime).strftime("%d/%m %H:%M") if last_mp4_mtime else ""
    )

    return {
        "state": state,
        "n_complete": n_complete,
        "n_stale": n_stale,
        "n_missing": n_missing,
        "n_selected": len(selected_files),
        "n_outputs": len(speaker_entries),
        "selected_label": selected_label,
        "last_mp4_date": last_str,
    }


def generate_sosie_page_html(project_id: str, personality_id: str) -> str:
    """Render a sosie personality page.

    Layout: header (display name, bio, character_block, differentiation strategy)
    + per-post grid showing all variant outputs side-by-side. Click any image
    to open it fullscreen with its full manifest (prompt, seed, model,
    resolution — every parameter needed to reproduce the image).
    """
    pdir = ROOT / "projects" / project_id
    pers_path = pdir / "personalities" / f"{personality_id}.json"
    if not pers_path.exists():
        return f"<h1>Personality not found: {personality_id}</h1>"
    pers = json.loads(pers_path.read_text(encoding="utf-8"))

    seg_dir = pdir / "segments" / personality_id
    posts = pers.get("posts", [])
    variants = pers.get("variants", [])

    def _img_url(rel: Path) -> str:
        return "/" + str(rel.relative_to(ROOT)).replace("\\", "/")

    posts_html = ""
    archive_html = ""  # collapsible archive at bottom for non-keepers
    # User-marked keepers: list of {post_id, variant_id} (variant_id None=default)
    keeper_keys = {(k.get("post_id"), k.get("variant_id")) for k in pers.get("viewer_keepers", [])}

    # Sort posts by most-recent image mtime descending so newest post-blocks
    # appear at the top of the page (user requested 2026-04-30 for sosie).
    def _post_mtime(p):
        post_id, slug = p["post_id"], p["situation_slug"]
        mts = [img.stat().st_mtime for img in seg_dir.glob(f"{post_id}_{slug}_*F.png")]
        return max(mts) if mts else 0

    posts = sorted(posts, key=_post_mtime, reverse=True)
    for post in posts:
        post_id = post["post_id"]
        slug = post["situation_slug"]
        trope = post.get("trope", "")
        comedy = post.get("comedy_layer", "")
        caption = post.get("caption_idea", "")

        # Split tiles into keepers (main grid) + archive (collapsible)
        keeper_tiles = ""
        archive_tiles = ""

        def _emit_tile(img_path, manifest_path, label, vid, hypothesis):
            tile = _sosie_tile(
                img_path=img_path,
                manifest_path=manifest_path,
                variant_label=label,
                variant_id=vid,
                hypothesis=hypothesis,
            )
            return tile

        rendered_paths = set()
        # 1) Default first (no variant tag at all)
        default_img = seg_dir / f"{post_id}_{slug}_F.png"
        if default_img.exists():
            tile_html = _emit_tile(
                default_img,
                seg_dir / f"{post_id}_{slug}_manifest.json",
                "default",
                "default",
                "Top-level character_block (no variant tag)",
            )
            if (post_id, None) in keeper_keys:
                keeper_tiles += tile_html
            else:
                archive_tiles += tile_html
            rendered_paths.add(default_img)

        # 2) Every other matching PNG, sorted by mtime desc
        all_pngs = sorted(
            (p for p in seg_dir.glob(f"{post_id}_{slug}_*_F.png") if p not in rendered_paths),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        variant_by_id = {v["variant_id"]: v for v in variants}
        for img_path in all_pngs:
            stem = img_path.stem
            prefix = f"{post_id}_{slug}_"
            tag = (
                stem[len(prefix) : -2] if stem.startswith(prefix) and stem.endswith("_F") else stem
            )
            vid = next(
                (
                    v
                    for v in sorted(variant_by_id, key=len, reverse=True)
                    if tag == v or tag.startswith(v + "_")
                ),
                None,
            )
            label_parts = []
            hypo = ""
            if vid:
                meta = variant_by_id[vid]
                label_parts.append(meta.get("label", vid))
                hypo = meta.get("hypothesis", "")
                remainder = tag[len(vid) :].lstrip("_")
            else:
                remainder = tag
            if remainder:
                label_parts.append(remainder)
            label = " · ".join(label_parts) or tag
            manifest_path = seg_dir / f"{stem[:-2]}_manifest.json"
            tile_html = _emit_tile(img_path, manifest_path, label, vid or tag, hypo)
            if (post_id, vid) in keeper_keys:
                keeper_tiles += tile_html
            else:
                archive_tiles += tile_html

        # Build the post block (only renders if it has at least one keeper or archive tile)
        if keeper_tiles:
            posts_html += f"""
        <section class="post-block">
          <header>
            <h3><span class="post-id">{post_id}</span> — {slug}</h3>
            <div class="post-meta"><b>Trope</b> {trope}</div>
            <div class="post-meta"><b>Comedy</b> {comedy}</div>
            <div class="post-caption">{caption}</div>
          </header>
          <div class="tiles">{keeper_tiles}</div>
        </section>
        """
        if archive_tiles:
            archive_html += f"""
        <section class="post-block archive-block">
          <header>
            <h3><span class="post-id">{post_id}</span> — {slug}</h3>
            <div class="post-meta"><b>Trope</b> {trope}</div>
          </header>
          <div class="tiles">{archive_tiles}</div>
        </section>
        """

    # If no keepers explicitly marked, treat all as keepers (back-compat)
    if not keeper_keys:
        posts_html += archive_html
        archive_html = ""

    # Wrap archive in a collapsible <details> at the bottom
    if archive_html:
        archive_html = f"""
      <details class="archive-section">
        <summary>📦 Archive — variantes / itérations / rejected (cliquer pour ouvrir)</summary>
        {archive_html}
      </details>
        """

    diff = pers.get("differentiation_strategy", {})
    diff_keep = "<br>".join(f"• {x}" for x in diff.get("real_person_traits_we_keep", []))
    diff_dep = "<br>".join(f"• {x}" for x in diff.get("deliberate_departures_from_real_person", []))

    char_block = pers.get("character_block", "")
    bio = pers.get("bio_suggestion", "")

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8"><title>Sosie · {pers.get("display_name", personality_id)}</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',system-ui,sans-serif; background:#0f0f1e; color:#e0e0e0; padding:20px 32px; }}
  a {{ color:#a78bfa; text-decoration:none; }}
  a:hover {{ color:#c4b5fd; }}
  header.top {{ margin-bottom:24px; padding-bottom:16px; border-bottom:1px solid #334155; }}
  h1 {{ font-size:1.4em; color:#fff; margin-bottom:6px; }}
  .breadcrumb {{ font-size:0.78em; color:#64748b; margin-bottom:14px; }}
  .bio {{ background:#16213e; padding:10px 14px; border-radius:6px; font-size:0.86em; color:#94a3b8; border-left:3px solid #6366f1; margin-bottom:12px; }}
  .char-block {{ background:#1a1a2e; padding:10px 14px; border-radius:6px; font-size:0.82em; color:#cbd5e1; font-family:monospace; line-height:1.5; margin-bottom:12px; border-left:3px solid #4ade80; }}
  .diff {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:12px; }}
  .diff > div {{ background:#1a1a2e; padding:10px 14px; border-radius:6px; font-size:0.82em; }}
  .diff h4 {{ color:#fbbf24; font-size:0.74em; text-transform:uppercase; letter-spacing:0.04em; margin-bottom:6px; }}
  .post-block {{ background:#16213e; border:1px solid #334155; border-radius:10px; margin-bottom:18px; padding:14px 16px; }}
  .post-block header h3 {{ font-size:1em; color:#fff; margin-bottom:6px; }}
  .post-id {{ background:#1e1b4b; color:#a78bfa; padding:2px 8px; border-radius:4px; font-family:monospace; font-size:0.78em; margin-right:6px; }}
  .post-meta {{ font-size:0.8em; color:#94a3b8; margin-bottom:3px; }}
  .post-meta b {{ color:#64748b; margin-right:4px; }}
  .post-caption {{ font-size:0.84em; color:#cbd5e1; font-style:italic; margin-top:4px; padding:4px 8px; background:#0f172a; border-radius:4px; }}
  .tiles {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:12px; margin-top:12px; }}
  .tile {{ background:#0f172a; border:1px solid #334155; border-radius:8px; overflow:hidden; transition:all 0.15s; }}
  .tile:hover {{ border-color:#6366f1; transform:translateY(-2px); }}
  .tile img {{ width:100%; display:block; cursor:zoom-in; aspect-ratio:1080/1352; object-fit:cover; }}
  .tile .meta {{ padding:8px 10px; font-size:0.74em; }}
  .tile .vid {{ display:inline-block; padding:1px 6px; border-radius:3px; background:#1e1b4b; color:#a78bfa; font-family:monospace; font-weight:700; margin-bottom:4px; }}
  .tile .label {{ color:#cbd5e1; font-size:0.72em; margin-bottom:4px; }}
  .tile .hypo {{ color:#64748b; font-size:0.68em; line-height:1.3; }}
  .tile .manifest-link {{ display:block; margin-top:6px; font-size:0.68em; color:#6366f1; }}
  .empty-tile {{ padding:20px; color:#475569; font-style:italic; font-size:0.84em; }}
  details.archive-section {{ margin-top:32px; background:#1a1a2e; border:1px solid #334155; border-radius:10px; padding:0; overflow:hidden; }}
  details.archive-section summary {{ padding:14px 18px; cursor:pointer; font-size:0.92em; color:#94a3b8; background:#0f172a; user-select:none; list-style:none; }}
  details.archive-section summary::-webkit-details-marker {{ display:none; }}
  details.archive-section summary::before {{ content:"▶ "; display:inline-block; transition:transform 0.15s; margin-right:6px; }}
  details.archive-section[open] summary::before {{ transform:rotate(90deg); }}
  details.archive-section summary:hover {{ background:#16213e; color:#cbd5e1; }}
  details.archive-section .post-block {{ margin:14px; opacity:0.75; }}
  details.archive-section .post-block:hover {{ opacity:1; }}

  .view-toggle {{ display:inline-flex; align-items:center; gap:8px; background:#16213e; border:1px solid #334155; border-radius:999px; padding:4px; margin-bottom:18px; user-select:none; }}
  .view-toggle button {{ background:transparent; border:none; color:#94a3b8; padding:6px 16px; border-radius:999px; font-size:0.82em; cursor:pointer; transition:all 0.15s; font-weight:600; }}
  .view-toggle button.active {{ background:#6366f1; color:#fff; }}
  .view-toggle button:not(.active):hover {{ color:#cbd5e1; }}

  /* Instagram gallery view: flat 3-col square grid, no metadata, no headers */
  .all-posts.view-instagram {{ display:grid; grid-template-columns:repeat(3,1fr); gap:2px; max-width:935px; margin:0 auto; }}
  .all-posts.view-instagram .post-block {{ display:contents; background:transparent; border:none; padding:0; margin:0; border-radius:0; }}
  .all-posts.view-instagram .post-block > header {{ display:none; }}
  .all-posts.view-instagram .tiles {{ display:contents; gap:0; margin:0; }}
  .all-posts.view-instagram .tile {{ background:transparent; border:none; border-radius:0; aspect-ratio:1/1; overflow:hidden; position:relative; }}
  .all-posts.view-instagram .tile:hover {{ transform:none; }}
  .all-posts.view-instagram .tile:hover::after {{ content:""; position:absolute; inset:0; background:rgba(0,0,0,0.4); pointer-events:none; }}
  .all-posts.view-instagram .tile img {{ aspect-ratio:1/1; object-fit:cover; height:100%; }}
  .all-posts.view-instagram .tile .meta {{ display:none; }}
  .lightbox {{ position:fixed; inset:0; background:rgba(0,0,0,0.95); display:none; align-items:flex-start; justify-content:center; z-index:1000; overflow-y:auto; padding:20px; }}
  .lightbox.open {{ display:flex; }}
  .lightbox-content {{ display:flex; gap:20px; max-width:1400px; width:100%; }}
  .lightbox img {{ max-width:600px; height:fit-content; border-radius:8px; }}
  .manifest-pane {{ flex:1; background:#0f172a; padding:18px 22px; border-radius:8px; max-height:90vh; overflow-y:auto; }}
  .manifest-pane h3 {{ font-size:1em; color:#fff; margin-bottom:12px; }}
  .manifest-pane pre {{ font-family:monospace; font-size:0.75em; color:#cbd5e1; white-space:pre-wrap; line-height:1.5; }}
  .close-btn {{ position:absolute; top:14px; right:18px; font-size:2em; color:#94a3b8; cursor:pointer; background:none; border:none; }}
</style>
</head><body>
<div class="breadcrumb"><a href="/">← Index</a> / Sosies / {pers.get("display_name", personality_id)}</div>
<header class="top">
  <h1>{pers.get("display_name", personality_id)}</h1>
  <div class="bio">{bio}</div>
  <h4 style="color:#4ade80; font-size:0.78em; text-transform:uppercase; letter-spacing:0.04em; margin-top:8px; margin-bottom:6px;">Character block (substitué dans tous les prompts)</h4>
  <div class="char-block">{char_block}</div>
  <div class="diff">
    <div>
      <h4>Traits gardés du vrai</h4>
      {diff_keep}
    </div>
    <div>
      <h4>Dérives explicites</h4>
      {diff_dep}
    </div>
  </div>
</header>

<div class="view-toggle" role="tablist">
  <button id="btn-detailed" class="active" onclick="setView('detailed')">📋 Vue détaillée</button>
  <button id="btn-instagram" onclick="setView('instagram')">📷 Vue Instagram</button>
  <a href="/sosie/compare?project={project_id}&personality={personality_id}" style="margin-left:14px; padding:6px 16px; background:#1e1b4b; color:#a78bfa; border-radius:999px; font-size:0.82em; font-weight:600; text-decoration:none;">⚖ Comparer algos</a>
</div>

<div id="all-posts" class="all-posts view-detailed">
{posts_html}
</div>
{archive_html}

<div class="lightbox" id="lb"><button class="close-btn" onclick="document.getElementById('lb').classList.remove('open')">✕</button>
  <div class="lightbox-content">
    <img id="lb-img" src="">
    <div class="manifest-pane">
      <h3>Manifest</h3>
      <pre id="lb-manifest">Loading…</pre>
    </div>
  </div>
</div>
<script>
async function openTile(imgUrl, manifestUrl) {{
  document.getElementById('lb-img').src = imgUrl;
  const pre = document.getElementById('lb-manifest');
  pre.textContent = 'Loading…';
  document.getElementById('lb').classList.add('open');
  if (manifestUrl) {{
    try {{
      const r = await fetch(manifestUrl);
      const j = await r.json();
      pre.textContent = JSON.stringify(j, null, 2);
    }} catch(e) {{
      pre.textContent = 'Manifest not found';
    }}
  }} else {{
    pre.textContent = '(no manifest)';
  }}
}}
document.getElementById('lb').addEventListener('click', e => {{
  if (e.target.id === 'lb') document.getElementById('lb').classList.remove('open');
}});
document.addEventListener('keydown', e => {{
  if (e.key === 'Escape') document.getElementById('lb').classList.remove('open');
}});

function setView(mode) {{
  const container = document.getElementById('all-posts');
  const btnDet = document.getElementById('btn-detailed');
  const btnIg = document.getElementById('btn-instagram');
  if (mode === 'instagram') {{
    container.classList.remove('view-detailed');
    container.classList.add('view-instagram');
    btnDet.classList.remove('active');
    btnIg.classList.add('active');
    localStorage.setItem('sosie-view-mode', 'instagram');
  }} else {{
    container.classList.remove('view-instagram');
    container.classList.add('view-detailed');
    btnIg.classList.remove('active');
    btnDet.classList.add('active');
    localStorage.setItem('sosie-view-mode', 'detailed');
  }}
}}
// Restore last-used view mode from localStorage
(function() {{
  const saved = localStorage.getItem('sosie-view-mode');
  if (saved === 'instagram') setView('instagram');
}})();
</script>
</body></html>"""


def generate_sosie_compare_html(project_id: str, personality_id: str) -> str:
    """Side-by-side comparison: Standard Flux 2 vs PuLID R1/R2/R3 vs RefLatent R1/R2/R3.

    For each test scene (post_01, post_18, post_24 — chic / banal / ridicule),
    aligns the 7 outputs in a single row so the user can compare identity
    preservation across the 3 algos × 3 reference images. Click any image →
    lightbox + manifest like the main /sosie page.
    """
    pdir = ROOT / "projects" / project_id
    pers_path = pdir / "personalities" / f"{personality_id}.json"
    if not pers_path.exists():
        return f"<h1>Personality not found: {personality_id}</h1>"
    pers = json.loads(pers_path.read_text(encoding="utf-8"))

    seg_dir = pdir / "segments" / personality_id
    refs_dir = pdir / "_pulid_refs"

    # Hardcoded test matrix scenes — match the bash script that generated them
    test_scenes = ["post_01", "post_18", "post_24"]
    refs_order = ["R1", "R2", "R3"]
    ref_files = {
        "R1": "ref1_closer_06_2024.jpg",
        "R2": "ref2_closer_04_2024.jpg",
        "R3": "ref3_purepeople_sosie.jpg",
    }

    def _resolve_ref(filename: str) -> Path:
        """After the v1/v2 reorg, refs may be at root or in v*/ subdir."""
        for cand in [refs_dir / filename] + sorted(refs_dir.glob(f"v*/{filename}")):
            if cand.exists():
                return cand
        return refs_dir / filename  # default (will show as missing)

    def _url(p: Path) -> str:
        return "/" + str(p.relative_to(ROOT)).replace("\\", "/") if p.exists() else ""

    def _tile_html(img_path: Path, manifest_path: Path, label: str) -> str:
        if not img_path.exists():
            return f'<div class="cmp-tile cmp-empty"><span>—</span><div class="cmp-label">{label}</div></div>'
        img_url = _url(img_path)
        manifest_url = _url(manifest_path) if manifest_path.exists() else ""
        return (
            f'<div class="cmp-tile">'
            f'<img src="{img_url}" loading="lazy" '
            f"onclick=\"openCmp('{img_url}', '{manifest_url}')\">"
            f'<div class="cmp-label">{label}</div>'
            f"</div>"
        )

    # Resolve scene metadata from posts[]
    posts_by_id = {p["post_id"]: p for p in pers.get("posts", [])}

    rows_html = ""
    for scene_id in test_scenes:
        post = posts_by_id.get(scene_id)
        if not post:
            rows_html += f'<section class="cmp-row"><h3>{scene_id} — post non trouvé dans le JSON</h3></section>'
            continue
        slug = post["situation_slug"]
        trope = post.get("trope", "")

        # Standard Flux 2 (no ref)
        std_img = seg_dir / f"{scene_id}_{slug}_F.png"
        std_manifest = seg_dir / f"{scene_id}_{slug}_manifest.json"
        std_tile = _tile_html(std_img, std_manifest, "Standard")

        # PuLID R1/R2/R3
        pulid_tiles = ""
        for r in refs_order:
            img = seg_dir / f"{scene_id}_{slug}_PuLID_{r}_F.png"
            mnf = seg_dir / f"{scene_id}_{slug}_PuLID_{r}_manifest.json"
            pulid_tiles += _tile_html(img, mnf, f"PuLID {r}")

        # RefLatent R1/R2/R3
        rl_tiles = ""
        for r in refs_order:
            img = seg_dir / f"{scene_id}_{slug}_RefLatent_{r}_F.png"
            mnf = seg_dir / f"{scene_id}_{slug}_RefLatent_{r}_manifest.json"
            rl_tiles += _tile_html(img, mnf, f"RefLatent {r}")

        rows_html += f"""
        <section class="cmp-row">
          <header>
            <h3><span class="post-id">{scene_id}</span> {slug}</h3>
            <div class="cmp-trope">{trope}</div>
          </header>
          <div class="cmp-grid">
            <div class="cmp-group cmp-group-std">
              <div class="cmp-group-label">STANDARD</div>
              {std_tile}
            </div>
            <div class="cmp-group cmp-group-pulid">
              <div class="cmp-group-label">PULID</div>
              <div class="cmp-group-row">{pulid_tiles}</div>
            </div>
            <div class="cmp-group cmp-group-rl">
              <div class="cmp-group-label">REFERENCE LATENT</div>
              <div class="cmp-group-row">{rl_tiles}</div>
            </div>
          </div>
        </section>
        """

    # Reference images thumbnail strip
    refs_html = ""
    for r in refs_order:
        ref_path = _resolve_ref(ref_files[r])
        url = _url(ref_path) if ref_path.exists() else ""
        if url:
            refs_html += f'<div class="ref-thumb"><img src="{url}"><div class="ref-label">{r} <span>{ref_files[r]}</span></div></div>'
        else:
            refs_html += f'<div class="ref-thumb cmp-empty"><span>—</span><div class="ref-label">{r} (missing)</div></div>'

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8"><title>Compare · {pers.get("display_name", personality_id)}</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:'Segoe UI',system-ui,sans-serif; background:#0f0f1e; color:#e0e0e0; padding:20px 32px; }}
  a {{ color:#a78bfa; text-decoration:none; }}
  a:hover {{ color:#c4b5fd; }}
  .breadcrumb {{ font-size:0.78em; color:#64748b; margin-bottom:14px; }}
  h1 {{ font-size:1.4em; color:#fff; margin-bottom:6px; }}
  .subtitle {{ font-size:0.86em; color:#94a3b8; margin-bottom:18px; }}

  .ref-strip {{ display:flex; gap:14px; margin-bottom:24px; padding:14px; background:#16213e; border:1px solid #334155; border-radius:8px; }}
  .ref-strip h4 {{ flex-shrink:0; align-self:center; color:#fbbf24; font-size:0.78em; text-transform:uppercase; letter-spacing:0.04em; margin-right:10px; }}
  .ref-thumb {{ flex:0 0 110px; }}
  .ref-thumb img {{ width:110px; height:140px; object-fit:cover; border-radius:6px; border:1px solid #334155; }}
  .ref-label {{ font-size:0.74em; color:#cbd5e1; margin-top:4px; font-family:monospace; }}
  .ref-label span {{ color:#64748b; font-size:0.86em; display:block; }}

  .cmp-row {{ background:#16213e; border:1px solid #334155; border-radius:10px; margin-bottom:18px; padding:14px 16px; }}
  .cmp-row header {{ margin-bottom:10px; padding-bottom:8px; border-bottom:1px solid #283348; }}
  .cmp-row h3 {{ font-size:1em; color:#fff; margin-bottom:4px; }}
  .post-id {{ background:#1e1b4b; color:#a78bfa; padding:2px 8px; border-radius:4px; font-family:monospace; font-size:0.78em; margin-right:6px; }}
  .cmp-trope {{ font-size:0.82em; color:#94a3b8; }}

  .cmp-grid {{ display:grid; grid-template-columns:auto 1fr 1fr; gap:14px; align-items:start; }}
  .cmp-group {{ background:#0f172a; border-radius:8px; padding:8px; }}
  .cmp-group-label {{ font-size:0.7em; color:#64748b; text-transform:uppercase; letter-spacing:0.06em; margin-bottom:6px; font-weight:700; }}
  .cmp-group-std .cmp-group-label {{ color:#94a3b8; }}
  .cmp-group-pulid .cmp-group-label {{ color:#4ade80; }}
  .cmp-group-rl .cmp-group-label {{ color:#fbbf24; }}
  .cmp-group-row {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:6px; }}

  .cmp-tile {{ background:#1a1a2e; border:1px solid #334155; border-radius:6px; overflow:hidden; transition:all 0.15s; cursor:zoom-in; }}
  .cmp-tile:hover {{ border-color:#6366f1; transform:translateY(-1px); }}
  .cmp-tile img {{ width:100%; aspect-ratio:1080/1352; object-fit:cover; display:block; }}
  .cmp-tile .cmp-label {{ font-size:0.66em; color:#cbd5e1; padding:3px 6px; font-family:monospace; }}
  .cmp-empty {{ display:flex; flex-direction:column; align-items:center; justify-content:center; color:#475569; aspect-ratio:1080/1352; }}
  .cmp-empty span {{ font-size:1.5em; }}

  .lightbox {{ position:fixed; inset:0; background:rgba(0,0,0,0.95); display:none; align-items:flex-start; justify-content:center; z-index:1000; overflow-y:auto; padding:20px; }}
  .lightbox.open {{ display:flex; }}
  .lightbox-content {{ display:flex; gap:20px; max-width:1400px; width:100%; }}
  .lightbox img {{ max-width:600px; height:fit-content; border-radius:8px; }}
  .manifest-pane {{ flex:1; background:#0f172a; padding:18px 22px; border-radius:8px; max-height:90vh; overflow-y:auto; }}
  .manifest-pane h3 {{ font-size:1em; color:#fff; margin-bottom:12px; }}
  .manifest-pane pre {{ font-family:monospace; font-size:0.75em; color:#cbd5e1; white-space:pre-wrap; line-height:1.5; }}
  .close-btn {{ position:absolute; top:14px; right:18px; font-size:2em; color:#94a3b8; cursor:pointer; background:none; border:none; }}
</style>
</head><body>
<div class="breadcrumb"><a href="/">← Index</a> / Sosies / <a href="/sosie?project={project_id}&personality={personality_id}">{pers.get("display_name", personality_id)}</a> / Compare</div>
<h1>Identity-preservation comparison</h1>
<div class="subtitle">3 algos × 3 references × 3 scenes = 27 cells. Standard = Flux 2 sans ref. PuLID = face embedding ArcFace injecté. RefLatent = Flux 2 natif multi-ref via VAE-encoded latent.</div>

<div class="ref-strip">
  <h4>Refs</h4>
  {refs_html}
</div>

{rows_html}

<div class="lightbox" id="lb"><button class="close-btn" onclick="document.getElementById('lb').classList.remove('open')">✕</button>
  <div class="lightbox-content">
    <img id="lb-img" src="">
    <div class="manifest-pane">
      <h3>Manifest</h3>
      <pre id="lb-manifest">Loading…</pre>
    </div>
  </div>
</div>
<script>
async function openCmp(imgUrl, manifestUrl) {{
  document.getElementById('lb-img').src = imgUrl;
  const pre = document.getElementById('lb-manifest');
  pre.textContent = 'Loading…';
  document.getElementById('lb').classList.add('open');
  if (manifestUrl) {{
    try {{
      const r = await fetch(manifestUrl);
      const j = await r.json();
      pre.textContent = JSON.stringify(j, null, 2);
    }} catch(e) {{
      pre.textContent = 'Manifest not found';
    }}
  }} else {{
    pre.textContent = '(no manifest)';
  }}
}}
document.getElementById('lb').addEventListener('click', e => {{
  if (e.target.id === 'lb') document.getElementById('lb').classList.remove('open');
}});
document.addEventListener('keydown', e => {{
  if (e.key === 'Escape') document.getElementById('lb').classList.remove('open');
}});
</script>
</body></html>"""


def _sosie_tile(
    img_path: Path, manifest_path: Path, variant_label: str, variant_id: str, hypothesis: str
) -> str:
    """One image tile in the sosie page grid."""
    img_url = "/" + str(img_path.relative_to(ROOT)).replace("\\", "/")
    manifest_url = (
        "/" + str(manifest_path.relative_to(ROOT)).replace("\\", "/")
        if manifest_path.exists()
        else ""
    )
    hypo_short = (hypothesis[:120] + "…") if len(hypothesis) > 120 else hypothesis
    return f"""
    <div class="tile">
      <img src="{img_url}" onclick="openTile('{img_url}', '{manifest_url}')" loading="lazy">
      <div class="meta">
        <span class="vid">{variant_id}</span>
        <div class="label">{variant_label}</div>
        <div class="hypo">{hypo_short}</div>
        {f'<a class="manifest-link" href="{manifest_url}" target="_blank">→ manifest</a>' if manifest_url else ""}
      </div>
    </div>
    """


def list_projects() -> list:
    """List all projects with their available scripts and detailed asset counts."""
    projects = []
    for pdir in sorted(PROJECTS_DIR.iterdir()):
        if not pdir.is_dir():
            continue
        config_path = pdir / "config.json"
        if not config_path.exists():
            continue
        config = json.loads(config_path.read_text(encoding="utf-8"))

        scripts = []
        seen = set()
        scripts_dir = pdir / "scripts"
        script_files = list(scripts_dir.glob("*.json")) if scripts_dir.exists() else []
        script_files += list(pdir.glob("script_*.json"))

        from datetime import datetime

        for sf_path in sorted(script_files):
            name = sf_path.stem.replace("script_", "")
            if name in seen:
                continue
            if "optionB" in name or "optionC" in name:
                continue
            archived_match = re.match(r"(.+?)_\d+shots$", name)
            if archived_match:
                continue
            v_match = re.match(r"(s\d+e\d+)_v\d+", name)
            if v_match:
                base_script = pdir / f"script_{v_match.group(1)}.json"
                if base_script.exists():
                    continue
            seen.add(name)
            try:
                data = json.loads(sf_path.read_text(encoding="utf-8"))
                script_title = data.get("title", data.get("author", ""))
                scenes = data.get("scenes", [])
                shots = data.get("shots", [])
                segments_list = data.get("segments", [])
                n_scenes = len(scenes)
                if shots:
                    n_lines = len(shots)
                    fmt = "shots"
                elif scenes:
                    n_lines = sum(len(sc.get("lines", [])) for sc in scenes)
                    fmt = "scenes"
                elif segments_list:
                    n_lines = len(segments_list)
                    fmt = "segments"
                else:
                    n_lines = len(data.get("lines", []))
                    fmt = "lines"
            except Exception:
                script_title, n_scenes, n_lines, fmt = "", 0, 0, "?"
            mtime = sf_path.stat().st_mtime
            date_str = datetime.fromtimestamp(mtime).strftime("%d/%m %H:%M")
            is_s00 = name.startswith("s00")
            scripts.append(
                {
                    "name": name,
                    "title": script_title,
                    "n_scenes": n_scenes,
                    "n_lines": n_lines,
                    "format": fmt,
                    "date": date_str,
                    "is_s00": is_s00,
                    "mtime": mtime,
                    "sort_key": ("0" if is_s00 else "1") + name,
                }
            )
        scripts.sort(key=lambda s: s["sort_key"])

        # Build ep_key -> latest script mtime map for downstream completion checks
        script_mtimes_by_ep = {}
        for s in scripts:
            m_ep = re.match(r"(v\d+|s\d+e\d+)", s["name"])
            ek = m_ep.group(1) if m_ep else s["name"]
            if ek not in script_mtimes_by_ep or s["mtime"] > script_mtimes_by_ep[ek]:
                script_mtimes_by_ep[ek] = s["mtime"]

        # Load tracking.json for verdicts
        tracking_path = pdir / "tracking.json"
        tracking = {}
        if tracking_path.exists():
            try:
                tracking = json.loads(tracking_path.read_text(encoding="utf-8")).get("episodes", {})
            except Exception:
                pass

        # Sosie projects have a different structure: personalities/*.json
        # instead of scripts/*.json. We surface each personality as if it were
        # a "script" so the index table treats it uniformly.
        is_sosie = config.get("project_type") == "instagram_lookalike"
        if is_sosie:
            scripts = []
            pers_dir = pdir / "personalities"
            if pers_dir.exists():
                for pers_path in sorted(pers_dir.glob("*.json")):
                    try:
                        pers_data = json.loads(pers_path.read_text(encoding="utf-8"))
                    except Exception:
                        continue
                    pers_id = pers_path.stem
                    pers_seg = pdir / "segments" / pers_id
                    img_count = len(list(pers_seg.glob("*_F.png"))) if pers_seg.exists() else 0
                    n_posts = len(pers_data.get("posts", []))
                    n_variants = len(pers_data.get("variants", []))
                    mtime = pers_path.stat().st_mtime
                    date_str = datetime.fromtimestamp(mtime).strftime("%d/%m %H:%M")
                    scripts.append(
                        {
                            "name": pers_id,
                            "title": pers_data.get("display_name", pers_id),
                            "n_scenes": n_variants,
                            "n_lines": n_posts,
                            "format": "personality",
                            "date": date_str,
                            "is_s00": False,
                            "mtime": mtime,
                            "sort_key": "1" + pers_id,
                            "_sosie_img_count": img_count,
                            "_sosie_n_variants": n_variants,
                        }
                    )

        # Build per-episode asset details
        seg_dir = pdir / "segments"
        episode_assets = {}
        is_microlearning = pdir.name == "microlearning_youtube"

        if seg_dir.exists():
            for sdir in sorted(seg_dir.iterdir()):
                if not sdir.is_dir() or sdir.name.startswith("_") or sdir.name == "voice_samples":
                    continue
                if (
                    "_24shots" in sdir.name
                    or "_hd" in sdir.name
                    or "optionB" in sdir.name
                    or "optionC" in sdir.name
                ):
                    continue

                ep_name = sdir.name
                info = {"dir": ep_name}

                # Get verdicts for this episode
                ep_tracking = tracking.get(ep_name, {}).get("lines", {})

                if is_microlearning:
                    channels = {}
                    channels_approved = {}
                    for ch in "ABCDEF":
                        n = len(list(sdir.glob(f"shot_*_flux_{ch}*.png")))
                        if n:
                            channels[ch] = n
                            approved = sum(
                                1
                                for v in ep_tracking.values()
                                if v.get(f"verdict_{ch}_image") == "approved"
                            )
                            channels_approved[ch] = approved
                    info["channels"] = channels
                    info["channels_approved"] = channels_approved
                    info["n_images"] = sum(channels.values())
                    # Check cross-channel coverage: each shot has at least one approved image
                    shots_covered = 0
                    for line_id in ep_tracking:
                        line_data = ep_tracking[line_id]
                        if any(
                            line_data.get(f"verdict_{ch}_image") == "approved" for ch in "ABCDEF"
                        ):
                            shots_covered += 1
                    info["shots_covered"] = shots_covered
                    production_voices = {"deep600", "deep800", "youtube500"}
                    active_voices = []
                    for vname in sorted(production_voices):
                        vf = sdir / f"full_voice_{vname}.wav"
                        if vf.exists():
                            active_voices.append(vname)
                    info["voices"] = active_voices
                    info["n_voices"] = len(active_voices)

                    m_ep = re.match(r"(v\d+|s\d+e\d+)", ep_name)
                    ep_key_for_completion = m_ep.group(1) if m_ep else ep_name
                    info["completion"] = _microlearning_completion(
                        seg_dir=sdir,
                        output_dir=pdir / "output",
                        ep_key=ep_key_for_completion,
                        script_mtime=script_mtimes_by_ep.get(ep_key_for_completion, 0.0),
                    )
                else:
                    info["n_images"] = len(list(sdir.glob("*.png")))
                    n_vid = len(list(sdir.glob("*_ltx*.mp4")))
                    info["n_videos"] = n_vid
                    # Per-channel image verdicts
                    img_channels = {}
                    img_channels_approved = {}
                    for ch in "ABC":
                        total = sum(
                            1
                            for v in ep_tracking.values()
                            if v.get(f"verdict_{ch}_image") is not None
                        )
                        approved = sum(
                            1
                            for v in ep_tracking.values()
                            if v.get(f"verdict_{ch}_image") == "approved"
                        )
                        if total:
                            img_channels[ch] = total
                            img_channels_approved[ch] = approved
                    info["img_channels"] = img_channels
                    info["img_channels_approved"] = img_channels_approved
                    # Video verdicts
                    vid_total = sum(
                        1 for v in ep_tracking.values() if v.get("verdict_A_video") is not None
                    )
                    vid_approved = sum(
                        1 for v in ep_tracking.values() if v.get("verdict_A_video") == "approved"
                    )
                    vid_passable = sum(
                        1 for v in ep_tracking.values() if v.get("verdict_A_video") == "passable"
                    )
                    info["vid_total"] = vid_total
                    info["vid_approved"] = vid_approved
                    info["vid_passable"] = vid_passable

                    if pdir.name == "linkedin_talking_selfie":
                        info["completion"] = _linkedin_completion(
                            output_dir=pdir / "output",
                            speaker_key=ep_name,
                            script_mtime=script_mtimes_by_ep.get(ep_name, 0.0),
                            seg_dir=sdir,
                        )

                m = re.match(r"(v\d+|s\d+e\d+)", ep_name)
                ep_key = m.group(1) if m else ep_name
                episode_assets[ep_key] = info

        projects.append(
            {
                "id": pdir.name,
                "title": config.get("title", pdir.name),
                "style": config.get("style", ""),
                "scripts": scripts,
                "episode_assets": episode_assets,
                "is_microlearning": is_microlearning,
                "is_sosie": is_sosie,
            }
        )
    return projects


def _progress_bar(current, total, width=50):
    """Generate a tiny inline progress bar with auto color (green=complete, yellow=partial, empty=0)."""
    if total == 0:
        return f'<span class="prog-wrap prog-empty" style="width:{width}px"><span class="prog-text">—</span></span>'
    pct = min(100, round(100 * current / total))
    if current >= total:
        color = "#4ade80"
        border = "#22543d"
    elif current > 0:
        color = "#fbbf24"
        border = "#78350f"
    else:
        return f'<span class="prog-wrap prog-zero" style="width:{width}px" title="0/{total}"><span class="prog-text">0/{total}</span></span>'
    return (
        f'<span class="prog-wrap" style="width:{width}px;border-color:{border}" title="{current}/{total}">'
        f'<span class="prog-fill" style="width:{pct}%;background:{color}"></span>'
        f'<span class="prog-text">{current}/{total}</span></span>'
    )


def _channel_pills(channels, channels_approved, total_shots):
    """Generate per-channel pill badges showing approved/total for microlearning images."""
    pills = []
    for ch in "ABCDEF":
        n = channels.get(ch, 0)
        if n == 0:
            continue
        approved = channels_approved.get(ch, 0)
        cls = "ch-pill"
        if approved >= n:
            cls += " ch-full"
        elif approved > 0:
            cls += " ch-partial"
        pills.append(
            f'<span class="{cls}" title="Channel {ch}: {approved} approved / {n} generated"><b>{ch}</b> {approved}/{n}</span>'
        )
    return " ".join(pills) if pills else '<span class="ch-none">—</span>'


def generate_index_html(projects: list) -> str:
    """Generate the project index page with unified tabular layout and per-episode asset details."""
    project_groups = {
        "microlearning_youtube": "YouTube Micro-Learning",
        "bebe_animaux": "TikTok Dialogue",
        "fraise_vs_avocat": "TikTok Dialogue",
        "linkedin_talking_selfie": "LinkedIn Talking Selfie",
        "sosie_instagram": "Instagram Sosies (Parodie)",
    }

    sections_html = ""
    for p in projects:
        group_label = project_groups.get(p["id"], "Autre")
        ep_assets = p.get("episode_assets", {})

        ep_groups = {}
        for s in p["scripts"]:
            m = re.match(r"(v\d+|s\d+e\d+)", s["name"])
            ep_key = m.group(1) if m else s["name"]
            ep_groups.setdefault(ep_key, []).append(s)

        rows_html = ""
        for ep_key in sorted(ep_groups.keys()):
            group = ep_groups[ep_key]
            main = sorted(group, key=lambda x: len(x["name"]))[0]
            raw_topic = main.get("title") or main["name"]
            if isinstance(raw_topic, list):
                raw_topic = " ".join(str(x) for x in raw_topic)
            topic = str(raw_topic).split("(")[0].split("—")[0].strip()
            if len(topic) > 35:
                topic = topic[:32] + "..."
            n_content = main["n_lines"]
            assets = ep_assets.get(ep_key, {})
            link_class = "ep-link ep-s00" if main.get("is_s00") else "ep-link"
            # For non-episode keys (linkedin speakers), use sequential numbering
            ep_label = ep_key.upper()
            if not re.match(r"(v\d+|s\d+e\d+)", ep_key):
                ep_idx = sorted(ep_groups.keys()).index(ep_key) + 1
                ep_label = str(ep_idx)

            # Common: video column
            n_vid = assets.get("n_videos", 0)
            vid_ok = assets.get("vid_approved", 0)
            vid_pass = assets.get("vid_passable", 0)
            vid_total = assets.get("vid_total", 0)
            if n_vid or vid_total:
                vid_bar = _progress_bar(vid_ok, n_content, width=48)
            else:
                vid_bar = '<span class="ch-none">—</span>'

            if p.get("is_sosie"):
                unit = "posts"
                n_variants = main.get("_sosie_n_variants", 0)
                img_count = main.get("_sosie_img_count", 0)
                shots_cls = "col-shots shots-ok" if img_count > 0 else "col-shots"
                detail_html = (
                    f'<span class="ch-pill ch-full"><b>V</b> {n_variants}</span>'
                    if n_variants
                    else '<span class="ch-none">—</span>'
                )
                if img_count > 0:
                    final_html = f'<span class="final-pill final-complete" title="{img_count} image(s) générée(s)">{img_count} img</span>'
                else:
                    final_html = '<span class="ch-none" title="Aucune image générée">—</span>'

                rows_html += (
                    f"<tr>"
                    f'<td class="col-ep"><a href="/sosie?project={p["id"]}&personality={main["name"]}" class="{link_class}">{ep_label}</a></td>'
                    f'<td class="col-title"><a href="/sosie?project={p["id"]}&personality={main["name"]}" class="title-link">{topic}</a></td>'
                    f'<td class="{shots_cls}">{n_content} <span class="unit">{unit}</span></td>'
                    f'<td class="col-detail">{detail_html}</td>'
                    f'<td class="col-progress"></td>'
                    f'<td class="col-progress col-final">{final_html}</td>'
                    f'<td class="col-date">{main["date"]}</td>'
                    f"</tr>"
                )
            elif p.get("is_microlearning"):
                unit = "shots"
                channels = assets.get("channels", {})
                channels_approved = assets.get("channels_approved", {})
                voices = assets.get("voices", [])
                shots_covered = assets.get("shots_covered", 0)

                shots_cls = "col-shots shots-ok" if shots_covered >= n_content > 0 else "col-shots"
                images_html = _channel_pills(channels, channels_approved, n_content)
                voice_bar = _progress_bar(len(voices), 3, width=48)

                comp = assets.get("completion", {}) or {}
                comp_state = comp.get("state", "none")
                n_ready = comp.get("n_ready", 0)
                n_total = comp.get("n_total", 3)
                last_date = comp.get("last_mp4_date", "")
                if comp_state == "complete":
                    title = f"Vidéo complète — {n_ready}/{n_total} voix prêtes (dernier MP4 {last_date})"
                    final_html = (
                        f'<span class="final-pill final-complete" title="{title}">✓ complète</span>'
                    )
                elif comp_state == "partial":
                    title = f"{n_ready}/{n_total} voix prêtes, {n_total - n_ready} manquantes (dernier MP4 {last_date})"
                    final_html = f'<span class="final-pill final-partial" title="{title}">{n_ready}/{n_total}</span>'
                elif comp_state == "stale":
                    reasons = (
                        "; ".join(comp.get("stale_reasons", [])) or "input plus récent que MP4"
                    )
                    title = f"À ré-assembler — {reasons}"
                    final_html = (
                        f'<span class="final-pill final-stale" title="{title}">⟳ stale</span>'
                    )
                else:
                    final_html = '<span class="ch-none" title="Aucun MP4 final assemblé">—</span>'

                rows_html += (
                    f"<tr>"
                    f'<td class="col-ep"><a href="/storyboard?project={p["id"]}&script={main["name"]}" class="{link_class}">{ep_label}</a></td>'
                    f'<td class="col-title"><a href="/storyboard?project={p["id"]}&script={main["name"]}" class="title-link">{topic}</a></td>'
                    f'<td class="{shots_cls}">{n_content}</td>'
                    f'<td class="col-detail">{images_html}</td>'
                    f'<td class="col-progress">{voice_bar}</td>'
                    f'<td class="col-progress col-final">{final_html}</td>'
                    f'<td class="col-date">{main["date"]}</td>'
                    f"</tr>"
                )
            else:
                unit = "lines" if main["format"] in ("lines", "scenes") else "seg"
                img_channels = assets.get("img_channels", {})
                img_channels_approved = assets.get("img_channels_approved", {})

                detail_parts = []
                for ch in "ABC":
                    n_ch = img_channels.get(ch, 0)
                    if not n_ch:
                        continue
                    ok_ch = img_channels_approved.get(ch, 0)
                    cls = "ch-pill"
                    if ok_ch >= n_ch:
                        cls += " ch-full"
                    elif ok_ch > 0:
                        cls += " ch-partial"
                    detail_parts.append(
                        f'<span class="{cls}" title="Image {ch}: {ok_ch} approved / {n_ch} reviewed"><b>{ch}</b> {ok_ch}/{n_ch}</span>'
                    )
                detail_html = (
                    " ".join(detail_parts) if detail_parts else '<span class="ch-none">—</span>'
                )

                content_cls = (
                    "col-shots shots-ok" if (vid_ok >= n_content and n_content > 0) else "col-shots"
                )

                comp = assets.get("completion") or {}
                if comp:
                    cstate = comp.get("state", "none")
                    last_date = comp.get("last_mp4_date", "")
                    sel = comp.get("selected_label", "")
                    if cstate == "complete":
                        title = f"Vidéo complète — {sel} ({last_date})"
                        final_html = f'<span class="final-pill final-complete" title="{title}">✓ complète</span>'
                    elif cstate == "stale":
                        title = f"Sélection obsolète — {comp.get('n_stale', 0)} fichier(s) plus ancien(s) que les inputs"
                        final_html = (
                            f'<span class="final-pill final-stale" title="{title}">⟳ stale</span>'
                        )
                    elif cstate == "selected_missing":
                        title = "selected:true dans manifest mais fichier absent du disque"
                        final_html = (
                            f'<span class="final-pill final-stale" title="{title}">⚠ missing</span>'
                        )
                    elif cstate == "pending":
                        n_outs = comp.get("n_outputs", 0)
                        title = f"{n_outs} sortie(s) générée(s), aucune marquée selected:true dans output_manifest.json"
                        final_html = f'<span class="final-pill final-partial" title="{title}">⊘ pending</span>'
                    else:
                        title = "Aucune entrée dans output_manifest.json pour ce locuteur"
                        final_html = f'<span class="ch-none" title="{title}">—</span>'
                    final_cell = f'<td class="col-progress col-final">{final_html}</td>'
                else:
                    final_cell = f'<td class="col-progress">{vid_bar}</td>'

                rows_html += (
                    f"<tr>"
                    f'<td class="col-ep"><a href="/storyboard?project={p["id"]}&script={main["name"]}" class="{link_class}">{ep_label}</a></td>'
                    f'<td class="col-title"><a href="/storyboard?project={p["id"]}&script={main["name"]}" class="title-link">{topic}</a></td>'
                    f'<td class="{content_cls}">{n_content} <span class="unit">{unit}</span></td>'
                    f'<td class="col-detail">{detail_html}</td>'
                    f'<td class="col-progress"></td>'
                    f"{final_cell}"
                    f'<td class="col-date">{main["date"]}</td>'
                    f"</tr>"
                )

        # Header badges
        total_content = sum(
            sorted(ep_groups.get(ek, []), key=lambda x: len(x["name"]))[0]["n_lines"]
            for ek in ep_groups
        )
        total_img = sum(a.get("n_images", 0) for a in ep_assets.values())
        total_vid = sum(a.get("n_videos", 0) for a in ep_assets.values())
        badges = [f'<span class="badge badge-ep">{len(ep_groups)} ep</span>']
        if total_img:
            badges.append(f'<span class="badge badge-neutral">{total_img} img</span>')
        if total_vid:
            badges.append(f'<span class="badge badge-neutral">{total_vid} vid</span>')

        if p.get("is_microlearning"):
            th_content = "Shots"
            th_detail = "Images (approved/generated)"
            th_extra = "Voix"
            th_video = "Final"
        elif p.get("is_sosie"):
            th_content = "Posts"
            th_detail = "Variants"
            th_extra = ""
            th_video = "Images"
        else:
            th_content = "Contenu"
            th_detail = "Images (approved/reviewed)"
            th_extra = ""
            uses_completion = any(a.get("completion") for a in ep_assets.values())
            th_video = "Final" if uses_completion else "Vidéo"

        # Per-project shortcut links (YouTube preview, list cards, compare thumbs)
        shortcuts = []
        if p.get("is_microlearning"):
            shortcuts.append(
                f'<a class="proj-shortcut" href="/youtube?project={p["id"]}" title="Preview chaîne YouTube">📺 chaîne</a>'
            )
            shortcuts.append(
                f'<a class="proj-shortcut" href="/list_cards?project={p["id"]}" title="Preview list-cards (transitions section)">🃏 list cards</a>'
            )
            shortcuts.append(
                f'<a class="proj-shortcut" href="/scenes?project={p["id"]}" title="Preview scenes (image+text+transitions calques)">🎬 scenes</a>'
            )
            shortcuts.append(
                f'<a class="proj-shortcut" href="/thumbnails/compare?project={p["id"]}" title="Comparer thumbnails entre variants">🖼️ compare thumbs</a>'
            )
        shortcuts_html = (
            f'<div class="project-shortcuts">{" ".join(shortcuts)}</div>' if shortcuts else ""
        )

        sections_html += f"""
        <div class="project-section">
          <div class="project-header">
            <div class="project-header-left">
              <h2>{p["title"]}</h2>
              <span class="project-type">{group_label}</span>
            </div>
            <div class="project-header-right">{" ".join(badges)}</div>
          </div>
          {shortcuts_html}
          <table class="ep-table">
            <thead><tr>
              <th class="col-ep">Ep</th>
              <th class="col-title">Titre</th>
              <th class="col-shots">{th_content}</th>
              <th class="col-detail">{th_detail}</th>
              <th class="col-progress">{th_extra}</th>
              <th class="col-progress col-final">{th_video}</th>
              <th class="col-date">Modifié</th>
            </tr></thead>
            <tbody>{rows_html}</tbody>
          </table>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8">
<title>Storyboard Viewer</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #1a1a2e; color: #e0e0e0; padding: 24px 40px; }}
  h1 {{ text-align: center; font-size: 1.5em; color: #fff; margin-bottom: 6px; }}
  .subtitle {{ text-align: center; font-size: 0.82em; color: #555; margin-bottom: 24px; }}
  .container {{ max-width: 1100px; margin: 0 auto; }}

  .project-section {{ background: #16213e; border: 1px solid #334155; border-radius: 10px; margin-bottom: 18px; overflow: hidden; }}
  .project-header {{ display: flex; justify-content: space-between; align-items: center; padding: 12px 16px; border-bottom: 1px solid #334155; background: #1a2744; }}
  .project-header-left {{ display: flex; align-items: baseline; gap: 10px; }}
  .project-header h2 {{ font-size: 1.1em; color: #fff; margin: 0; }}
  .project-type {{ font-size: 0.7em; color: #6366f1; background: #1e1b4b; padding: 2px 7px; border-radius: 4px; font-weight: 600; white-space: nowrap; }}
  .project-header-right {{ display: flex; gap: 5px; flex-shrink: 0; }}

  .badge {{ font-size: 0.7em; padding: 2px 7px; border-radius: 4px; font-weight: 600; }}
  .badge-ep {{ background: #1e1e3a; color: #818cf8; }}
  .badge-neutral {{ background: #1e293b; color: #94a3b8; }}

  .ep-table {{ width: 100%; border-collapse: collapse; table-layout: fixed; }}
  .ep-table thead th {{ font-size: 0.66em; color: #555; text-transform: uppercase; letter-spacing: 0.04em; text-align: left; padding: 6px 10px; border-bottom: 1px solid #283348; font-weight: 600; }}
  .ep-table tbody tr {{ transition: background 0.15s; }}
  .ep-table tbody tr:hover {{ background: #1e293b; }}
  .ep-table tbody td {{ padding: 6px 10px; border-bottom: 1px solid #1e293b; font-size: 0.84em; }}
  .ep-table tbody tr:last-child td {{ border-bottom: none; }}

  .col-ep {{ width: 90px; }}
  .col-title {{ width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .col-shots {{ width: 55px; text-align: center; color: #94a3b8; font-weight: 600; }}
  .col-shots.shots-ok {{ color: #4ade80; }}
  .col-detail {{ }}
  .col-progress {{ width: 62px; }}
  .col-final {{ width: 88px; text-align: center; }}
  .col-date {{ width: 80px; text-align: right; color: #555; font-size: 0.76em; font-family: monospace; }}

  .final-pill {{ display: inline-block; font-size: 0.7em; padding: 2px 7px; border-radius: 4px; font-weight: 700; letter-spacing: 0.02em; border: 1px solid; white-space: nowrap; }}
  .final-pill.final-complete {{ background: #052e1a; color: #4ade80; border-color: #22543d; }}
  .final-pill.final-partial {{ background: #2a1f05; color: #fbbf24; border-color: #78350f; }}
  .final-pill.final-stale {{ background: #2e1a05; color: #fb923c; border-color: #7c2d12; }}
  .unit {{ font-size: 0.76em; color: #555; }}

  .ep-link {{ color: #a78bfa; font-weight: 700; text-decoration: none; font-family: monospace; font-size: 0.86em; }}
  .ep-link:hover {{ color: #c4b5fd; }}
  .ep-s00 {{ color: #f59e0b; }}
  .ep-s00:hover {{ color: #fbbf24; }}
  .title-link {{ color: #e0e0e0; text-decoration: none; }}
  .title-link:hover {{ color: #fff; text-decoration: underline; }}

  .ch-pill {{ display: inline-block; font-size: 0.68em; padding: 1px 4px; border-radius: 3px; margin: 0 1px; background: #1e293b; color: #64748b; border: 1px solid #334155; }}
  .ch-pill b {{ color: #a78bfa; margin-right: 1px; }}
  .ch-pill.ch-full {{ border-color: #22543d; color: #4ade80; }}
  .ch-pill.ch-full b {{ color: #4ade80; }}
  .ch-pill.ch-partial {{ border-color: #78350f; color: #fbbf24; }}
  .ch-pill.ch-partial b {{ color: #fbbf24; }}
  .ch-none {{ color: #333; font-size: 0.78em; }}

  .prog-wrap {{ display: inline-block; position: relative; height: 14px; background: #1e293b; border-radius: 3px; overflow: hidden; vertical-align: middle; border: 1px solid #334155; }}
  .prog-wrap.prog-zero {{ }}
  .prog-fill {{ display: block; height: 100%; border-radius: 2px; opacity: 0.75; }}
  .prog-text {{ position: absolute; top: 0; left: 0; right: 0; text-align: center; font-size: 0.62em; line-height: 14px; color: #bbb; font-weight: 600; }}

  /* Top navigation bar */
  .topnav {{
    position: sticky; top: 0; z-index: 50;
    background: #0f1729; border-bottom: 1px solid #283348;
    padding: 10px 20px; margin: -24px -40px 24px;
    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  }}
  .topnav-brand {{
    font-weight: 700; color: #a78bfa; font-size: 0.95em;
    margin-right: 16px;
  }}
  .topnav a {{
    color: #cbd5e1; text-decoration: none;
    padding: 6px 12px; border-radius: 6px;
    font-size: 0.82em; font-weight: 500;
    background: #1e293b; border: 1px solid #334155;
    transition: background .12s, border-color .12s;
  }}
  .topnav a:hover {{ background: #283348; border-color: #475569; color: #fff; }}
  .topnav a.active {{ background: #4f46e5; border-color: #6366f1; color: #fff; }}
  .topnav-sep {{ color: #475569; margin: 0 4px; }}

  /* Per-project shortcut row */
  .project-shortcuts {{
    display: flex; gap: 6px; padding: 8px 16px;
    background: #131e36; border-bottom: 1px solid #283348;
    flex-wrap: wrap;
  }}
  .proj-shortcut {{
    color: #c4b5fd; text-decoration: none;
    font-size: 0.78em; padding: 4px 10px;
    background: #1e1b4b; border: 1px solid #312e81; border-radius: 999px;
    transition: background .12s;
  }}
  .proj-shortcut:hover {{ background: #312e81; color: #fff; }}
</style>
</head><body>
<nav class="topnav">
  <span class="topnav-brand">▶ Storyboard Viewer</span>
  <a href="/" class="active">📋 Index</a>
  <span class="topnav-sep">·</span>
  <span style="font-size:0.7em;color:#64748b;text-transform:uppercase;letter-spacing:0.05em;">Petit Malin</span>
  <a href="/youtube?project=microlearning_youtube">📺 chaîne</a>
  <a href="/list_cards?project=microlearning_youtube">🃏 list cards</a>
  <a href="/scenes?project=microlearning_youtube">🎬 scenes</a>
  <a href="/thumbnails/compare?project=microlearning_youtube">🖼️ thumbs compare</a>
</nav>
<h1>Storyboard Viewer</h1>
<div class="subtitle">{len(projects)} projets</div>
<div class="container">{sections_html}</div>
</body></html>"""


# ═══════════════════════════════════════════════════════════════════════
#  Status dashboard (kept as-is)
# ═══════════════════════════════════════════════════════════════════════


def generate_status_html() -> str:
    """Generate global project status dashboard."""
    from shared.project_state import get_global_state

    state = get_global_state()
    total_assets = sum(p["asset_stats"]["total_assets"] for p in state.values())
    total_size = sum(p["asset_stats"]["total_size_mb"] for p in state.values())

    projects_html = ""
    for pid, pdata in state.items():
        episodes_html = ""
        for eid, edata in sorted(pdata["episodes"].items()):
            c = edata["completion"]
            seg = edata["segments"]
            status_cls = {
                "in_progress": "status-wip",
                "completed": "status-done",
                "untracked": "status-unknown",
            }.get(edata["status"], "status-unknown")
            fixes_html = ""
            for fix in edata.get("fixes", []):
                fixes_html += (
                    f'<div class="fix-item">L{fix["line"]} {fix["variant"]}/{fix["asset_type"]}: '
                    f"{fix['notes'][:80]}</div>"
                )
            episodes_html += f"""
            <div class="episode-row">
              <span class="ep-name {status_cls}">{eid}</span>
              <div class="ep-bar">
                <div class="ep-fill" style="width:{c["pct"]}%"></div>
                <span class="ep-pct">{c["pct"]}%</span>
              </div>
              <span class="ep-stats">{c["approved"]}/{c["total_lines"]}</span>
              <span class="ep-assets">img:{seg["images"]} aud:{seg["audio"]} vid:{seg["video"]}</span>
              {f'<span class="ep-fixes">{edata["pending_fixes"]} fixes</span>' if edata["pending_fixes"] else ""}
            </div>
            {f'<div class="fixes-list">{fixes_html}</div>' if fixes_html else ""}"""

        outputs_html = ""
        if pdata["outputs"]:
            total_out_mb = sum(o["size_mb"] for o in pdata["outputs"])
            outputs_html = f'<div class="project-outputs">{len(pdata["outputs"])} outputs ({total_out_mb:.0f} MB)</div>'

        projects_html += f"""
        <div class="project-card">
          <div class="project-header">
            <h2>{pdata["title"]}</h2>
            <div class="project-meta">
              {pdata["asset_stats"]["total_assets"]} assets
              ({pdata["asset_stats"]["total_size_mb"]} MB)
              | {pdata["voices_locked"]} voices locked
            </div>
          </div>
          <div class="episodes">{episodes_html}</div>
          {outputs_html}
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Pipeline Status</title>
<style>
  body {{ background: #0d1117; color: #e6edf3; font-family: -apple-system, sans-serif; margin: 0; padding: 20px; }}
  .nav {{ background: #161b22; padding: 10px 20px; margin: -20px -20px 20px; display: flex; gap: 15px; align-items: center; }}
  .nav a {{ color: #58a6ff; text-decoration: none; }}
  h1 {{ text-align: center; color: #58a6ff; }}
  .summary {{ text-align: center; color: #8b949e; margin-bottom: 30px; }}
  .project-card {{ background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 20px; margin-bottom: 20px; max-width: 900px; margin-left: auto; margin-right: auto; }}
  .project-header h2 {{ margin: 0 0 5px; color: #f0f6fc; }}
  .project-meta {{ color: #8b949e; font-size: 0.85em; }}
  .project-outputs {{ color: #8b949e; font-size: 0.8em; margin-top: 8px; padding-top: 8px; border-top: 1px solid #21262d; }}
  .episode-row {{ display: flex; align-items: center; gap: 10px; padding: 6px 0; }}
  .ep-name {{ font-weight: 600; min-width: 100px; font-size: 0.9em; }}
  .status-wip {{ color: #d29922; }}
  .status-done {{ color: #3fb950; }}
  .status-unknown {{ color: #8b949e; }}
  .ep-bar {{ flex: 1; background: #21262d; border-radius: 6px; height: 20px; position: relative; overflow: hidden; }}
  .ep-fill {{ background: #238636; height: 100%; border-radius: 6px; transition: width 0.3s; }}
  .ep-pct {{ position: absolute; right: 8px; top: 2px; font-size: 0.75em; color: #e6edf3; }}
  .ep-stats {{ font-size: 0.8em; color: #8b949e; min-width: 50px; }}
  .ep-assets {{ font-size: 0.75em; color: #6e7681; font-family: monospace; }}
  .ep-fixes {{ font-size: 0.75em; color: #f85149; font-weight: 600; }}
  .fixes-list {{ padding: 4px 0 4px 110px; }}
  .fix-item {{ font-size: 0.8em; color: #f85149; padding: 2px 0; }}
</style>
</head><body>
<div class="nav">
  <a href="/">📋 Index</a>
  <span style="color:#475569;margin:0 4px;">·</span>
  <span style="font-size:0.7em;color:#64748b;text-transform:uppercase;letter-spacing:0.05em;margin-right:6px;">Petit Malin</span>
  <a href="/youtube?project=microlearning_youtube">📺 chaîne</a>
  <a href="/list_cards?project=microlearning_youtube">🃏 list cards</a>
  <a href="/thumbnails/compare?project=microlearning_youtube">🖼️ thumbs compare</a>
</div>
<h1>Pipeline Status</h1>
<div class="summary">{total_assets} assets | {total_size:.0f} MB | {len(state)} projects</div>
{projects_html}
</body></html>"""


# ═══════════════════════════════════════════════════════════════════════
#  HTTP Server
# ═══════════════════════════════════════════════════════════════════════


class ViewerHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            html = generate_index_html(list_projects())
            self._send_html(html)
        elif parsed.path == "/storyboard":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            script = params.get("script", [""])[0]
            if project and script:
                html = generate_page_html(project, script)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project or script parameter</h1>")
        elif parsed.path == "/sosie":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            personality = params.get("personality", [""])[0]
            if project and personality:
                # Route by schema_version: 2.0 = user_provided_photos
                # (Instagram-UI mock), legacy = AI-generated test grid.
                pers_path = (
                    Path(__file__).resolve().parent
                    / "projects" / project / "personalities" / f"{personality}.json"
                )
                use_ig_mock = False
                if pers_path.exists():
                    try:
                        pers = json.loads(pers_path.read_text(encoding="utf-8"))
                        use_ig_mock = pers.get("approach") == "user_provided_photos"
                    except Exception:
                        pass
                if use_ig_mock:
                    from viewer.pages.sosie_instagram import generate_instagram_profile_page
                    html = generate_instagram_profile_page(project, personality)
                else:
                    html = generate_sosie_page_html(project, personality)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project or personality parameter</h1>")
        elif parsed.path == "/youtube":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            variant = params.get("variant", [""])[0] or None
            if project:
                from viewer.pages.youtube_channel import generate_youtube_channel_page
                html = generate_youtube_channel_page(project, variant)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project parameter</h1>")
        elif parsed.path == "/list_cards":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            episode = params.get("episode", [""])[0] or None
            if project:
                from viewer.pages.list_cards import generate_list_cards_page
                html = generate_list_cards_page(project, episode)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project parameter</h1>")
        elif parsed.path == "/scenes":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            episode = params.get("episode", [""])[0] or None
            if project:
                from viewer.pages.scenes import generate_scenes_page
                html = generate_scenes_page(project, episode)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project parameter</h1>")
        elif parsed.path == "/thumbnails/compare":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            if project:
                from viewer.pages.thumbnails_compare import generate_thumbnails_compare_page
                html = generate_thumbnails_compare_page(project)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project parameter</h1>")
        elif parsed.path == "/sosie/compare":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            personality = params.get("personality", [""])[0]
            if project and personality:
                html = generate_sosie_compare_html(project, personality)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project or personality parameter</h1>")
        elif parsed.path == "/ab_test":
            # Legacy route kept for backwards compatibility
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            folder = params.get("folder", [""])[0]
            if project and folder:
                # Try to extract script name from folder
                script = ""
                for part in folder.strip("/").split("/"):
                    if part.startswith("v0") or part.startswith("s0"):
                        script = part
                        break
                if script:
                    html = generate_page_html(project, script)
                else:
                    html = f"<h1>Could not determine script from folder: {folder}</h1>"
                self._send_html(html)
            else:
                self._send_html("<h1>Usage: /ab_test?project=...&folder=...</h1>")
        elif parsed.path == "/studio":
            params = parse_qs(parsed.query)
            project = params.get("project", ["microlearning_youtube"])[0]
            episode = params.get("episode", [""])[0] or None
            tab = params.get("tab", ["select"])[0]
            shot_str = params.get("shot", [""])[0]
            shot = int(shot_str) if shot_str.isdigit() else None
            filter_mode = params.get("filter", ["all"])[0]
            if filter_mode not in ("all", "todo"):
                filter_mode = "all"
            from viewer.pages.studio import generate_studio_page
            self._send_html(generate_studio_page(project, episode, tab, shot, filter_mode))
        elif parsed.path == "/api/preview_render":
            self._handle_preview_render(parse_qs(parsed.query))
        elif parsed.path == "/stock-library":
            from viewer.pages.stock_library import generate_stock_library_page
            self._send_html(generate_stock_library_page())
        elif parsed.path == "/stock-select":
            # Legacy route — redirect to /studio?tab=select
            params = parse_qs(parsed.query)
            qs = []
            for k in ("project", "episode", "shot"):
                v = params.get(k, [""])[0]
                if v:
                    qs.append(f"{k}={v}")
            qs.append("tab=select")
            new_url = "/studio?" + "&".join(qs)
            self.send_response(302)
            self.send_header("Location", new_url)
            self.end_headers()
        elif parsed.path == "/api/timings":
            self._handle_timings_api(parse_qs(parsed.query))
        else:
            # Serve static files with Range request support (needed for audio seek)
            self.directory = str(ROOT)
            range_header = self.headers.get("Range")
            if range_header and range_header.startswith("bytes="):
                self._serve_range(range_header)
            else:
                # Cache static assets (images, audio, video) for 5 min
                path = self.translate_path(self.path)
                if path.endswith((".png", ".jpg", ".wav", ".mp4", ".mp3")):
                    self.extensions_map.setdefault(".wav", "audio/wav")
                    super().do_GET()
                else:
                    super().do_GET()

    def _handle_timings_api(self, params):
        """GET /api/timings?project=X&episode=Y&voice=Z → shot timings + resolved images."""
        project = params.get("project", [""])[0]
        episode = params.get("episode", [""])[0]
        voice = params.get("voice", ["deep600"])[0]
        if not project or not episode:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error":"project and episode required"}')
            return
        try:
            pdir = ROOT / "projects" / project
            seg_dir = pdir / "segments" / episode
            timings_path = seg_dir / f"voice_timings_{voice}.json"
            if not timings_path.exists():
                self.send_response(404)
                self.end_headers()
                self.wfile.write(f'{{"error":"no timings for {voice}"}}'.encode())
                return

            timings = json.loads(timings_path.read_text(encoding="utf-8"))

            # Load tracking for image selection
            tracking_path = pdir / "tracking.json"
            tracking = {}
            if tracking_path.exists():
                tracking = json.loads(tracking_path.read_text(encoding="utf-8"))
            ep_lines = tracking.get("episodes", {}).get(episode, {}).get("lines", {})

            # Load script for shot text
            script_path = pdir / "scripts" / f"script_{episode}.json"
            script_shots = {}
            script_data = {}
            if script_path.exists():
                script_data = json.loads(script_path.read_text(encoding="utf-8"))
                for s in script_data.get("shots", []):
                    script_shots[s["id"]] = s.get("text", "")

            # Detect list-card intro shots (replace image with technique MP4)
            list_card_intros = {}
            scenes_dir = seg_dir / "scenes"
            cards_dir = seg_dir / "list_cards"
            try:
                from shared.list_card_intro_detect import (
                    list_card_intros_by_shot_id,
                )
                list_card_intros = list_card_intros_by_shot_id(script_data)
            except Exception:
                pass

            # Resolve image per shot
            # Priority: 1. approved (green) image, 2. E (fallback exists = F was bad),
            #           3. F (production default), 4. D, B, A, C
            fallback_channels = ["E", "F", "D", "B", "A", "C"]
            result_shots = []
            for shot in timings.get("shots", []):
                sid = shot["id"]
                line_data = ep_lines.get(str(sid - 1), {})
                img_rel = ""

                # Pick the most recently approved channel (by verdict timestamp).
                # Bug fix 2026-05-14 : was hardcoded priority A-F first, which let
                # a stale Klein approval (e.g. verdict_E_image=approved from April)
                # override a more recent word-image (W) or stock pick (G/H/I) made
                # in May. Rule : the last user action wins, regardless of channel.
                approved_candidates: list[tuple[str, str, str]] = []  # (ts, channel, file)
                for ch_key, verdict_val in line_data.items():
                    if not (ch_key.startswith("verdict_") and ch_key.endswith("_image")):
                        continue
                    if verdict_val != "approved":
                        continue
                    ch = ch_key[len("verdict_"):-len("_image")]
                    ts = line_data.get(f"verdict_{ch}_image_timestamp", "") or ""
                    file_path = line_data.get(f"verdict_{ch}_image_file", "")
                    # Legacy A-F : if no explicit file in tracking, resolve to flux_<ch>.png
                    if not file_path and ch in fallback_channels:
                        cand = seg_dir / f"shot_{sid:02d}_flux_{ch}.png"
                        if cand.exists():
                            file_path = os.path.relpath(cand, ROOT)
                    if file_path:
                        approved_candidates.append((ts, ch, file_path))

                if approved_candidates:
                    # ISO-8601 timestamps compare lexicographically → most recent wins.
                    approved_candidates.sort(reverse=True)
                    _, _, candidate_file = approved_candidates[0]
                    p = ROOT / candidate_file
                    if p.exists():
                        img_rel = os.path.relpath(p, ROOT)

                # Fallback : explicit selected_image_file (covers the case where user
                # selected an image without approving it via verdict, or where the
                # most-recent approved file is missing on disk).
                if not img_rel:
                    sel_file = line_data.get("selected_image_file", "")
                    if sel_file:
                        p = ROOT / sel_file
                        if p.exists():
                            img_rel = os.path.relpath(p, ROOT)

                # 4. Fallback: E > F > D > B > A > C
                if not img_rel:
                    for ch in fallback_channels:
                        candidate = seg_dir / f"shot_{sid:02d}_flux_{ch}.png"
                        if candidate.exists():
                            img_rel = os.path.relpath(candidate, ROOT)
                            break

                # Determine channel and verdict for this image
                img_channel = ""
                if img_rel:
                    import re as _re

                    ch_m = _re.search(r"_flux_([A-F])", img_rel)
                    if ch_m:
                        img_channel = ch_m.group(1)
                img_verdict = (
                    line_data.get(f"verdict_{img_channel}_image", "") if img_channel else ""
                )

                # Resolve scene MP4 (image + sub-titre + transition rendered)
                scene_mp4_rel = ""
                if scenes_dir.exists():
                    matches = sorted(scenes_dir.glob(f"shot_{sid:03d}_*.mp4"))
                    # Prefer the most recent (latest regen with current rules)
                    if matches:
                        latest = max(matches, key=lambda p: p.stat().st_mtime)
                        scene_mp4_rel = "/" + os.path.relpath(latest, ROOT)

                # Resolve list-card MP4 if this is a section-intro shot
                list_card_mp4_rel = ""
                list_card_label = ""
                if sid in list_card_intros:
                    intro = list_card_intros[sid]
                    n = intro["n"]
                    list_card_label = intro["short_label"]
                    if cards_dir.exists():
                        cand = cards_dir / f"technique_{n}.mp4"
                        if not cand.exists():
                            cand_list = sorted(cards_dir.glob(f"technique_{n}_*.mp4"))
                            cand = cand_list[0] if cand_list else None
                        if cand and cand.exists():
                            list_card_mp4_rel = "/" + os.path.relpath(cand, ROOT)

                result_shots.append(
                    {
                        "id": sid,
                        "start": shot["start"],
                        "end": shot["end"],
                        "image": f"/{img_rel}" if img_rel else "",
                        "scene_mp4": scene_mp4_rel,
                        "list_card_mp4": list_card_mp4_rel,
                        "list_card_label": list_card_label,
                        "text": script_shots.get(sid, ""),
                        "channel": img_channel,
                        "verdict": img_verdict,
                    }
                )

            result = {
                "voice": voice,
                "episode": episode,
                "total_duration": timings.get(
                    "total_duration", result_shots[-1]["end"] if result_shots else 0
                ),
                "shots": result_shots,
            }

            body = json.dumps(result, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f'{{"error":"{e}"}}'.encode())

    def _serve_range(self, range_header):
        """Serve partial content for audio/video seek support."""
        path = self.translate_path(self.path)
        try:
            file_size = os.path.getsize(path)
            range_spec = range_header.replace("bytes=", "")
            start_str, end_str = range_spec.split("-")
            start = int(start_str) if start_str else 0
            end = int(end_str) if end_str else file_size - 1
            end = min(end, file_size - 1)
            length = end - start + 1

            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(path))
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

            with open(path, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except Exception:
            self.send_error(416, "Range Not Satisfiable")

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        if parsed.path == "/api/verdict":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                line = data["line"]
                variant = data["variant"]
                verdict = data.get("verdict")
                notes = data.get("notes", "")
                fix_action = data.get("fix_action", "")

                from shared.tracking import (
                    get_line_data,
                    load_tracking,
                    reject_with_notes,
                    save_tracking,
                    update_verdict,
                )

                asset_type = data.get("asset_type", "image")
                tracking = load_tracking(project)

                if verdict == "rejected" and (notes or fix_action):
                    reject_with_notes(
                        tracking, episode, line, variant, asset_type, notes, fix_action
                    )
                else:
                    update_verdict(tracking, episode, line, variant, verdict, asset_type)

                # Save version info on EVERY verdict
                version = data.get("version", "")
                version_file = data.get("version_file", "")
                line_data = get_line_data(tracking, episode, line)
                if version and verdict:
                    vkey = f"verdict_{variant}_{asset_type}"
                    line_data[f"{vkey}_version"] = version
                    line_data[f"{vkey}_file"] = version_file
                    if verdict in ("approved", "passable"):
                        line_data[f"selected_{asset_type}_version"] = version
                        line_data[f"selected_{asset_type}_file"] = version_file

                # Save zoom level if provided
                zoom_level = data.get("zoom_level")
                if zoom_level and float(zoom_level) > 1.0:
                    line_data[f"zoom_{variant}_{asset_type}"] = round(float(zoom_level), 2)
                elif verdict and f"zoom_{variant}_{asset_type}" in line_data and not zoom_level:
                    # Clear zoom if re-approving without zoom
                    pass  # Keep existing zoom — user must explicitly reset

                # Save lineage from asset_registry on video approval
                if verdict in ("approved", "passable") and asset_type == "video" and version_file:
                    try:
                        from shared.asset_registry import AssetRegistry

                        registry = AssetRegistry(project)
                        rel = version_file.replace(f"projects/{project}/", "")
                        asset_entry = registry.get_latest(rel)
                        if asset_entry and asset_entry.get("sources"):
                            line_data[f"selected_{asset_type}_sources"] = asset_entry["sources"]
                    except Exception:
                        pass

                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/assign-free-image":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                line = data["line"]
                image_rel = data["image_rel"]
                # Sanitize: strip URL prefix if accidentally sent
                if image_rel.startswith("http"):
                    image_rel = image_rel.split("/", 3)[-1]
                if image_rel.startswith("/"):
                    image_rel = image_rel[1:]

                from shared.tracking import get_line_data, load_tracking, save_tracking

                tracking = load_tracking(project)
                line_data = get_line_data(tracking, episode, line)

                # Store assignment with lineage
                from datetime import datetime as _dt

                line_data["assigned_free_image"] = image_rel
                line_data["assigned_free_image_timestamp"] = _dt.now().isoformat()
                line_data["assigned_free_image_source"] = (
                    "archive"
                    if "/_archive/" in image_rel
                    else "cross-episode"
                    if episode not in image_rel
                    else "current-episode"
                )
                line_data["selected_image"] = "F"
                line_data["selected_image_file"] = image_rel

                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/unassign-image":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                line = data["line"]

                from shared.tracking import get_line_data, load_tracking, save_tracking

                tracking = load_tracking(project)
                line_data = get_line_data(tracking, episode, line)

                # Remove assignment — image returns to Free pool
                removed = line_data.pop("assigned_free_image", "")
                line_data.pop("assigned_free_image_timestamp", None)
                line_data.pop("assigned_free_image_source", None)
                if line_data.get("selected_image") == "F":
                    line_data.pop("selected_image", None)
                    line_data.pop("selected_image_file", None)

                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "removed": removed}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/deprecate-image":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                image_rel = data["image_rel"]

                from shared.tracking import ensure_episode, load_tracking, save_tracking

                tracking = load_tracking(project)
                ep_data = ensure_episode(tracking, episode)

                # Add to deprecated list
                if "deprecated_images" not in ep_data:
                    ep_data["deprecated_images"] = []
                if image_rel not in ep_data["deprecated_images"]:
                    ep_data["deprecated_images"].append(image_rel)

                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/thumbnail_candidate_toggle":
            # Toggle a shot's thumbnail-candidate flag in output_manifest.
            # Body: {project, episode, shot, action: "add"|"remove"}
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                shot = int(data["shot"])
                action = data.get("action", "toggle")  # add | remove | toggle

                mf, mf_path = _read_output_manifest(project)
                episodes = mf.setdefault("episodes", {})
                ep = episodes.setdefault(episode, {})
                cands = list(ep.get("thumbnail_candidates", []))

                if action == "add" and shot not in cands:
                    cands.append(shot)
                elif action == "remove" and shot in cands:
                    cands.remove(shot)
                elif action == "toggle":
                    if shot in cands:
                        cands.remove(shot)
                    else:
                        cands.append(shot)
                cands.sort()
                ep["thumbnail_candidates"] = cands
                mf_path.parent.mkdir(parents=True, exist_ok=True)
                mf_path.write_text(json.dumps(mf, indent=2, ensure_ascii=False))

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "ok": True,
                    "candidates": cands,
                    "is_candidate": shot in cands,
                }).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/thumbnail_pick_winner":
            # Mark a thumbnail FILE as the final winner for an episode.
            # Body: {project, episode, path}  where `path` is the relative
            # URL of the chosen thumbnail (e.g.
            # "/projects/.../variants/v3_alert/.../v04_confiance_shot25.png").
            # path=null clears the winner.
            #
            # Storing the full path (vs just shot_id) handles all cases :
            # multi-variant (v1/v3), multi-candidate (shot25/shot76), and
            # legacy single-thumbnail-per-episode files.
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                winner = data.get("path")
                mf, mf_path = _read_output_manifest(project)
                episodes = mf.setdefault("episodes", {})
                ep = episodes.setdefault(episode, {})
                ep["thumbnail_winner"] = winner if winner else None
                mf_path.write_text(json.dumps(mf, indent=2, ensure_ascii=False))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "ok": True, "winner": ep["thumbnail_winner"],
                }).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/word_image_generate":
            # Generate a word-image PNG (orange bg + white word) for a shot.
            # Saves as shot_{NN}_word_{slug}.png next to the regular flux variants
            # so AssetDiscovery can pick it up. Returns the relative URL.
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                shot_id = int(data["shot"])
                word = (data.get("word") or "").strip()
                if not word:
                    raise ValueError("Empty word")

                from PIL import Image as _Image
                from shared.scene_renderer import (
                    SceneSpec, _render_word_image_frame, _build_timing_plan
                )

                # Use a fixed mid-hold poster frame (no animation in PNG).
                # Apply the project's calibration so the orange word lands at
                # the same scale as production scenes.
                _cal = _load_calibration(project)
                spec = SceneSpec(
                    text="", word_image_text=word,
                    duration_s=2.0, fps=30,
                    size=(1920, 1080),  # 16:9 — same as scenes/final video
                    bg_color=_cal.get("bg_color", "#FFFFFF"),
                    accent_color=_cal.get("accent_color", "#FF6A00"),
                    **_spec_kwargs_from_calibration(_cal),
                )
                plan = _build_timing_plan(spec)
                # Mid-hold = peak opacity (bg fully visible, word visible)
                mid_frame = int((spec.duration_s / 2) * spec.fps)
                img = _render_word_image_frame(spec, mid_frame, plan)

                # Sanitize the word for the filename
                slug = re.sub(r"[^A-Za-z0-9_-]+", "_", word)[:24].strip("_") or "word"
                fname = f"shot_{shot_id:02d}_word_{slug}.png"
                out_path = (ROOT / "projects" / project / "segments" /
                            episode / fname)
                out_path.parent.mkdir(parents=True, exist_ok=True)
                img.save(out_path, "PNG", optimize=True)

                # Lineage : write a sidecar manifest next to the PNG so the
                # asset is fully traceable (word, params, generator, date).
                # Keeps parity with how scene MP4s + Flux variants are tracked.
                from datetime import datetime as _dt
                manifest_path = out_path.with_suffix(".manifest.json")
                manifest = {
                    "kind": "word_image",
                    "shot_id": shot_id,
                    "word": word,
                    "slug": slug,
                    "spec": {
                        "size": list(spec.size),
                        "bg_color": spec.bg_color,
                        "accent_color": spec.accent_color,
                        "word_image_text": spec.word_image_text,
                        "word_image_bg_fade_s": spec.word_image_bg_fade_s,
                        "word_image_text_offset_s": spec.word_image_text_offset_s,
                    },
                    "generator": "storyboard_viewer.py /api/word_image_generate",
                    "renderer": "shared.scene_renderer._render_word_image_frame",
                    "renderer_version": 2,
                    "created_at": _dt.now().isoformat(timespec="seconds"),
                    "outputs": {"png": fname},
                }
                manifest_path.write_text(
                    json.dumps(manifest, indent=2, ensure_ascii=False))

                rel = f"projects/{project}/segments/{episode}/{fname}"

                # Auto-approve channel W in tracking : when user generates
                # a word-image, they intentionally chose to override the
                # GenAI image with a stylised orange-bg+white-word card.
                # That intent IS a verdict → mark W approved + selected so
                # the assembler picks it up. Avoids the "verdict E got
                # overwritten by word-image" bug (2026-05-10).
                try:
                    from shared.tracking import (
                        get_line_data, load_tracking, save_tracking,
                        update_verdict,
                    )
                    tracking = load_tracking(project)
                    line = shot_id - 1  # tracking lines are 0-indexed (int — update_verdict does `line + 1` internally)
                    update_verdict(tracking, episode, line, "W", "approved", "image")
                    line_data = get_line_data(tracking, episode, line)
                    line_data["verdict_W_image_file"] = rel
                    line_data["verdict_W_image_version"] = slug
                    line_data["selected_image"] = "W"
                    line_data["selected_image_file"] = rel
                    line_data["selected_image_version"] = slug
                    save_tracking(project, tracking)
                except Exception as _e:
                    # Non-fatal : the file is on disk + manifest written.
                    # Tracking auto-update is a UX nicety, not a hard req.
                    print(f"[word-image] tracking update warn: {_e}")

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "ok": True, "rel": rel, "url": "/" + rel, "word": word,
                    "manifest": manifest_path.name,
                    "channel": "W", "verdict": "approved", "selected": True,
                }).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/set_voice":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project"); episode = _safe_id(data["episode"], field="episode"); voice = _safe_id(data["voice"], field="voice")
                # Update output_manifest.episodes.<ep>.selected_voice
                om_path = ROOT / "projects" / project / "output" / "output_manifest.json"
                om = json.loads(om_path.read_text()) if om_path.exists() else {"project": project, "episodes": {}}
                om.setdefault("episodes", {}).setdefault(episode, {})["selected_voice"] = voice
                om["last_updated"] = datetime.now().isoformat(timespec="seconds")
                om_path.parent.mkdir(parents=True, exist_ok=True)
                om_path.write_text(json.dumps(om, indent=2, ensure_ascii=False))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "voice": voice}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
        elif parsed.path == "/api/finalize_episode":
            # Publish-ready gate. Runs the same checks that almost let the
            # v06 broken video ship :
            #   1. script ↔ voice_timings drift (shared.audio_validator)
            #   2. scene MP4s vs tracking.json (shared.scene_staleness)
            #   3. final mp4 exists + duration sane (≥80% of audio total)
            #   4. UPLOAD_<ep>.md exists + has chapter block
            # On success, marks `output_manifest.episodes.<ep>.ready_to_upload`.
            # On failure, returns the list of blockers so /studio can show them.
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                voice = _safe_id(data["voice"], field="voice")
                blockers: list[dict] = []
                warnings_: list[dict] = []

                # 1. script ↔ audio drift
                try:
                    from shared.audio_validator import audit_script_audio_drift
                    rep = audit_script_audio_drift(project, episode, voice)
                    if rep.severity == "error":
                        blockers.append({
                            "kind": "script_audio_drift",
                            "severity": "error",
                            "summary": f"{len(rep.entries)} shot(s) diverge entre script et voice_timings",
                            "details": rep.to_dict(),
                        })
                    elif rep.severity == "warning":
                        warnings_.append({
                            "kind": "script_audio_drift",
                            "severity": "warning",
                            "summary": f"{len(rep.entries)} shot(s) avec texte modifié dans le script post-TTS",
                            "details": rep.to_dict(),
                        })
                except Exception as e:
                    warnings_.append({"kind": "drift_check_failed", "details": str(e)})

                # 2. scene staleness vs tracking
                try:
                    from shared.scene_staleness import find_stale_scenes
                    stale = find_stale_scenes(project, episode)
                    if stale:
                        blockers.append({
                            "kind": "stale_scenes",
                            "severity": "error",
                            "summary": f"{len(stale)} scene(s) MP4 plus anciens que tracking.json",
                            "details": [s.to_dict() if hasattr(s, "to_dict") else s for s in stale],
                        })
                except Exception as e:
                    warnings_.append({"kind": "staleness_check_failed", "details": str(e)})

                # 3. final.mp4 sanity
                final_mp4 = ROOT / "projects" / project / "output" / f"{episode}_{voice}.mp4"
                if not final_mp4.exists():
                    blockers.append({
                        "kind": "final_mp4_missing",
                        "severity": "error",
                        "summary": f"Vidéo finale absente : {final_mp4.name}",
                    })
                else:
                    import subprocess as _sp
                    try:
                        mp4_dur = float(_sp.check_output([
                            "ffprobe","-v","error","-show_entries","format=duration",
                            "-of","csv=p=0",str(final_mp4)
                        ]).decode().strip())
                        timings_path = ROOT / "projects" / project / "segments" / episode / f"voice_timings_{voice}.json"
                        if timings_path.exists():
                            tt = json.loads(timings_path.read_text()).get("total_duration", 0)
                            speed = float(json.loads(
                                (ROOT / "projects" / project / "output" / "output_manifest.json").read_text()
                            ).get("episodes", {}).get(episode, {}).get("speed_factor", 1.0)) if (ROOT / "projects" / project / "output" / "output_manifest.json").exists() else 1.0
                            expected = tt / max(speed, 1e-6)
                            if mp4_dur < 0.8 * expected:
                                blockers.append({
                                    "kind": "final_mp4_truncated",
                                    "severity": "error",
                                    "summary": f"Durée mp4 {mp4_dur:.1f}s < 80%% de l'attendu {expected:.1f}s (speed={speed})",
                                })
                    except Exception as e:
                        warnings_.append({"kind": "mp4_probe_failed", "details": str(e)})

                # 4. UPLOAD pack + chapters
                upload_md = ROOT / "projects" / project / "output" / episode / f"UPLOAD_{episode}.md"
                if not upload_md.exists():
                    blockers.append({
                        "kind": "upload_pack_missing",
                        "severity": "error",
                        "summary": f"UPLOAD_{episode}.md manquant",
                    })
                else:
                    content = upload_md.read_text()
                    if "⏱ Chapitres" not in content:
                        warnings_.append({
                            "kind": "no_chapters",
                            "summary": "Bloc 'Chapitres' absent de UPLOAD pack",
                        })

                ready = not blockers
                om_path = ROOT / "projects" / project / "output" / "output_manifest.json"
                om = json.loads(om_path.read_text()) if om_path.exists() else {"project": project, "episodes": {}}
                om.setdefault("episodes", {}).setdefault(episode, {})
                om["episodes"][episode]["ready_to_upload"] = ready
                om["episodes"][episode]["last_finalize_check"] = datetime.now().isoformat(timespec="seconds")
                om["episodes"][episode]["finalize_blockers"] = [b["kind"] for b in blockers]
                om["episodes"][episode]["finalize_warnings"] = [w["kind"] for w in warnings_]
                om_path.parent.mkdir(parents=True, exist_ok=True)
                om_path.write_text(json.dumps(om, indent=2, ensure_ascii=False))

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "ok": ready,
                    "ready_to_upload": ready,
                    "blockers": blockers,
                    "warnings": warnings_,
                }, ensure_ascii=False).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
        elif parsed.path == "/api/genai_request":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project"); episode = _safe_id(data["episode"], field="episode")
                shot = int(data["shot"])
                # Auto-generate a Flux/Klein prompt tailored to this shot
                # using the shot text + section + episode topic.
                script = json.loads((ROOT / "projects" / project / "scripts" / f"script_{episode}.json").read_text())
                shot_data = None
                for s in script.get("shots", []):
                    if (s.get("id") or s.get("shot_id")) == shot:
                        shot_data = s
                        break
                if not shot_data:
                    raise ValueError(f"shot {shot} not found in script")

                from shared.stock.query_gen import expand_query_fr_to_en
                topic = episode.split("_", 1)[-1] if "_" in episode else ""
                expanded = expand_query_fr_to_en(
                    shot_data.get("text", ""),
                    section=shot_data.get("section", ""),
                    topic=topic,
                )
                concepts = expanded.get("matched_concepts", [])[:6]
                base = ", ".join(concepts) if concepts else "abstract concept"
                scene_body = f"{base}, related to: {shot_data.get('text', '')[:120]}"

                # T-16 audit 2026-05-19 : utilise le canonical `build_prompt()`
                # de petitmalin_auto au lieu de réécrire un Klein prompt en
                # parallèle (drift cross-stack). Le canon JSON est la source
                # de vérité — édits sur klein_canon.json propagent ici aussi.
                try:
                    import sys as _sys
                    _AUTO_ROOT = Path("/media/adam/ssd1to/petitmalin_auto")
                    if str(_AUTO_ROOT) not in _sys.path:
                        _sys.path.insert(0, str(_AUTO_ROOT))
                    from pipeline.klein_prompt_template import build_prompt as _kpt_build, load_canon as _kpt_load
                    canon = _kpt_load(_AUTO_ROOT / "tools")
                    generated_prompt = _kpt_build(scene_body, canon=canon)
                except Exception as _e:
                    # Hard fallback : minimal local prompt (legacy behaviour)
                    generated_prompt = (
                        f"Klein pictogram doodle, single subject, flat outline, "
                        f"orange/white palette, no text. Subject : {base}. "
                        f"(canon import failed : {_e})"
                    )

                user_prompt = data.get("prompt", "").strip()
                # Dry-run : __preview_only__ returns the generated prompt without queueing
                if user_prompt == "__preview_only__":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"ok": True, "generated_prompt": generated_prompt}).encode())
                    return

                queue_path = ROOT / "projects" / project / "segments" / episode / "_genai_queue.json"
                queue_path.parent.mkdir(parents=True, exist_ok=True)
                queue = []
                if queue_path.exists():
                    try: queue = json.loads(queue_path.read_text())
                    except: queue = []
                queue.append({
                    "shot": shot,
                    "shot_text": shot_data.get("text", ""),
                    "section": shot_data.get("section", ""),
                    "auto_generated_prompt": generated_prompt,
                    "user_override_prompt": user_prompt or None,
                    "expanded_concepts": concepts,
                    "requested_at": datetime.now().isoformat(timespec="seconds"),
                    "status": "pending",
                })
                queue_path.write_text(json.dumps(queue, indent=2, ensure_ascii=False))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True, "queued": len(queue), "generated_prompt": generated_prompt}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
        elif parsed.path == "/api/stock_select":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                shot = int(data["shot"])
                channel = data["channel"]  # I | S | P (or legacy channel A-F when legacy_path used)
                raw_asset_id = data.get("asset_id")
                legacy_path = data.get("legacy_path")  # for A-F legacy Klein/Flux PNGs

                source = slug = license_id = None
                local_path = None
                asset_id: int | None = None

                if legacy_path:
                    # Legacy selection : asset_id is synthetic, save the path.
                    # Channel resolved from filename pattern :
                    #   shot_NN_flux_<A-F>[_vN].png → A-F (Klein/Flux GenAI)
                    #   shot_NN_word_<slug>.png    → W   (user-generated word-image)
                    # Without W handling, the verdict was previously written
                    # under channel "?" → tracking lost it → next nav-back
                    # to the shot showed no SELECTED marker (shot 57 v02 incident).
                    local_path = str(legacy_path).lstrip("/")
                    import re as _re
                    fname = Path(local_path).name
                    m_flux = _re.match(r"shot_\d+_flux_([A-F])(?:_v\d+)?\.png$", fname)
                    m_word = _re.match(r"shot_\d+_word_.+\.png$", fname)
                    if m_flux:
                        leg_channel = m_flux.group(1)
                    elif m_word:
                        leg_channel = "W"
                    else:
                        leg_channel = "?"
                    channel = leg_channel  # override to A/B/C/D/E/F or W
                    source = f"legacy-{leg_channel}"
                    slug = Path(local_path).stem
                    license_id = "internal"
                else:
                    asset_id = int(raw_asset_id)
                    from shared.stock.catalog import db as _stock_db
                    with _stock_db() as conn:
                        row = conn.execute(
                            "SELECT source, slug, local_path, license FROM assets WHERE id = ?",
                            (asset_id,),
                        ).fetchone()
                        if not row:
                            raise ValueError(f"asset {asset_id} not in catalog")
                        conn.execute(
                            "UPDATE assets SET used_count = used_count + 1, last_used_at = ? WHERE id = ?",
                            (datetime.now().isoformat(timespec="seconds"), asset_id),
                        )
                    source, slug, local_path, license_id = row["source"], row["slug"], row["local_path"], row["license"]
                    # /studio sends channel="S" for all stock picks (legacy
                    # naming); remap to the proper /storyboard channel
                    # (G/H/I) based on the asset's source so the legacy
                    # viewer can show the green border on the right cell.
                    mapped_ch = _STOCK_CHANNEL_OF_SOURCE.get(source)
                    if mapped_ch:
                        channel = mapped_ch

                from shared.tracking import get_line_data, load_tracking, save_tracking, update_verdict

                tracking = load_tracking(project)
                line_idx = shot - 1
                update_verdict(tracking, episode, line_idx, channel, "approved", "image")
                line_data = get_line_data(tracking, episode, line_idx)
                vkey = f"verdict_{channel}_image"
                line_data["selected_image"] = channel
                line_data["selected_image_file"] = local_path
                line_data["selected_image_source"] = source
                line_data[f"{vkey}_file"] = local_path
                line_data[f"{vkey}_source"] = source
                if asset_id is not None:
                    line_data[f"{vkey}_asset_id"] = asset_id
                line_data[f"{vkey}_license"] = license_id
                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({
                    "ok": True,
                    "source": source,
                    "slug": slug,
                    "local_path": local_path,
                    "channel": channel,
                }).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
        elif parsed.path == "/api/stock_unselect":
            try:
                data = json.loads(body)
                project = _safe_id(data["project"], field="project")
                episode = _safe_id(data["episode"], field="episode")
                shot = int(data["shot"])
                from shared.tracking import get_line_data, load_tracking, save_tracking
                tracking = load_tracking(project)
                line = get_line_data(tracking, episode, shot - 1)
                # Wipe selection-related fields; verdicts on individual channels
                # stay untouched (user can re-confirm without re-validating each).
                for key in ("selected_image", "selected_image_file",
                            "selected_image_source", "selected_image_asset_id",
                            "selected_image_license"):
                    line.pop(key, None)
                save_tracking(project, tracking)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True}).encode())
            except Exception as e:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())
        elif parsed.path == "/api/calibrate_preview":
            self._handle_calibrate_preview(body)
        elif parsed.path == "/api/calibrate_save":
            self._handle_calibrate_save(body)
        elif parsed.path == "/api/save_text_display":
            self._handle_save_text_display(body)
        elif parsed.path == "/api/pending_fixes":
            try:
                data = json.loads(body)
                project = _safe_id(data.get("project", ""), field="project") if data.get("project") else ""
                episode = _safe_id(data.get("episode", ""), field="episode") if data.get("episode") else ""

                from shared.tracking import get_pending_fixes, load_tracking

                tracking = load_tracking(project)
                fixes = get_pending_fixes(tracking, episode)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"fixes": fixes}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def _handle_preview_render(self, params):
        """Render a STATIC scene PNG preview of the settled state (post-fade-in).

        User wants a fast still-frame, not an MP4. Picks the frame just after
        the enter animation completes (~enter_duration_s + 0.1) and renders ONE
        frame via shared.scene_renderer._render_frame.
        Returns {ok, preview_url} pointing to PNG under workspace/.cache/preview/.
        """
        try:
            project = params.get("project", [""])[0]
            episode = params.get("episode", [""])[0]
            shot_id = int(params.get("shot", ["0"])[0])
            legacy_path_raw = params.get("legacy_path", [""])[0]
            asset_id_raw = params.get("asset_id", [""])[0]

            if not project or not episode or not shot_id:
                raise ValueError("missing project/episode/shot")

            if legacy_path_raw:
                # Legacy Klein/Flux PNG path (already raster on disk)
                local_path = legacy_path_raw.lstrip("/")
                asset_path = ROOT / local_path
                if not asset_path.exists():
                    raise ValueError(f"legacy path not found: {local_path}")
                file_format = "png"
                asset_id = abs(hash(local_path)) % (10**8)  # cache key
            else:
                asset_id = int(asset_id_raw or 0)
                if not asset_id:
                    raise ValueError("missing asset_id or legacy_path")
                from shared.stock.catalog import db as _stock_db
                with _stock_db() as conn:
                    row = conn.execute(
                        "SELECT local_path, file_format FROM assets WHERE id = ?", (asset_id,)
                    ).fetchone()
                    if not row:
                        raise ValueError(f"asset {asset_id} not found")
                    asset_path = ROOT / row["local_path"]
                    file_format = row["file_format"]

            # Load shot text + section from script
            script = json.loads((ROOT / "projects" / project / "scripts" / f"script_{episode}.json").read_text())
            shot_data = None
            for s in script.get("shots", []):
                if (s.get("id") or s.get("shot_id")) == shot_id:
                    shot_data = s
                    break
            if not shot_data:
                raise ValueError(f"shot {shot_id} not in script")
            # Same subtitle normalisation as production (generate_scenes.py).
            # The viewer preview was previously showing trailing periods even
            # though the rendered MP4 strips them — the preview misled the
            # user into thinking the render was wrong.
            #
            # `override_text_display` (optional query param) : when the user is
            # editing highlights in the /studio Select tab, the JS sends the
            # in-progress markdown here so the preview reflects the unsaved
            # change. If absent, falls back to script's text_display, then text.
            from shared.subtitle_normalize import clean_subtitle
            override_td = params.get("override_text_display", [None])[0]
            if override_td is not None:
                effective_td = override_td
            else:
                effective_td = shot_data.get("text_display") or shot_data.get("text", "")
            shot_text = clean_subtitle(
                effective_td or shot_data.get("text", "")
            )

            # Resolve voice + shot timings
            from viewer.pages.studio import _selected_voice, _voice_timings  # type: ignore
            voice = _selected_voice(project, episode)
            timings = _voice_timings(project, episode, voice)
            shot_start = shot_end = None
            for tsh in timings.get("shots", []):
                if tsh.get("id") == shot_id:
                    shot_start = tsh.get("start", 0.0)
                    shot_end = tsh.get("end", 1.0)
                    break
            if shot_start is None:
                shot_start, shot_end = 0.0, 3.0
            duration = max(0.5, shot_end - shot_start)

            cache_dir = ROOT / "workspace" / ".cache" / "preview"
            cache_dir.mkdir(parents=True, exist_ok=True)
            png_input = cache_dir / f"asset_{asset_id}.png"
            # Cache key components :
            #   • `c<cal_mtime>`  — invalidates on /studio Calibrage change
            #   • `h<td_hash>`    — invalidates whenever the EFFECTIVE
            #                       text_display changes (override OR script).
            #                       Without this, the cached PNG from before a
            #                       highlight rewrite was served stale (shot 6
            #                       v02 incident 2026-05-12 nuit).
            # Use a stable hash (zlib.crc32) — Python's `hash()` is salted per
            # process, so cache keys would shift across viewer restarts and
            # produce churn instead of hits.
            import zlib as _zlib
            cal_path = PROJECTS_DIR / project / "calibration.json"
            cal_mtime = int(cal_path.stat().st_mtime) if cal_path.exists() else 0
            td_hash = _zlib.crc32((effective_td or "").encode("utf-8")) & 0xFFFFFF
            preview_png = cache_dir / f"scene_{project}_{episode}_s{shot_id}_a{asset_id}_c{cal_mtime}_h{td_hash}.png"

            # Fast path : if the preview PNG already exists with this cache
            # key, return it immediately. This makes Q/D nav essentially free
            # after the first visit. The cache invalidates automatically on
            # calibration change (mtime in filename) and when the underlying
            # SVG is replaced (mtime check below).
            if preview_png.exists() and preview_png.stat().st_size > 1000:
                # Check the source SVG/PNG hasn't been replaced since
                if preview_png.stat().st_mtime >= asset_path.stat().st_mtime:
                    preview_url = "/" + str(preview_png.relative_to(ROOT))
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    self.wfile.write(json.dumps({
                        "ok": True, "preview_url": preview_url,
                        "duration": duration, "settled_t": 0.5,
                        "asset_path": str(asset_path.relative_to(ROOT)),
                        "cached": True,
                    }).encode())
                    return

            # ── Word-image detection ──
            # If the asset is a word-image (shot_NN_word_<slug>.png), switch
            # to word-image render mode: full-canvas orange rect + huge white
            # word, NO subtitle overlay. The associated `.manifest.json`
            # holds the original cased word (e.g. "10 POMPES" vs slug "10_POMPES").
            #
            # WHY : word-images are user overrides of GenAI that fill the
            # entire 16:9 frame. Pasting them into the regular image slot
            # (with subtitle below) gives a tiny crop — defeats the purpose.
            # _render_frame already handles word-image mode automatically
            # when spec.word_image_text is non-empty.
            word_image_text = None
            asset_name = Path(asset_path).name
            word_match = re.match(r"^shot_\d+_word_(.+?)(?:_v\d+)?\.png$", asset_name)
            if word_match:
                # Try manifest first (preserves original case + spaces)
                manifest_path = asset_path.with_suffix(".manifest.json")
                if not manifest_path.exists():
                    manifest_path = asset_path.parent / (asset_path.stem + ".manifest.json")
                if manifest_path.exists():
                    try:
                        wm = json.loads(manifest_path.read_text(encoding="utf-8"))
                        word_image_text = wm.get("word") or wm.get("spec", {}).get("word_image_text")
                    except Exception:
                        pass
                # Fallback : derive from slug (e.g. "10_POMPES" → "10 POMPES")
                if not word_image_text:
                    word_image_text = word_match.group(1).replace("_", " ").upper()

            # Rasterize SVG → high-res PNG (or copy raster as-is). Skip
            # rasterization for word-images: their PNG is unused — the renderer
            # draws the orange rect from scratch.
            if not word_image_text:
                if file_format == "svg":
                    import cairosvg
                    cairosvg.svg2png(url=str(asset_path), write_to=str(png_input),
                                     output_width=1200, output_height=1200)
                else:
                    import shutil as _sh
                    _sh.copy2(asset_path, png_input)

            # Build SceneSpec, render the SETTLED frame (post-enter animation).
            # Apply the project's calibration so the Select-tab preview matches
            # what the final production scene will look like — same image-zone
            # size, same text padding, same highlight density. Without this,
            # the preview was a permanent 100% scale even when the user had
            # saved 130% in the Calibrage tab.
            from shared.scene_renderer import (
                SceneSpec, _build_timing_plan, _render_frame
            )
            from PIL import Image as _Image
            _cal = _load_calibration(project)
            _cal_kwargs = _spec_kwargs_from_calibration(_cal)
            # Word-image mode : drop subtitle (text=""), set word_image_text.
            # _render_frame branches on spec.word_image_text != "" to call
            # _render_word_image_frame (full-canvas accent + huge word).
            spec_text = "" if word_image_text else shot_text
            spec = SceneSpec(
                text=spec_text,
                image_path=str(png_input) if not word_image_text else "",
                layout="text_below",
                duration_s=duration,
                fps=30,
                bg_color=_cal.get("bg_color", "#FFFFFF"),
                text_color=_cal.get("text_color", "#222222"),
                accent_color=_cal.get("accent_color", "#FF6A00"),
                enter_transition="fade_slide_up",
                exit_transition="fade_slide_up",
                word_image_text=word_image_text,
                **_cal_kwargs,
            )
            plan = _build_timing_plan(spec)
            # Pick the frame at the midpoint between enter-end and exit-start
            # = scene fully settled, no animation
            enter_end = max(spec.image_enter_offset_s, spec.text_enter_offset_s) + spec.enter_duration_s
            exit_start = max(0.5, duration - spec.exit_duration_s - 0.1)
            settled_t = max(enter_end + 0.05, min(duration * 0.5, exit_start - 0.1))
            settled_frame_idx = int(settled_t * spec.fps)
            # Cache the source PIL image once so _render_frame doesn't re-open.
            # Word-image mode skips this entirely — the renderer paints from
            # scratch (orange rect + word), no source image consumed.
            if word_image_text:
                cached_image = None
            else:
                _src = _Image.open(str(png_input))
                cached_image = _src.convert("RGBA") if "A" in _src.mode or _src.mode == "P" else _src.convert("RGB")
            img = _render_frame(spec, settled_frame_idx, plan=plan, cached_image=cached_image)
            img.save(preview_png, "PNG", optimize=False)

            preview_url = "/" + str(preview_png.relative_to(ROOT))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(json.dumps({
                "ok": True,
                "preview_url": preview_url,
                "duration": duration,
                "settled_t": settled_t,
                "asset_path": str(asset_path.relative_to(ROOT)),
            }).encode())
        except Exception as e:
            import traceback as _tb
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e), "trace": _tb.format_exc()[-500:]}).encode())

    def _handle_calibrate_save(self, body):
        """POST /api/calibrate_save → write params to projects/<p>/calibration.json."""
        try:
            data = json.loads(body)
            project = _safe_id(data["project"], field="project")
            params = data.get("params") or {}
            target = ROOT / "projects" / project / "calibration.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(params, indent=2), encoding="utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "path": str(target.relative_to(ROOT))}).encode())
        except Exception as e:
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())

    def _handle_save_text_display(self, body):
        """POST /api/save_text_display → persist `text_display` markdown into
        the shot of the script JSON. This is THE source of truth for orange
        highlights: read by `generate_scenes.py` at production time and by
        `/api/preview_render` for live preview.

        Body : {project, episode, shot, text_display}
        Where text_display contains markdown `**word**` to highlight in orange.

        Writes back to projects/<project>/scripts/script_<episode>.json with a
        safe read-modify-write (no race because the viewer is the only writer).
        """
        try:
            data = json.loads(body)
            project = _safe_id(data["project"], field="project")
            episode = _safe_id(data["episode"], field="episode")
            shot_id = int(data["shot"])
            text_display = data.get("text_display", "") or ""

            script_path = ROOT / "projects" / project / "scripts" / f"script_{episode}.json"
            if not script_path.exists():
                raise FileNotFoundError(f"script not found: {script_path.relative_to(ROOT)}")

            script = json.loads(script_path.read_text(encoding="utf-8"))
            shots = script.get("shots", [])
            target = None
            for s in shots:
                if (s.get("id") or s.get("shot_id")) == shot_id:
                    target = s
                    break
            if target is None:
                raise ValueError(f"shot {shot_id} not in script")

            # Sanity: text_display without ** markers is still valid (=clears highlights).
            # Strip if equals plain text (so we don't store redundant copies).
            plain = target.get("text", "").strip()
            if text_display.strip() == plain:
                # No highlights: store empty so generate_scenes.py falls back to `text`
                target["text_display"] = ""
            else:
                target["text_display"] = text_display

            # Write with stable formatting (preserves 4-space indent like the rest of the file)
            script_path.write_text(
                json.dumps(script, ensure_ascii=False, indent=4),
                encoding="utf-8",
            )

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "ok": True,
                "shot": shot_id,
                "text_display": target["text_display"],
                "path": str(script_path.relative_to(ROOT)),
            }).encode())
        except Exception as e:
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode())

    def _handle_calibrate_preview(self, body):
        """POST /api/calibrate_preview → return PNG (image/png) of one settled frame.

        Accepts {project, params}. `params.shot_pick` is either "__pilot__"
        (renders a 1920×1080 black-bordered placeholder as the image layer)
        or "<episode>::<shot_id>" (uses real shot text + selected stock asset
        when available, otherwise a placeholder).
        """
        try:
            from PIL import Image as _Image, ImageDraw as _ImageDraw
            from shared.scene_renderer import (
                SceneSpec, _build_timing_plan, _render_frame
            )
            data = json.loads(body)
            project = _safe_id(data["project"], field="project")
            params = data.get("params") or {}
            shot_pick = params.get("shot_pick") or "__pilot__"

            cache_dir = ROOT / "workspace" / ".cache" / "preview"
            cache_dir.mkdir(parents=True, exist_ok=True)

            # ── Determine text + image source ──
            preview_text = ""
            image_pil: _Image.Image | None = None

            if shot_pick == "__pilot__":
                preview_text = "Texte de démonstration — **mot orange** pour vérifier le rendu."
                # Pilot image : 1200×1200 transparent + thick black outline rect
                pilot = _Image.new("RGBA", (1200, 1200), (0, 0, 0, 0))
                d = _ImageDraw.Draw(pilot)
                d.rectangle([(8, 8), (1191, 1191)], outline=(0, 0, 0, 255), width=8)
                # diagonal cross for visual cue
                d.line([(8, 8), (1191, 1191)], fill=(0, 0, 0, 80), width=3)
                d.line([(1191, 8), (8, 1191)], fill=(0, 0, 0, 80), width=3)
                image_pil = pilot
            else:
                try:
                    episode, sid_str = shot_pick.split("::", 1)
                    shot_id = int(sid_str)
                except Exception:
                    raise ValueError(f"bad shot_pick: {shot_pick}")
                script_p = ROOT / "projects" / project / "scripts" / f"script_{episode}.json"
                if not script_p.exists():
                    raise ValueError(f"script missing: {script_p}")
                script = json.loads(script_p.read_text())
                shot_data = next(
                    (s for s in script.get("shots", [])
                     if (s.get("id") or s.get("shot_id")) == shot_id), None
                )
                if not shot_data:
                    raise ValueError(f"shot {shot_id} not found")
                from shared.subtitle_normalize import clean_subtitle
                preview_text = clean_subtitle(
                    shot_data.get("text_display") or shot_data.get("text") or ""
                )

                # Resolve the image source for this shot, in priority order :
                #   1. `tracking.selected_image_file` (user-confirmed pick)
                #   2. top stock candidate (channel I or S) from
                #      `stock_matches.json` — gives a meaningful preview even
                #      when the shot hasn't been validated yet
                #   3. pilot frame (visual placeholder)
                candidate_paths: list[str] = []

                from shared.tracking import get_line_data, load_tracking
                tracking = load_tracking(project)
                line = get_line_data(tracking, episode, shot_id - 1)
                sel_file = line.get("selected_image_file")
                if sel_file:
                    candidate_paths.append(sel_file)

                # Look up top stock candidate from stock_matches.json
                stock_p = ROOT / "projects" / project / "segments" / episode / "stock_matches.json"
                if stock_p.exists():
                    try:
                        sm = json.loads(stock_p.read_text())
                        shot_match = sm.get("shots", {}).get(str(shot_id), {})
                        # Prefer S (illustrations) for cohabit layouts ; I as fallback
                        for ch in ("S", "I", "P"):
                            for c in (shot_match.get(ch) or [])[:3]:
                                lp = c.get("local_path")
                                if lp:
                                    candidate_paths.append(lp)
                    except Exception:
                        pass

                # Try each candidate path in order
                for lp in candidate_paths:
                    p = ROOT / lp
                    if not p.exists():
                        continue
                    try:
                        if p.suffix.lower() == ".svg":
                            import cairosvg
                            png_p = cache_dir / f"cal_src_{abs(hash(str(p))) % 10**8}.png"
                            cairosvg.svg2png(url=str(p), write_to=str(png_p),
                                             output_width=1200, output_height=1200)
                            image_pil = _Image.open(str(png_p))
                        else:
                            image_pil = _Image.open(str(p))
                        # Preserve alpha if present
                        if "A" in image_pil.mode or image_pil.mode == "P":
                            image_pil = image_pil.convert("RGBA")
                        break  # got a usable image
                    except Exception:
                        image_pil = None
                        continue

                if image_pil is None:
                    # Final fallback : pilot frame
                    pilot = _Image.new("RGBA", (1200, 1200), (0, 0, 0, 0))
                    d = _ImageDraw.Draw(pilot)
                    d.rectangle([(8, 8), (1191, 1191)], outline=(0, 0, 0, 255), width=8)
                    image_pil = pilot

            # Apply highlight_density override on text
            density = str(params.get("highlight_density", "auto"))
            if density == "none":
                preview_text = preview_text.replace("**", "")

            # Resolve layout — whitelist; unknown → text_below.
            layout = str(params.get("layout", "text_below"))
            if layout not in {
                "text_below", "image_below", "text_right", "text_left",
                "full_image", "text_overlay_bottom", "text_overlay_top"
            }:
                layout = "text_below"

            # Sanity-cast numeric params
            def _f(k, default):
                try:
                    return float(params.get(k, default))
                except Exception:
                    return default
            def _i(k, default):
                try:
                    return int(float(params.get(k, default)))
                except Exception:
                    return default

            spec = SceneSpec(
                text=preview_text,
                image_path=None,  # we pass cached_image directly
                layout=layout,
                duration_s=3.0,
                fps=30,
                bg_color=str(params.get("bg_color", "#FFFFFF")),
                text_color=str(params.get("text_color", "#0F0F0F")),
                accent_color=str(params.get("accent_color", "#FF6A00")),
                enter_transition="fade_slide_up",
                exit_transition="fade_slide_up",
                enter_duration_s=_f("enter_duration_s", 0.50),
                exit_duration_s=_f("exit_duration_s", 0.35),
                image_enter_offset_s=_f("image_enter_offset_s", 0.0),
                text_enter_offset_s=_f("text_enter_offset_s", 0.10),
                slide_distance_px=_i("slide_distance_px", 80),
                text_padding_px=_i("text_padding_px", 32),
                text_max_lines=_i("text_max_lines", 4),
            )

            # image_size_pct is passed directly to SceneSpec — the renderer
            # resizes the *image slot* in `_layout_slots()` (text slot then
            # shrinks/grows automatically to fill leftover space). No image
            # padding hack needed any more.
            scale_pct = _f("image_scale_pct", 100)
            spec.image_size_pct = max(60.0, min(150.0, float(scale_pct)))

            # Patch spec.image_path so _render_frame's existence-check passes
            # — we feed the actual data via cached_image so the path is unused
            # past that guard. Use a sentinel that exists.
            spec.image_path = str(ROOT / "shared" / "scene_renderer.py")

            plan = _build_timing_plan(spec)
            enter_end = max(spec.image_enter_offset_s, spec.text_enter_offset_s) + spec.enter_duration_s
            settled_t = enter_end + 0.10
            settled_frame_idx = int(settled_t * spec.fps)

            img = _render_frame(spec, settled_frame_idx, plan=plan, cached_image=image_pil)
            preview_png = cache_dir / f"calibrate_{project}.png"
            img.save(preview_png, "PNG", optimize=False)

            payload = preview_png.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
        except Exception as e:
            import traceback as _tb
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e),
                                          "trace": _tb.format_exc()[-500:]}).encode())

    def _send_html(self, html):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, format, *args):
        pass


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Storyboard viewer — multi-project")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    # ThreadingHTTPServer (Python 3.7+) handles each request on a worker
    # thread so scene-renders + thumb fetches + audio Range requests don't
    # queue serially. Without this, rapid Q/D nav stacks 5-10 preview
    # renders behind a single render → 5-15 s of perceived lag.
    server = ThreadingHTTPServer(("127.0.0.1", args.port), ViewerHandler)
    server.daemon_threads = True  # don't block on worker threads at shutdown
    print(f"Storyboard Viewer: http://localhost:{args.port}")
    print(
        f"Projects: {', '.join(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir() and (p / 'config.json').exists())}"
    )

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
        server.server_close()


if __name__ == "__main__":
    main()

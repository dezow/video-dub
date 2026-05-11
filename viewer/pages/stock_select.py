"""Viewer page : stock-library candidate selection — Coolors-style 4-quadrant layout.

Route ``/stock-select?project=…&episode=…&shot=…``

Layout : 2×2 grid of "tiles". Each tile shows one image candidate from one
source/library. Mousewheel on a tile = cycle through libraries (sources).
Click an image = select it as the shot verdict (channel "S") + advance.

Keyboard:
- 1 / 2 / 3 / 4 = quick-select tile 1-4 image
- J / K or ←/→ = prev/next shot
- L / ↑ = lock current tiles (no-op for now, future palette mode)
- S = skip
"""
from __future__ import annotations

import html
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def _read_matches(project: str, episode: str) -> dict:
    p = ROOT / "projects" / project / "segments" / episode / "stock_matches.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def _read_tracking_line(project: str, episode: str, shot_id: int) -> dict:
    p = ROOT / "projects" / project / "tracking.json"
    if not p.exists():
        return {}
    t = json.loads(p.read_text(encoding="utf-8"))
    return (
        t.get("episodes", {})
        .get(episode, {})
        .get("lines", {})
        .get(str(shot_id - 1), {})
    )


def _script_shot_count(project: str, episode: str) -> int:
    p = ROOT / "projects" / project / "scripts" / f"script_{episode}.json"
    if not p.exists():
        return 0
    try:
        return len(json.loads(p.read_text(encoding="utf-8")).get("shots", []))
    except Exception:
        return 0


def _list_episodes_with_matches(project: str) -> list[str]:
    seg_root = ROOT / "projects" / project / "segments"
    if not seg_root.exists():
        return []
    return sorted(
        ep_dir.name
        for ep_dir in seg_root.iterdir()
        if ep_dir.is_dir() and (ep_dir / "stock_matches.json").exists()
    )


def _bucket_by_source(shot_data: dict) -> dict[str, list[dict]]:
    """Combine all channels' candidates into a per-source dict, sorted by score."""
    by_src: dict[str, list[dict]] = defaultdict(list)
    seen: set = set()
    for ch in ("I", "S", "P"):
        for c in shot_data.get(ch, []):
            aid = c.get("id")
            if aid in seen:
                continue
            seen.add(aid)
            by_src[c.get("source", "?")].append(c)
    for src in by_src:
        by_src[src].sort(key=lambda c: -c.get("score", 0))
    return dict(by_src)


# Default source order for the 4 starting tiles (picked to maximize visual diversity)
_DEFAULT_TILE_SOURCES = ["lucide", "tabler", "undraw", "phosphor"]


_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: #0e0e10; color: #eee; overflow: hidden;
  display: flex; flex-direction: column; min-height: 100vh;
}

.topnav {
  background: #18181b; padding: 8px 16px;
  display: flex; gap: 12px; align-items: center;
  border-bottom: 1px solid #2a2a2a; flex-shrink: 0;
}
.topnav a { color: #aaa; text-decoration: none; font-size: 13px; padding: 4px 8px; border-radius: 4px; }
.topnav a:hover { background: #2a2a2a; color: #fff; }
.topnav .brand { font-weight: 700; color: #FF6A00; }
.topnav .sep { color: #444; }
.topnav .ep-tab.active { background: #FF6A00; color: #000; font-weight: 600; }

.shot-header {
  background: #18181b; padding: 12px 20px; border-bottom: 1px solid #2a2a2a;
  display: flex; gap: 16px; align-items: center; flex-shrink: 0;
}
.shot-position { font-size: 13px; color: #888; font-weight: 600; }
.shot-section {
  background: #FF6A00; color: #000;
  padding: 2px 8px; border-radius: 3px; font-size: 11px; font-weight: 700;
  text-transform: uppercase;
}
.shot-text { font-size: 16px; font-weight: 500; flex-grow: 1; }
.shot-query { font-size: 11px; color: #666; font-style: italic; }

.quad-grid {
  display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr;
  gap: 2px; padding: 2px; flex-grow: 1; background: #000; min-height: 0;
}
.tile {
  background: #fafafa; position: relative; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  overflow: hidden; transition: filter .12s; border: 3px solid transparent;
}
.tile:hover { filter: brightness(1.02); }
.tile.selected { border-color: #00d56a; }
.tile.locked { border-color: #FF6A00; }
.tile.empty {
  background: #1a1a1c; color: #666;
  font-size: 14px; cursor: not-allowed;
}
.tile-img {
  max-width: 70%; max-height: 70%;
  pointer-events: none; user-select: none;
}
.tile-header {
  position: absolute; top: 0; left: 0; right: 0;
  background: rgba(0,0,0,.78); color: #eee;
  padding: 6px 12px; display: flex; justify-content: space-between;
  font-size: 12px; font-weight: 600; align-items: center;
  pointer-events: none;
}
.tile-keylabel {
  position: absolute; top: 38px; left: 12px;
  background: rgba(255,106,0,.95); color: #000;
  width: 26px; height: 26px; border-radius: 4px;
  display: flex; align-items: center; justify-content: center;
  font-weight: 700; font-size: 14px; pointer-events: none;
}
.tile-meta {
  position: absolute; bottom: 0; left: 0; right: 0;
  background: rgba(0,0,0,.7); color: #fff;
  padding: 5px 12px; font-size: 11px; pointer-events: none;
  display: flex; justify-content: space-between;
}
.tile-meta .slug { font-weight: 600; }
.tile-source-label {
  color: #FF6A00; font-weight: 700; letter-spacing: 0.5px;
  text-transform: uppercase; font-size: 11px;
}

.nav-bar {
  background: #18181b; padding: 8px 20px;
  display: flex; gap: 14px; align-items: center; justify-content: space-between;
  border-top: 1px solid #2a2a2a; flex-shrink: 0; font-size: 13px;
}
.nav-bar button {
  background: #2a2a2a; color: #fff; border: 1px solid #444;
  padding: 6px 12px; border-radius: 4px; cursor: pointer; font-size: 13px;
}
.nav-bar button:hover { background: #FF6A00; color: #000; border-color: #FF6A00; }
.nav-bar kbd {
  background: #2a2a2a; color: #aaa; padding: 1px 5px; border-radius: 3px;
  font-size: 11px; font-family: monospace; margin: 0 1px;
}
.nav-bar .hint { color: #666; }

.toast {
  position: fixed; top: 80px; left: 50%; transform: translateX(-50%);
  background: #00d56a; color: #000; padding: 10px 18px;
  border-radius: 6px; font-weight: 600; opacity: 0; transition: opacity .25s;
  pointer-events: none; z-index: 1000;
}
.toast.show { opacity: 1; }
"""


def generate_stock_select_page(project: str, episode: str | None = None, shot: int | None = None, channel: str = "S") -> str:
    """Note: channel arg kept for API back-compat. All selections record as 'S'."""
    eps = _list_episodes_with_matches(project)
    if not eps:
        return _empty_state(project, "Aucun stock_matches.json. Lance scripts/stock/03_match_episode.py.")

    if not episode or episode not in eps:
        episode = eps[0]

    matches = _read_matches(project, episode)
    shots = matches.get("shots", {})
    total = _script_shot_count(project, episode) or len(shots)

    if not shots:
        return _empty_state(project, f"Pas de matches pour {episode}.")

    shot_ids_int = sorted(int(k) for k in shots.keys())
    if shot is None:
        shot = shot_ids_int[0]
    shot = max(shot_ids_int[0], min(shot, shot_ids_int[-1]))

    shot_data = shots.get(str(shot), {})
    by_src = _bucket_by_source(shot_data)
    sources_by_size = sorted(by_src.keys(), key=lambda s: -len(by_src[s]))

    # Build per-shot data for JS (only current shot to keep page light)
    js_shot_data = {
        "sources": sources_by_size,
        "by_source": {src: [_compact_candidate(c) for c in by_src[src]] for src in by_src},
    }

    # Selected asset from tracking (highlight if any tile shows it)
    tr = _read_tracking_line(project, episode, shot)
    selected_path = (tr.get("selected_image_file") or "").lstrip("/")

    # Episode tabs
    ep_tabs = "".join(
        f'<a class="ep-tab{" active" if ep == episode else ""}" '
        f'href="/stock-select?project={_esc(project)}&episode={_esc(ep)}">{_esc(ep)}</a>'
        for ep in eps
    )

    next_shot = shot + 1 if (shot + 1) in shot_ids_int else shot
    prev_shot = shot - 1 if (shot - 1) in shot_ids_int else shot

    # Pick defaults: any of _DEFAULT_TILE_SOURCES that have candidates, otherwise fallback to top-by-count
    default_tile_sources = []
    for src in _DEFAULT_TILE_SOURCES:
        if src in by_src and src not in default_tile_sources:
            default_tile_sources.append(src)
    for src in sources_by_size:
        if len(default_tile_sources) >= 4:
            break
        if src not in default_tile_sources:
            default_tile_sources.append(src)
    while len(default_tile_sources) < 4:
        default_tile_sources.append("")  # empty tile placeholder

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Stock Select — {_esc(project)} — {_esc(episode)} — shot {shot}</title>
<style>{_CSS}</style>
</head>
<body data-project="{_esc(project)}" data-episode="{_esc(episode)}" data-shot="{shot}">

<nav class="topnav">
  <span class="brand">▶ Stock Select</span>
  <a href="/">Index</a>
  <a href="/storyboard?project={_esc(project)}&script={_esc(episode)}">Storyboard</a>
  <a href="/stock-library">🗂️ Library</a>
  <span class="sep">·</span>
  {ep_tabs}
</nav>

<div class="shot-header">
  <span class="shot-position">Shot #{shot} / {total}</span>
  <span class="shot-section">{_esc(shot_data.get('section', ''))}</span>
  <span class="shot-text">{_esc(shot_data.get('text', ''))}</span>
  <span class="shot-query">→ {_esc(shot_data.get('query_en', ''))}</span>
</div>

<div class="quad-grid">
  <div class="tile" id="tile-0" data-tile-idx="0"></div>
  <div class="tile" id="tile-1" data-tile-idx="1"></div>
  <div class="tile" id="tile-2" data-tile-idx="2"></div>
  <div class="tile" id="tile-3" data-tile-idx="3"></div>
</div>

<div class="nav-bar">
  <div>
    <button onclick="navShot({prev_shot})"><kbd>J</kbd> ← Prev</button>
    <button onclick="navShot({next_shot})"><kbd>K</kbd> Next →</button>
    <button onclick="skipShot()"><kbd>S</kbd> Skip</button>
  </div>
  <span class="hint">
    🖱️ Wheel sur un carré = change la source · Click = sélectionne ·
    <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> <kbd>4</kbd> = quick-pick
  </span>
</div>

<div class="toast" id="toast"></div>

<script>
const project = document.body.dataset.project;
const episode = document.body.dataset.episode;
const shot = parseInt(document.body.dataset.shot);
const shotIds = {json.dumps(shot_ids_int)};
const data = {json.dumps(js_shot_data)};
const defaultSources = {json.dumps(default_tile_sources)};
const selectedPath = {json.dumps(selected_path)};

// Per-tile state: {{src: 'lucide', idx: 0}} — idx within data.by_source[src]
const state = defaultSources.map(src => ({{src, idx: 0}}));

function toast(msg, color) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.background = color || '#00d56a';
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 1300);
}}

function currentCandidate(tileIdx) {{
  const s = state[tileIdx];
  if (!s || !s.src) return null;
  const list = data.by_source[s.src] || [];
  return list[s.idx] || null;
}}

function renderTile(tileIdx) {{
  const el = document.getElementById('tile-' + tileIdx);
  if (!el) return;
  const s = state[tileIdx];
  const c = currentCandidate(tileIdx);
  el.classList.remove('selected', 'locked', 'empty');
  if (!c) {{
    el.classList.add('empty');
    el.innerHTML = `<div>Source "${{s ? s.src : '—'}}" : aucun candidat<br>🖱️ scroll pour cycler</div>`;
    return;
  }}
  const list = data.by_source[s.src] || [];
  const isSelected = c.lp === selectedPath;
  if (isSelected) el.classList.add('selected');
  el.innerHTML = `
    <div class="tile-header">
      <span class="tile-source-label">${{s.src}}</span>
      <span>${{s.idx + 1}} / ${{list.length}}</span>
    </div>
    <div class="tile-keylabel">${{tileIdx + 1}}</div>
    <img class="tile-img" src="/${{c.lp}}" alt="${{c.slug}}" loading="lazy">
    <div class="tile-meta">
      <span class="slug">${{c.slug}}</span>
      <span>✦${{c.score}}</span>
    </div>
  `;
}}

function renderAll() {{
  for (let i = 0; i < 4; i++) renderTile(i);
}}

function cycleSourceInTile(tileIdx, dir) {{
  // Cycle to next/prev source in data.sources, keep idx=0 in new source
  const allSrcs = data.sources;
  if (!allSrcs.length) return;
  let curSrc = state[tileIdx].src || allSrcs[0];
  let i = allSrcs.indexOf(curSrc);
  if (i < 0) i = 0;
  i = (i + dir + allSrcs.length) % allSrcs.length;
  state[tileIdx] = {{src: allSrcs[i], idx: 0}};
  renderTile(tileIdx);
}}

function cycleCandidateInTile(tileIdx, dir) {{
  const s = state[tileIdx];
  if (!s || !s.src) return;
  const list = data.by_source[s.src] || [];
  if (!list.length) return;
  s.idx = (s.idx + dir + list.length) % list.length;
  renderTile(tileIdx);
}}

function navShot(target) {{
  if (target === shot) return;
  window.location.href = `/stock-select?project=${{encodeURIComponent(project)}}` +
    `&episode=${{encodeURIComponent(episode)}}&shot=${{target}}`;
}}

function findNextShot() {{
  const idx = shotIds.indexOf(shot);
  if (idx >= 0 && idx + 1 < shotIds.length) return shotIds[idx + 1];
  return shot;
}}

async function selectTile(tileIdx) {{
  const c = currentCandidate(tileIdx);
  if (!c) {{ toast('Aucun candidat dans ce carré', '#f55'); return; }}
  try {{
    const resp = await fetch('/api/stock_select', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{
        project, episode, shot, channel: 'S', asset_id: c.id
      }})
    }});
    const j = await resp.json();
    if (j.ok) {{
      toast('✓ ' + c.source + ' · ' + c.slug);
      setTimeout(() => navShot(findNextShot()), 350);
    }} else {{
      toast('✗ ' + (j.error || 'erreur'), '#f55');
    }}
  }} catch (e) {{
    toast('✗ network', '#f55');
  }}
}}

function skipShot() {{ navShot(findNextShot()); }}

// Wire up tiles
for (let i = 0; i < 4; i++) {{
  const el = document.getElementById('tile-' + i);
  // Click image to select
  el.addEventListener('click', e => {{
    selectTile(i);
  }});
  // Wheel = cycle SOURCE (library) of this tile.
  // Shift+wheel = cycle CANDIDATE within current source.
  el.addEventListener('wheel', e => {{
    e.preventDefault();
    const dir = e.deltaY > 0 ? 1 : -1;
    if (e.shiftKey) {{
      cycleCandidateInTile(i, dir);
    }} else {{
      cycleSourceInTile(i, dir);
    }}
  }}, {{passive: false}});
}}

document.addEventListener('keydown', e => {{
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if (/^[1-4]$/.test(e.key)) {{
    selectTile(parseInt(e.key) - 1);
    return;
  }}
  if (e.key === 'j' || e.key === 'J' || e.key === 'ArrowLeft') {{
    navShot(shotIds[Math.max(0, shotIds.indexOf(shot) - 1)]);
    return;
  }}
  if (e.key === 'k' || e.key === 'K' || e.key === 'ArrowRight') {{
    navShot(shotIds[Math.min(shotIds.length - 1, shotIds.indexOf(shot) + 1)]);
    return;
  }}
  if (e.key === 's' || e.key === 'S') {{ skipShot(); return; }}
}});

renderAll();
</script>

</body>
</html>
"""


def _compact_candidate(c: dict) -> dict:
    """Reduce candidate dict to minimum fields for browser-side rendering."""
    return {
        "id": c.get("id"),
        "source": c.get("source"),
        "slug": c.get("slug"),
        "lp": c.get("local_path"),
        "score": c.get("score"),
    }


def _empty_state(project: str, msg: str) -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Stock Select</title>
<style>{_CSS}</style></head>
<body>
<nav class="topnav"><span class="brand">▶ Stock Select</span> <a href="/">Index</a></nav>
<div style="padding:60px;text-align:center;color:#666;">{_esc(msg)}<br><br>Project: {_esc(project)}</div>
</body></html>"""

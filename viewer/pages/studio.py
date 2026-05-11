"""Microlearning Studio — new project-focused viewer.

Three-step flow:
  /studio?project=&episode=&tab=script   (1. write script + DA + shots)
  /studio?project=&episode=&tab=audio    (2. voice refs + per-shot audio)
  /studio?project=&episode=&tab=select   (3. coolors-style image selection)

The Select tab is the centerpiece: 4 quadrants of candidates per shot,
mousewheel cycles source/library, click = preview, Z = confirm + advance,
Q/D = nav shots, audio auto-plays per shot.

The old /storyboard (legacy) remains accessible for previews, list-cards,
final outputs, and cross-project tools.
"""
from __future__ import annotations

import html
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def _read_json(p: Path) -> dict:
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_matches(project: str, episode: str) -> dict:
    return _read_json(ROOT / "projects" / project / "segments" / episode / "stock_matches.json")


def _read_tracking_line(project: str, episode: str, shot_id: int) -> dict:
    t = _read_json(ROOT / "projects" / project / "tracking.json")
    return (
        t.get("episodes", {})
        .get(episode, {})
        .get("lines", {})
        .get(str(shot_id - 1), {})
    )


def _read_script(project: str, episode: str) -> dict:
    return _read_json(ROOT / "projects" / project / "scripts" / f"script_{episode}.json")


def _list_episodes_with_matches(project: str) -> list[str]:
    seg_root = ROOT / "projects" / project / "segments"
    if not seg_root.exists():
        return []
    return sorted(
        d.name for d in seg_root.iterdir()
        if d.is_dir() and (d / "stock_matches.json").exists()
    )


def _selected_voice(project: str, episode: str) -> str:
    """Read output_manifest selected_voice if available, else default to first voice_timings_*.json."""
    om = _read_json(ROOT / "projects" / project / "output" / "output_manifest.json")
    sel = om.get("episodes", {}).get(episode, {}).get("selected_voice")
    if sel:
        return sel
    seg = ROOT / "projects" / project / "segments" / episode
    for f in seg.glob("voice_timings_*.json"):
        return f.stem.replace("voice_timings_", "")
    return "youtube500"


def _voice_timings(project: str, episode: str, voice: str) -> dict:
    return _read_json(ROOT / "projects" / project / "segments" / episode / f"voice_timings_{voice}.json")


def _bucket_by_source(shot_data: dict) -> dict[str, list[dict]]:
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


_DEFAULT_TILE_SOURCES = ["lucide", "tabler", "undraw", "phosphor"]


# ────────────────────────────── CSS (shared by 3 tabs) ──────────────────────────────
_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body { height: 100%; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: #0e0e10; color: #eee;
  display: flex; flex-direction: column; min-height: 100vh; overflow: hidden;
}

.topbar {
  background: #18181b; padding: 8px 16px; flex-shrink: 0;
  display: flex; gap: 14px; align-items: center;
  border-bottom: 1px solid #2a2a2a; font-size: 13px;
}
.topbar a { color: #aaa; text-decoration: none; padding: 4px 8px; border-radius: 4px; }
.topbar a:hover { background: #2a2a2a; color: #fff; }
.topbar .brand { font-weight: 700; color: #FF6A00; font-size: 14px; }
.topbar .ep-tab.active { background: #FF6A00; color: #000; font-weight: 600; }
.topbar .sep { color: #444; }

.tabs {
  background: #1a1a1c; padding: 6px 16px; flex-shrink: 0;
  display: flex; gap: 6px; border-bottom: 1px solid #2a2a2a;
}
.tab {
  background: #18181b; color: #aaa; padding: 8px 16px; border-radius: 4px 4px 0 0;
  font-size: 13px; font-weight: 600; text-decoration: none;
  border: 1px solid transparent;
}
.tab:hover { color: #fff; background: #2a2a2a; }
.tab.active { background: #FF6A00; color: #000; border-color: #FF6A00; }
.tab-num { background: rgba(0,0,0,.2); padding: 1px 6px; border-radius: 2px; margin-right: 6px; }

.toast {
  position: fixed; top: 110px; left: 50%; transform: translateX(-50%);
  background: #00d56a; color: #000; padding: 10px 18px;
  border-radius: 6px; font-weight: 600; opacity: 0; transition: opacity .25s;
  pointer-events: none; z-index: 1000;
}
.toast.show { opacity: 1; }
"""


def _topbar_html(project: str, episode: str, eps: list[str]) -> str:
    ep_tabs = "".join(
        f'<a class="ep-tab{" active" if e == episode else ""}" '
        f'href="/studio?project={_esc(project)}&episode={_esc(e)}">{_esc(e)}</a>'
        for e in eps
    )
    return f"""
<nav class="topbar">
  <span class="brand">▶ Studio · microlearning</span>
  <a href="/">Index</a>
  <a href="/storyboard?project={_esc(project)}&script={_esc(episode)}">Legacy viewer</a>
  <a href="/stock-library">🗂️ Library</a>
  <span class="sep">·</span>
  {ep_tabs}
</nav>
"""


def _tabs_html(project: str, episode: str, active: str) -> str:
    tabs = [
        ("script", "1", "📝 Script"),
        ("audio", "2", "🎙️ Audio"),
        ("select", "3", "🎨 Image Select"),
    ]
    return f"""
<div class="tabs">
  {"".join(
    f'<a class="tab{" active" if t == active else ""}" '
    f'href="/studio?project={_esc(project)}&episode={_esc(episode)}&tab={t}">'
    f'<span class="tab-num">{n}</span>{_esc(label)}</a>'
    for t, n, label in tabs
  )}
</div>
"""


# ────────────────────────────── TAB: script ──────────────────────────────
_SCRIPT_CSS = """
.script-body { padding: 16px 24px; overflow-y: auto; flex-grow: 1; }
.script-grid { display: grid; grid-template-columns: 60px 100px 1fr 100px; gap: 6px 12px; }
.script-grid .row { display: contents; }
.script-grid .row > div {
  padding: 6px 10px; border-bottom: 1px solid #2a2a2a; font-size: 13px;
}
.script-grid .row:hover > div { background: #1f1f22; }
.script-grid .sid { color: #888; font-weight: 600; font-family: monospace; }
.script-grid .section {
  background: #2a2a2a; color: #ccc; padding: 2px 8px; border-radius: 3px;
  font-size: 10px; font-weight: 700; text-transform: uppercase;
  display: inline-block; align-self: center;
}
.script-grid .section.hook { background: #FF6A00; color: #000; }
.script-grid .section.cta { background: #00d56a; color: #000; }
.script-grid .text strong { color: #FF6A00; }
.script-grid .duration { color: #999; font-size: 12px; text-align: right; }
.script-stats {
  background: #1a1a1c; padding: 10px 24px; display: flex; gap: 20px;
  border-bottom: 1px solid #2a2a2a; font-size: 13px;
}
.script-stats .stat strong { color: #FF6A00; }
"""


def _render_text_with_highlights(text: str) -> str:
    """Render markdown **mot** as orange <strong>."""
    import re
    def repl(m):
        return f"<strong>{_esc(m.group(1))}</strong>"
    return re.sub(r"\*\*([^*]+)\*\*", repl, _esc(text))


def _generate_script_tab(project: str, episode: str, eps: list[str]) -> str:
    script = _read_script(project, episode)
    shots = script.get("shots", [])
    total = len(shots)
    hl_count = sum(1 for s in shots if "**" in (s.get("text_display") or ""))

    rows = []
    for s in shots:
        sid = s.get("id") or s.get("shot_id", 0)
        text = s.get("text_display") or s.get("text", "")
        section = (s.get("section") or "").strip()
        duration = s.get("duration_est") or "—"
        sec_class = section.split("_")[0] if section else ""
        rows.append(f"""
<div class="row">
  <div class="sid">#{sid:03d}</div>
  <div><span class="section {sec_class}">{_esc(section)}</span></div>
  <div class="text">{_render_text_with_highlights(text)}</div>
  <div class="duration">{_esc(str(duration))}</div>
</div>""")

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "script")}
<div class="script-stats">
  <span class="stat"><strong>{total}</strong> shots</span>
  <span class="stat"><strong>{hl_count}</strong> highlights orange</span>
  <span class="stat">Cible : <strong>30-40%</strong> shots avec élément orange combiné (HL + W + list-cards)</span>
</div>
<div class="script-body">
  <p style="color:#888;font-size:13px;margin-bottom:16px;">
    Édition inline à venir. Pour le moment, modifie le JSON directement :
    <code style="background:#222;padding:2px 6px;border-radius:3px;">projects/microlearning_youtube/scripts/script_{_esc(episode)}.json</code>
  </p>
  <div class="script-grid">{"".join(rows)}</div>
</div>
"""


# ────────────────────────────── TAB: audio ──────────────────────────────
_AUDIO_CSS = """
.audio-body { padding: 16px 24px; overflow-y: auto; flex-grow: 1; }
.audio-controls {
  background: #1a1a1c; padding: 14px 24px; display: flex; gap: 16px; align-items: center;
  border-bottom: 1px solid #2a2a2a;
}
.audio-controls audio { width: 100%; max-width: 600px; }
.audio-info { font-size: 13px; color: #ccc; }
.audio-info strong { color: #FF6A00; }
.audio-shots {
  display: grid; grid-template-columns: 60px 100px 1fr 80px 90px; gap: 6px 12px;
  font-size: 13px;
}
.audio-shots .row { display: contents; cursor: pointer; }
.audio-shots .row > div { padding: 6px 10px; border-bottom: 1px solid #2a2a2a; }
.audio-shots .row:hover > div { background: #1f1f22; }
.audio-shots .play-btn {
  background: #2a2a2a; border: 1px solid #444; color: #fff;
  padding: 3px 10px; border-radius: 3px; cursor: pointer; font-size: 12px;
}
.audio-shots .play-btn:hover { background: #FF6A00; color: #000; }
"""


def _generate_audio_tab(project: str, episode: str, eps: list[str]) -> str:
    voice = _selected_voice(project, episode)
    timings = _voice_timings(project, episode, voice)
    shots = timings.get("shots", [])
    total_dur = timings.get("total_duration", 0)
    full_voice_path = f"projects/{project}/segments/{episode}/full_voice_{voice}.wav"

    rows = []
    for s in shots:
        sid = s.get("id")
        st = s.get("start", 0)
        en = s.get("end", 0)
        text = s.get("text", "")
        rows.append(f"""
<div class="row" onclick="playRange({st}, {en})">
  <div>#{sid:03d}</div>
  <div>{st:.2f}s</div>
  <div>{_esc(text)}</div>
  <div>{en - st:.2f}s</div>
  <div><button class="play-btn">▶ {st:.1f}-{en:.1f}</button></div>
</div>""")

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "audio")}
<div class="audio-controls">
  <audio id="audio" controls src="/{full_voice_path}"></audio>
  <span class="audio-info">
    Voice : <strong>{_esc(voice)}</strong> · {total_dur:.1f}s total · {len(shots)} shots
  </span>
</div>
<div class="audio-body">
  <p style="color:#888;font-size:13px;margin-bottom:14px;">
    Click sur un shot pour jouer la plage [start, end] uniquement.
  </p>
  <div class="audio-shots">{"".join(rows)}</div>
</div>
<script>
const audio = document.getElementById('audio');
let _stopAt = null;
function playRange(start, end) {{
  if (!audio) return;
  audio.currentTime = start;
  _stopAt = end;
  audio.play();
}}
audio.addEventListener('timeupdate', () => {{
  if (_stopAt !== null && audio.currentTime >= _stopAt) {{
    audio.pause();
    _stopAt = null;
  }}
}});
</script>
"""


# ────────────────────────────── TAB: select (4-quadrants + audio + preview) ──────────────────────────────
_SELECT_CSS = """
.shot-bar {
  background: #18181b; padding: 10px 20px; border-bottom: 1px solid #2a2a2a;
  display: flex; gap: 14px; align-items: center; flex-wrap: wrap; flex-shrink: 0;
}
.shot-pos { font-size: 13px; color: #888; font-weight: 600; }
.shot-section {
  background: #FF6A00; color: #000; padding: 2px 8px; border-radius: 3px;
  font-size: 11px; font-weight: 700; text-transform: uppercase;
}
.shot-text { font-size: 16px; font-weight: 500; flex-grow: 1; min-width: 200px; }
.shot-query { font-size: 11px; color: #666; font-style: italic; }
.shot-audio { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #aaa; }
.shot-audio audio { width: 240px; height: 28px; }

.main-area {
  flex-grow: 1; display: grid; grid-template-columns: 1fr 380px;
  min-height: 0; overflow: hidden;
}
.quad-grid {
  display: grid; grid-template-columns: 1fr 1fr; grid-template-rows: 1fr 1fr;
  gap: 2px; background: #000; padding: 2px; overflow: hidden;
}
.tile {
  background: #fafafa; position: relative; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  overflow: hidden; border: 3px solid transparent;
  transition: filter .12s;
}
.tile:hover { filter: brightness(1.04); }
.tile.selected { border-color: #00d56a; }
.tile.previewed { border-color: #FF6A00; }
.tile.empty { background: #1a1a1c; color: #666; font-size: 13px; cursor: not-allowed; padding: 16px; text-align: center; }
.tile-img { max-width: 70%; max-height: 70%; pointer-events: none; user-select: none; }
.tile-header {
  position: absolute; top: 0; left: 0; right: 0;
  background: rgba(0,0,0,.78); color: #eee;
  padding: 5px 10px; display: flex; justify-content: space-between;
  font-size: 11px; font-weight: 600; pointer-events: none;
}
.tile-pos { font-size: 11px; color: #ddd; font-weight: 600; }
.tile-meta {
  position: absolute; bottom: 0; left: 0; right: 0;
  background: rgba(0,0,0,.7); color: #fff;
  padding: 4px 10px; font-size: 11px; pointer-events: none;
  display: flex; justify-content: space-between;
}
.tile-source-label {
  color: #FF6A00; font-weight: 700; letter-spacing: .3px;
  text-transform: none; font-size: 13px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  max-width: 75%;
}

.side-panel {
  background: #15151a; border-left: 1px solid #2a2a2a;
  display: flex; flex-direction: column; min-height: 0;
}
.side-section {
  padding: 14px 16px; border-bottom: 1px solid #2a2a2a;
}
.side-section h3 {
  font-size: 12px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; margin-bottom: 8px; letter-spacing: .5px;
}
.side-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.side-actions button {
  background: #2a2a2a; color: #fff; border: 1px solid #444;
  padding: 8px 12px; border-radius: 4px; cursor: pointer; font-size: 12px;
  font-weight: 600; flex: 1; min-width: 120px;
}
.side-actions button:hover { background: #FF6A00; color: #000; border-color: #FF6A00; }
.preview-stage {
  flex-grow: 1; background: #fff; display: flex; flex-direction: column;
  min-height: 200px; position: relative;
}
.preview-empty { color: #999; padding: 40px; text-align: center; flex-grow: 1; display: flex; align-items: center; justify-content: center; font-size: 13px; }
.preview-stage img { max-width: 100%; max-height: 100%; object-fit: contain; }
.preview-overlay-text {
  position: absolute; bottom: 0; left: 0; right: 0;
  background: rgba(255,255,255,.95); color: #000;
  padding: 12px 18px; font-size: 15px; font-weight: 500;
}
.preview-overlay-text strong { color: #FF6A00; }
.preview-caption {
  padding: 8px 12px; background: #1f1f22; color: #aaa; font-size: 11px;
  display: flex; justify-content: space-between;
}

.modal-bg {
  position: fixed; inset: 0; background: rgba(0,0,0,.7);
  display: none; align-items: center; justify-content: center; z-index: 999;
}
.modal-bg.show { display: flex; }
.modal {
  background: #1a1a1c; border: 1px solid #FF6A00; border-radius: 8px;
  padding: 24px; width: 480px; max-width: 90vw;
}
.modal h3 { margin-bottom: 12px; color: #FF6A00; }
.modal label { display: block; margin-bottom: 6px; font-size: 12px; color: #aaa; }
.modal input, .modal textarea {
  width: 100%; padding: 10px; background: #0e0e10; color: #fff;
  border: 1px solid #444; border-radius: 4px; font-size: 14px; margin-bottom: 12px;
}
.modal textarea { min-height: 80px; resize: vertical; }
.modal .actions { display: flex; gap: 10px; justify-content: flex-end; }
.modal .actions button {
  background: #2a2a2a; color: #fff; border: 1px solid #444;
  padding: 8px 14px; border-radius: 4px; cursor: pointer; font-size: 13px;
}
.modal .actions .ok { background: #FF6A00; color: #000; border-color: #FF6A00; }

.bottom-bar {
  background: #18181b; padding: 8px 20px; border-top: 1px solid #2a2a2a;
  flex-shrink: 0; display: flex; gap: 14px; align-items: center; justify-content: space-between;
  font-size: 12px; color: #aaa;
}
.bottom-bar kbd {
  background: #2a2a2a; color: #fff; padding: 2px 6px; border-radius: 3px;
  font-size: 11px; font-family: monospace; margin: 0 1px; border: 1px solid #444;
}
"""


def _compact_candidate(c: dict) -> dict:
    return {
        "id": c.get("id"),
        "source": c.get("source"),
        "slug": c.get("slug"),
        "lp": c.get("local_path"),
        "score": c.get("score"),
    }


def _generate_select_tab(project: str, episode: str, eps: list[str], shot: int | None = None) -> str:
    matches = _read_matches(project, episode)
    shots_data = matches.get("shots", {})
    if not shots_data:
        return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#666;'>Pas de stock_matches.json pour {_esc(episode)}.<br>Lance <code>scripts/stock/03_match_episode.py --episode {_esc(episode)}</code></div>"

    shot_ids_int = sorted(int(k) for k in shots_data.keys())
    if shot is None:
        shot = shot_ids_int[0]
    shot = max(shot_ids_int[0], min(shot, shot_ids_int[-1]))

    sd = shots_data.get(str(shot), {})
    # Merge all candidates from all channels, dedupe, sort by score desc.
    seen: set = set()
    merged: list[dict] = []
    for ch in ("I", "S", "P"):
        for c in sd.get(ch, []):
            aid = c.get("id")
            if aid in seen:
                continue
            seen.add(aid)
            merged.append(c)
    merged.sort(key=lambda c: -c.get("score", 0))
    js_shot_data = {
        "candidates": [_compact_candidate(c) for c in merged],
    }
    # also keep by_source for stats sidebar
    by_src = _bucket_by_source(sd)

    tr = _read_tracking_line(project, episode, shot)
    selected_path = (tr.get("selected_image_file") or "").lstrip("/")

    # Total candidates + per-source breakdown for the sidebar
    n_total = len(merged)
    src_breakdown = sorted(((src, len(by_src[src])) for src in by_src), key=lambda x: -x[1])

    # Audio timings for this shot
    voice = _selected_voice(project, episode)
    timings = _voice_timings(project, episode, voice)
    audio_url = f"/projects/{project}/segments/{episode}/full_voice_{voice}.wav"
    shot_start, shot_end = 0.0, 1.0
    for tsh in timings.get("shots", []):
        if tsh.get("id") == shot:
            shot_start = tsh.get("start", 0.0)
            shot_end = tsh.get("end", 1.0)
            break

    # Each tile starts at a different offset in the merged pool for parallel exploration
    step = max(1, n_total // 4) if n_total else 1
    tile_initial_idx = [i * step % max(1, n_total) for i in range(4)] if n_total else [0, 0, 0, 0]

    next_shot = shot + 1 if (shot + 1) in shot_ids_int else shot
    prev_shot = shot - 1 if (shot - 1) in shot_ids_int else shot

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "select")}

<div class="shot-bar">
  <span class="shot-pos">Shot #{shot} / {len(shot_ids_int)}</span>
  <span class="shot-section">{_esc(sd.get('section', ''))}</span>
  <span class="shot-text">{_esc(sd.get('text', ''))}</span>
  <span class="shot-query">→ {_esc(sd.get('query_en', ''))}</span>
  <span class="shot-audio">
    <audio id="audio" src="{audio_url}" preload="auto"></audio>
    🔊 <span id="audio-status">ready</span>
  </span>
</div>

<div class="main-area">
  <div class="quad-grid">
    <div class="tile" id="tile-0" data-tile-idx="0"></div>
    <div class="tile" id="tile-1" data-tile-idx="1"></div>
    <div class="tile" id="tile-2" data-tile-idx="2"></div>
    <div class="tile" id="tile-3" data-tile-idx="3"></div>
  </div>

  <aside class="side-panel">
    <div class="side-section">
      <h3>Preview</h3>
      <div class="preview-stage" id="preview">
        <div class="preview-empty">Click une image dans un carré pour voir le rendu.</div>
      </div>
      <div class="preview-caption">
        <span id="preview-caption-left">—</span>
        <span id="preview-caption-right"></span>
      </div>
    </div>
    <div class="side-section">
      <h3>Autres options</h3>
      <div class="side-actions">
        <button onclick="openWordImage()">🟧 Word image</button>
        <button onclick="openGenAI()">🤖 GenAI prompt</button>
      </div>
    </div>
    <div class="side-section">
      <h3>Confirm</h3>
      <p style="color:#aaa;font-size:12px;margin-bottom:10px;">
        Quand le preview correspond, presse <kbd>Z</kbd> pour confirmer et passer au shot suivant.
      </p>
      <button onclick="confirmSelection()" style="background:#FF6A00;color:#000;border:none;padding:10px 16px;border-radius:4px;cursor:pointer;font-weight:700;width:100%;font-size:13px;">
        ✓ Confirmer (Z)
      </button>
    </div>
  </aside>
</div>

<div class="bottom-bar">
  <div>
    <kbd>Q</kbd> prev shot · <kbd>D</kbd> next shot · <kbd>Z</kbd> confirm · <kbd>S</kbd> skip
  </div>
  <div>
    🖱️ Wheel = cycle candidat · Shift+wheel = jump 10 · <kbd>1</kbd>-<kbd>4</kbd> preview tile · {n_total} candidats au total
  </div>
</div>

<div class="toast" id="toast"></div>

<!-- Word image modal -->
<div class="modal-bg" id="modal-word">
  <div class="modal">
    <h3>🟧 Word image</h3>
    <label>Mot à afficher en blanc sur fond orange :</label>
    <input id="word-input" type="text" placeholder="DOPAMINE" maxlength="40">
    <div class="actions">
      <button onclick="closeModal('word')">Cancel</button>
      <button class="ok" onclick="submitWordImage()">Générer + sélectionner</button>
    </div>
  </div>
</div>

<!-- GenAI modal -->
<div class="modal-bg" id="modal-genai">
  <div class="modal">
    <h3>🤖 GenAI request</h3>
    <label>Prompt sur mesure pour Klein/Flux (sera ajouté à la queue) :</label>
    <textarea id="genai-input" placeholder="A flat illustration of a tired person..."></textarea>
    <p style="font-size:11px;color:#888;margin-bottom:12px;">
      Le viewer note ta demande. La génération réelle se fera plus tard via le pipeline existant.
    </p>
    <div class="actions">
      <button onclick="closeModal('genai')">Cancel</button>
      <button class="ok" onclick="submitGenAI()">Enregistrer demande</button>
    </div>
  </div>
</div>

<script>
const project = "{_esc(project)}";
const episode = "{_esc(episode)}";
const shot = {shot};
const shotIds = {json.dumps(shot_ids_int)};
const data = {json.dumps(js_shot_data)};
const tileInitialIdx = {json.dumps(tile_initial_idx)};
const selectedPath = {json.dumps(selected_path)};
const shotStart = {shot_start};
const shotEnd = {shot_end};
const candidates = data.candidates || [];
const totalCands = candidates.length;

// Per-tile state : each tile holds an index into the MERGED candidates pool.
// Wheel cycles the tile through ALL candidates (across all libraries).
const state = tileInitialIdx.map(i => ({{idx: i}}));
let _previewedTileIdx = null;
let _previewedAssetId = null;
let _previewedPath = null;

function toast(msg, color) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.background = color || '#00d56a';
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 1300);
}}

function currentCandidate(tileIdx) {{
  if (!totalCands) return null;
  const s = state[tileIdx];
  return candidates[s.idx] || null;
}}

function renderTile(tileIdx) {{
  const el = document.getElementById('tile-' + tileIdx);
  if (!el) return;
  const c = currentCandidate(tileIdx);
  el.classList.remove('selected', 'previewed', 'empty');
  if (!c) {{
    el.classList.add('empty');
    el.innerHTML = `Aucun candidat pour ce shot.<br>Essaie 🟧 Word ou 🤖 GenAI`;
    return;
  }}
  if (c.lp === selectedPath) el.classList.add('selected');
  if (tileIdx === _previewedTileIdx) el.classList.add('previewed');
  const pos = state[tileIdx].idx + 1;
  el.innerHTML = `
    <div class="tile-header">
      <span class="tile-source-label">${{c.source}} · ${{c.slug}}</span>
      <span class="tile-pos">${{pos}} / ${{totalCands}}</span>
    </div>
    <img class="tile-img" src="/${{c.lp}}" alt="${{c.slug}}" loading="lazy">
    <div class="tile-meta">
      <span style="font-weight:600;">✦${{c.score}}</span>
      <span style="opacity:.6;">tile ${{tileIdx + 1}}</span>
    </div>
  `;
}}

function renderAll() {{ for (let i = 0; i < 4; i++) renderTile(i); }}

function cycleCandidateInTile(tileIdx, dir) {{
  if (!totalCands) return;
  const s = state[tileIdx];
  s.idx = (s.idx + dir + totalCands) % totalCands;
  renderTile(tileIdx);
}}

function jumpInTile(tileIdx, jumpAmount) {{
  if (!totalCands) return;
  const s = state[tileIdx];
  s.idx = (s.idx + jumpAmount + totalCands * 10) % totalCands;
  renderTile(tileIdx);
}}

function navShot(target) {{
  if (target === shot) return;
  window.location.href = `/studio?project=${{encodeURIComponent(project)}}` +
    `&episode=${{encodeURIComponent(episode)}}&tab=select&shot=${{target}}`;
}}

function nextShot() {{
  const idx = shotIds.indexOf(shot);
  if (idx >= 0 && idx + 1 < shotIds.length) return shotIds[idx + 1];
  return shot;
}}
function prevShot() {{
  const idx = shotIds.indexOf(shot);
  if (idx > 0) return shotIds[idx - 1];
  return shot;
}}

// Preview: show selected image with shot text in side panel
function previewTile(tileIdx) {{
  const c = currentCandidate(tileIdx);
  if (!c) {{ toast('Aucun candidat dans ce carré', '#f55'); return; }}
  _previewedTileIdx = tileIdx;
  _previewedAssetId = c.id;
  _previewedPath = c.lp;
  const stage = document.getElementById('preview');
  // Render with shot text overlay (highlights orange)
  fetch(`/api/preview_render?project=${{encodeURIComponent(project)}}` +
        `&episode=${{encodeURIComponent(episode)}}&shot=${{shot}}` +
        `&asset_id=${{c.id}}`)
    .then(r => r.json())
    .then(j => {{
      if (j.ok) {{
        stage.innerHTML = `<img src="${{j.preview_url}}?t=${{Date.now()}}" alt="preview">`;
        document.getElementById('preview-caption-left').textContent = `${{c.source}} · ${{c.slug}}`;
        document.getElementById('preview-caption-right').textContent = `tile ${{tileIdx + 1}}`;
        renderAll();
      }} else {{
        stage.innerHTML = `<div class="preview-empty">Erreur preview : ${{j.error || '?'}}</div>`;
      }}
    }})
    .catch(e => {{
      stage.innerHTML = `<div class="preview-empty">Network error</div>`;
    }});
}}

async function confirmSelection() {{
  if (!_previewedAssetId) {{
    toast('Click d\\'abord une image pour preview avant de confirmer (Z)', '#f55');
    return;
  }}
  try {{
    const resp = await fetch('/api/stock_select', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{
        project, episode, shot, channel: 'S', asset_id: _previewedAssetId
      }})
    }});
    const j = await resp.json();
    if (j.ok) {{
      toast('✓ ' + j.source + ' · ' + j.slug + ' — confirmé');
      setTimeout(() => navShot(nextShot()), 350);
    }} else {{
      toast('✗ ' + (j.error || 'erreur'), '#f55');
    }}
  }} catch (e) {{
    toast('✗ network', '#f55');
  }}
}}

function skipShot() {{ navShot(nextShot()); }}

// Audio playback : auto-play shot range on load
const audio = document.getElementById('audio');
const audioStatus = document.getElementById('audio-status');
let _stopAt = null;

function playShotAudio() {{
  if (!audio) return;
  audio.currentTime = shotStart;
  _stopAt = shotEnd;
  audio.play().catch(() => {{}});
  audioStatus.textContent = `playing ${{shotStart.toFixed(1)}}s - ${{shotEnd.toFixed(1)}}s`;
}}
audio.addEventListener('timeupdate', () => {{
  if (_stopAt !== null && audio.currentTime >= _stopAt) {{
    audio.pause();
    _stopAt = null;
    audioStatus.textContent = 'paused';
  }}
}});
audio.addEventListener('loadedmetadata', () => {{
  // Auto-play on shot load
  setTimeout(playShotAudio, 200);
}});

// Modals
function openWordImage() {{ document.getElementById('modal-word').classList.add('show'); document.getElementById('word-input').focus(); }}
function openGenAI() {{ document.getElementById('modal-genai').classList.add('show'); document.getElementById('genai-input').focus(); }}
function closeModal(name) {{ document.getElementById('modal-' + name).classList.remove('show'); }}

async function submitWordImage() {{
  const word = document.getElementById('word-input').value.trim();
  if (!word) {{ toast('Mot vide', '#f55'); return; }}
  closeModal('word');
  toast('Génération word image ' + word + '...');
  try {{
    const r = await fetch('/api/word_image_generate', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot, word}})
    }});
    const j = await r.json();
    if (j.ok || j.success) {{
      toast('✓ Word image généré, advance suivante');
      setTimeout(() => navShot(nextShot()), 600);
    }} else {{
      toast('✗ ' + (j.error || 'erreur word image'), '#f55');
    }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

async function submitGenAI() {{
  const prompt = document.getElementById('genai-input').value.trim();
  if (!prompt) {{ toast('Prompt vide', '#f55'); return; }}
  closeModal('genai');
  try {{
    const r = await fetch('/api/genai_request', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot, prompt}})
    }});
    const j = await r.json();
    if (j.ok) {{ toast('✓ Demande GenAI enregistrée'); }}
    else {{ toast('✗ ' + (j.error || 'erreur'), '#f55'); }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

// Tile wheel + click
// Wheel = step 1 candidate · Shift+wheel = jump 10 candidates
for (let i = 0; i < 4; i++) {{
  const el = document.getElementById('tile-' + i);
  el.addEventListener('click', () => previewTile(i));
  el.addEventListener('wheel', e => {{
    e.preventDefault();
    const dir = e.deltaY > 0 ? 1 : -1;
    if (e.shiftKey) jumpInTile(i, dir * 10);
    else cycleCandidateInTile(i, dir);
  }}, {{passive: false}});
}}

// Keyboard ZQSD
document.addEventListener('keydown', e => {{
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  // Don't trap typing in modal inputs
  const tag = (e.target.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.key.toLowerCase();
  if (k === 'z') {{ e.preventDefault(); confirmSelection(); return; }}
  if (k === 'q' || e.key === 'ArrowLeft') {{ navShot(prevShot()); return; }}
  if (k === 'd' || e.key === 'ArrowRight') {{ navShot(nextShot()); return; }}
  if (k === 's') {{ skipShot(); return; }}
  if (/^[1-4]$/.test(e.key)) {{ previewTile(parseInt(e.key) - 1); return; }}
}});

renderAll();
</script>
"""


# ────────────────────────────── Top-level dispatch ──────────────────────────────
def generate_studio_page(project: str, episode: str | None = None, tab: str = "select", shot: int | None = None) -> str:
    eps = _list_episodes_with_matches(project)
    if not eps:
        # No matches yet — show a minimal placeholder
        return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>Studio</title><style>{_CSS}</style></head>
<body>
<nav class="topbar"><span class="brand">▶ Studio</span><a href="/">Index</a></nav>
<div style="padding:60px;text-align:center;color:#666;">
  Aucun stock_matches.json pour ce projet. Lance d'abord :<br>
  <code style="background:#222;padding:4px 8px;border-radius:3px;">scripts/stock/03_match_episode.py --episode &lt;ep&gt;</code>
</div>
</body></html>"""
    if not episode or episode not in eps:
        episode = eps[0]

    if tab == "script":
        body = _generate_script_tab(project, episode, eps)
    elif tab == "audio":
        body = _generate_audio_tab(project, episode, eps)
    else:
        body = _generate_select_tab(project, episode, eps, shot)

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Studio — {_esc(project)} · {_esc(episode)} · {_esc(tab)}</title>
<style>{_CSS}{_SCRIPT_CSS}{_AUDIO_CSS}{_SELECT_CSS}</style>
</head>
<body>
{body}
</body>
</html>"""

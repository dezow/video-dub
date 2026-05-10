"""Viewer page : preview composed scenes (image + text + transitions).

Route ``/scenes?project=…&episode=…`` shows poster + autoplay-loop MP4
for every scene found under
``projects/<project>/segments/<episode>/scenes/``.

Each scene = a shot rendered with one layout + transition pair.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _list_episodes(project: str) -> list[tuple[str, Path]]:
    seg_root = ROOT / "projects" / project / "segments"
    if not seg_root.exists():
        return []
    out = []
    for ep_dir in sorted(seg_root.iterdir()):
        if not ep_dir.is_dir():
            continue
        scenes_dir = ep_dir / "scenes"
        if scenes_dir.exists() and any(scenes_dir.glob("*.mp4")):
            out.append((ep_dir.name, scenes_dir))
    return out


def _list_scenes_in_dir(scenes_dir: Path) -> list[dict]:
    items = []
    for mp4 in sorted(scenes_dir.glob("*.mp4")):
        name = mp4.stem
        poster = scenes_dir / f"{name}_poster.png"
        manifest = _read_json(scenes_dir / f"{name}_manifest.json")
        rel_dir = mp4.parent.relative_to(ROOT)
        items.append({
            "name": name,
            "video_url": f"/{rel_dir}/{mp4.name}",
            "poster_url": f"/{rel_dir}/{poster.name}" if poster.exists() else None,
            "manifest": manifest,
        })
    return items


_CSS = """
:root {
  --bg: #0f0f0f; --surface: #1a1a1a; --border: #2a2a2a;
  --text: #f0f0f0; --text-2: #999; --accent: #FF6A00;
  --thumb-w: 320px;
}
body[data-zoom="s"]  { --thumb-w: 240px; }
body[data-zoom="m"]  { --thumb-w: 320px; }
body[data-zoom="l"]  { --thumb-w: 480px; }
body[data-zoom="xl"] { --thumb-w: 640px; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Roboto','Inter',sans-serif;
  background: var(--bg); color: var(--text); padding: 16px 24px;
}
.sc-topnav {
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 10px 0; margin-bottom: 16px;
  border-bottom: 1px solid var(--border); background: var(--bg);
}
.sc-topnav-brand { font-weight: 700; color: var(--accent); margin-right: 12px; }
.sc-topnav-sep { color: #475569; margin: 0 4px; }
.sc-topnav a {
  color: var(--text); text-decoration: none;
  padding: 6px 12px; border-radius: 6px;
  font-size: 13px; font-weight: 500;
  background: var(--surface); border: 1px solid var(--border);
}
.sc-topnav a:hover { background: #2a2a2a; color: #fff; }
.sc-topnav a.active { background: var(--accent); color: #000; border-color: var(--accent); font-weight: 600; }
.sc-zoom-label { font-size: 11px; color: var(--text-2); text-transform: uppercase; letter-spacing: 0.05em; }
.sc-zoom-btn {
  font-family: inherit; font-size: 12px; font-weight: 600;
  padding: 4px 10px; min-width: 36px;
  border: 1px solid var(--border); background: var(--surface);
  color: var(--text); cursor: pointer; border-radius: 6px;
}
.sc-zoom-btn.active { background: var(--accent); color: #000; border-color: var(--accent); }
.sc-tabs { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 20px; }
.sc-tab {
  padding: 6px 14px; border-radius: 999px;
  background: var(--surface); color: var(--text-2);
  font-size: 13px; text-decoration: none;
  border: 1px solid var(--border);
}
.sc-tab.active { background: var(--accent); color: #000; font-weight: 600; border-color: var(--accent); }
.sc-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(var(--thumb-w), 1fr));
  gap: 18px;
}
.sc-card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
  overflow: hidden;
}
.sc-card video, .sc-card img {
  width: 100%; aspect-ratio: 16/9; display: block; background: #000;
}
.sc-meta { padding: 10px 12px; }
.sc-name { font-size: 13px; font-weight: 600; margin-bottom: 4px; }
.sc-text {
  font-size: 11px; color: var(--text-2); line-height: 1.3;
  margin-bottom: 6px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden;
}
.sc-spec {
  font-size: 10px; color: var(--text-2);
  font-family: 'Monaco','Menlo',monospace;
  display: flex; gap: 8px; flex-wrap: wrap;
}
.sc-spec span { background: #222; padding: 1px 6px; border-radius: 4px; }
.sc-empty { color: var(--text-2); padding: 40px 0; text-align: center; }
"""


def _render_card_html(card: dict) -> str:
    spec = card["manifest"].get("spec", {})
    text = spec.get("text", "")
    layout = spec.get("layout", "—")
    enter = spec.get("enter_transition", "—")
    exit_ = spec.get("exit_transition", "—")
    duration = spec.get("duration_s", "—")
    if card["video_url"]:
        media = (
            f'<video src="{_esc(card["video_url"])}" '
            f'poster="{_esc(card["poster_url"]) if card["poster_url"] else ""}" '
            f'autoplay loop muted playsinline></video>'
        )
    elif card["poster_url"]:
        media = f'<img src="{_esc(card["poster_url"])}" alt="">'
    else:
        media = '<div style="aspect-ratio:16/9;background:#222;"></div>'
    return f"""
<div class="sc-card">
  {media}
  <div class="sc-meta">
    <div class="sc-name">{_esc(card["name"])}</div>
    <div class="sc-text">{_esc(text)}</div>
    <div class="sc-spec">
      <span>{_esc(layout)}</span>
      <span>{_esc(enter)}</span>
      <span>{_esc(str(duration))}s</span>
    </div>
  </div>
</div>
""".strip()


def generate_scenes_page(project: str, episode: str | None = None) -> str:
    episodes = _list_episodes(project)
    if not episodes:
        body = '<div class="sc-empty">Aucune scene générée. Lance scripts/generators/generate_scenes.py.</div>'
        tabs = ""
    else:
        if not episode:
            episode = episodes[0][0]
        tabs = "".join(
            f'<a class="sc-tab {"active" if ep == episode else ""}" '
            f'href="/scenes?project={_esc(project)}&episode={_esc(ep)}">{_esc(ep)}</a>'
            for ep, _ in episodes
        )
        body = '<div class="sc-empty">Aucune scene pour cet épisode.</div>'
        for ep, dir_ in episodes:
            if ep == episode:
                cards = _list_scenes_in_dir(dir_)
                if cards:
                    body = '<div class="sc-grid">' + "\n".join(
                        _render_card_html(c) for c in cards
                    ) + "</div>"
                break
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Scenes — {_esc(project)}</title>
<style>{_CSS}</style>
</head>
<body data-zoom="m">
  <nav class="sc-topnav">
    <span class="sc-topnav-brand">▶ Storyboard Viewer</span>
    <a href="/">📋 Index</a>
    <span class="sc-topnav-sep">·</span>
    <a href="/youtube?project={_esc(project)}">📺 chaîne</a>
    <a href="/list_cards?project={_esc(project)}">🃏 list cards</a>
    <a href="/scenes?project={_esc(project)}" class="active">🎬 scenes</a>
    <a href="/thumbnails/compare?project={_esc(project)}">🖼️ thumbs compare</a>
    <span class="sc-topnav-sep">·</span>
    <span class="sc-zoom-label">zoom :</span>
    <button class="sc-zoom-btn" data-zoom="s">S</button>
    <button class="sc-zoom-btn active" data-zoom="m">M</button>
    <button class="sc-zoom-btn" data-zoom="l">L</button>
    <button class="sc-zoom-btn" data-zoom="xl">XL</button>
  </nav>
  <h1 style="font-size:18px;font-weight:700;margin-bottom:14px;">
    Scenes · {_esc(project)} {f'· {_esc(episode)}' if episode else ''}
  </h1>
  <nav class="sc-tabs">{tabs}</nav>
  {body}
  <script>
    document.querySelectorAll('.sc-zoom-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.body.dataset.zoom = btn.dataset.zoom;
        document.querySelectorAll('.sc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b === btn));
        try {{ localStorage.setItem('sc-zoom', btn.dataset.zoom); }} catch (e) {{}}
      }});
    }});
    try {{
      const saved = localStorage.getItem('sc-zoom');
      if (saved) {{
        document.body.dataset.zoom = saved;
        document.querySelectorAll('.sc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b.dataset.zoom === saved));
      }}
    }} catch (e) {{}}
  </script>
</body>
</html>
"""

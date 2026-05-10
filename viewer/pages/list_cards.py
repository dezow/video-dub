"""Viewer page : preview animated list-cards (section transitions).

Two routes :

- ``/list_cards?project=…&episode=…``  : poster + autoplay-loop MP4 for every
  card available under the episode's segments dir, side-by-side with controls.
- ``/list_cards/compare?project=…&names=a,b,c`` : the same N cards stacked for
  side-by-side review (e.g. compare 3 patterns of the same text).

Cards live under ``projects/<project>/segments/<episode>/list_cards/`` :

    segments/v02_dopamine/list_cards/
        technique_1_poster.png
        technique_1.mp4
        technique_1_manifest.json
        technique_2_poster.png
        ...

Each card directory is auto-discovered (any matching trio = one card).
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


def _list_episodes_with_cards(project: str) -> list[tuple[str, Path]]:
    """Return [(episode_id, list_cards_dir), …] for episodes that have cards."""
    seg_root = ROOT / "projects" / project / "segments"
    if not seg_root.exists():
        return []
    out = []
    for ep_dir in sorted(seg_root.iterdir()):
        if not ep_dir.is_dir():
            continue
        cards_dir = ep_dir / "list_cards"
        if cards_dir.exists() and any(cards_dir.glob("*.mp4")):
            out.append((ep_dir.name, cards_dir))
    return out


def _list_cards_in_dir(cards_dir: Path) -> list[dict]:
    """For a list_cards/ dir, return [{name, poster_url, video_url, manifest}, …]"""
    items = []
    for mp4 in sorted(cards_dir.glob("*.mp4")):
        name = mp4.stem
        poster = cards_dir / f"{name}_poster.png"
        manifest = _read_json(cards_dir / f"{name}_manifest.json")
        rel_dir = mp4.parent.relative_to(ROOT)
        items.append({
            "name": name,
            "video_url": f"/{rel_dir}/{mp4.name}",
            "poster_url": f"/{rel_dir}/{poster.name}" if poster.exists() else None,
            "manifest": manifest,
        })
    return items


# ── HTML rendering ───────────────────────────────────────────────────────────


_CSS = """
:root {
  --bg: #0f0f0f; --surface: #1a1a1a; --border: #2a2a2a;
  --text: #f0f0f0; --text-2: #999; --accent: #FF6A00;
  --thumb-w: 480px;
}
body[data-zoom="s"]  { --thumb-w: 320px; }
body[data-zoom="m"]  { --thumb-w: 480px; }
body[data-zoom="l"]  { --thumb-w: 640px; }
body[data-zoom="xl"] { --thumb-w: 880px; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Roboto','Inter',sans-serif;
  background: var(--bg); color: var(--text); padding: 16px 24px;
}
.lc-topbar { display: flex; align-items: center; gap: 16px; margin-bottom: 24px; }
.lc-topbar h1 { font-size: 20px; font-weight: 700; }

.lc-topnav {
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 10px 0; margin-bottom: 16px;
  border-bottom: 1px solid var(--border);
}
.lc-topnav-brand { font-weight: 700; color: var(--accent); margin-right: 12px; }
.lc-topnav-sep { color: #475569; margin: 0 4px; }
.lc-topnav a {
  color: var(--text); text-decoration: none;
  padding: 6px 12px; border-radius: 6px;
  font-size: 13px; font-weight: 500;
  background: var(--surface); border: 1px solid var(--border);
  transition: background .12s;
}
.lc-topnav a:hover { background: #2a2a2a; color: #fff; }
.lc-topnav a.active { background: var(--accent); color: #000; border-color: var(--accent); font-weight: 600; }
.lc-tabs { display: flex; gap: 4px; flex-wrap: wrap; margin-bottom: 24px; }
.lc-tab {
  padding: 6px 14px; border-radius: 999px;
  background: var(--surface); color: var(--text-2);
  font-size: 13px; text-decoration: none;
  border: 1px solid var(--border);
}
.lc-tab.active { background: var(--accent); color: #000; font-weight: 600; border-color: var(--accent); }
.lc-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(var(--thumb-w), 1fr));
  gap: 20px;
}
.lc-zoom-label { font-size: 11px; color: var(--text-2); text-transform: uppercase; letter-spacing: 0.05em; }
.lc-zoom-btn {
  font-family: inherit; font-size: 12px; font-weight: 600;
  padding: 4px 10px; min-width: 36px;
  border: 1px solid var(--border); background: var(--surface);
  color: var(--text); cursor: pointer; border-radius: 6px;
}
.lc-zoom-btn.active { background: var(--accent); color: #000; border-color: var(--accent); }
.lc-card {
  background: var(--surface); border: 1px solid var(--border); border-radius: 12px;
  overflow: hidden;
}
.lc-card video, .lc-card img {
  width: 100%; aspect-ratio: 16/9; display: block; background: #000;
}
.lc-card-meta { padding: 12px 14px; }
.lc-card-name { font-size: 14px; font-weight: 600; margin-bottom: 4px; }
.lc-card-text { font-size: 12px; color: var(--text-2); line-height: 1.4; margin-bottom: 8px; }
.lc-card-spec {
  font-size: 11px; color: var(--text-2);
  font-family: 'Monaco','Menlo',monospace;
}
.lc-card-spec span { display: inline-block; margin-right: 8px; }
.lc-empty { color: var(--text-2); padding: 40px 0; text-align: center; }
"""


def _render_card_html(card: dict) -> str:
    spec = card["manifest"].get("spec", {})
    text = spec.get("text", "")
    pattern = spec.get("pattern", "—")
    accent = spec.get("accent_color", "—")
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
<div class="lc-card">
  {media}
  <div class="lc-card-meta">
    <div class="lc-card-name">{_esc(card["name"])}</div>
    <div class="lc-card-text">{_esc(text)}</div>
    <div class="lc-card-spec">
      <span>pattern : <strong>{_esc(pattern)}</strong></span>
      <span>accent : <code>{_esc(accent)}</code></span>
      <span>{_esc(str(duration))}s</span>
    </div>
  </div>
</div>
""".strip()


def generate_list_cards_page(project: str, episode: str | None = None) -> str:
    """Single-page render of all list-cards for an episode (or the index if
    no episode is given)."""
    episodes = _list_episodes_with_cards(project)

    # Tab bar (one tab per episode)
    if episodes:
        tabs = "".join(
            f'<a class="lc-tab {"active" if ep == episode else ""}" '
            f'href="/list_cards?project={_esc(project)}&episode={_esc(ep)}">{_esc(ep)}</a>'
            for ep, _ in episodes
        )
    else:
        tabs = '<span class="lc-empty">Aucun list-card disponible. Lance le générateur pour en produire.</span>'

    # Default to first episode if none specified
    if not episode and episodes:
        episode = episodes[0][0]

    cards_html = '<div class="lc-empty">Aucun list-card pour cet épisode.</div>'
    if episode:
        for ep, dir_ in episodes:
            if ep == episode:
                cards = _list_cards_in_dir(dir_)
                if cards:
                    cards_html = '<div class="lc-grid">' + "\n".join(
                        _render_card_html(c) for c in cards
                    ) + "</div>"
                break

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>List cards — {_esc(project)}</title>
<style>{_CSS}</style>
</head>
<body data-zoom="m">
  <nav class="lc-topnav">
    <span class="lc-topnav-brand">▶ Storyboard Viewer</span>
    <a href="/">📋 Index</a>
    <span class="lc-topnav-sep">·</span>
    <a href="/youtube?project={_esc(project)}">📺 chaîne</a>
    <a href="/list_cards?project={_esc(project)}" class="active">🃏 list cards</a>
    <a href="/scenes?project={_esc(project)}">🎬 scenes</a>
    <a href="/thumbnails/compare?project={_esc(project)}">🖼️ thumbs compare</a>
    <span class="lc-topnav-sep">·</span>
    <span class="lc-zoom-label">zoom :</span>
    <button class="lc-zoom-btn" data-zoom="s">S</button>
    <button class="lc-zoom-btn active" data-zoom="m">M</button>
    <button class="lc-zoom-btn" data-zoom="l">L</button>
    <button class="lc-zoom-btn" data-zoom="xl">XL</button>
  </nav>
  <header class="lc-topbar">
    <h1>List cards · {_esc(project)}</h1>
  </header>
  <nav class="lc-tabs">{tabs}</nav>
  {cards_html}
  <script>
    document.querySelectorAll('.lc-zoom-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.body.dataset.zoom = btn.dataset.zoom;
        document.querySelectorAll('.lc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b === btn));
        try {{ localStorage.setItem('lc-zoom', btn.dataset.zoom); }} catch (e) {{}}
      }});
    }});
    try {{
      const saved = localStorage.getItem('lc-zoom');
      if (saved) {{
        document.body.dataset.zoom = saved;
        document.querySelectorAll('.lc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b.dataset.zoom === saved));
      }}
    }} catch (e) {{}}
  </script>
</body>
</html>
"""

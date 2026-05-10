"""Viewer page : compare thumbnails side-by-side across variants / candidates.

Route ``/thumbnails/compare?project=…`` shows a grid of all thumbnails found
under every variant of ``youtube_preview/variants/<v>/assets/thumbnails/``,
grouped by episode, one column per variant.

Useful when iterating on the thumbnail style across variants v1, v2, etc.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def _list_variants(project: str) -> list[str]:
    base = ROOT / "projects" / project / "youtube_preview" / "variants"
    if not base.exists():
        return []
    return sorted(
        d.name for d in base.iterdir()
        if d.is_dir() and not d.name.startswith("_")
        and (d / "channel.json").exists()
    )


def _thumbs_for_variant(project: str, variant: str) -> dict[str, str]:
    """Return {episode_id: thumbnail_url} for every PNG under
    youtube_preview/variants/<v>/assets/thumbnails/."""
    base = ROOT / "projects" / project / "youtube_preview" / "variants" / variant / "assets" / "thumbnails"
    if not base.exists():
        return {}
    out = {}
    for png in sorted(base.glob("*.png")):
        ep_id = png.stem
        rel = png.relative_to(ROOT)
        out[ep_id] = f"/{rel}"
    return out


def _episode_titles(project: str) -> dict[str, str]:
    """Read script JSON titles for each episode, fall back to the raw id."""
    titles = {}
    scripts_dir = ROOT / "projects" / project / "scripts"
    if scripts_dir.exists():
        for sp in sorted(scripts_dir.glob("script_v*.json")):
            ep = sp.stem.replace("script_", "")
            try:
                titles[ep] = json.loads(sp.read_text()).get("title", "")
            except Exception:
                pass
    return titles


_CSS = """
:root {
  --bg: #ffffff; --surface: #f8f8f8; --border: #e5e5e5;
  --text: #0f0f0f; --text-2: #606060; --accent: #FF6A00;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Roboto','Arial',sans-serif;
  background: var(--bg); color: var(--text); padding: 24px;
}
.tc-topbar { display: flex; align-items: center; gap: 16px; margin-bottom: 24px; }
.tc-topbar h1 { font-size: 20px; font-weight: 700; }

.tc-topnav {
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap;
  padding: 10px 0; margin-bottom: 16px;
  border-bottom: 1px solid var(--border); background: var(--bg);
}
.tc-topnav-brand { font-weight: 700; color: var(--accent); margin-right: 12px; }
.tc-topnav-sep { color: #cbd5e1; margin: 0 4px; }
.tc-topnav a {
  color: var(--text); text-decoration: none;
  padding: 6px 12px; border-radius: 6px;
  font-size: 13px; font-weight: 500;
  background: var(--surface); border: 1px solid var(--border);
}
.tc-topnav a:hover { background: #ececec; }
.tc-topnav a.active { background: var(--accent); color: #fff; border-color: var(--accent); font-weight: 600; }
.tc-table {
  display: grid; gap: 16px;
  grid-template-columns: 200px repeat(var(--n-variants), minmax(280px, 1fr));
  align-items: start;
}
.tc-cell-header {
  font-size: 14px; font-weight: 600; padding: 12px 4px;
  border-bottom: 1px solid var(--border); position: sticky; top: 0;
  background: var(--bg); z-index: 1;
}
.tc-row-label { padding: 12px 4px; font-size: 13px; }
.tc-row-label .ep-id { font-weight: 600; }
.tc-row-label .ep-title {
  display: block; color: var(--text-2); margin-top: 4px;
  font-size: 12px; line-height: 1.3;
}
.tc-thumb {
  aspect-ratio: 16/9; border-radius: 8px; overflow: hidden;
  background: var(--surface); border: 1px solid var(--border);
}
.tc-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.tc-thumb.empty {
  display: flex; align-items: center; justify-content: center;
  color: var(--text-2); font-size: 12px;
  background: repeating-linear-gradient(45deg, #f0f0f0, #f0f0f0 8px, #f8f8f8 8px, #f8f8f8 16px);
}
"""


def generate_thumbnails_compare_page(project: str) -> str:
    variants = _list_variants(project)
    if not variants:
        return f"<h1>Aucun variant pour {_esc(project)}</h1>"

    titles = _episode_titles(project)
    # All episode ids = union of episode keys across variants
    all_eps: set[str] = set()
    thumbs_by_variant = {}
    for v in variants:
        d = _thumbs_for_variant(project, v)
        thumbs_by_variant[v] = d
        all_eps.update(d.keys())
    eps = sorted(all_eps)

    # Header row
    header = '<div></div>' + "".join(
        f'<div class="tc-cell-header">{_esc(v)}</div>'
        for v in variants
    )

    rows = []
    for ep in eps:
        title = titles.get(ep, "")
        cells = [
            f'<div class="tc-row-label"><span class="ep-id">{_esc(ep)}</span>'
            f'<span class="ep-title">{_esc(title[:80])}</span></div>'
        ]
        for v in variants:
            url = thumbs_by_variant[v].get(ep)
            if url:
                cells.append(
                    f'<div class="tc-thumb"><img src="{_esc(url)}" alt="{_esc(ep)}"></div>'
                )
            else:
                cells.append(
                    '<div class="tc-thumb empty">— absent —</div>'
                )
        rows.extend(cells)

    n_variants = len(variants)
    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Compare thumbnails — {_esc(project)}</title>
<style>{_CSS}</style>
</head>
<body>
  <nav class="tc-topnav">
    <span class="tc-topnav-brand">▶ Storyboard Viewer</span>
    <a href="/">📋 Index</a>
    <a href="/status">📊 Status</a>
    <span class="tc-topnav-sep">·</span>
    <a href="/youtube?project={_esc(project)}">📺 chaîne</a>
    <a href="/list_cards?project={_esc(project)}">🃏 list cards</a>
    <a href="/thumbnails/compare?project={_esc(project)}" class="active">🖼️ thumbs compare</a>
  </nav>
  <header class="tc-topbar">
    <h1>Comparer thumbnails · {_esc(project)}</h1>
  </header>
  <div class="tc-table" style="--n-variants:{n_variants}">
    {header}
    {"".join(rows)}
  </div>
</body>
</html>
"""

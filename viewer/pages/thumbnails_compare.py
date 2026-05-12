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
  /* Thumbnail base width — overridden by JS via [data-zoom] on body */
  --thumb-w: 200px;
  --label-w: 130px;
}
body[data-zoom="s"]  { --thumb-w: 140px; --label-w: 110px; }
body[data-zoom="m"]  { --thumb-w: 200px; --label-w: 130px; }
body[data-zoom="l"]  { --thumb-w: 280px; --label-w: 150px; }
body[data-zoom="xl"] { --thumb-w: 380px; --label-w: 170px; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: 'Roboto','Arial',sans-serif;
  background: var(--bg); color: var(--text); padding: 16px 24px;
}
.tc-topbar { display: flex; align-items: center; gap: 16px; margin-bottom: 16px; }
.tc-topbar h1 { font-size: 18px; font-weight: 700; }
.tc-topbar .tc-stats {
  font-size: 12px; color: var(--text-2);
  margin-left: auto;
}

.tc-topnav {
  /* Fixed height + scroll inner overflow → guaranteed predictable
     height for downstream sticky offsets. Without this, flex-wrap kicks
     in on narrower windows, the topnav becomes 2 lines tall (~96px)
     while .tc-cell-header sticks at the hardcoded top: 56px and ends
     up UNDERNEATH the topnav, overlapping the first thumbnail row
     (shot row "hidden by header" bug reported 2026-05-12).
     Solution : single-line nav, X-scroll for overflow, declared height. */
  position: sticky; top: 0; z-index: 50;
  display: flex; align-items: center; gap: 8px; flex-wrap: nowrap;
  height: 56px; padding: 0 0;
  overflow-x: auto; overflow-y: hidden;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--border); background: var(--bg);
  scrollbar-width: thin;
}
.tc-topnav > * { flex-shrink: 0; }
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
.tc-zoom-label { font-size: 11px; color: var(--text-2); text-transform: uppercase; letter-spacing: 0.05em; }
.tc-zoom-btn {
  font-family: inherit; font-size: 12px; font-weight: 600;
  padding: 4px 10px; min-width: 36px;
  border: 1px solid var(--border); background: var(--surface);
  color: var(--text); cursor: pointer; border-radius: 6px;
}
.tc-zoom-btn.active { background: var(--accent); color: #fff; border-color: var(--accent); }
.tc-zoom-btn:hover:not(.active) { background: #ececec; }

/* Compact responsive grid : episodes as rows, variants as cells.
   IMPORTANT : we use grid-gap=0 + cell padding instead of gap=8px so
   sticky cells fully cover any thumbnail that scrolls under them. With
   grid-gap, the gap was a transparent strip that revealed thumbs scrolling
   horizontally under the row labels (user-reported bug 2026-05-10). */
.tc-grid-wrap { overflow-x: auto; }
.tc-grid {
  display: grid; gap: 0;
  grid-template-columns: var(--label-w) repeat(var(--n-variants), var(--thumb-w));
  align-items: stretch;
  min-width: max-content;
}
/* Header row : variant names. NON-sticky vertically — they scroll away
   when the user scrolls down past them, then come back when scrolling
   up. Previously they were `sticky top:56px`, which caused episode rows
   to be partially hidden behind them when scrolling (user-reported
   "2eme ligne de v02 cachée par les headers" 2026-05-12 nuit).
   Trade-off accepted : user scrolls back to see column labels (cheap
   since only 7 episodes total fit in <1 viewport).
   Headers keep sticky-LEFT via the corner cell so horizontal scroll
   still shows them. */
.tc-cell-header {
  font-size: 13px; font-weight: 600; padding: 12px 4px 10px;
  border-bottom: 2px solid var(--text);
  background: var(--bg); z-index: 1;
  text-align: center;
}
/* Row label : episode id. Sticky-LEFT so it stays visible when
   scrolling horizontally on a wide grid. NO sticky-top — see header
   comment above. */
.tc-row-label {
  padding: 10px 12px; font-size: 12px;
  position: sticky; left: 0; z-index: 4;
  background: var(--bg);
  border-right: 2px solid var(--text);
  border-bottom: 1px solid var(--border);
  display: flex; flex-direction: column; justify-content: center;
}
/* Corner cell (row 0, col 0) : sticky-LEFT only (was sticky-both —
   sticky-top removed to fix overlap bug above). When user scrolls
   horizontally, this cell stays visible alongside the row labels. */
.tc-cell-corner {
  position: sticky; left: 0; z-index: 6;
  background: var(--bg);
  border-bottom: 2px solid var(--text);
  border-right: 2px solid var(--text);
}
/* Thumb cells need an explicit gap inside the padding (grid-gap is 0
   now) to keep the same airy spacing between thumbnails. */
.tc-grid > .tc-thumb { margin: 4px; }
.tc-row-label .ep-id { font-weight: 600; font-size: 13px; }
.tc-row-label .ep-title {
  color: var(--text-2); margin-top: 2px;
  font-size: 11px; line-height: 1.3;
  display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical;
  overflow: hidden;
}
.tc-thumb {
  position: relative;
  aspect-ratio: 16/9; border-radius: 6px; overflow: hidden;
  background: var(--surface); border: 1px solid var(--border);
  cursor: zoom-in; transition: transform .12s, box-shadow .12s;
}
.tc-thumb:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
.tc-thumb-winner {
  border: 3px solid #FF6A00;
  box-shadow: 0 0 0 1px #FF6A00, 0 6px 20px rgba(255,106,0,0.35);
}
.tc-crown {
  position: absolute; top: 4px; left: 4px;
  font-size: 24px;
  z-index: 5;
  filter: drop-shadow(0 2px 3px rgba(0,0,0,0.5));
}
.tc-thumb-meta-bar {
  position: absolute; bottom: 0; left: 0; right: 0;
  background: linear-gradient(transparent 0%, rgba(0,0,0,0.65) 60%);
  padding: 14px 6px 5px; display: flex; justify-content: space-between;
  align-items: center; z-index: 4;
}
.tc-thumb-label {
  font-size: 10px; color: #fff; font-weight: 600;
  text-shadow: 0 1px 2px rgba(0,0,0,0.7);
  text-transform: uppercase; letter-spacing: 0.04em;
}
.tc-pick-btn {
  font-size: 10px; padding: 3px 8px;
  background: rgba(255,255,255,0.92); color: #000;
  border: 1px solid #fff; border-radius: 3px;
  cursor: pointer; font-weight: 600;
  transition: background 0.12s, transform 0.1s;
}
.tc-pick-btn:hover:not(:disabled) { background: #FF6A00; color: #fff; border-color: #FF6A00; }
.tc-pick-btn:active { transform: scale(0.95); }
.tc-pick-btn-active { background: #FF6A00; color: #fff; border-color: #FF6A00; }
.tc-pick-btn:disabled { opacity: 0.6; cursor: wait; }

.tc-winner-info {
  display: block; margin-top: 4px; font-size: 10px;
}
.tc-winner-badge {
  background: rgba(255,106,0,0.15); color: #FF6A00;
  padding: 2px 6px; border-radius: 3px; font-weight: 600;
}
.tc-winner-none { color: var(--text-2); font-style: italic; }
.tc-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.tc-thumb.empty {
  display: flex; align-items: center; justify-content: center;
  color: var(--text-2); font-size: 11px; cursor: default;
  background: repeating-linear-gradient(45deg, #f0f0f0, #f0f0f0 6px, #f8f8f8 6px, #f8f8f8 12px);
}
.tc-thumb.empty:hover { transform: none; box-shadow: none; }

/* Lightbox — click any thumbnail to expand */
.tc-lightbox {
  position: fixed; inset: 0; z-index: 200;
  background: rgba(0,0,0,0.92);
  display: none; align-items: center; justify-content: center;
  cursor: zoom-out; padding: 32px;
}
.tc-lightbox.open { display: flex; }
.tc-lightbox img {
  max-width: 100%; max-height: 100%;
  object-fit: contain; border-radius: 8px;
  box-shadow: 0 8px 32px rgba(0,0,0,0.5);
}
.tc-lightbox-meta {
  position: absolute; bottom: 16px; left: 50%;
  transform: translateX(-50%);
  background: rgba(0,0,0,0.8); color: #fff;
  padding: 6px 14px; border-radius: 999px;
  font-size: 13px;
}
"""


def _winners_per_episode(project: str) -> dict[str, str]:
    """Read thumbnail_winner per episode from output_manifest.json.
    Returns {episode_id: winner_path} (only non-null entries)."""
    import json as _json
    p = ROOT / "projects" / project / "output" / "output_manifest.json"
    if not p.exists():
        return {}
    try:
        d = _json.loads(p.read_text())
    except Exception:
        return {}
    out = {}
    for ep, info in d.get("episodes", {}).items():
        w = info.get("thumbnail_winner")
        if w:
            out[ep] = w
    return out


def _list_all_thumbnails_per_episode(project: str) -> dict[str, list[tuple[str, str]]]:
    """Like `_thumbs_for_variant` but enumerates ALL thumbnails per episode
    across all variants (handles multi-candidate files like
    `v04_confiance_shot25.png`). Returns {ep_id: [(label, url), ...]}.
    """
    import re as _re
    base = ROOT / "projects" / project / "youtube_preview" / "variants"
    out: dict[str, list[tuple[str, str]]] = {}
    if not base.exists():
        return out
    for variant_dir in sorted(base.iterdir()):
        if not variant_dir.is_dir():
            continue
        thumbs_dir = variant_dir / "assets" / "thumbnails"
        if not thumbs_dir.exists():
            continue
        for png in sorted(thumbs_dir.glob("*.png")):
            # Accept any name that STARTS with `<ep_prefix>` where ep_prefix
            # is `v<NN>_<word>` (canonical episode id format). Everything
            # after the prefix becomes the candidate-label suffix. We extract
            # the shot number from anywhere in that suffix so naming like
            # `v02_dopamine_a_pos_shot21.png` still surfaces "shot21" cleanly.
            # Before the regex was strict `<ep>(_shot\d+)?$` → multi-token
            # suffixes silently dropped the file (shot 21 thumbs invisible
            # bug 2026-05-12 nuit).
            stem = png.stem
            m = _re.match(r"(v\d+_[a-z]+)(?:_(.+))?$", stem)
            if not m:
                continue
            ep, suffix = m.group(1), (m.group(2) or "")
            shot_m = _re.search(r"shot(\d+)", suffix)
            shot = shot_m.group(1) if shot_m else None
            url = "/" + png.relative_to(ROOT).as_posix()
            if shot:
                label = f"{variant_dir.name} · shot{shot}"
            elif suffix:
                label = f"{variant_dir.name} · {suffix}"
            else:
                label = variant_dir.name
            out.setdefault(ep, []).append((label, url))
    return out


def generate_thumbnails_compare_page(project: str) -> str:
    variants = _list_variants(project)
    if not variants:
        return f"<h1>Aucun variant pour {_esc(project)}</h1>"

    titles = _episode_titles(project)
    # All thumbnails per episode (across variants AND multi-candidates)
    all_thumbs = _list_all_thumbnails_per_episode(project)
    eps = sorted(all_thumbs.keys())
    winners = _winners_per_episode(project)

    # Number of columns = max thumbs any episode has (pad shorter rows with
    # empty placeholders so the CSS grid stays aligned — bug fix 2026-05-11).
    n_variants = max((len(t) for t in all_thumbs.values()), default=len(variants))

    # Header : 1 corner + n_variants column headers. Use known variant names
    # for the first len(variants) columns, then generic "+N" for any extras
    # from multi-candidate thumbs.
    header_cells = ['<div class="tc-cell-corner"></div>']
    for i in range(n_variants):
        label = variants[i] if i < len(variants) else f'+{i - len(variants) + 1}'
        header_cells.append(f'<div class="tc-cell-header">{_esc(label)}</div>')
    header = ''.join(header_cells)

    rows = []
    n_thumbs = 0
    for ep in eps:
        title = titles.get(ep, "")
        winner_path = winners.get(ep, "")
        winner_badge = (
            f'<span class="tc-winner-badge">🏆 {_esc(winner_path.split("/")[-1])}</span>'
            if winner_path else
            '<span class="tc-winner-none">no winner picked</span>'
        )
        cells = [
            f'<div class="tc-row-label"><span class="ep-id">{_esc(ep)}</span>'
            f'<span class="ep-title">{_esc(title[:60])}</span>'
            f'<span class="tc-winner-info">{winner_badge}</span>'
            f'</div>'
        ]
        # Show ALL thumbnails for this ep (not just 1 per variant). When
        # there are multi-candidates, they appear as additional cells.
        thumbs_for_ep = all_thumbs.get(ep, [])
        for label, url in thumbs_for_ep:
            is_winner = (url == winner_path)
            extra_cls = " tc-thumb-winner" if is_winner else ""
            crown = '<span class="tc-crown">🏆</span>' if is_winner else ""
            cells.append(
                f'<div class="tc-thumb{extra_cls}" data-src="{_esc(url)}" '
                f'data-url="{_esc(url)}" data-ep="{_esc(ep)}" '
                f'data-label="{_esc(label)}" '
                f'data-meta="{_esc(ep)} · {_esc(label)}">'
                f'{crown}'
                f'<img src="{_esc(url)}" alt="{_esc(ep)} {_esc(label)}" loading="lazy">'
                f'<div class="tc-thumb-meta-bar">'
                f'<span class="tc-thumb-label">{_esc(label)}</span>'
                f'<button class="tc-pick-btn{" tc-pick-btn-active" if is_winner else ""}" '
                f'onclick="event.stopPropagation();tcPickWinner(this)">'
                f'{"🏆 winner" if is_winner else "Pick"}'
                f'</button>'
                f'</div>'
                f'</div>'
            )
            n_thumbs += 1
        # Pad row to exactly n_variants thumb cells so the grid stays aligned
        # even when some episodes have fewer thumbs than others (e.g. v04 has
        # 3 candidates but v02 has 2 → without padding, v02's row would
        # shift the v04 row by one column).
        n_in_row = len(thumbs_for_ep)
        for _ in range(n_variants - n_in_row):
            cells.append('<div class="tc-thumb empty">—</div>')
        rows.extend(cells)

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Compare thumbnails — {_esc(project)}</title>
<style>{_CSS}</style>
</head>
<body data-zoom="m">
  <nav class="tc-topnav">
    <span class="tc-topnav-brand">▶ Storyboard Viewer</span>
    <a href="/">📋 Index</a>
    <span class="tc-topnav-sep">·</span>
    <a href="/youtube?project={_esc(project)}">📺 chaîne</a>
    <a href="/list_cards?project={_esc(project)}">🃏 list cards</a>
    <a href="/scenes?project={_esc(project)}">🎬 scenes</a>
    <a href="/thumbnails/compare?project={_esc(project)}" class="active">🖼️ thumbs compare</a>
    <span class="tc-topnav-sep">·</span>
    <span class="tc-zoom-label">zoom :</span>
    <button class="tc-zoom-btn" data-zoom="s">S</button>
    <button class="tc-zoom-btn active" data-zoom="m">M</button>
    <button class="tc-zoom-btn" data-zoom="l">L</button>
    <button class="tc-zoom-btn" data-zoom="xl">XL</button>
  </nav>
  <header class="tc-topbar">
    <h1>Comparer thumbnails · {_esc(project)}</h1>
    <span class="tc-stats">{len(eps)} épisodes · {n_variants} variants · {n_thumbs} thumbnails</span>
  </header>
  <div class="tc-grid-wrap">
    <div class="tc-grid" style="--n-variants:{n_variants}">
      {header}
      {"".join(rows)}
    </div>
  </div>

  <!-- Lightbox : click on any thumbnail to expand it full-screen -->
  <div class="tc-lightbox" id="tc-lightbox">
    <img id="tc-lightbox-img" src="" alt="">
    <span class="tc-lightbox-meta" id="tc-lightbox-meta"></span>
  </div>

  <script>
    // Zoom buttons → switch [data-zoom] on body
    document.querySelectorAll('.tc-zoom-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const zoom = btn.dataset.zoom;
        document.body.dataset.zoom = zoom;
        document.querySelectorAll('.tc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b === btn));
        // Persist preference in localStorage
        try {{ localStorage.setItem('tc-zoom', zoom); }} catch (e) {{}}
      }});
    }});
    // Restore zoom from localStorage on load
    try {{
      const saved = localStorage.getItem('tc-zoom');
      if (saved) {{
        document.body.dataset.zoom = saved;
        document.querySelectorAll('.tc-zoom-btn').forEach(b =>
          b.classList.toggle('active', b.dataset.zoom === saved));
      }}
    }} catch (e) {{}}

    // Lightbox : click thumbnail → fullscreen
    const lb = document.getElementById('tc-lightbox');
    const lbImg = document.getElementById('tc-lightbox-img');
    const lbMeta = document.getElementById('tc-lightbox-meta');
    document.querySelectorAll('.tc-thumb[data-src]').forEach(el => {{
      el.addEventListener('click', () => {{
        lbImg.src = el.dataset.src;
        lbMeta.textContent = el.dataset.meta || '';
        lb.classList.add('open');
      }});
    }});
    lb.addEventListener('click', () => lb.classList.remove('open'));
    document.addEventListener('keydown', e => {{
      if (e.key === 'Escape') lb.classList.remove('open');
    }});

    // ── Pick winner : POST /api/thumbnail_pick_winner with the chosen path
    window.tcPickWinner = async function(btn) {{
      const cell = btn.closest('.tc-thumb');
      if (!cell) return;
      const project = '{_esc(project)}';
      const episode = cell.dataset.ep;
      const path = cell.dataset.url;
      const wasWinner = btn.classList.contains('tc-pick-btn-active');
      btn.disabled = true;
      try {{
        const r = await fetch('/api/thumbnail_pick_winner', {{
          method: 'POST',
          headers: {{'Content-Type': 'application/json'}},
          body: JSON.stringify({{
            project, episode,
            path: wasWinner ? null : path,  // toggle off if already winner
          }}),
        }});
        if (!r.ok) throw new Error(await r.text());
        // Reload to refresh winner highlights
        location.reload();
      }} catch (e) {{
        console.warn('pick winner err', e);
        alert('Erreur : ' + e.message);
        btn.disabled = false;
      }}
    }};
  </script>
</body>
</html>
"""

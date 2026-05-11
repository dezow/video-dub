"""Stock library overview page.

Route ``/stock-library``  — shows every source in the local catalog with:
- name + license + license link
- asset count
- 12 sample thumbnails
- direct link to the source's full grid
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.stock.catalog import db, asset_count  # type: ignore


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


# Provider websites + descriptions (curated)
SOURCE_META = {
    "lucide":            ("https://lucide.dev/",                          "Lucide — fork de Feather, 1700+ icônes outline modernes."),
    "tabler":            ("https://tabler.io/icons",                       "Tabler Icons — 5500+ icônes outline + filled, design system propre."),
    "phosphor":          ("https://phosphoricons.com/",                    "Phosphor Icons — 9000+ icônes, 6 weights (thin → bold + duotone)."),
    "heroicons":         ("https://heroicons.com/",                        "Heroicons — 316 icônes officielles Tailwind, outline + solid."),
    "iconoir":           ("https://iconoir.com/",                          "Iconoir — 1500+ icônes line + solid, esthétique homogène."),
    "bootstrap-icons":   ("https://icons.getbootstrap.com/",                "Bootstrap Icons — 2000+ icônes officielles Bootstrap."),
    "feather":           ("https://feathericons.com/",                     "Feather — 287 icônes minimalistes, le canon outline."),
    "remixicon":         ("https://remixicon.com/",                        "Remix Icon — 3000+ icônes outline + fill, dispo en 24 catégories."),
    "akar":              ("https://akaricons.com/",                        "Akar Icons — 454 icônes outline minimaliste."),
    "humbleicons":       ("https://humbleicons.com/",                      "Humble Icons — 286 icônes outline simples et lisibles."),
    "iconpark":          ("https://iconpark.oceanengine.com/",              "IconPark (ByteDance) — 2600+ illustrations + icônes, multi-style."),
    "cssgg":             ("https://css.gg/",                                "css.gg — 700+ icônes CSS pures, mini, lisibles."),
    "carbon-icons":      ("https://carbondesignsystem.com/guidelines/icons/", "IBM Carbon Icons — 2700+ icônes UI corporate, line + solid."),
    "carbon-pictograms": ("https://carbondesignsystem.com/guidelines/pictograms/", "IBM Carbon Pictograms — 1500+ illustrations vectorielles (style flat coloré)."),
    "undraw":            ("https://undraw.co/",                            "unDraw — 1300+ illustrations flat single-character, transparent bg, customisable color."),
}


def generate_stock_library_page() -> str:
    """List all sources in the catalog with metadata + sample thumbnails."""
    with db() as conn:
        cur = conn.execute(
            "SELECT source, channel, license, COUNT(*) AS n "
            "FROM assets GROUP BY source, channel, license ORDER BY n DESC"
        )
        sources = cur.fetchall()
        total = asset_count(conn)

        # Pull 12 samples per source
        samples_by_src: dict[str, list[dict]] = {}
        for row in sources:
            src = row["source"]
            cur2 = conn.execute(
                "SELECT slug, local_path FROM assets WHERE source = ? "
                "ORDER BY RANDOM() LIMIT 12",
                (src,),
            )
            samples_by_src[src] = [
                {"slug": r["slug"], "lp": r["local_path"]} for r in cur2.fetchall()
            ]

    blocks = []
    for row in sources:
        src = row["source"]
        ch = row["channel"]
        n = row["n"]
        lic = row["license"]
        url, desc = SOURCE_META.get(src, ("", "—"))
        sample_html = "".join(
            f'<div class="sample"><img src="/{_esc(s["lp"])}" loading="lazy" title="{_esc(s["slug"])}"></div>'
            for s in samples_by_src.get(src, [])
        )
        ch_label = {"I": "🎯 Icons", "S": "🎨 Illustrations", "P": "📸 Photos"}.get(ch, ch)
        blocks.append(f"""
<section class="src-block">
  <header>
    <div class="src-title">
      <h2>{_esc(src)}</h2>
      <span class="ch-badge">{_esc(ch_label)}</span>
      <span class="lic">{_esc(lic)}</span>
      {('<a class="site" href="' + _esc(url) + '" target="_blank">↗</a>') if url else ''}
    </div>
    <div class="src-count">{n:,} assets</div>
  </header>
  <p class="src-desc">{_esc(desc)}</p>
  <div class="samples">{sample_html}</div>
</section>
""")

    body = "\n".join(blocks)
    n_sources = len(sources)

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Stock Library — {total} assets / {n_sources} sources</title>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  background: #0e0e10; color: #eee; padding: 0; line-height: 1.5;
}}
.topnav {{
  background: #18181b; padding: 10px 20px;
  display: flex; gap: 14px; align-items: center;
  border-bottom: 1px solid #2a2a2a; position: sticky; top: 0; z-index: 100;
}}
.topnav a {{ color: #aaa; text-decoration: none; font-size: 13px; padding: 4px 8px; border-radius: 4px; }}
.topnav a:hover {{ background: #2a2a2a; color: #fff; }}
.topnav .brand {{ font-weight: 700; color: #FF6A00; }}
h1 {{ padding: 20px 24px 8px; font-size: 22px; font-weight: 700; }}
.intro {{ padding: 0 24px 16px; color: #999; font-size: 14px; }}
.intro strong {{ color: #FF6A00; }}
.src-block {{
  background: #17171a; border: 1px solid #2a2a2a; border-radius: 8px;
  margin: 0 24px 16px; padding: 16px;
}}
.src-block header {{
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 6px;
}}
.src-title {{ display: flex; gap: 10px; align-items: center; }}
.src-title h2 {{ font-size: 18px; font-weight: 700; }}
.ch-badge {{
  background: #2a2a2a; color: #fff; padding: 2px 8px; border-radius: 3px;
  font-size: 11px; font-weight: 600;
}}
.lic {{ color: #00d56a; font-size: 12px; font-weight: 600; padding: 2px 6px; background: rgba(0, 213, 106, .1); border-radius: 3px; }}
.site {{ color: #FF6A00; text-decoration: none; font-size: 14px; }}
.src-count {{ color: #FF6A00; font-size: 16px; font-weight: 700; }}
.src-desc {{ color: #aaa; font-size: 13px; margin-bottom: 12px; }}
.samples {{
  display: grid; grid-template-columns: repeat(12, 1fr); gap: 6px;
}}
.sample {{
  background: #fff; aspect-ratio: 1/1; border-radius: 4px;
  display: flex; align-items: center; justify-content: center;
  padding: 4px; overflow: hidden;
}}
.sample img {{ max-width: 100%; max-height: 100%; }}
</style>
</head>
<body>

<nav class="topnav">
  <span class="brand">▶ Storyboard</span>
  <a href="/">Index</a>
  <a href="/stock-select?project=microlearning_youtube">🎨 Stock Select</a>
  <a href="/stock-library">🗂️ Library</a>
</nav>

<h1>Stock Library</h1>
<p class="intro">
  <strong>{total:,}</strong> assets across <strong>{n_sources}</strong> sources, tous libres de droits (CC0 / MIT / Apache / ISC).
  Mass-downloaded localement. Aucune dépendance API à l'usage.
  Tu peux trier visuellement à <a href="/stock-select?project=microlearning_youtube">/stock-select</a>.
</p>

{body}

</body>
</html>"""

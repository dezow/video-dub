"""YouTube channel viewer — mock-up of the real channel home as a visitor sees it.

Renders a YouTube-FR channel home page from a `channel.json` variant under
``projects/<project>/youtube_preview/variants/<variant>/``. Used to iterate on
the channel's Direction Artistique (name, branding, banner, layout, thumbnails)
**before** publishing for real.

Pattern mirrors ``viewer/pages/sosie_instagram.py``: we render hand-written
HTML/CSS/JS in a single string — no template engine, no framework, easy to
tweak at the pixel level to match a real YouTube page.

Layout
------
1. YouTube top bar (logo + fake search)
2. Channel banner (full-width)
3. Profile header (avatar / name / handle / tagline / stats / subscribe button)
4. Tabs (Accueil active, others decorative)
5. Featured video (large card + caption + play → opens MP4)
6. Sections (each = title + grid of 6 video cards)
7. About modal (toggle button in profile header)

Inputs
------
- ``youtube_preview/active_variant.txt`` — variant name fallback when no query
- ``youtube_preview/variants/<variant>/channel.json``
- ``youtube_preview/variants/<variant>/overrides.json`` (optional)
- All ``scripts/script_*.json`` for per-episode title/description/hashtags
- ``output/output_manifest.json`` for the selected voice MP4 per episode
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


# ── Helpers ──────────────────────────────────────────────────────────────────


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _format_duration(seconds: float | int | None) -> str:
    if not seconds:
        return ""
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    if m >= 60:
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def _description_to_html(desc: str) -> str:
    """Render a YouTube description: line breaks + #hashtag / @mention coloring."""
    lines = []
    for line in desc.split("\n"):
        words = []
        for word in line.split(" "):
            if word.startswith("#") or word.startswith("@"):
                words.append(f'<span class="yt-link">{_esc(word)}</span>')
            elif word.startswith("http://") or word.startswith("https://"):
                words.append(f'<a href="{_esc(word)}" class="yt-link" target="_blank" rel="noopener">{_esc(word)}</a>')
            else:
                words.append(_esc(word))
        lines.append(" ".join(words))
    return "<br>".join(lines)


# ── Data resolution ──────────────────────────────────────────────────────────


def _resolve_active_variant(project: str, requested: str | None) -> str:
    """Return the variant name to render — query param wins, else active_variant.txt."""
    if requested:
        return requested
    active_path = ROOT / "projects" / project / "youtube_preview" / "active_variant.txt"
    if active_path.exists():
        return active_path.read_text(encoding="utf-8").strip().splitlines()[0]
    return "v1_doodle_minimal"


def _list_variants(project: str) -> list[str]:
    """List all variants available under youtube_preview/variants/, excluding _archive."""
    base = ROOT / "projects" / project / "youtube_preview" / "variants"
    if not base.exists():
        return []
    return sorted(
        d.name for d in base.iterdir()
        if d.is_dir() and not d.name.startswith("_")
        and (d / "channel.json").exists()
    )


def _list_episodes(project: str) -> list[dict]:
    """Return an ordered list of episodes with metadata from script + overrides + manifest.

    Each entry::

        {
          "id":           "v02_dopamine",
          "title":        "...",
          "description":  "...",
          "hashtags":     ["#x", ...],
          "duration_s":   312.4,         # from voice_timings JSON if available
          "duration_label": "5:12",
          "thumbnail":    "/projects/.../v02_dopamine.png" or None,
          "mp4_url":      "/projects/.../v02_dopamine_youtube500.mp4" or None,
          "mp4_voice":    "youtube500" or None,
        }
    """
    proj_dir = ROOT / "projects" / project
    scripts_dir = proj_dir / "scripts"
    output_manifest = _read_json(proj_dir / "output" / "output_manifest.json")

    episodes_meta = output_manifest.get("episodes", {})

    items = []
    for script_path in sorted(scripts_dir.glob("script_v*.json")):
        ep_id = script_path.stem.replace("script_", "")
        if ep_id not in episodes_meta and not script_path.exists():
            continue
        script = _read_json(script_path)
        # voice timings → duration
        duration_s = None
        for voice in ("youtube500", "deep600", "deep800"):
            t_path = proj_dir / "segments" / ep_id / f"voice_timings_{voice}.json"
            if t_path.exists():
                t = _read_json(t_path)
                if t.get("total_duration"):
                    duration_s = float(t["total_duration"])
                    break
        # selected MP4 from manifest
        ep_manifest = episodes_meta.get(ep_id, {})
        selected_mp4 = ep_manifest.get("selected") or None
        selected_voice = ep_manifest.get("selected_voice")
        mp4_url = None
        if selected_mp4:
            mp4_path = proj_dir / "output" / selected_mp4
            if mp4_path.exists():
                mp4_url = f"/projects/{project}/output/{selected_mp4}"
        items.append({
            "id": ep_id,
            "title": script.get("title", ""),
            "description_template": script.get("description_template", ""),
            "hashtags": script.get("hashtags", []),
            "thumbnail_concept": script.get("thumbnail_concept", ""),
            "duration_s": duration_s,
            "duration_label": _format_duration(duration_s),
            "mp4_url": mp4_url,
            "mp4_voice": selected_voice,
        })
    return items


def _resolve_episode_meta(ep: dict, overrides: dict, variant_assets_url: str) -> dict:
    """Merge per-episode overrides into base meta and resolve thumbnail URL."""
    ep_id = ep["id"]
    over = overrides.get("episodes", {}).get(ep_id, {})
    title = over.get("title") or ep["title"]
    description = over.get("description") or ep.get("description_template") or ""
    tags = over.get("tags") or ep.get("hashtags") or []
    duration_label = over.get("duration_label") or ep.get("duration_label") or ""
    view_count_displayed = over.get("view_count_displayed") or ""
    uploaded_displayed = over.get("uploaded_displayed") or ""
    thumb_rel = over.get("thumbnail") or f"assets/thumbnails/{ep_id}.png"
    # Check if the file exists under the variant dir (else fall back to placeholder)
    thumb_abs = ROOT / variant_assets_url.lstrip("/").replace(
        f"/projects/{ep_id}", ""
    )  # noqa: not used; we just compute existence below via direct path
    return {
        **ep,
        "title": title,
        "description": description,
        "tags": tags,
        "duration_label": duration_label,
        "view_count_displayed": view_count_displayed,
        "uploaded_displayed": uploaded_displayed,
        "thumb_rel": thumb_rel,
    }


# ── Rendering ────────────────────────────────────────────────────────────────


def _render_video_card(ep: dict, variant_url: str, channel_name: str, style: dict) -> str:
    """Render one YouTube video card (thumbnail + meta below)."""
    thumb_url = f"{variant_url}/{ep['thumb_rel']}"
    # Existence check — fall back to gray placeholder if file missing
    thumb_path = ROOT / thumb_url.lstrip("/")
    has_thumb = thumb_path.exists()
    thumb_html = (
        f'<img src="{thumb_url}" alt="" loading="lazy">'
        if has_thumb
        else f'<div class="yt-thumb-placeholder" aria-label="Thumbnail à générer">'
        f'<span>{_esc(ep["id"])}</span></div>'
    )
    duration_overlay = (
        f'<span class="yt-duration">{_esc(ep["duration_label"])}</span>'
        if style.get("show_duration_overlay") and ep["duration_label"]
        else ""
    )
    # Hover preview MP4 (muted, 2 s loop)
    hover_video = (
        f'<video class="yt-hover-video" muted playsinline preload="none" '
        f'data-mp4="{_esc(ep["mp4_url"])}"></video>'
        if ep.get("mp4_url") else ""
    )
    meta_line = []
    if style.get("show_view_count") and ep.get("view_count_displayed"):
        meta_line.append(_esc(ep["view_count_displayed"]))
    if style.get("show_upload_age") and ep.get("uploaded_displayed"):
        meta_line.append(_esc(ep["uploaded_displayed"]))
    meta_html = " • ".join(meta_line)
    return f"""
<div class="yt-card" data-ep="{_esc(ep['id'])}" data-mp4="{_esc(ep.get('mp4_url') or '')}">
  <div class="yt-thumb">
    {thumb_html}
    {hover_video}
    {duration_overlay}
  </div>
  <div class="yt-card-meta">
    <div class="yt-card-title" title="{_esc(ep['title'])}">{_esc(ep['title'])}</div>
    <div class="yt-card-channel">{_esc(channel_name)}</div>
    <div class="yt-card-stats">{meta_html}</div>
  </div>
</div>
""".strip()


def _render_section(title: str, cards_html: str) -> str:
    return f"""
<section class="yt-section">
  <h2 class="yt-section-title">{_esc(title)}</h2>
  <div class="yt-grid">{cards_html}</div>
</section>
""".strip()


def _render_featured(ep: dict | None, caption: str, variant_url: str,
                     channel_name: str) -> str:
    if not ep:
        return ""
    thumb_url = f"{variant_url}/{ep['thumb_rel']}"
    has_thumb = (ROOT / thumb_url.lstrip("/")).exists()
    thumb_html = (
        f'<img src="{thumb_url}" alt="">'
        if has_thumb
        else f'<div class="yt-thumb-placeholder yt-thumb-placeholder-big">'
        f'<span>{_esc(ep["id"])}</span></div>'
    )
    return f"""
<section class="yt-featured" data-ep="{_esc(ep['id'])}" data-mp4="{_esc(ep.get('mp4_url') or '')}">
  <div class="yt-featured-thumb">
    {thumb_html}
    <button class="yt-play-btn" aria-label="Lire la vidéo featured">▶</button>
  </div>
  <div class="yt-featured-meta">
    <div class="yt-featured-caption">{_esc(caption)}</div>
    <h1 class="yt-featured-title">{_esc(ep['title'])}</h1>
    <div class="yt-featured-channel">{_esc(channel_name)}</div>
    <div class="yt-featured-desc">{_description_to_html(ep['description'][:300])}</div>
  </div>
</section>
""".strip()


# ── Main entry point ─────────────────────────────────────────────────────────


def generate_youtube_channel_page(project: str, variant: str | None = None) -> str:
    """Generate the full HTML for the YouTube channel mockup."""
    variant_name = _resolve_active_variant(project, variant)
    variant_dir = ROOT / "projects" / project / "youtube_preview" / "variants" / variant_name
    variant_url = f"/projects/{project}/youtube_preview/variants/{variant_name}"
    all_variants = _list_variants(project)

    channel = _read_json(variant_dir / "channel.json")
    overrides = _read_json(variant_dir / "overrides.json")

    if not channel:
        return f"<h1>Variant introuvable : {_esc(variant_name)}</h1><p>Cherché dans : <code>{_esc(str(variant_dir))}</code></p>"

    identity = channel.get("identity", {})
    branding = channel.get("branding", {})
    stats = channel.get("stats_displayed", {})
    about = channel.get("about", {})
    layout = channel.get("homepage_layout", {})
    card_style = channel.get("video_card_style", {})

    channel_name = identity.get("channel_name", "—")
    handle = identity.get("handle", "")
    tagline = identity.get("tagline", "")
    accent = branding.get("accent_color", "#FF0000")
    primary = branding.get("primary_color", "#000000")
    profile_pic_url = f"{variant_url}/{branding.get('profile_pic', 'assets/profile_pic.png')}"
    banner_url = f"{variant_url}/{branding.get('banner', 'assets/banner.png')}"
    has_profile_pic = (ROOT / profile_pic_url.lstrip("/")).exists()
    has_banner = (ROOT / banner_url.lstrip("/")).exists()

    # Episodes : merge overrides
    eps_raw = _list_episodes(project)
    eps_by_id = {
        e["id"]: _resolve_episode_meta(e, overrides, variant_url)
        for e in eps_raw
    }

    # Featured video
    featured_id = layout.get("featured_video")
    featured_ep = eps_by_id.get(featured_id) if featured_id else None
    featured_caption = layout.get("featured_video_caption", "")
    featured_html = _render_featured(featured_ep, featured_caption, variant_url, channel_name)

    # Sections
    sections_html = []
    for sec in layout.get("sections", []):
        title = sec.get("title", "")
        sec_type = sec.get("type", "videos_recent")
        if sec_type == "videos_recent":
            limit = int(sec.get("limit", 6))
            picked = list(eps_by_id.values())[:limit]
        elif sec_type == "playlist":
            picked = [eps_by_id[i] for i in sec.get("video_ids", []) if i in eps_by_id]
        else:
            picked = []
        if not picked:
            continue
        cards_html = "\n".join(
            _render_video_card(ep, variant_url, channel_name, card_style)
            for ep in picked
        )
        sections_html.append(_render_section(title, cards_html))

    # About modal content
    about_links_html = "".join(
        f'<a class="yt-about-link" href="{_esc(l.get("url", ""))}" target="_blank" rel="noopener">'
        f'{_esc(l.get("label", ""))}</a>'
        for l in about.get("links", [])
    )
    topics_html = " · ".join(_esc(t) for t in about.get("topics", []))

    banner_block = (
        f'<img class="yt-banner-img" src="{banner_url}" alt="">'
        if has_banner
        else f'<div class="yt-banner-placeholder">Banner à fournir — {branding.get("banner", "assets/banner.png")} · 2560×1440 px</div>'
    )
    avatar_block = (
        f'<img class="yt-avatar-img" src="{profile_pic_url}" alt="">'
        if has_profile_pic
        else f'<div class="yt-avatar-placeholder" style="background:{_esc(accent)}">'
             f'<span>{_esc(channel_name[:1] or "?")}</span></div>'
    )

    return _render_page_html(
        project=project,
        variant_name=variant_name,
        all_variants=all_variants,
        accent=accent,
        primary=primary,
        channel_name=channel_name,
        handle=handle,
        tagline=tagline,
        banner_block=banner_block,
        avatar_block=avatar_block,
        stats=stats,
        about=about,
        about_links_html=about_links_html,
        topics_html=topics_html,
        featured_html=featured_html,
        sections_html="\n".join(sections_html),
    )


# ── HTML template ────────────────────────────────────────────────────────────


def _render_page_html(**ctx) -> str:
    """Bundle the final page HTML/CSS/JS. Faithful to YouTube light mode —
    the brand orange ONLY appears inside the user-supplied banner / PP /
    thumbnails, never in YouTube's own UI chrome (subscribe button stays
    black, search bar stays grey, etc.).

    `color-scheme: light` is set explicitly so user agents that auto-flip
    forms / scrollbars / form controls based on the OS preference don't
    leak dark-mode chrome into our preview."""
    project = ctx["project"]
    variant_name = ctx["variant_name"]
    all_variants = ctx.get("all_variants", [variant_name])
    # Variant switcher (chip pills, top-right of the topbar)
    variant_chips = "".join(
        f'<a class="yt-variant-chip {"active" if v == variant_name else ""}" '
        f'href="/youtube?project={_esc(project)}&variant={_esc(v)}">{_esc(v)}</a>'
        for v in all_variants
    )
    return f"""<!doctype html>
<html lang="fr" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>{_esc(ctx["channel_name"])} — chaîne YouTube (preview)</title>
<style>
  html {{ color-scheme: light only; }}
  /* Force light mode regardless of OS prefers-color-scheme */
  @media (prefers-color-scheme: dark) {{
    html, body {{ color-scheme: light; background: #ffffff; color: #0f0f0f; }}
  }}
  /* ── YouTube light-mode palette (matches youtube.com 2025) ────────── */
  :root {{
    --yt-bg:           #ffffff;
    --yt-surface:      #f8f8f8;
    --yt-border:       #e5e5e5;
    --yt-text:         #0f0f0f;
    --yt-text-2:       #606060;     /* secondary grey */
    --yt-chip:         #f2f2f2;     /* default button bg */
    --yt-chip-hover:   #e5e5e5;
    --yt-subscribe-bg: #0f0f0f;     /* "S'abonner" = black on light */
    --yt-subscribe-fg: #ffffff;
    --yt-red:          #cc0000;     /* the only red */
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ height: 100%; }}
  body {{
    font-family: 'Roboto', 'Arial', system-ui, sans-serif;
    background: var(--yt-bg); color: var(--yt-text);
    min-height: 100vh; line-height: 1.4;
    -webkit-font-smoothing: antialiased;
  }}

  /* ── Top bar ──────────────────────────────────────────────────────── */
  .yt-topbar {{
    position: sticky; top: 0; z-index: 100;
    display: flex; align-items: center; gap: 16px;
    height: 56px; padding: 0 16px;
    background: var(--yt-bg);
  }}
  .yt-burger {{
    width: 40px; height: 40px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    color: var(--yt-text); cursor: not-allowed; font-size: 20px;
  }}
  .yt-logo {{
    display: flex; align-items: center; gap: 4px;
    font-weight: 600; font-size: 20px; letter-spacing: -0.5px;
    color: var(--yt-text);
  }}
  .yt-logo-icon {{
    background: var(--yt-red); color: white;
    width: 28px; height: 20px;
    display: inline-flex; align-items: center; justify-content: center;
    border-radius: 6px; font-size: 13px; line-height: 1;
  }}
  .yt-search {{
    flex: 1; max-width: 540px; margin: 0 24px;
    display: flex; align-items: stretch;
    border: 1px solid var(--yt-border); border-radius: 999px;
    background: var(--yt-bg); overflow: hidden;
  }}
  .yt-search input {{
    flex: 1; padding: 0 16px;
    background: transparent; border: 0;
    color: var(--yt-text); font-size: 14px;
    pointer-events: none;
  }}
  .yt-search-btn {{
    padding: 0 20px; min-width: 64px;
    background: var(--yt-chip); border: 0; border-left: 1px solid var(--yt-border);
    color: var(--yt-text-2); cursor: not-allowed;
  }}
  .yt-preview-badge {{
    margin-left: auto;
    padding: 4px 10px; border-radius: 999px;
    background: var(--yt-chip); color: var(--yt-text-2);
    font-size: 11px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.5px;
  }}

  /* ── Banner ───────────────────────────────────────────────────────── */
  .yt-banner {{
    width: 100%; max-width: 2160px; margin: 0 auto;
    padding: 16px 24px 0;
  }}
  .yt-banner-inner {{
    width: 100%; aspect-ratio: 1546 / 240;
    border-radius: 12px; overflow: hidden;
    background: var(--yt-surface);
  }}
  .yt-banner-img {{ width: 100%; height: 100%; object-fit: cover; }}
  .yt-banner-placeholder {{
    width: 100%; height: 100%;
    display: flex; align-items: center; justify-content: center;
    color: var(--yt-text-2); font-style: italic;
  }}

  /* ── Profile header ───────────────────────────────────────────────── */
  .yt-profile {{
    max-width: 2160px; margin: 0 auto;
    padding: 24px 24px 0;
    display: flex; gap: 32px; align-items: flex-start;
  }}
  .yt-avatar {{
    width: 128px; height: 128px; border-radius: 50%;
    overflow: hidden; flex-shrink: 0;
  }}
  @media (min-width: 1280px) {{
    .yt-avatar {{ width: 160px; height: 160px; }}
  }}
  .yt-avatar-img {{ width: 100%; height: 100%; object-fit: cover; }}
  .yt-avatar-placeholder {{
    width: 100%; height: 100%;
    display: flex; align-items: center; justify-content: center;
    color: white; font-size: 56px; font-weight: 700;
  }}
  .yt-profile-info {{ flex: 1; min-width: 0; }}
  .yt-channel-name {{
    font-size: 36px; font-weight: 700; line-height: 1.1;
    margin-bottom: 8px; color: var(--yt-text);
    display: flex; align-items: center; gap: 6px;
  }}
  .yt-verified {{ color: var(--yt-text-2); font-size: 16px; }}
  .yt-channel-meta-row {{
    font-size: 14px; color: var(--yt-text-2);
    margin-bottom: 4px;
  }}
  .yt-channel-meta-row .yt-handle {{
    color: var(--yt-text); font-weight: 500;
  }}
  .yt-tagline {{
    font-size: 14px; color: var(--yt-text-2);
    margin-bottom: 4px;
  }}
  .yt-description-short {{
    font-size: 14px; color: var(--yt-text);
    margin-bottom: 12px;
  }}
  .yt-actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  .yt-btn {{
    padding: 0 16px; height: 36px;
    border-radius: 999px;
    font-family: inherit; font-size: 14px; font-weight: 500;
    border: 0; cursor: pointer;
    display: inline-flex; align-items: center; gap: 6px;
    transition: background .12s;
  }}
  .yt-btn-subscribe {{
    background: var(--yt-subscribe-bg); color: var(--yt-subscribe-fg);
  }}
  .yt-btn-subscribe:hover {{ background: #272727; }}
  .yt-btn-secondary {{
    background: var(--yt-chip); color: var(--yt-text);
  }}
  .yt-btn-secondary:hover {{ background: var(--yt-chip-hover); }}
  .yt-btn-outline {{
    background: transparent; color: var(--yt-text);
    border: 1px solid var(--yt-border);
    padding: 0 14px; height: 36px;
  }}
  .yt-btn-outline:hover {{ background: var(--yt-chip); }}
  .yt-more-link {{
    color: var(--yt-text); font-weight: 600;
    margin-left: 4px; cursor: pointer;
  }}
  .yt-more-link:hover {{ text-decoration: underline; }}
  .yt-verified {{ color: var(--yt-text-2); font-size: 16px; margin-left: 4px; }}

  /* ── Tabs ─────────────────────────────────────────────────────────── */
  .yt-tabs-wrap {{
    max-width: 2160px; margin: 16px auto 0;
    padding: 0 24px; border-bottom: 1px solid var(--yt-border);
  }}
  .yt-tabs {{
    display: flex; gap: 24px; overflow-x: auto;
  }}
  .yt-tab {{
    padding: 12px 4px; font-size: 14px; font-weight: 500;
    color: var(--yt-text-2); cursor: not-allowed;
    border-bottom: 2px solid transparent; white-space: nowrap;
  }}
  .yt-tab.active {{
    color: var(--yt-text); border-bottom-color: var(--yt-text);
    cursor: default; font-weight: 600;
  }}

  /* ── Featured ─────────────────────────────────────────────────────── */
  .yt-featured {{
    max-width: 2160px; margin: 24px auto;
    padding: 0 24px;
    display: grid;
    grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    gap: 24px; align-items: start;
    cursor: pointer;
  }}
  .yt-featured-thumb {{
    position: relative; aspect-ratio: 16/9;
    border-radius: 12px; overflow: hidden;
    background: var(--yt-surface);
  }}
  .yt-featured-thumb img {{ width: 100%; height: 100%; object-fit: cover; }}
  .yt-thumb-placeholder, .yt-thumb-placeholder-big {{
    width: 100%; height: 100%;
    display: flex; align-items: center; justify-content: center;
    background: repeating-linear-gradient(45deg, #ececec, #ececec 10px, #f5f5f5 10px, #f5f5f5 20px);
    color: var(--yt-text-2); font-family: monospace; font-size: 14px;
  }}
  .yt-thumb-placeholder-big {{ font-size: 18px; }}
  .yt-play-btn {{
    position: absolute; left: 50%; top: 50%;
    transform: translate(-50%, -50%);
    width: 68px; height: 48px; border-radius: 12px;
    background: rgba(0,0,0,0.85); color: white;
    border: 0; font-size: 24px; cursor: pointer;
    display: flex; align-items: center; justify-content: center;
  }}
  .yt-play-btn:hover {{ background: var(--yt-red); }}
  .yt-featured-caption {{
    color: var(--yt-text-2); font-weight: 600; font-size: 12px;
    text-transform: uppercase; letter-spacing: 0.5px;
    margin-bottom: 8px;
  }}
  .yt-featured-title {{
    font-size: 22px; font-weight: 600; margin-bottom: 8px;
    line-height: 1.25; color: var(--yt-text);
  }}
  .yt-featured-channel {{
    font-size: 13px; color: var(--yt-text-2); margin-bottom: 12px;
  }}
  .yt-featured-desc {{
    font-size: 14px; color: var(--yt-text-2);
    max-height: 200px; overflow: hidden;
  }}

  /* ── Sections + cards ─────────────────────────────────────────────── */
  .yt-section {{
    max-width: 2160px; margin: 32px auto;
    padding: 0 24px;
  }}
  .yt-section-title {{
    font-size: 16px; font-weight: 700; margin-bottom: 16px;
    color: var(--yt-text);
  }}
  .yt-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 24px 16px;
  }}

  .yt-card {{ cursor: pointer; }}
  .yt-thumb {{
    position: relative; aspect-ratio: 16/9;
    border-radius: 12px; overflow: hidden;
    background: var(--yt-surface);
    margin-bottom: 12px;
  }}
  .yt-thumb img {{
    width: 100%; height: 100%; object-fit: cover;
    transition: border-radius .15s;
  }}
  .yt-card:hover .yt-thumb {{ border-radius: 0; }}
  .yt-card:hover .yt-thumb img {{ border-radius: 0; }}
  .yt-hover-video {{
    position: absolute; inset: 0;
    width: 100%; height: 100%;
    object-fit: cover;
    opacity: 0; transition: opacity .2s;
    pointer-events: none;
  }}
  .yt-card:hover .yt-hover-video.loaded {{ opacity: 1; }}
  .yt-duration {{
    position: absolute; right: 8px; bottom: 8px;
    background: rgba(0,0,0,0.85); color: white;
    padding: 2px 4px; border-radius: 4px;
    font-size: 12px; font-weight: 500;
  }}
  .yt-card-meta {{ padding: 0 4px; }}
  .yt-card-title {{
    font-size: 14px; font-weight: 500;
    line-height: 1.4; margin-bottom: 4px;
    color: var(--yt-text);
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
    overflow: hidden;
  }}
  .yt-card-channel {{
    font-size: 12px; color: var(--yt-text-2);
    margin-bottom: 2px;
  }}
  .yt-card-stats {{
    font-size: 12px; color: var(--yt-text-2);
  }}

  /* ── Modals ───────────────────────────────────────────────────────── */
  .yt-modal-backdrop {{
    position: fixed; inset: 0; background: rgba(0,0,0,0.75);
    display: none; align-items: center; justify-content: center;
    z-index: 200;
  }}
  .yt-modal-backdrop.open {{ display: flex; }}
  .yt-modal-content {{
    width: min(960px, 92vw); max-height: 90vh;
    background: var(--yt-bg); border-radius: 12px;
    overflow: hidden; display: flex; flex-direction: column;
    color: var(--yt-text);
  }}
  .yt-modal-content video {{
    width: 100%; aspect-ratio: 16/9; background: black;
  }}
  .yt-modal-meta {{ padding: 16px 20px; overflow-y: auto; }}
  .yt-modal-meta h2 {{ font-size: 18px; margin-bottom: 8px; }}
  .yt-modal-close {{
    position: absolute; right: 16px; top: 16px;
    background: rgba(0,0,0,0.6); color: white;
    border: 0; width: 36px; height: 36px;
    border-radius: 50%; cursor: pointer;
    font-size: 18px; line-height: 1;
  }}

  .yt-link {{ color: #065fd4; }}
  a {{ color: var(--yt-text); text-decoration: none; }}

  /* About modal */
  .yt-about-section {{ margin-bottom: 20px; }}
  .yt-about-section h3 {{
    font-size: 13px; color: var(--yt-text-2);
    text-transform: uppercase; letter-spacing: 0.5px;
    margin-bottom: 6px;
  }}
  .yt-about-section p {{ font-size: 14px; color: var(--yt-text); }}
  .yt-about-link {{
    display: inline-block; margin-right: 12px;
    color: var(--yt-text); font-size: 14px;
    border-bottom: 1px solid var(--yt-border);
    padding-bottom: 1px;
  }}

  /* Variant switcher (chip pills in topbar — review-only) */
  .yt-variant-switcher {{
    display: flex; gap: 6px; align-items: center;
    margin-left: auto; padding-left: 16px;
    border-left: 1px solid var(--yt-border);
  }}
  .yt-variant-switcher-label {{
    font-size: 11px; color: var(--yt-text-2);
    text-transform: uppercase; letter-spacing: 0.5px;
    margin-right: 4px;
  }}
  .yt-variant-chip {{
    padding: 4px 10px; border-radius: 999px;
    background: var(--yt-chip); color: var(--yt-text);
    font-size: 12px; font-weight: 500;
    text-decoration: none; border: 1px solid var(--yt-border);
    transition: background .12s;
  }}
  .yt-variant-chip:hover {{ background: var(--yt-chip-hover); }}
  .yt-variant-chip.active {{
    background: var(--yt-text); color: white;
    border-color: var(--yt-text);
  }}

  /* Review-only footer (small, unobtrusive) */
  .yt-review-footer {{
    max-width: 2160px; margin: 48px auto 24px;
    padding: 16px 24px; border-top: 1px dashed var(--yt-border);
    color: var(--yt-text-2); font-size: 11px;
  }}
  .yt-review-footer code {{
    background: var(--yt-chip); padding: 1px 6px; border-radius: 4px;
    color: var(--yt-text); font-size: 11px;
  }}
</style>
</head>
<body>

<header class="yt-topbar">
  <span class="yt-burger" aria-hidden="true">☰</span>
  <span class="yt-logo">
    <span class="yt-logo-icon">▶</span>
    <span>YouTube</span>
  </span>
  <div class="yt-search">
    <input placeholder="Rechercher" disabled>
    <button class="yt-search-btn" disabled aria-label="Rechercher">🔍</button>
  </div>
  <div class="yt-variant-switcher" role="group" aria-label="Variant DA">
    <span class="yt-variant-switcher-label">DA</span>
    {variant_chips}
  </div>
</header>

<div class="yt-banner">
  <div class="yt-banner-inner">
    {ctx["banner_block"]}
  </div>
</div>

<section class="yt-profile">
  <div class="yt-avatar">{ctx["avatar_block"]}</div>
  <div class="yt-profile-info">
    <h1 class="yt-channel-name">
      <span>{_esc(ctx["channel_name"])}</span>
      <span class="yt-verified" title="Vérifié" aria-hidden="true">✓</span>
    </h1>
    <div class="yt-channel-meta-row">
      <span class="yt-handle">{_esc(ctx["handle"])}</span>
      &nbsp;·&nbsp; <strong>{_esc(ctx["stats"].get("subscribers", "0"))}</strong> abonnés
      &nbsp;·&nbsp; <strong>{_esc(str(ctx["stats"].get("video_count", 0)))}</strong> vidéos
    </div>
    {f'<div class="yt-tagline">{_esc(ctx["tagline"])}</div>' if ctx["tagline"] else ""}
    <div class="yt-description-short">
      {_description_to_html(ctx["about"].get("description_short", ""))}
      <a href="#" id="yt-about-btn" class="yt-more-link">…plus</a>
    </div>
    <div class="yt-actions">
      <button class="yt-btn yt-btn-subscribe">S'abonner</button>
      <button class="yt-btn yt-btn-outline">Rejoindre</button>
    </div>
  </div>
</section>

<div class="yt-tabs-wrap">
  <nav class="yt-tabs">
    <span class="yt-tab active">Accueil</span>
    <span class="yt-tab">Vidéos</span>
    <span class="yt-tab">Shorts</span>
    <span class="yt-tab">Playlists</span>
    <span class="yt-tab">Communauté</span>
    <span class="yt-tab">À propos</span>
  </nav>
</div>

{ctx["featured_html"]}

{ctx["sections_html"]}

<div class="yt-review-footer">
  Preview · variant <code>{_esc(variant_name)}</code> · édite <code>channel.json</code> du variant et recharge.
</div>

<!-- Video player modal -->
<div class="yt-modal-backdrop" id="yt-player-modal">
  <div class="yt-modal-content" style="position:relative;">
    <button class="yt-modal-close" id="yt-player-close">×</button>
    <video id="yt-player-video" controls></video>
    <div class="yt-modal-meta">
      <h2 id="yt-player-title"></h2>
      <div id="yt-player-desc" style="font-size:14px; color:var(--yt-text-2); white-space:pre-wrap;"></div>
    </div>
  </div>
</div>

<!-- About modal -->
<div class="yt-modal-backdrop" id="yt-about-modal">
  <div class="yt-modal-content" style="position:relative; max-width:680px;">
    <button class="yt-modal-close" id="yt-about-close">×</button>
    <div class="yt-modal-meta">
      <h2>À propos de {_esc(ctx["channel_name"])}</h2>
      <div class="yt-about-section">
        <h3>Description</h3>
        <p>{_description_to_html(ctx["about"].get("description_full", "") or ctx["about"].get("description_short", ""))}</p>
      </div>
      <div class="yt-about-section">
        <h3>Statistiques</h3>
        <p>{_esc(ctx["stats"].get("subscribers", "0"))} abonnés ·
        {_esc(str(ctx["stats"].get("video_count", 0)))} vidéos ·
        {_esc(ctx["stats"].get("view_count", "—"))} vues</p>
        <p style="color:var(--yt-text-2);">{_esc(ctx["stats"].get("joined_at_displayed", ""))}</p>
      </div>
      <div class="yt-about-section">
        <h3>Coordonnées</h3>
        <p>{_esc(ctx["about"].get("business_email", "—"))}</p>
        <p style="color:var(--yt-text-2);">{_esc(ctx["about"].get("country", ""))}</p>
      </div>
      <div class="yt-about-section">
        <h3>Liens</h3>
        <div>{ctx["about_links_html"] or "<p style='color:var(--yt-text-2);'>—</p>"}</div>
      </div>
      <div class="yt-about-section">
        <h3>Sujets</h3>
        <p>{ctx["topics_html"]}</p>
      </div>
    </div>
  </div>
</div>

<script>
(() => {{
  const playerModal = document.getElementById('yt-player-modal');
  const playerVideo = document.getElementById('yt-player-video');
  const playerTitle = document.getElementById('yt-player-title');
  const playerDesc = document.getElementById('yt-player-desc');
  const aboutModal = document.getElementById('yt-about-modal');

  function openPlayer(mp4, title, desc) {{
    if (!mp4) return;
    playerVideo.src = mp4;
    playerTitle.textContent = title || '';
    playerDesc.textContent = desc || '';
    playerModal.classList.add('open');
    playerVideo.play().catch(() => {{}});
  }}
  function closePlayer() {{
    playerVideo.pause();
    playerVideo.removeAttribute('src');
    playerVideo.load();
    playerModal.classList.remove('open');
  }}
  document.getElementById('yt-player-close').addEventListener('click', closePlayer);
  playerModal.addEventListener('click', e => {{ if (e.target === playerModal) closePlayer(); }});

  // Card / featured click → open player
  document.querySelectorAll('.yt-card, .yt-featured').forEach(el => {{
    el.addEventListener('click', () => {{
      const mp4 = el.dataset.mp4;
      const title = el.querySelector('.yt-card-title, .yt-featured-title')?.textContent || '';
      openPlayer(mp4, title, '');
    }});
  }});

  // Hover preview: load + autoplay 2 s on hover, then pause
  document.querySelectorAll('.yt-card').forEach(card => {{
    const video = card.querySelector('.yt-hover-video');
    if (!video || !video.dataset.mp4) return;
    let timer = null;
    card.addEventListener('mouseenter', () => {{
      if (!video.src) {{
        video.src = video.dataset.mp4;
        video.addEventListener('loadeddata', () => video.classList.add('loaded'), {{ once: true }});
      }}
      video.currentTime = 0;
      video.play().catch(() => {{}});
      timer = setTimeout(() => video.pause(), 2200);
    }});
    card.addEventListener('mouseleave', () => {{
      if (timer) clearTimeout(timer);
      video.pause();
      video.classList.remove('loaded');
    }});
  }});

  // About modal
  document.getElementById('yt-about-btn').addEventListener('click', () => aboutModal.classList.add('open'));
  document.getElementById('yt-about-close').addEventListener('click', () => aboutModal.classList.remove('open'));
  aboutModal.addEventListener('click', e => {{ if (e.target === aboutModal) aboutModal.classList.remove('open'); }});

  document.addEventListener('keydown', e => {{
    if (e.key === 'Escape') {{
      closePlayer();
      aboutModal.classList.remove('open');
    }}
  }});
}})();
</script>

</body>
</html>
"""

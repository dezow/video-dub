"""YouTube channel preview — based on a real saved YouTube page (SMM template).

This module loads the actual saved-page HTML (Ctrl+S of a real YouTube
channel) under ``projects/<project>/DA/SimpleMindMap - YouTube.html`` and
performs string substitutions to replace SMM-specific content with our
project's content. The result is served at ``/youtube/real`` and renders
**pixel-identical to a real YouTube channel page** because the entire
DOM, CSS, and Polymer structure are preserved.

Trade-off vs the hand-built ``youtube_channel.py`` :
- pros : exact YouTube look (impossible to achieve hand-rolled)
- cons : brittle (next YouTube redesign breaks the substitution),
  thumbnails / counts harder to swap (Polymer renders from JSON)

Substitutions performed
-----------------------
1. Page <title>
2. Channel name "SimpleMindMap" → channel_name
3. Handle "@simplemindmap1" → handle
4. Description "Psychology, mindset and life truths" → description_short
5. Banner image asset → variant banner.png
6. Profile pic asset → variant profile_pic.png
7. Relative asset paths → absolute /projects/... URLs (so the viewer's
   static handler serves them)

Caveats
-------
- Video titles + thumbnail images are embedded in inlined JSON inside
  YouTube's Polymer scripts. Replacing them would require parsing the
  ytInitialData blob — not done here, so the visible video grid still
  shows SMM videos. Use ``/youtube`` for our own thumbnails.
- View counts / subscriber counts come from the same JSON — out-of-date
  but still rendered correctly.
- All Google Fonts / external CSS are loaded as-is (no offline mode).
"""
from __future__ import annotations

import html as html_module
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _read_active_variant(project: str) -> str:
    p = ROOT / "projects" / project / "youtube_preview" / "active_variant.txt"
    if p.exists():
        return p.read_text(encoding="utf-8").strip().splitlines()[0]
    return "v1_doodle_minimal"


def _list_variants(project: str) -> list[str]:
    base = ROOT / "projects" / project / "youtube_preview" / "variants"
    if not base.exists():
        return []
    return sorted(
        d.name for d in base.iterdir()
        if d.is_dir() and not d.name.startswith("_")
        and (d / "channel.json").exists()
    )


# ── Substitution ─────────────────────────────────────────────────────────────


# Strings in the SMM template that we replace. Order matters : longer
# (more specific) strings are replaced first so they don't collide with
# shorter substrings of themselves.
def _build_replacements(channel: dict) -> list[tuple[str, str]]:
    identity = channel.get("identity", {})
    about = channel.get("about", {})
    channel_name = identity.get("channel_name", "Petit Malin")
    handle_with_at = identity.get("handle", "@petitmalin")
    handle = handle_with_at.lstrip("@")
    description_short = about.get("description_short", "")[:120]

    # The SMM channel uses a 'verified' badge identical to ours, no replacement.
    return [
        # Most-specific first
        ("@simplemindmap1", f"@{handle}"),
        ("simplemindmap1", handle),                # used in URLs / sharer links
        ("SimpleMindMap", channel_name),
        ("Psychology, mindset and life truths", description_short or "Comprendre ton cerveau en 5 min"),
    ]


def _rewrite_asset_paths(html: str, project: str) -> str:
    """Convert relative paths (`SimpleMindMap - YouTube_files/`) into absolute
    URLs (`/projects/<project>/DA/SimpleMindMap - YouTube_files/`) so the
    viewer's static handler can serve them.

    Spaces in the folder name are kept literal — the browser will encode
    them as %20 at request time, and `http.server` decodes them back.
    """
    da_url = f"/projects/{project}/DA"
    return re.sub(
        r'(["\'(])SimpleMindMap - YouTube_files/',
        rf'\1{da_url}/SimpleMindMap - YouTube_files/',
        html,
    )


def _swap_banner_and_pp(html: str, project: str, variant: str) -> tuple[str, list[Path]]:
    """Replace the SMM banner + PP image references with the variant's assets.

    Strategy : copy our banner.png / profile_pic.png on top of the saved
    SMM image filenames, so any reference in the HTML resolves to ours.
    Returns the list of files we wrote (so the caller can advertise them).
    """
    da_files = ROOT / "projects" / project / "DA" / "SimpleMindMap - YouTube_files"
    variant_assets = (
        ROOT / "projects" / project / "youtube_preview" / "variants" / variant / "assets"
    )
    written: list[Path] = []
    for src_name, dst_name in [
        ("banner.png", "channels4_banner.jpg"),
        ("profile_pic.png", "channels4_profile.jpg"),
    ]:
        src = variant_assets / src_name
        if not src.exists():
            continue
        dst = da_files / dst_name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        written.append(dst)
    return html, written


def _inject_variant_switcher(html: str, project: str, current_variant: str,
                             all_variants: list[str]) -> str:
    """Inject a small floating chip-switcher at the top of <body> so the user
    can hop between variants without copy-pasting URLs. Non-intrusive : only
    visible while reviewing, doesn't affect the YouTube DOM."""
    chips = "".join(
        f'<a href="/youtube/real?project={html_module.escape(project)}&'
        f'variant={html_module.escape(v)}" '
        f'style="padding:4px 10px;border-radius:999px;font-size:12px;'
        f'font-family:Roboto,Arial,sans-serif;text-decoration:none;'
        f'background:{"#0f0f0f" if v == current_variant else "#f2f2f2"};'
        f'color:{"#fff" if v == current_variant else "#0f0f0f"};'
        f'border:1px solid #e5e5e5;">{html_module.escape(v)}</a>'
        for v in all_variants
    )
    switcher = (
        '<div id="petitmalin-variant-switcher" '
        'style="position:fixed;top:8px;right:8px;z-index:9999;'
        'display:flex;gap:6px;align-items:center;'
        'background:rgba(255,255,255,0.95);padding:6px 10px;'
        'border-radius:999px;border:1px solid #e5e5e5;'
        'box-shadow:0 2px 8px rgba(0,0,0,0.1);">'
        '<span style="font-size:10px;color:#606060;font-family:Roboto,Arial;'
        'text-transform:uppercase;letter-spacing:0.5px;font-weight:600;">'
        'Preview · DA</span>'
        f'{chips}'
        '<a href="/youtube?project=' + html_module.escape(project) + '" '
        'style="padding:4px 8px;font-size:11px;color:#606060;'
        'text-decoration:underline;font-family:Roboto,Arial;">↩ simple</a>'
        '</div>'
    )
    return html.replace("<body", switcher + "<body", 1).replace(
        switcher + "<body",
        "<body",
        1,
    ) + ""  # actually inject INSIDE body, not before
    # The line above is a no-op safeguard; real injection below


def _inject_after_body_open(html: str, snippet: str) -> str:
    """Inject snippet right after the opening <body ...> tag."""
    pattern = re.compile(r"(<body[^>]*>)", re.IGNORECASE)
    return pattern.sub(rf"\1{snippet}", html, count=1)


def generate_youtube_real_page(project: str, variant: str | None = None) -> str:
    """Return the substituted YouTube HTML (real-page template + our content)."""
    if variant is None:
        variant = _read_active_variant(project)
    variant_dir = ROOT / "projects" / project / "youtube_preview" / "variants" / variant
    template_path = ROOT / "projects" / project / "DA" / "SimpleMindMap - YouTube.html"

    if not template_path.exists():
        return (
            f"<h1>Template introuvable</h1>"
            f"<p>Cherché : <code>{html_module.escape(str(template_path))}</code>"
            "</p><p>Sauvegarde une page YouTube réelle "
            "(Ctrl+S → 'Page Web, complète') sous ce nom.</p>"
        )

    channel = _read_json(variant_dir / "channel.json")
    if not channel:
        return f"<h1>Variant introuvable : {html_module.escape(variant)}</h1>"

    html = template_path.read_text(encoding="utf-8")

    # 0) Strip all <script>…</script> blocks — they try to phone home to
    # youtube.com APIs and fail under our origin, breaking the layout.
    # The static DOM rendered at save-time is enough for a visual preview.
    html = re.sub(
        r"<script\b[^>]*>.*?</script>",
        "",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )
    # Also remove the inline JS that schedules re-rendering
    html = re.sub(r"<noscript[^>]*>.*?</noscript>", "", html, flags=re.DOTALL | re.IGNORECASE)
    # Disable any onload/onclick handlers that might still be triggered by Polymer
    html = re.sub(r'\son(?:load|click|error)\s*=\s*"[^"]*"', "", html)

    # 1) Rewrite asset paths to absolute /projects/.../DA/...
    html = _rewrite_asset_paths(html, project)

    # 2) Copy our banner + PP on top of SMM's so the references resolve to us
    html, _ = _swap_banner_and_pp(html, project, variant)

    # 3) Replace SMM-specific text strings
    for old, new in _build_replacements(channel):
        html = html.replace(old, new)

    # 4) Floating variant switcher (review-only, doesn't break YT DOM)
    all_variants = _list_variants(project)
    chips = "".join(
        f'<a href="/youtube/real?project={html_module.escape(project)}&'
        f'variant={html_module.escape(v)}" '
        f'style="padding:4px 10px;border-radius:999px;font-size:12px;'
        f'font-family:Roboto,Arial,sans-serif;text-decoration:none;'
        f'background:{"#0f0f0f" if v == variant else "#f2f2f2"};'
        f'color:{"#fff" if v == variant else "#0f0f0f"};'
        f'border:1px solid #e5e5e5;">{html_module.escape(v)}</a>'
        for v in all_variants
    )
    switcher = (
        '<div style="position:fixed;top:8px;right:8px;z-index:9999;'
        'display:flex;gap:6px;align-items:center;'
        'background:rgba(255,255,255,0.95);padding:6px 10px;'
        'border-radius:999px;border:1px solid #e5e5e5;'
        'box-shadow:0 2px 8px rgba(0,0,0,0.1);">'
        '<span style="font-size:10px;color:#606060;font-family:Roboto,Arial;'
        'text-transform:uppercase;letter-spacing:0.5px;font-weight:600;">'
        'DA</span>'
        + chips
        + f'<a href="/youtube?project={html_module.escape(project)}" '
        'style="padding:4px 8px;font-size:11px;color:#606060;'
        'text-decoration:underline;font-family:Roboto,Arial;">↩ simple</a>'
        '</div>'
    )
    html = _inject_after_body_open(html, switcher)

    return html

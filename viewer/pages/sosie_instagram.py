"""Sosie Instagram viewer — mock-up of the real IG profile UI.

Renders a faithful Instagram profile page from a `personality.json`
with `approach: user_provided_photos` and `schema_version: 2.0`.

Layout: profile header (PP + handle + stats + bio + contact), then
3-col post grid (newest first), then per-post detail modal on click.

Photos served from `projects/<project>/segments/<persona_id>/photos/`
+ profile pic from `segments/<persona_id>/profile_pic.png`.
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _bio_to_html(bio: str) -> str:
    """Render the bio with line breaks + #hashtag/@mention coloring."""
    out_lines = []
    for line in bio.split("\n"):
        # Color hashtags + mentions
        words = []
        for word in line.split(" "):
            if word.startswith("#") or word.startswith("@"):
                words.append(f'<span class="ig-blue">{_esc(word)}</span>')
            else:
                words.append(_esc(word))
        out_lines.append(" ".join(words))
    return "<br>".join(out_lines)


def _post_thumb(persona_id: str, photo: dict, idx: int) -> str:
    """Render one grid thumb."""
    src = f"/projects/sosie_instagram/segments/{persona_id}/photos/{photo['file']}"
    return (
        f'<div class="ig-thumb" data-post-idx="{idx}" '
        f'role="button" tabindex="0" aria-label="Voir le post {idx + 1}">'
        f'<img src="{src}" alt="Post {idx + 1}" loading="lazy">'
        f'</div>'
    )


def _post_modal(persona_id: str, photo: dict, idx: int, total: int) -> str:
    """Render the detail modal for one post."""
    src = f"/projects/sosie_instagram/segments/{persona_id}/photos/{photo['file']}"
    caption = _esc(photo.get("caption", ""))
    hashtags = " ".join(
        f'<span class="ig-blue">{_esc(h)}</span>'
        for h in photo.get("hashtags", [])
    )
    added = photo.get("added_at", "")
    user_desc = _esc(photo.get("user_description", ""))
    obs = _esc(photo.get("claude_observation", ""))
    notes = _esc(photo.get("notes", ""))
    validated = " ✓ validé" if photo.get("validated") else " (en attente validation)"

    # The lineage section is OUR project metadata, hidden by default but
    # toggleable via a "details" affordance — useful for review, not on
    # the actual published account.
    return f"""
<div class="ig-modal" id="post-modal-{idx}" data-idx="{idx}" data-total="{total}">
  <div class="ig-modal-content">
    <div class="ig-modal-img">
      <img src="{src}" alt="Post {idx + 1}">
    </div>
    <div class="ig-modal-side">
      <div class="ig-modal-head">
        <span class="ig-handle-small">@joules.13</span>
        <span class="ig-modal-meta">{_esc(added)}{validated}</span>
      </div>
      <div class="ig-modal-caption">
        <span class="ig-handle-small">@joules.13</span> {caption}
        <div class="ig-hashtags">{hashtags}</div>
      </div>
      <details class="ig-lineage">
        <summary>Lineage (review-only, pas publié)</summary>
        <div class="ig-lineage-body">
          <p><b>User description :</b> {user_desc}</p>
          <p><b>Claude observation :</b> {obs}</p>
          {f'<p><b>Notes :</b> {notes}</p>' if notes else ''}
          <p class="ig-lineage-file"><b>File :</b> {_esc(photo['file'])}</p>
        </div>
      </details>
      <div class="ig-modal-nav">
        <button class="ig-prev" data-target="{(idx - 1) % total}" aria-label="Post précédent">‹</button>
        <span class="ig-counter">{idx + 1} / {total}</span>
        <button class="ig-next" data-target="{(idx + 1) % total}" aria-label="Post suivant">›</button>
      </div>
    </div>
    <button class="ig-close" aria-label="Fermer">×</button>
  </div>
</div>
"""


def _css() -> str:
    return r"""
* { box-sizing: border-box; margin: 0; padding: 0; }
body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif;
  background: #fafafa;
  color: #262626;
  -webkit-font-smoothing: antialiased;
}
a { color: inherit; text-decoration: none; }

.ig-topbar {
  background: #fff;
  border-bottom: 1px solid #dbdbdb;
  position: sticky;
  top: 0;
  z-index: 100;
  padding: 12px 24px;
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 0.85em;
}
.ig-topbar .ig-logo {
  font-family: 'Brush Script MT', cursive;
  font-size: 1.6em;
  font-weight: 600;
}
.ig-topbar .ig-back {
  color: #0095f6;
  font-weight: 600;
}

.ig-container {
  max-width: 935px;
  margin: 0 auto;
  padding: 30px 20px 80px;
}

/* ── Profile header ──────────────────────────────────────────────── */
.ig-profile-header {
  display: flex;
  gap: 80px;
  margin-bottom: 44px;
  padding-bottom: 30px;
  align-items: flex-start;
}
.ig-pp {
  flex-shrink: 0;
}
.ig-pp img {
  width: 150px;
  height: 150px;
  border-radius: 50%;
  object-fit: cover;
  border: 1px solid #dbdbdb;
}
.ig-meta {
  flex: 1;
}
.ig-meta-top {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 18px;
  flex-wrap: wrap;
}
.ig-handle {
  font-size: 1.7em;
  font-weight: 300;
}
.ig-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.ig-btn {
  background: #efefef;
  color: #262626;
  border: none;
  padding: 7px 16px;
  border-radius: 8px;
  font-size: 0.85em;
  font-weight: 600;
  cursor: pointer;
}
.ig-btn.primary {
  background: #0095f6;
  color: #fff;
}
.ig-btn.primary:hover { background: #1877f2; }
.ig-btn:hover:not(.primary) { background: #dbdbdb; }
.ig-stats {
  display: flex;
  gap: 38px;
  margin-bottom: 18px;
  font-size: 1em;
}
.ig-stat b { font-weight: 600; }

.ig-name {
  font-weight: 600;
  margin-bottom: 4px;
  font-size: 0.95em;
}
.ig-bio {
  font-size: 0.92em;
  line-height: 1.45;
  white-space: pre-line;
  margin-bottom: 4px;
}
.ig-blue { color: #00376b; cursor: pointer; }
.ig-blue:hover { text-decoration: underline; }
.ig-contact {
  font-size: 0.85em;
  color: #00376b;
  margin-top: 6px;
}

/* ── Highlights row (story circles, decorative for now) ──────────── */
.ig-highlights {
  display: flex;
  gap: 30px;
  padding: 20px 0;
  border-bottom: 1px solid #dbdbdb;
  margin-bottom: 8px;
}
.ig-hl {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  font-size: 0.78em;
}
.ig-hl-circle {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: linear-gradient(135deg, #f4f4f4 0%, #efefef 100%);
  border: 1px solid #dbdbdb;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.5em;
  color: #8e8e8e;
}

/* ── Tabs ────────────────────────────────────────────────────────── */
.ig-tabs {
  display: flex;
  justify-content: center;
  gap: 60px;
  border-top: 1px solid #dbdbdb;
  padding-top: 14px;
  margin-bottom: 4px;
}
.ig-tab {
  font-size: 0.72em;
  letter-spacing: 0.08em;
  font-weight: 600;
  color: #8e8e8e;
  padding: 14px 0;
  border-top: 1px solid transparent;
  margin-top: -1px;
  text-transform: uppercase;
}
.ig-tab.active {
  color: #262626;
  border-top: 1px solid #262626;
}

/* ── Post grid ───────────────────────────────────────────────────── */
.ig-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px;
}
.ig-thumb {
  aspect-ratio: 1 / 1;
  overflow: hidden;
  cursor: pointer;
  position: relative;
  background: #efefef;
}
.ig-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: opacity 0.15s;
}
.ig-thumb:hover img { opacity: 0.92; }

/* ── Post detail modal ──────────────────────────────────────────── */
.ig-modal {
  display: none;
  position: fixed;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0, 0, 0, 0.7);
  z-index: 200;
  align-items: center;
  justify-content: center;
  padding: 30px;
}
.ig-modal.open { display: flex; }
.ig-modal-content {
  background: #fff;
  border-radius: 8px;
  display: flex;
  max-width: 1100px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  position: relative;
}
.ig-modal-img {
  flex: 1.5;
  background: #000;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
}
.ig-modal-img img {
  max-width: 100%;
  max-height: 90vh;
  object-fit: contain;
}
.ig-modal-side {
  flex: 1;
  min-width: 320px;
  max-width: 420px;
  display: flex;
  flex-direction: column;
  border-left: 1px solid #dbdbdb;
}
.ig-modal-head {
  padding: 14px 16px;
  border-bottom: 1px solid #dbdbdb;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.ig-handle-small {
  font-weight: 600;
  font-size: 0.9em;
}
.ig-modal-meta {
  font-size: 0.75em;
  color: #8e8e8e;
}
.ig-modal-caption {
  padding: 16px;
  font-size: 0.92em;
  line-height: 1.45;
  flex: 1;
  overflow-y: auto;
}
.ig-hashtags {
  margin-top: 10px;
  word-break: break-word;
}
.ig-lineage {
  border-top: 1px solid #dbdbdb;
  padding: 10px 16px;
  background: #fafafa;
  font-size: 0.78em;
}
.ig-lineage summary {
  cursor: pointer;
  color: #00376b;
  user-select: none;
}
.ig-lineage-body {
  margin-top: 8px;
  color: #555;
}
.ig-lineage-body p { margin-bottom: 6px; }
.ig-modal-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 16px;
  border-top: 1px solid #dbdbdb;
  background: #fff;
}
.ig-modal-nav button {
  background: none;
  border: none;
  font-size: 1.6em;
  color: #262626;
  cursor: pointer;
  padding: 4px 12px;
}
.ig-modal-nav button:hover { color: #0095f6; }
.ig-counter {
  font-size: 0.78em;
  color: #8e8e8e;
}
.ig-close {
  position: absolute;
  top: 8px;
  right: 12px;
  background: none;
  border: none;
  color: #fff;
  font-size: 2em;
  cursor: pointer;
  z-index: 10;
}
"""


def _js() -> str:
    return r"""
(function() {
  const thumbs = document.querySelectorAll('.ig-thumb');
  const modals = document.querySelectorAll('.ig-modal');

  function openModal(idx) {
    modals.forEach(m => m.classList.toggle('open', parseInt(m.dataset.idx) === idx));
    document.body.style.overflow = 'hidden';
  }
  function closeAll() {
    modals.forEach(m => m.classList.remove('open'));
    document.body.style.overflow = '';
  }

  thumbs.forEach(t => {
    t.addEventListener('click', () => openModal(parseInt(t.dataset.postIdx)));
    t.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        openModal(parseInt(t.dataset.postIdx));
      }
    });
  });
  document.querySelectorAll('.ig-close').forEach(b => b.addEventListener('click', closeAll));
  document.querySelectorAll('.ig-prev, .ig-next').forEach(b => {
    b.addEventListener('click', e => {
      const tgt = parseInt(b.dataset.target);
      openModal(tgt);
    });
  });
  modals.forEach(m => m.addEventListener('click', e => { if (e.target === m) closeAll(); }));
  document.addEventListener('keydown', e => {
    const open = document.querySelector('.ig-modal.open');
    if (!open) return;
    if (e.key === 'Escape') closeAll();
    else if (e.key === 'ArrowLeft') {
      const prev = open.querySelector('.ig-prev'); if (prev) prev.click();
    } else if (e.key === 'ArrowRight') {
      const nxt = open.querySelector('.ig-next'); if (nxt) nxt.click();
    }
  });
})();
"""


# ── Public entry point ──────────────────────────────────────────────────────


def generate_instagram_profile_page(project_id: str, personality_id: str) -> str:
    """Render the Instagram-UI mockup page for a user-photo persona."""
    pers_path = ROOT / "projects" / project_id / "personalities" / f"{personality_id}.json"
    if not pers_path.exists():
        return f"<h1>Persona not found: {personality_id}</h1>"
    pers = json.loads(pers_path.read_text(encoding="utf-8"))
    if pers.get("approach") != "user_provided_photos":
        return (
            f"<h1>Persona {personality_id} uses old AI-generated approach</h1>"
            f"<p>Schema version: {pers.get('schema_version', '?')}. "
            f"Use the legacy /sosie route for AI-generated personas.</p>"
        )

    account = pers.get("account", {})
    photos = pers.get("photos", [])
    target = pers.get("lookalike_target", {})
    handle = account.get("handle", "@unknown").lstrip("@")
    display_name = account.get("display_name", handle)
    bio = account.get("bio", "")
    contact_email = account.get("contact_email", "")
    pp = account.get("profile_pic", "profile_pic.png")
    pp_url = f"/projects/{project_id}/segments/{personality_id}/{pp}"
    stats = account.get("stats_displayed", {"posts": len(photos), "followers": "—", "following": "—"})

    # Posts grid (newest first — reverse order of photos[])
    photos_ordered = list(reversed(photos))
    n_total = len(photos_ordered)
    grid_html = "\n".join(_post_thumb(personality_id, p, i) for i, p in enumerate(photos_ordered))
    modals_html = "\n".join(
        _post_modal(personality_id, p, i, n_total) for i, p in enumerate(photos_ordered)
    )

    # Highlights (decorative — derived from hashtag_markers)
    hl_marks = (target.get("hashtag_markers") or [])[:5]
    hl_html = "\n".join(
        f'<div class="ig-hl"><div class="ig-hl-circle">⭐</div><span>{_esc(h.lstrip("#")[:12])}</span></div>'
        for h in hl_marks
    )

    return f"""<!DOCTYPE html>
<html lang="fr"><head>
<meta charset="UTF-8">
<title>{_esc(display_name)} (@{_esc(handle)}) — Instagram preview</title>
<style>{_css()}</style>
</head><body>

<div class="ig-topbar">
  <a href="/" class="ig-back">← Index</a>
  <span class="ig-logo">Instagram</span>
  <span style="margin-left:auto; color:#8e8e8e; font-size:0.78em;">
    Preview viewer — pas le vrai Instagram. Compte parodique sosie.
  </span>
</div>

<div class="ig-container">
  <div class="ig-profile-header">
    <div class="ig-pp"><img src="{pp_url}" alt="{_esc(display_name)}"></div>
    <div class="ig-meta">
      <div class="ig-meta-top">
        <span class="ig-handle">{_esc(handle)}</span>
        <div class="ig-actions">
          <button class="ig-btn primary">Suivre</button>
          <button class="ig-btn">Message</button>
          <a class="ig-btn" href="mailto:{_esc(contact_email)}">Contact</a>
        </div>
      </div>
      <div class="ig-stats">
        <span class="ig-stat"><b>{stats.get('posts', n_total)}</b> publications</span>
        <span class="ig-stat"><b>{_esc(str(stats.get('followers', '—')))}</b> abonnés</span>
        <span class="ig-stat"><b>{_esc(str(stats.get('following', '—')))}</b> abonnements</span>
      </div>
      <div class="ig-name">{_esc(display_name)}</div>
      <div class="ig-bio">{_bio_to_html(bio)}</div>
      {f'<div class="ig-contact">📩 <a href="mailto:{_esc(contact_email)}">{_esc(contact_email)}</a></div>' if contact_email else ''}
    </div>
  </div>

  {f'<div class="ig-highlights">{hl_html}</div>' if hl_html else ''}

  <div class="ig-tabs">
    <span class="ig-tab active">▦ PUBLICATIONS</span>
    <span class="ig-tab">📷 RÉELS</span>
    <span class="ig-tab">👤 IDENTIFIÉ(E)</span>
  </div>

  <div class="ig-grid">
    {grid_html}
  </div>
</div>

{modals_html}

<script>{_js()}</script>
</body></html>"""

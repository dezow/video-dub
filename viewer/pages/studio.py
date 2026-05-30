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
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))


def _esc(s: str | None) -> str:
    return html.escape(s or "", quote=True)


# mtime-aware JSON cache : invalidates when the file on disk is rewritten
# (e.g. tracking.json after a confirmSelection POST). Keeps per-request reads
# at O(stat) instead of O(parse) — typical stock_matches.json is 5-10 MB and
# parses in ~100 ms ; the Select tab page generates 100+ such reads.
_JSON_CACHE: dict[str, tuple[float, dict]] = {}


def _read_json(p: Path) -> dict:
    if not p.exists():
        return {}
    key = str(p)
    try:
        mtime = p.stat().st_mtime
    except OSError:
        return {}
    cached = _JSON_CACHE.get(key)
    if cached and cached[0] == mtime:
        return cached[1]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}
    _JSON_CACHE[key] = (mtime, data)
    return data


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
    """Episodes surfaced in the studio topbar dropdown.

    Includes :
    - Episodes whose `segments/<ep>/` has a `stock_matches.json` (full
      stock-pivot pipeline ran).
    - Episodes whose `scripts/script_<ep>.json` exists (recipe-v3 / auto-
      pipeline produced episodes that haven't run the stock-match step).
      For those, the Select tab shows the "Pas de stock_matches" handler
      but navigation across all episodes still works — important for v10+
      auto pipeline outputs that are bridged in without stock matching.
    """
    seg_root = ROOT / "projects" / project / "segments"
    scripts_root = ROOT / "projects" / project / "scripts"
    eps: set[str] = set()
    if seg_root.exists():
        for d in seg_root.iterdir():
            if d.is_dir() and (d / "stock_matches.json").exists():
                eps.add(d.name)
    if scripts_root.exists():
        for sp in scripts_root.glob("script_v*.json"):
            slug = sp.stem.replace("script_", "")
            # Skip variant scripts like v02_dopamine_24shots — main episode only.
            if "_" in slug and slug.split("_")[-1].endswith("shots"):
                continue
            # Skip .bak/.backup/.archive variants.
            if any(tag in slug for tag in (".bak", ".backup", ".archive", "_archive")):
                continue
            eps.add(slug)
    return sorted(eps)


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


_LEGACY_FILE_RE = re.compile(r"^shot_(\d+)_flux_(Z[ABC]|[A-FZ])(?:_v\d+)?\.png$")
_WORD_FILE_RE = re.compile(r"^shot_(\d+)_word_(.+?)(?:_v\d+)?\.png$")


def _legacy_images_by_shot(project: str, episode: str) -> dict[int, list[dict]]:
    """Glob ALL pre-generated PNG variants for each shot, in display order.

    Includes:
      • Klein/Flux GenAI variants : `shot_NN_flux_{A..F}.png` → channels A-F
      • Word-images (user-generated orange BG + white text) :
        `shot_NN_word_<slug>.png` → channel W

    Order matters : W variants surface FIRST (most recent user intent),
    followed by A-F (historical pipeline output). Both appear in /studio's
    left "GenAI" strip ; click selects, wheel cycles across variants.

    ⚠ ANTI-REGRESSION : whenever a new on-disk channel/asset-type is
    introduced (W in 2026-05-10, future X/Y/Z...), this function MUST be
    extended to include it. The canonical resolver for ASSEMBLY remains
    `shared.asset_discovery.AssetDiscovery.get_images()` (already handles
    W via `rest.startswith("word_")` branch). Both viewers + assemble
    must converge through compatible enumeration — divergence here is a
    cross-viewer drift bug (see shot 57 v02 incident 2026-05-12).
    """
    seg = ROOT / "projects" / project / "segments" / episode
    if not seg.exists():
        return {}
    out: dict[int, list[dict]] = {}

    # Word-images first (newest user-generated overrides)
    for f in sorted(seg.glob("shot_*_word_*.png")):
        m = _WORD_FILE_RE.match(f.name)
        if not m:
            continue
        sid = int(m.group(1))
        slug = m.group(2)
        rel = f.relative_to(ROOT).as_posix()
        out.setdefault(sid, []).append({
            "id": f"legacy_{sid}_W_{f.name}",
            "src": f"legacy-W",
            "sg": f.stem,
            "lp": rel,
            "is_legacy": True,
            "channel": "W",
            "word_slug": slug,
        })

    # Klein/Flux A-F (historical pipeline)
    for f in sorted(seg.glob("shot_*_flux_*.png")):
        m = _LEGACY_FILE_RE.match(f.name)
        if not m:
            continue
        sid = int(m.group(1))
        channel = m.group(2)
        rel = f.relative_to(ROOT).as_posix()
        out.setdefault(sid, []).append({
            "id": f"legacy_{sid}_{channel}_{f.name}",
            "src": f"legacy-{channel}",
            "sg": f.stem,
            "lp": rel,
            "is_legacy": True,
            "channel": channel,
        })
    return out


def _list_card_intro_shot_ids(project: str, episode: str) -> set[int]:
    """Shots whose text starts with 'Technique numéro X' etc. — handled by
    list_card_renderer, not stock images. Excluded from /studio select."""
    try:
        script = _read_script(project, episode)
        from shared.list_card_intro_detect import list_card_intros_by_shot_id
        return set(list_card_intros_by_shot_id(script).keys())
    except Exception:
        return set()


def _selected_shots_for(project: str, episode: str) -> set[int]:
    """Shots that have a resolvable production image, using the SAME logic
    as `shared.asset_discovery.AssetDiscovery.selected_image_for_shot` —
    which is the resolver consumed by `generate_scenes.py` and the legacy
    /storyboard viewer.

    A shot counts as DONE iff AssetDiscovery returns a non-None Path,
    i.e. ANY of :
      1. `selected_image=X` channel with approved/passable verdict.
      2. Any channel A-F with approved/passable verdict.
      3. ANY image variant exists on disk for the shot (fallback to
         "latest of any channel").

    Falling back to step 3 means an episode that has Klein/Flux F renders
    on disk for every shot will count as 100 % done — matching the
    production pipeline which uses those F renders by default.

    Before this fix : only `selected_image_file` was checked → 84 todo
    for a finished episode v02_dopamine. After : 0 todo if every shot
    has any disk image (= matches /storyboard).
    """
    try:
        from shared.asset_discovery import AssetDiscovery
        disco = AssetDiscovery(project, episode)
        # disco.get_shots() returns normalized Shot list with id
        shots = disco.get_shots()
        out: set[int] = set()
        for shot in shots:
            sid = shot.id
            path, _channel = disco.selected_image_for_shot(sid)
            if path is not None:
                out.add(sid)
        return out
    except Exception:
        return set()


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
        ("calibrate", "⚙", "Calibrage"),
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

.da-grid {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px;
  padding: 16px 24px; background: #0f0f12; border-bottom: 1px solid #2a2a2a;
}
.da-card {
  background: #1a1a1c; border: 1px solid #2a2a2a; border-radius: 8px;
  padding: 14px;
}
.da-card h4 {
  font-size: 12px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; letter-spacing: .5px; margin-bottom: 8px;
}
.da-score { font-size: 28px; font-weight: 700; color: #FF6A00; }
.bias-row {
  display: grid; grid-template-columns: 90px 1fr 30px; gap: 8px;
  align-items: center; margin-bottom: 4px; font-size: 11px;
}
.bias-name { color: #ccc; }
.bias-bar { background: #0a0a0c; height: 8px; border-radius: 4px; overflow: hidden; }
.bias-fill { height: 100%; transition: width .2s; }
.bias-count { color: #888; font-weight: 600; text-align: right; }
"""


def _render_text_with_highlights(text: str) -> str:
    """Render markdown **mot** as orange <strong>."""
    import re
    def repl(m):
        return f"<strong>{_esc(m.group(1))}</strong>"
    return re.sub(r"\*\*([^*]+)\*\*", repl, _esc(text))


_COGNITIVE_BIAS_PATTERNS = {
    "negativity": re.compile(r"\b(perdre|risque|danger|erreur|piège|fail|échec|sans|jamais|0|zéro|brule|brûle|gâche|gâcher|fini|grillé|cassé)\b", re.IGNORECASE),
    "authority":  re.compile(r"\b(Harvard|Stanford|MIT|Berkeley|Yale|Princeton|Oxford|Cambridge|étude|recherche|chercheur|prof|docteur|psy|expert|NASA|neurosci|Huberman|Kahneman)\b", re.IGNORECASE),
    "anchoring":  re.compile(r"\b\d+\s?(%|secondes?|min|minutes?|heures?|jours?|fois|x)\b", re.IGNORECASE),
    "completeness": re.compile(r"\b(tout|toujours|jamais|partout|100\s?%|complet|complète|entièrement)\b", re.IGNORECASE),
    "scarcity":   re.compile(r"\b(seul|unique|rare|exclusiv|juste|seulement|aujourd'?hui|maintenant|dans \d+ jour)\b", re.IGNORECASE),
    "reciprocity":re.compile(r"\b(gratuit|cadeau|offre|reçois|partage|donne|aide)\b", re.IGNORECASE),
    "curiosity":  re.compile(r"\b(secret|voici|découvrir|c'est pourquoi|la raison|truc|hack|astuce)\b", re.IGNORECASE),
    "social_proof": re.compile(r"\b(millions?|milliers?|tout le monde|chacun|on est|gens|personnes|utilisateurs)\b", re.IGNORECASE),
}


def _analyze_script(shots: list[dict]) -> dict:
    """Return a DA-quality dashboard for the script."""
    n = len(shots) or 1
    text_all = " ".join((s.get("text") or "") for s in shots)

    # Cognitive biases : count shots that contain at least one match
    bias_counts: dict[str, int] = {}
    for name, pat in _COGNITIVE_BIAS_PATTERNS.items():
        bias_counts[name] = sum(1 for s in shots if pat.search(s.get("text") or ""))

    # Hook quality (first 5 shots)
    hook_shots = shots[:5]
    hook_text = " ".join((s.get("text") or "") for s in hook_shots)
    hook_has_stat = bool(re.search(r"\d+\s?(%|secondes?|min|fois|x)", hook_text, re.IGNORECASE))
    hook_has_question = "?" in hook_text
    hook_has_tu = re.search(r"\btu\b", hook_text, re.IGNORECASE) is not None
    hook_has_anchor = bool(_COGNITIVE_BIAS_PATTERNS["anchoring"].search(hook_text))
    hook_has_curiosity = bool(_COGNITIVE_BIAS_PATTERNS["curiosity"].search(hook_text))
    hook_score = sum([hook_has_stat, hook_has_question, hook_has_tu, hook_has_anchor, hook_has_curiosity])

    # Rhythm : highlights density + avg word count per shot
    word_counts = [len((s.get("text") or "").split()) for s in shots]
    avg_words = sum(word_counts) / max(1, len(word_counts))
    hl_count = sum(1 for s in shots if "**" in (s.get("text_display") or ""))
    hl_pct = 100 * hl_count / n

    # Virality score (heuristic 0-100)
    bias_pct = 100 * sum(1 for c in bias_counts.values() if c >= 3) / max(1, len(bias_counts))  # how many biases used ≥3 times
    virality = round(
        20 * (hook_score / 5)                  # hook quality
        + 30 * min(1, hl_pct / 25)             # highlights ≥25% gives full
        + 30 * (bias_pct / 100)                # biases coverage
        + 10 * (1 if avg_words < 12 else 0.5)  # short punchy shots
        + 10 * (1 if "?" in text_all and text_all.count("?") >= 5 else 0.3)  # multiple questions
    )

    return {
        "total": n,
        "highlights": hl_count,
        "hl_pct": hl_pct,
        "avg_words": avg_words,
        "biases": bias_counts,
        "hook_score": hook_score,
        "hook_checks": {
            "stat": hook_has_stat,
            "question": hook_has_question,
            "tu": hook_has_tu,
            "anchor": hook_has_anchor,
            "curiosity": hook_has_curiosity,
        },
        "virality": virality,
    }


def _generate_script_tab(project: str, episode: str, eps: list[str]) -> str:
    script = _read_script(project, episode)
    shots = script.get("shots", [])
    a = _analyze_script(shots)

    # Hook checklist
    hcs = a["hook_checks"]
    hook_html = "<ul style='margin-top:6px;font-size:12px;list-style:none;padding:0;'>" + "".join(
        f"<li style='padding:2px 0;color:{'#0d6' if v else '#888'};'>{'✓' if v else '○'} {k}</li>"
        for k, v in [("stat chiffrée", hcs["stat"]), ("question (?)", hcs["question"]), ("tutoiement", hcs["tu"]), ("ancrage temporel", hcs["anchor"]), ("curiosity gap", hcs["curiosity"])]
    ) + "</ul>"

    # Biases bar chart
    biases_html = ""
    max_count = max(a["biases"].values()) or 1
    for name, count in sorted(a["biases"].items(), key=lambda x: -x[1]):
        pct = 100 * count / max(1, max_count)
        color = "#FF6A00" if count >= 3 else "#666"
        biases_html += f"""
<div class='bias-row'>
  <span class='bias-name'>{name}</span>
  <div class='bias-bar'><div class='bias-fill' style='width:{pct}%; background:{color};'></div></div>
  <span class='bias-count'>{count}</span>
</div>"""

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

    virality_color = "#0d6" if a["virality"] >= 70 else ("#FFC107" if a["virality"] >= 50 else "#f55")

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "script")}

<div class="da-grid">
  <div class="da-card">
    <h4>🎯 Hook (first 5 shots)</h4>
    <div class="da-score" style="color:#FF6A00;">{a["hook_score"]} / 5</div>
    {hook_html}
  </div>
  <div class="da-card">
    <h4>🧠 Biais cognitifs (count par shot)</h4>
    <div style="font-size:11px;color:#888;margin-bottom:6px;">cible : ≥3 occurrences sur ≥4 biais</div>
    {biases_html}
  </div>
  <div class="da-card">
    <h4>⚡ Rythme</h4>
    <div class="da-score">{a["avg_words"]:.1f} mots/shot</div>
    <div style="font-size:12px;color:#888;margin-top:6px;">Cible : 8-14 mots/shot. {a["total"]} shots total.</div>
    <div style="margin-top:10px;">
      <div style="font-size:12px;">Highlights orange : <strong style="color:#FF6A00;">{a["highlights"]}</strong> ({a["hl_pct"]:.1f}%)</div>
      <div style="font-size:11px;color:#888;margin-top:4px;">Cible combinée (HL + W + list-cards) : 30-40%</div>
    </div>
  </div>
  <div class="da-card">
    <h4>🚀 Virality score</h4>
    <div class="da-score" style="color:{virality_color};font-size:48px;">{a["virality"]}</div>
    <div style="font-size:11px;color:#888;">heuristic = hook×20% + HL×30% + biais×30% + rythme×10% + questions×10%</div>
    <div style="margin-top:10px;font-size:11px;">
      <a href="/projects/{_esc(project)}/PLAYBOOK.md" target="_blank" style="color:#FF6A00;">📖 PLAYBOOK</a>
    </div>
  </div>
</div>

<div class="script-body">
  <p style="color:#888;font-size:13px;margin-bottom:16px;">
    Édition inline = TODO. Pour modifier : <code style="background:#222;padding:2px 6px;border-radius:3px;">projects/microlearning_youtube/scripts/script_{_esc(episode)}.json</code>
    puis re-charger la page.
  </p>
  <div class="script-grid">{"".join(rows)}</div>
</div>
"""


# ────────────────────────────── TAB: audio ──────────────────────────────
_AUDIO_CSS = """
.audio-body { padding: 16px 24px; overflow-y: auto; flex-grow: 1; }
.audio-section {
  background: #1a1a1c; padding: 14px 24px; border-bottom: 1px solid #2a2a2a;
}
.audio-section h3 {
  font-size: 13px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; letter-spacing: .5px; margin-bottom: 10px;
}
.voice-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px;
}
.voice-card {
  background: #0f0f12; border: 2px solid #2a2a2a; border-radius: 6px;
  padding: 10px;
}
.voice-card.selected { border-color: #00d56a; }
.voice-name { font-weight: 700; color: #fff; }
.voice-stats { font-size: 11px; color: #888; margin: 4px 0 8px; }
.voice-card audio { width: 100%; height: 32px; margin-bottom: 6px; }
.voice-actions button {
  background: #2a2a2a; color: #fff; border: 1px solid #444;
  padding: 5px 10px; border-radius: 4px; cursor: pointer; font-size: 12px;
  width: 100%;
}
.voice-card.selected .voice-actions button { background: #00d56a; color: #000; border-color: #00d56a; }
.voice-card:not(.selected) .voice-actions button:hover { background: #FF6A00; color: #000; }

.voice-samples-grid {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 8px;
}
.voice-sample {
  background: #0f0f12; padding: 6px 10px; border-radius: 4px;
  border: 1px solid #2a2a2a; display: flex; align-items: center; gap: 8px;
}
.sample-name { font-size: 11px; color: #ccc; min-width: 100px; }
.voice-sample audio { flex-grow: 1; height: 28px; }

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


def _list_available_voices(project: str, episode: str) -> list[dict]:
    """List all voices that have both voice_timings_*.json AND full_voice_*.wav.

    Excludes -cropped / -pretrim / -trimmed / -old24shots / -pre_dedup variants
    (those are intermediate artefacts kept for lineage, not selectable refs).
    """
    seg = ROOT / "projects" / project / "segments" / episode
    if not seg.exists():
        return []
    out = []
    EXCLUDE_SUFFIXES = ("_cropped", "_pretrim", "_trimmed", "_old24shots", "_pre_dedup")
    seen: set[str] = set()
    for tjson in sorted(seg.glob("voice_timings_*.json")):
        name = tjson.stem.replace("voice_timings_", "")
        if any(name.endswith(suf) or f"{suf}_v" in name for suf in EXCLUDE_SUFFIXES):
            continue
        # Drop _v1/_v2/_v3 etc. suffixes — pick newest
        base = re.sub(r"_v\d+$", "", name)
        if base in seen:
            continue
        seen.add(base)
        wav = seg / f"full_voice_{name}.wav"
        if not wav.exists():
            # try base name
            wav = seg / f"full_voice_{base}.wav"
            if not wav.exists():
                continue
            name = base
        try:
            timings = json.loads(tjson.read_text())
            n_shots = len(timings.get("shots", []))
            duration = timings.get("total_duration", 0)
        except Exception:
            n_shots = 0
            duration = 0
        out.append({
            "name": name,
            "n_shots": n_shots,
            "duration": duration,
            "wav_url": "/" + wav.relative_to(ROOT).as_posix(),
            "wav_size": wav.stat().st_size,
        })
    return out


def _list_voice_samples(project: str) -> list[dict]:
    """Reference voice samples (voice-ref WAVs used to clone)."""
    # Look in projects/<p>/segments/voice_samples + segments/v*/_voice_tests
    samples = []
    root = ROOT / "projects" / project / "segments"
    if root.exists():
        # Project-level voice_samples folder
        vs_dir = root / "voice_samples"
        if vs_dir.exists():
            for w in sorted(vs_dir.glob("*.wav")):
                samples.append({
                    "name": w.stem,
                    "url": "/" + w.relative_to(ROOT).as_posix(),
                    "size": w.stat().st_size,
                    "loc": "voice_samples",
                })
    return samples[:24]  # cap to avoid huge lists


def _generate_audio_tab(project: str, episode: str, eps: list[str]) -> str:
    voice = _selected_voice(project, episode)
    timings = _voice_timings(project, episode, voice)
    shots = timings.get("shots", [])
    total_dur = timings.get("total_duration", 0)
    full_voice_path = f"projects/{project}/segments/{episode}/full_voice_{voice}.wav"

    voices = _list_available_voices(project, episode)
    samples = _list_voice_samples(project)

    # Voice picker cards
    voice_cards_html = ""
    for v in voices:
        is_sel = v["name"] == voice
        cls = "voice-card selected" if is_sel else "voice-card"
        size_mb = v["wav_size"] / 1024 / 1024
        voice_cards_html += f"""
<div class="{cls}" data-voice="{_esc(v["name"])}">
  <div class="voice-name">{_esc(v["name"])} {' ✓' if is_sel else ''}</div>
  <div class="voice-stats">{v["n_shots"]} shots · {v["duration"]:.1f}s · {size_mb:.1f} MB</div>
  <audio controls preload="none" src="{_esc(v["wav_url"])}"></audio>
  <div class="voice-actions">
    <button onclick="selectVoice('{_esc(v["name"])}')">{'✓ Selected' if is_sel else '✏ Use this voice'}</button>
  </div>
</div>"""

    # Voice samples (reference WAVs)
    samples_html = ""
    for s in samples[:8]:
        samples_html += f"""
<div class="voice-sample">
  <span class="sample-name">{_esc(s["name"])}</span>
  <audio controls preload="none" src="{_esc(s["url"])}"></audio>
</div>"""

    # Per-shot timing rows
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

<div class="audio-section">
  <h3>🎙️ Voice refs disponibles ({len(voices)})</h3>
  <div class="voice-grid">{voice_cards_html if voices else '<em style="color:#888;">Aucune voix dispo (manque voice_timings_*.json + full_voice_*.wav)</em>'}</div>
</div>

{('<div class="audio-section"><h3>🔊 Samples voice ref (project)</h3><div class="voice-samples-grid">' + samples_html + '</div></div>') if samples_html else ''}

<div class="audio-section">
  <h3>🎵 Audio complet — voice <strong style="color:#FF6A00;">{_esc(voice)}</strong> ({total_dur:.1f}s)</h3>
  <audio id="audio" controls src="/{full_voice_path}" style="width:100%;max-width:800px;"></audio>
</div>

<div class="audio-body">
  <h3 style="font-size:13px;color:#FF6A00;text-transform:uppercase;margin-bottom:10px;">📋 Per-shot segments — click pour jouer la plage</h3>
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

async function selectVoice(name) {{
  try {{
    const r = await fetch('/api/set_voice', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project: '{_esc(project)}', episode: '{_esc(episode)}', voice: name}})
    }});
    const j = await r.json();
    if (j.ok) {{
      location.reload();
    }} else {{
      alert('Error: ' + (j.error || 'unknown'));
    }}
  }} catch (e) {{ alert('Network error'); }}
}}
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
  flex-grow: 1; display: grid;
  grid-template-rows: minmax(320px, 1fr) auto;  /* preview top, cats bottom */
  /* 4-col layout : GenAI strip + Drawings strip + Preview + Side-actions.
     Each strip = 180 px (1.3× the v6 width of 140 px — user feedback to
     enlarge thumbs). Strips have fixed height = grid row; cards keep
     their natural size and the strip scrolls (flex-shrink: 0). */
  grid-template-columns: 180px 180px 1fr 320px;
  min-height: 0; overflow: hidden;
}
/* Left strip #1 (col 1) : Legacy A-F GenAI variants, vertical with verdict
   colors. Replaces the horizontal `.legacy-bar` that used to sit below the
   preview — having two distinct review zones (left strip for stock vs
   bottom bar for GenAI) made the user scan too many places at once. */
.legacy-strip {
  grid-row: 1; grid-column: 1;
  background: #111114; border-right: 1px solid #2a2a2a;
  display: flex; flex-direction: column; gap: 4px; padding: 8px 6px;
  overflow-y: auto; min-height: 0;
}
.legacy-strip-header {
  font-size: 10px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; letter-spacing: .5px;
  padding: 2px 4px 6px; border-bottom: 1px solid #2a2a2a;
  display: flex; flex-direction: column; gap: 1px;
  flex-shrink: 0;
}
.legacy-strip-header .ls-count {
  font-size: 9px; color: #888; font-weight: 500; text-transform: none;
}
.legacy-strip .legacy-card {
  /* Vertical layout override : fill the strip width, 16:9 (GenAI images
     are video shots so 16:9 makes sense here, unlike the 1:1 drawings). */
  width: 100%; aspect-ratio: 16 / 9;
  flex-shrink: 0;
}
.legacy-strip-empty {
  color: #666; font-size: 10px; padding: 6px 4px; text-align: center;
}

/* Left strip #2 (col 2) : top-K Drawings — moved from col 1 to col 2 to
   make room for the new legacy-strip on the left. */
.drawings-strip {
  grid-row: 1; grid-column: 2;
  background: #111114; border-right: 1px solid #2a2a2a;
  display: flex; flex-direction: column; gap: 4px; padding: 8px 6px;
  overflow-y: auto; min-height: 0;
}
.drawings-strip-header {
  font-size: 10px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; letter-spacing: .5px;
  padding: 2px 4px 6px; border-bottom: 1px solid #2a2a2a;
  display: flex; flex-direction: column; gap: 1px;
  flex-shrink: 0;
}
.drawings-strip-header .ds-count {
  font-size: 9px; color: #888; font-weight: 500; text-transform: none;
}
.drawings-strip .card {
  /* Compact thumb in the narrow strip — square aspect, dense layout.
     flex-shrink: 0 keeps the card at its intrinsic size when the strip
     has more cards than fit; the strip scrolls instead of squishing. */
  background: #fafafa; aspect-ratio: 1 / 1;
  border: 2px solid transparent; border-radius: 3px;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer; overflow: hidden; position: relative;
  transition: transform .08s, border-color .1s;
  flex-shrink: 0;
}
.drawings-strip .card:hover { transform: scale(1.05); border-color: #FF6A00; z-index: 4; }
/* Same selection-vs-history distinction as legacy-bar : bright orange
   (DA color) marks the ACTIVE selection — only ONE per shot. */
.drawings-strip .card.selected {
  border-color: #FF6A00;
  box-shadow: 0 0 0 2px #FF6A00, 0 0 10px rgba(255,106,0,.4);
}
.drawings-strip .card-img { max-width: 90%; max-height: 90%; pointer-events: none; }

/* Preview area : grid col 3 (was 2 before legacy-strip insertion), content
   forced to 16:9 inside. */
.preview-area {
  grid-row: 1; grid-column: 3;
  background: #0a0a0c;  /* matte around the white 16:9 canvas */
  display: flex; flex-direction: column; align-items: center;
  justify-content: center; min-height: 0; position: relative;
  padding: 8px;
}
/* The 16:9 canvas itself — production resolution agnostic. CSS aspect-
   ratio + max-width/max-height ensure the preview always renders with
   the exact proportions YouTube will display (1920×1080 → 16:9). */
.preview-canvas {
  background: #fff; aspect-ratio: 16 / 9;
  max-width: 100%; max-height: 100%;
  width: auto; height: auto;
  display: flex; align-items: center; justify-content: center;
  position: relative; overflow: hidden;
  box-shadow: 0 4px 20px rgba(0,0,0,.3);
}
.preview-canvas img { width: 100%; height: 100%; object-fit: contain; }
/* Side-panel = top-right (col 4 since legacy-strip inserted at col 1) */
.side-area {
  grid-row: 1; grid-column: 4;
  background: #15151a; border-left: 1px solid #2a2a2a;
  display: flex; flex-direction: column; min-height: 0; overflow-y: auto;
}
/* Categories area = bottom, full width across all 4 columns */
.gallery {
  grid-row: 2; grid-column: 1 / 5;
  background: #0a0a0c; padding: 10px 14px; overflow-y: auto;
  max-height: 55vh; display: flex; flex-direction: column; gap: 6px;
  border-top: 1px solid #2a2a2a;
}
/* Legacy A-F GenAI card : base style. Sizing is set per container —
   `.legacy-strip .legacy-card` makes them fill width with 16:9 ratio. */
.legacy-card {
  background: #fafafa;
  border: 2px solid transparent; border-radius: 3px;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer; overflow: hidden; position: relative;
  transition: transform .08s, border-color .1s;
}
.legacy-card:hover { transform: scale(1.08); z-index: 4; }
.legacy-card.previewed { box-shadow: 0 0 0 3px #FF6A00 inset; }
.legacy-card-img { max-width: 100%; max-height: 100%; pointer-events: none; }
.legacy-card-label {
  position: absolute; top: 2px; left: 2px;
  background: rgba(0,0,0,.7); color: #fff;
  font-size: 9px; font-weight: 700; padding: 1px 4px; border-radius: 2px;
}
/* Verdict color encoding — see `feedback_viewer_selection_states.md`.
   The DA splits SELECTION (only one per shot) from HISTORY (multiple
   possible). Visually :
     - bright orange ring (DA color) + ✓ on the ACTIVE selection (= the
       one tracking.selected_image points to).
     - subtle muted-green hint on past `approved` verdicts (history).
     - subtle muted-amber on `passable`.
     - red faded on `rejected`.
   This way the user always sees AT MOST ONE bright marker per shot —
   the current production choice — and the history is informational. */
.legacy-card.verdict-approved {
  border-color: rgba(34,197,94,.45);  /* muted history green */
}
.legacy-card.verdict-passable {
  border-color: rgba(245,158,11,.40); opacity: 0.85;
}
.legacy-card.verdict-rejected {
  border-color: rgba(239,68,68,.6); opacity: 0.5;
}
/* The single "active selection" highlight — overrides any verdict border */
.legacy-card.verdict-selected {
  border-color: #FF6A00 !important;
  box-shadow: 0 0 0 2px #FF6A00, 0 0 12px rgba(255,106,0,.5) !important;
  opacity: 1 !important;
}
.legacy-card.verdict-selected::after {
  content: "✓ ACTIVE"; position: absolute; bottom: 2px; right: 2px;
  background: #FF6A00; color: #000; font-size: 9px; font-weight: 800;
  padding: 1px 5px; border-radius: 2px;
}
.cat-row {
  display: grid;
  grid-template-columns: 130px 1fr;
  gap: 10px; align-items: stretch;
  padding: 6px 0; border-bottom: 1px solid rgba(255,255,255,.04);
}
.cat-row:last-child { border-bottom: none; }
.cat-row-label {
  font-size: 11px; font-weight: 700; color: #FF6A00;
  text-transform: uppercase; letter-spacing: .8px;
  padding: 6px 4px 0; display: flex; flex-direction: column; gap: 3px;
}
.cat-row-label .cat-emoji { font-size: 18px; }
.cat-row-label .cat-count {
  font-size: 9px; color: #888; font-weight: 500; text-transform: none;
  letter-spacing: 0;
}
.cat-row-cards {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
  gap: 6px; align-items: stretch;
}
.cat-row-cards.dense {
  grid-template-columns: repeat(auto-fill, minmax(52px, 1fr));
  gap: 4px;
}
.cat-more-toggle {
  background: transparent; color: #888; border: none; cursor: pointer;
  font-size: 10px; padding: 2px 6px; font-family: inherit;
}
.cat-more-toggle:hover { color: #FF6A00; }
.cat-more-cards { display: none; margin-top: 6px; }
.cat-more-cards.expanded { display: grid; grid-template-columns: repeat(auto-fill, minmax(56px, 1fr)); gap: 4px; }
.card {
  background: #fafafa; aspect-ratio: 1 / 1;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer; border: 3px solid transparent; border-radius: 4px;
  overflow: hidden; position: relative; transition: transform .08s, border-color .1s;
}
.card:hover { transform: translateY(-2px); border-color: #FF6A00; z-index: 5; }
.card.selected {
  border-color: #FF6A00;  /* DA orange — single source of "active" marker */
  border-width: 3px;
  box-shadow: 0 0 0 1px #FF6A00, 0 0 12px rgba(255,106,0,.45);
}
.card.previewed { box-shadow: 0 0 0 3px #FF6A00 inset; }
.card-img { max-width: 86%; max-height: 86%; pointer-events: none; user-select: none; }
.card-meta {
  position: absolute; bottom: 0; left: 0; right: 0;
  background: rgba(0,0,0,.78); color: #fff;
  font-size: 10px; padding: 2px 6px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  opacity: 0; transition: opacity .12s; pointer-events: none;
}
.card:hover .card-meta { opacity: 1; }
.card.selected::after {
  content: "✓ ACTIVE"; position: absolute; top: 4px; right: 4px;
  background: #FF6A00; color: #000; padding: 2px 6px; border-radius: 3px;
  font-size: 9px; font-weight: 700; pointer-events: none;
}

.list-card-placeholder {
  background: #FF6A00; color: #000; padding: 40px; border-radius: 8px;
  margin: 24px; text-align: center;
}
.list-card-placeholder h2 { font-size: 24px; margin-bottom: 8px; }
.list-card-placeholder p { font-size: 14px; opacity: 0.85; }

.legacy-separator {
  grid-column: 1 / -1; padding: 14px 8px 8px;
  display: flex; align-items: center; gap: 10px;
  color: #888; font-size: 11px; text-transform: uppercase;
  letter-spacing: 1px; border-top: 1px dashed #444; margin-top: 6px;
}
.legacy-separator .legacy-label { white-space: nowrap; }
.card.legacy {
  border-color: rgba(255,106,0,.3);
  background: #f0f0f5;
}
.card.legacy::before {
  content: "GenAI"; position: absolute; top: 4px; left: 4px;
  background: rgba(255,106,0,.85); color: #000;
  padding: 1px 5px; border-radius: 3px;
  font-size: 9px; font-weight: 700; z-index: 2; pointer-events: none;
}

.filter-bar {
  background: #15151a; padding: 6px 16px; border-bottom: 1px solid #2a2a2a;
  display: flex; gap: 8px; align-items: center; flex-shrink: 0; font-size: 12px;
}
.filter-btn {
  background: #2a2a2a; color: #aaa; padding: 4px 12px;
  text-decoration: none; border-radius: 4px; font-weight: 600;
  border: 1px solid #444; font-size: 12px;
}
.filter-btn:hover { background: #3a3a3a; color: #fff; }
.filter-btn.active { background: #FF6A00; color: #000; border-color: #FF6A00; }
.filter-info { color: #888; margin-left: auto; }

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
  min-height: 200px; position: relative; align-items: center; justify-content: center;
  padding: 8px;
}
.preview-empty { color: #999; padding: 40px; text-align: center; flex-grow: 1; display: flex; align-items: center; justify-content: center; font-size: 13px; }
.preview-stage img { max-width: 100%; max-height: 100%; object-fit: contain; }
.preview-stage .preview-thumb-instant {
  /* Phase 1 of auto-preview : just the thumb, smaller and faded slightly
     so user knows the full scene-render is still loading. */
  max-width: 40%; max-height: 70%; opacity: 0.65;
  filter: blur(0.5px);
}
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
    aid = c.get("id")
    return {
        "id": aid,
        "src": c.get("source"),
        "sg": c.get("slug"),
        "lp": c.get("local_path"),
        "sc": c.get("score"),
    }


_THUMBS_ROOT = ROOT / "workspace" / ".cache" / "stock_thumbs"


def _thumb_url(asset_id: int) -> str:
    """Return path to pre-rasterized 224×224 PNG thumb (from CLIP encode pass).
    Falls back gracefully if missing."""
    return f"/workspace/.cache/stock_thumbs/{asset_id}.png"


def _select_tab_no_stock_view(project: str, episode: str, eps: list[str],
                                shot: int | None = None,
                                filter_mode: str = "all") -> str:
    """Fallback Select view for recipe v3 / auto pipeline episodes (v10+)
    that don't have stock_matches.json yet.

    Surfaces : top frame + tabs + per-shot table iterating script.json,
    each row shows the canonical Klein image (via AssetDiscovery cascade
    Z→F→E→D→C→B→A) + shot text. No stock candidates panel — just the
    canonical image. Click a row to navigate to that shot.

    To enable the full stock-match Select view, run
    `scripts/stock/03_match_episode.py --episode <ep>` which produces
    `segments/<ep>/stock_matches.json`.
    """
    from shared.asset_discovery import AssetDiscovery

    script_path = ROOT / "projects" / project / "scripts" / f"script_{episode}.json"
    if not script_path.exists():
        return (
            f"{_topbar_html(project, episode, eps)}"
            f"{_tabs_html(project, episode, 'select')}"
            f"<div style='padding:60px;text-align:center;color:#666;'>"
            f"Ni stock_matches.json ni script_{_esc(episode)}.json trouvés."
            f"</div>"
        )
    script = _read_json(script_path)
    shots_list = script.get("shots", [])
    if not shots_list:
        return (
            f"{_topbar_html(project, episode, eps)}"
            f"{_tabs_html(project, episode, 'select')}"
            f"<div style='padding:60px;text-align:center;color:#666;'>"
            f"Script vide pour {_esc(episode)}."
            f"</div>"
        )

    discovery = AssetDiscovery(project, episode)
    list_card_ids = _list_card_intro_shot_ids(project, episode)

    seg_dir = ROOT / "projects" / project / "segments" / episode

    def _resolve_canonical(sid: int) -> tuple[str | None, str | None]:
        """Resolve canonical Klein PNG for shot. Tries AssetDiscovery
        first, then falls back to direct filename scan supporting BOTH
        3-digit (auto pipeline) and 2-digit (main repo) padding patterns.
        """
        sel = discovery.selected_image_for_shot(sid)
        if sel and sel[0]:
            return ("/" + str(sel[0]).split("ClaudeCode_video-dub/")[-1], sel[1])
        # Fallback : try both padding patterns, cascade Z→F→E→D→C→B→A
        for digits in (3, 2):
            for ch in "ZFEDCBA":
                # Try _vN suffix variants first (preserve pattern)
                for suffix in ("_v3", "_v2", ""):
                    name = f"shot_{sid:0{digits}d}_flux_{ch}{suffix}.png"
                    p = seg_dir / name
                    if p.exists():
                        return ("/" + str(p).split("ClaudeCode_video-dub/")[-1], ch)
        return (None, None)

    # Build rows : one per shot
    rows = []
    for sh in shots_list:
        sid = sh.get("id")
        if sid is None:
            continue
        text = (sh.get("text") or "").replace("|", "/")[:120]
        section = sh.get("section", "")
        is_intro = sid in list_card_ids
        img_url, channel = _resolve_canonical(sid)
        if img_url:
            img_html = (
                f'<img src="{img_url}" alt="shot {sid}" '
                f'style="width:120px;aspect-ratio:16/9;object-fit:cover;'
                f'background:#fff;border:1px solid #ddd;border-radius:4px;">'
            )
            ch_badge = f'<span style="background:#FF6A00;color:#fff;padding:1px 6px;border-radius:3px;font-size:11px;font-weight:600;">{channel or "?"}</span>'
        else:
            img_html = (
                '<div style="width:120px;aspect-ratio:16/9;background:#f3f3f3;'
                'border:1px dashed #aaa;display:flex;align-items:center;'
                'justify-content:center;color:#999;font-size:11px;">no img</div>'
            )
            ch_badge = '<span style="color:#999;font-size:11px;">—</span>'

        section_color = "#ff6a00" if is_intro else "#666"
        rows.append(
            f'<tr style="border-bottom:1px solid #eee;">'
            f'<td style="padding:8px;text-align:center;font-weight:600;">{sid}</td>'
            f'<td style="padding:8px;color:{section_color};font-size:13px;">{section}</td>'
            f'<td style="padding:8px;">{img_html}</td>'
            f'<td style="padding:8px;text-align:center;">{ch_badge}</td>'
            f'<td style="padding:8px;font-size:14px;line-height:1.4;">{_esc(text)}</td>'
            f'</tr>'
        )

    info_block = (
        f'<div style="background:#fff8f2;border-left:3px solid #FF6A00;'
        f'padding:12px 18px;margin:0 0 18px;border-radius:0 6px 6px 0;'
        f'font-size:13px;color:#553;">'
        f'<strong>Recipe v3 / auto pipeline episode</strong> — '
        f'pas de stock_matches.json. La vue ci-dessous affiche l\'image '
        f'canonique Klein par shot (cascade Z→F→E→D→C→B→A via AssetDiscovery). '
        f'Pour activer la stock-match Select tab : '
        f'<code>scripts/stock/03_match_episode.py --episode {_esc(episode)}</code>.'
        f'</div>'
    )

    table = (
        f'<table style="width:100%;border-collapse:collapse;background:#fff;'
        f'border:1px solid #ddd;border-radius:6px;overflow:hidden;'
        f'font-family:system-ui,Arial,sans-serif;">'
        f'<thead style="background:#f8f8f8;border-bottom:2px solid #ddd;">'
        f'<tr>'
        f'<th style="padding:10px;text-align:center;width:50px;">#</th>'
        f'<th style="padding:10px;text-align:left;width:110px;">section</th>'
        f'<th style="padding:10px;text-align:left;width:140px;">canonical</th>'
        f'<th style="padding:10px;text-align:center;width:60px;">ch</th>'
        f'<th style="padding:10px;text-align:left;">text</th>'
        f'</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>'
    )

    return (
        f'{_topbar_html(project, episode, eps)}'
        f'{_tabs_html(project, episode, "select")}'
        f'<div style="padding:18px 24px;">'
        f'{info_block}'
        f'{table}'
        f'</div>'
    )


def _generate_select_tab(project: str, episode: str, eps: list[str], shot: int | None = None, filter_mode: str = "all") -> str:
    """SPA-style select tab : all data loaded once, Q/D nav is client-only.

    No page reload between shots. Image cards use pre-rasterized 224×224 PNG
    thumbs from workspace/.cache/stock_thumbs/{id}.png (cached during CLIP
    encoding pass, fallback to raw SVG path if thumb missing).
    """
    matches = _read_matches(project, episode)
    shots_data = matches.get("shots", {})
    if not shots_data:
        # 2026-05-30 — recipe v3 / auto pipeline episodes (v10+) don't have
        # stock_matches.json. Instead of dropping to a minimal table fallback,
        # we synthesise an empty `shots_data` dict from script.json so the
        # full SPA Select view runs (top frame + audio bar + shot nav + GenAI
        # bar + legacy Klein strip — only the stock candidates panel will be
        # empty). User sees the same rich UI as v02-v09, just without I/S/P
        # stock candidates. To populate those : run `scripts/stock/03_match_
        # episode.py --episode <ep>` to produce the matches JSON.
        script = _read_script(project, episode)
        shots_data = {
            str(s.get("id") or s.get("shot_id")): {
                "shot_id": s.get("id") or s.get("shot_id"),
                "I": [], "S": [], "P": [],
            }
            for s in script.get("shots", [])
            if (s.get("id") or s.get("shot_id")) is not None
        }
        if not shots_data:
            # Script also empty → genuine empty episode
            return _select_tab_no_stock_view(project, episode, eps, shot, filter_mode)

    all_shot_ids = sorted(int(k) for k in shots_data.keys())
    list_card_ids = _list_card_intro_shot_ids(project, episode)
    selected_ids = _selected_shots_for(project, episode)
    legacy_by_shot = _legacy_images_by_shot(project, episode)

    # Build flat per-shot data — embedded in page once, JS handles nav
    voice = _selected_voice(project, episode)
    timings = _voice_timings(project, episode, voice)
    timings_by_id = {t.get("id"): t for t in timings.get("shots", [])}
    full_audio_url = f"/projects/{project}/segments/{episode}/full_voice_{voice}.wav"

    # Pre-load tracking once
    tracking = _read_json(ROOT / "projects" / project / "tracking.json")
    tracking_lines = tracking.get("episodes", {}).get(episode, {}).get("lines", {})

    # Pre-load script too — `shots_data` comes from `stock_matches.json` which is
    # FROZEN at the time of the last `03_match_episode.py` run and DOES NOT include
    # `text_display`. The live source of truth for highlights is the script JSON.
    # Without this, the highlight textarea in /studio always showed empty after
    # script edits, even though /api/save_text_display had persisted them.
    script_shots = _read_script(project, episode).get("shots", [])
    script_by_id = {(s.get("id") or s.get("shot_id")): s for s in script_shots}

    # Pre-resolve "selected file missing from matches" lookups in bulk
    seen_paths: set[str] = set()
    paths_to_resolve: list[str] = []
    for sid in all_shot_ids:
        tr = tracking_lines.get(str(sid - 1), {})
        sp = (tr.get("selected_image_file") or "").lstrip("/")
        if sp and sp not in seen_paths:
            seen_paths.add(sp)
            paths_to_resolve.append(sp)
    path_to_asset: dict[str, dict] = {}
    if paths_to_resolve:
        from shared.stock.catalog import db as _db
        with _db() as conn:
            placeholders = ",".join("?" * len(paths_to_resolve))
            for r in conn.execute(
                f"SELECT id, source, slug, local_path FROM assets WHERE local_path IN ({placeholders})",
                paths_to_resolve,
            ).fetchall():
                path_to_asset[r["local_path"]] = {"id": r["id"], "src": r["source"], "sg": r["slug"], "lp": r["local_path"], "sc": 999}

    GALLERY_LIMIT = 60  # smaller than 100 to keep total page weight low
    all_shots_data: list[dict] = []
    for sid in all_shot_ids:
        sd = shots_data.get(str(sid), {})
        tr = tracking_lines.get(str(sid - 1), {})
        selected_path = (tr.get("selected_image_file") or "").lstrip("/")

        # Merge + dedupe + sort by score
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

        # Selected first
        sel_idx = None
        for i, c in enumerate(merged):
            if c.get("local_path") == selected_path:
                sel_idx = i
                break
        if sel_idx is not None:
            sel = merged.pop(sel_idx)
            merged.insert(0, sel)
        elif selected_path and selected_path in path_to_asset:
            merged.insert(0, dict(path_to_asset[selected_path]))

        gallery = merged[:GALLERY_LIMIT]
        # Compact JSON for the wire
        cands = []
        for c in gallery:
            cands.append({
                "id": c.get("id"),
                "src": c.get("source") or c.get("src"),
                "sg": c.get("slug") or c.get("sg"),
                "lp": c.get("local_path") or c.get("lp"),
                "sc": round(float(c.get("score", 0)), 3),
            })

        # Append legacy A-F Klein/Flux images (previously generated by our
        # pipeline) at the very end, marked with `legacy=true` so JS can
        # insert a visual separator before them.
        for leg in legacy_by_shot.get(sid, []):
            cands.append({
                "id": leg["id"],
                "src": leg["src"],
                "sg": leg["sg"],
                "lp": leg["lp"],
                "legacy": True,
            })

        # ── Legacy bar : card per shot variant (with verdict color)
        # Two families coexist :
        #   • W word-images : ALL variants kept (user may have generated
        #     multiple words for a same shot — e.g. "10 POMPES" + "1 minute"
        #     on shot 57 v02). Selection compared via `selected_image_file`
        #     (the exact path of the chosen variant).
        #   • A-F Klein/Flux : ONE card per channel (newest variant per glob)
        #     — verdict from `verdict_<X>_image` in tracking.json.
        # Order : W first (most recent user intent), then A→F (pipeline history).
        #
        # ⚠ ANTI-REGRESSION : when adding a new on-disk asset type (e.g.
        # future X, Y channels), extend BOTH the glob in
        # `_legacy_images_by_shot` AND this construction loop (regex +
        # ordering). The W word-images were missed in the v7 initial
        # implementation (regex `shot_\d+_flux_([A-F])` skipped them via
        # `continue`) — visible after shot 57 v02 incident 2026-05-12 soir.
        legacy_bar = []

        # 1. W word-images — ALL variants, in glob order (older→newer)
        sel_image_file = tr.get("selected_image_file") or ""
        sel_is_w = (tr.get("selected_image") == "W")
        verdict_w = (tr.get("verdict_W_image") or "").lower()
        for leg in legacy_by_shot.get(sid, []):
            if not leg.get("channel") == "W":
                continue
            # Selected if this exact W variant matches selected_image_file
            this_path = leg["lp"]
            is_selected = sel_is_w and (sel_image_file.endswith(leg["lp"].split("/")[-1])
                                        or sel_image_file == this_path)
            legacy_bar.append({
                "ch": "W",
                "lp": this_path,
                "v": verdict_w if is_selected else "",  # verdict only attached to selected variant
                "sel": 1 if is_selected else 0,
                "slug": leg.get("word_slug", ""),  # display tag (e.g. "10_POMPES")
            })

        # 2. A-F Klein/Flux — expose ALL versions per channel, newest first.
        # Fix 2026-05-19 : auparavant seul le dernier variant glob-sorted était
        # gardé (`legacy_by_channel[ch] = leg`) → user voyait juste _v3 sans
        # pouvoir comparer avec canonical et _v2. Maintenant chaque variant
        # `_vN` apparaît comme une carte distincte (newest on top).
        #
        # Le verdict (`verdict_F_image`) est per-channel donc partagé entre
        # tous les variants. La sélection `selected_image=F` reste channel-
        # level (AssetDiscovery résout au newest via glob pour la prod). Le
        # `selected_image_file` enregistre la variante exacte si elle a été
        # cliquée — c'est ce qui permet à un user de figer une variante non-
        # newest comme prod.
        from pathlib import Path as _Path

        def _version_key(filename: str) -> int:
            """canonical (no `_vN`) = 1, `_v2.png` = 2, `_v3.png` = 3, ..."""
            m = re.search(r"_v(\d+)\.png$", filename)
            return int(m.group(1)) if m else 1

        legacy_by_channel: dict[str, list[dict]] = {}
        for leg in legacy_by_shot.get(sid, []):
            if leg.get("channel") in (None, "W"):
                continue
            # Channel Z = canon recipe-driven (Petit Malin v3 — 2026-05-29).
            # Channels ZA/ZB/ZC = per-mode variants for v08+ 3-mode authoring
            # (2026-05-30). Regex matches `Z` direct (sa group 1) OR `ZA/ZB/ZC`
            # (sa group 1). Order matters: ZA|ZB|ZC must come before [A-FZ]
            # to win the alternation.
            ch_match = re.match(r"shot_\d+_flux_(Z[ABC]|[A-FZ])", leg["sg"])
            if not ch_match:
                continue
            ch = ch_match.group(1)
            legacy_by_channel.setdefault(ch, []).append(leg)

        # Iterate Z → F → A so Channel Z (canon recipe v3) ranks first, then
        # the F = Klein 4B legacy pipeline, etc. Within each channel,
        # variants are already sorted newest-first below.
        for ch in ("Z", "F", "E", "D", "C", "B", "A"):
            variants = legacy_by_channel.get(ch, [])
            if not variants:
                continue
            # Sort newest first (highest _vN, canonical=v1 last in list)
            variants.sort(key=lambda l: -_version_key(_Path(l["lp"]).name))
            verdict = (tr.get(f"verdict_{ch}_image") or "").lower()
            sel_image_file = tr.get("selected_image_file") or ""
            sel_filename = _Path(sel_image_file).name if sel_image_file else ""
            ch_is_selected_channel = (tr.get("selected_image") == ch)
            for idx, leg in enumerate(variants):
                this_filename = _Path(leg["lp"]).name
                vnum = _version_key(this_filename)
                vlabel = "" if vnum == 1 else f"v{vnum}"
                # A variant is "selected" if its channel matches the verdict
                # cascade selection AND (no specific file pinned OR this exact
                # file is pinned). Default channel-selection picks the newest
                # variant — which is idx=0 after the sort above.
                if ch_is_selected_channel:
                    if sel_filename:
                        is_selected = (this_filename == sel_filename)
                    else:
                        is_selected = (idx == 0)
                else:
                    is_selected = False
                legacy_bar.append({
                    "ch": ch,
                    "lp": leg["lp"],
                    "v": verdict if is_selected else verdict,  # verdict shared by all variants of channel
                    "sel": 1 if is_selected else 0,
                    "vn": vnum,      # version number (1 = canonical, 2+ = _vN)
                    "vlab": vlabel,  # display label "v2", "v3", "" for canonical
                })

        # ── Active path resolved by AssetDiscovery cascade ──
        # This is the path the OLD viewer / production pipeline would
        # actually render for this shot (via verdict cascade + disk
        # fallback). When the user opens /studio?tab=select, the preview
        # should auto-load THIS image (the "current production choice")
        # so they can compare against the new stock candidates.
        try:
            from shared.asset_discovery import AssetDiscovery as _AD
            _disco = _AD(project, episode)
            # Bug fix 2026-05-14 : pass skip_channels=() so W (word-image) is
            # honored in the Select tab's "active production choice" preview.
            # Default skip_channels=("W",) is for production scene_renderer
            # (which paints W as text-overlay over the Klein image), but the
            # /studio preview must show whatever the user actually picked —
            # including W when they generated + selected a word-image.
            _resolved, _resolved_ch = _disco.selected_image_for_shot(
                sid, skip_channels=()
            )
            active_legacy_path = (
                str(_resolved.relative_to(ROOT)) if _resolved else ""
            )
            active_legacy_channel = _resolved_ch or ""
        except Exception:
            active_legacy_path = ""
            active_legacy_channel = ""

        tsh = timings_by_id.get(sid, {})
        all_shots_data.append({
            "id": sid,
            "text": sd.get("text", ""),
            # text_display = same text with **markdown** for orange highlights.
            # Source of truth = script.json `shots[].text_display` (read by
            # generate_scenes.py at production). `shots_data` is from
            # `stock_matches.json` which is frozen at match-time — it never
            # has text_display. Always read this from the live script.
            "td": (script_by_id.get(sid, {}).get("text_display") or ""),
            "section": sd.get("section", ""),
            "q": sd.get("query_en", ""),
            "lc": sid in list_card_ids,
            "as": tsh.get("start", 0.0),
            "ae": tsh.get("end", 1.0),
            "sp": selected_path,
            "cands": cands,
            "legbar": legacy_bar,        # A-F GenAI cards with verdicts
            "lap": active_legacy_path,   # resolved path by AssetDiscovery cascade
            "lac": active_legacy_channel,  # channel letter (A-F) of the active legacy
        })

    # Filter "todo" — use the same `selected_ids` set computed by
    # AssetDiscovery cascade above, so this count matches the /storyboard
    # legacy viewer EXACTLY. Previously this checked `d["sp"]` which only
    # looked at `selected_image_file` and missed all 693 Klein/Flux
    # verdict-based selections → inflated todo counts.
    nav_ids_full = [d["id"] for d in all_shots_data if not d["lc"]]
    nav_ids_todo = [
        d["id"] for d in all_shots_data
        if not d["lc"] and d["id"] not in selected_ids
    ]
    nav_ids = nav_ids_todo if filter_mode == "todo" else nav_ids_full

    if not nav_ids:
        if filter_mode == "todo":
            return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#0d6;'><h2>🎉 Tous les shots sont validés !</h2><p style='margin-top:12px;color:#999;'>Bascule sur <a style='color:#FF6A00' href='/studio?project={_esc(project)}&episode={_esc(episode)}&tab=select&filter=all'>filter=all</a> pour re-naviguer.</p></div>"
        return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#999;'>Aucun shot disponible.</div>"

    if shot is None or shot not in nav_ids:
        shot = nav_ids[0]

    todo_count = len(nav_ids_todo)
    full_count = len(nav_ids_full)
    # Legacy variables still referenced by the template below
    is_list_card = False  # initial render will handle this client-side
    n_total_candidates = next((len(d["cands"]) for d in all_shots_data if d["id"] == shot), 0)
    sd = next((d for d in all_shots_data if d["id"] == shot), {})
    audio_url = full_audio_url
    list_card_msg = ""

    filter_toggle_url_all = f"/studio?project={_esc(project)}&episode={_esc(episode)}&tab=select&filter=all&shot={shot}"
    filter_toggle_url_todo = f"/studio?project={_esc(project)}&episode={_esc(episode)}&tab=select&filter=todo"
    filter_btn_html = (
        f'<a class="filter-btn{" active" if filter_mode == "todo" else ""}" href="{filter_toggle_url_todo}">🔘 todo only ({todo_count})</a>'
        f'<a class="filter-btn{" active" if filter_mode == "all" else ""}" href="{filter_toggle_url_all}">📋 all non-list-card ({full_count})</a>'
    )

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "select")}

<div class="shot-bar">
  <span class="shot-pos" id="shot-pos">…</span>
  <span class="shot-section" id="shot-section">…</span>
  <span class="shot-text" id="shot-text">…</span>
  <span class="shot-query" id="shot-query">…</span>
  <span class="shot-audio">
    <audio id="audio" src="{audio_url}" preload="auto"></audio>
    🔊 <span id="audio-status">ready</span>
  </span>
</div>

<div class="filter-bar">
  {filter_btn_html}
  <span class="filter-info" id="filter-info">Loading…</span>
</div>

<div class="main-area">
  <!-- COL 1 — Legacy A-F GenAI strip (vertical, verdict colors).
       Klein/Flux variants from the OLD /storyboard pipeline so the user
       can challenge previously-validated choices and migrate progressively. -->
  <aside class="legacy-strip" id="legacy-strip">
    <div class="legacy-strip-header">
      <span>🤖 GenAI<br>A → F</span>
      <span class="ls-count" id="ls-count">—</span>
    </div>
    <!-- legacy cards injected by renderShot() -->
  </aside>

  <!-- COL 2 — vertical strip of top-K Drawings -->
  <aside class="drawings-strip" id="drawings-strip">
    <div class="drawings-strip-header">
      <span>🎨 Top<br>Drawings</span>
      <span class="ds-count" id="ds-count">—</span>
    </div>
    <!-- thumbs injected by renderShot() — repurpose existing .card class -->
  </aside>

  <!-- COL 3 — 16:9 preview canvas -->
  <div class="preview-area">
    <div class="preview-canvas" id="preview">
      <div class="preview-empty">Loading…</div>
    </div>
    <div class="preview-caption">
      <span id="preview-caption-left">—</span>
      <span id="preview-caption-right"></span>
    </div>
  </div>

  <!-- RIGHT — actions + confirm (unchanged) -->
  <aside class="side-area">
    <div class="side-section">
      <h3>🎨 Highlights orange</h3>
      <p style="color:#aaa;font-size:11px;margin-bottom:6px;line-height:1.4;">
        Encadre les mots à mettre en orange avec <code>**mot**</code>. Vide = pas de highlights.
        La preview se met à jour automatiquement après ~600ms.
      </p>
      <textarea id="hl-textarea"
        style="width:100%;background:#1a1a1a;color:#eee;border:1px solid #333;padding:8px;border-radius:4px;font-family:ui-monospace,monospace;font-size:12px;line-height:1.45;resize:vertical;min-height:60px;"
        placeholder="Ex: Tu fais **4 erreurs** invisibles en 3 secondes."></textarea>
      <div style="display:flex;gap:6px;margin-top:6px;">
        <button id="hl-reset-btn" onclick="resetHighlights()"
          style="background:#333;color:#ddd;border:1px solid #444;padding:6px 10px;border-radius:4px;cursor:pointer;font-size:11px;flex:1;">
          ↺ Reset (=texte)
        </button>
        <button id="hl-save-btn" onclick="saveHighlights()"
          style="background:#FF6A00;color:#000;border:none;padding:6px 10px;border-radius:4px;cursor:pointer;font-weight:700;font-size:11px;flex:2;">
          💾 Sauver (persiste)
        </button>
      </div>
      <div id="hl-status" style="font-size:10px;color:#777;margin-top:5px;min-height:13px;"></div>
    </div>

    <div class="side-section">
      <h3>Autres options</h3>
      <div class="side-actions">
        <button onclick="openWordImage()">🟧 Word image</button>
        <button onclick="openGenAI()">🤖 GenAI prompt</button>
      </div>
    </div>
    <div class="side-section">
      <h3>Validation</h3>
      <p style="color:#aaa;font-size:11px;margin-bottom:10px;line-height:1.4;">
        <kbd>Z</kbd> confirme l'image actuelle.<br>
        <kbd>S</kbd> annule la sélection.<br>
        <kbd>Q</kbd>/<kbd>D</kbd> nav prev/next.
      </p>
      <button onclick="confirmSelection()" style="background:#FF6A00;color:#000;border:none;padding:10px 16px;border-radius:4px;cursor:pointer;font-weight:700;width:100%;font-size:13px;">
        ✓ Confirmer (Z)
      </button>
    </div>
  </aside>

  <!-- BOTTOM (spans 3 cols) — 3 category rows : Drawings / Pictos / Emojis -->
  <div class="gallery" id="gallery">
    <div style="padding:60px;text-align:center;color:#888;">Loading shots…</div>
  </div>
</div>

<div class="bottom-bar">
  <div>
    <kbd>Q</kbd> prev · <kbd>D</kbd> next · <kbd>Z</kbd> confirmer · <kbd>S</kbd> annuler la sélection
  </div>
  <div id="bottom-bar-info">Loading…</div>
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

<!-- GenAI modal — auto-generated prompt -->
<div class="modal-bg" id="modal-genai">
  <div class="modal">
    <h3>🤖 GenAI request — prompt auto-généré</h3>
    <label>Prompt Klein/Flux généré (auto, éditable) :</label>
    <textarea id="genai-input" placeholder="Loading auto-generated prompt..." rows="6"></textarea>
    <p style="font-size:11px;color:#888;margin-bottom:12px;">
      Ajoute à <code>_genai_queue.json</code> · run pipeline plus tard.
    </p>
    <div class="actions">
      <button onclick="closeModal('genai')">Cancel</button>
      <button class="ok" onclick="submitGenAI()">Queue prompt</button>
    </div>
  </div>
</div>

<script>
const project = "{_esc(project)}";
const episode = "{_esc(episode)}";
const filterMode = {json.dumps(filter_mode)};
// All shots' data embedded in page once. JS handles all nav client-side.
const ALL_SHOTS = {json.dumps(all_shots_data)};
const NAV_IDS = {json.dumps(nav_ids)};
const TODO_COUNT = {todo_count};
const FULL_COUNT = {full_count};

// Build {{ shot_id: data }} index for O(1) lookups
const SHOT_BY_ID = {{}};
for (const s of ALL_SHOTS) SHOT_BY_ID[s.id] = s;

let currentShot = {shot};
let _previewedAssetId = null;
const _previewCache = new Map();  // key=`${{shot}}_${{asset}}` → preview_url

function toast(msg, color) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.background = color || '#00d56a';
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 1300);
}}

function thumbUrl(assetId, fallbackLp) {{
  // Cached 224×224 PNG from CLIP encoding pass. Browser caches aggressively.
  return `/workspace/.cache/stock_thumbs/${{assetId}}.png`;
}}

function renderShot(sid) {{
  currentShot = sid;
  const d = SHOT_BY_ID[sid];
  if (!d) return;

  // Header
  const idxInNav = NAV_IDS.indexOf(sid);
  const progress = idxInNav >= 0 ? `${{idxInNav + 1}} / ${{NAV_IDS.length}}` : '—';
  document.getElementById('shot-pos').textContent = `Shot #${{sid}} · ${{progress}}${{d.lc ? ' · LIST-CARD' : ''}}`;
  document.getElementById('shot-section').textContent = d.section;
  document.getElementById('shot-text').textContent = d.text;
  document.getElementById('shot-query').textContent = '→ ' + d.q;
  document.getElementById('filter-info').textContent = `${{d.cands.length}} candidats · 🟢 sélectionné en premier`;
  document.getElementById('bottom-bar-info').textContent = `Click image = preview · Z confirme · ${{d.cands.length}} candidats`;

  // Sync highlights textarea with this shot's text_display.
  // Empty td → pre-fill with plain text so user can just add ** markers
  // around the words they want orange (no need to retype the sentence).
  const hlTa = document.getElementById('hl-textarea');
  if (hlTa) {{
    hlTa.value = d.td || d.text || '';
    document.getElementById('hl-status').textContent =
      d.td ? ('✓ saved · ' + (d.td.match(/\\*\\*/g)||[]).length/2 + ' highlight(s)') : '∅ pas de highlights';
  }}

  // Gallery
  const gallery = document.getElementById('gallery');
  if (d.lc) {{
    gallery.innerHTML = `
      <div class="list-card-placeholder">
        <h2>📋 List-card shot</h2>
        <p>Ce shot ("${{escapeHtml(d.text.slice(0,80))}}…") est une intro "Technique numéro X".<br>
        Rendu auto par <code>list_card_renderer</code>.<br>
        <strong>Aucune image stock requise.</strong> Press <kbd>D</kbd> pour passer.</p>
      </div>`;
  }} else {{
    // ── Strict 3-category mapping ────────────────────────────────────────
    // D = 🎨 Drawings  (manypixels, undraw, storyset, ira, lukasz, doodles,
    //     flowbite, healthicons, AND legacy A-F Klein/Flux renders)
    // P = 📐 Pictogrammes  (phosphor, tabler, carbon, heroicons, public-domain,
    //     lukasz-adam-icons — line/solid icons)
    // E = 😀 Emojis  (twemoji, noto, fluent-*, openmoji)
    const CATEGORY_OF_SOURCE = {{
      // Drawings
      'manypixels-flatline': 'D', 'manypixels-monochrome': 'D',
      'manypixels-outline':  'D', 'manypixels-two-color': 'D',
      'manypixels-isometric':'D',
      'undraw': 'D', 'storyset-pana': 'D', 'ira-design': 'D',
      'lukasz-adam': 'D', 'flowbite-3d': 'D', 'mega-doodles': 'D',
      'open-doodles': 'D', 'open-doodles-stanley': 'D',
      'healthicons-filled': 'D',
      // Pictogrammes
      'phosphor-fill': 'P', 'phosphor-bold': 'P', 'phosphor-duotone': 'P',
      'tabler-filled': 'P', 'heroicons-solid': 'P',
      'carbon-pictograms': 'P', 'lukasz-adam-icons': 'P',
      'public-domain': 'P',
      // Emojis
      'twemoji': 'E', 'noto-emoji': 'E',
      'fluent-flat': 'E', 'fluent-color': 'E',
      'fluent-animated-png': 'E', 'openmoji-color': 'E',
    }};
    const CATEGORIES = [
      {{key: 'D', emoji: '🎨', label: 'Drawings'}},
      {{key: 'P', emoji: '📐', label: 'Pictogrammes'}},
      {{key: 'E', emoji: '😀', label: 'Emojis'}},
    ];

    // Bucket candidates by category. Legacy A-F (Klein/Flux) are HIDDEN
    // from the 3-category gallery because they have their own dedicated
    // legacy-strip on the left of the preview (with verdict colors).
    // The bottom gallery is for fresh semantic stock matches only.
    const by_cat = {{D: [], P: [], E: []}};
    for (const c of d.cands) {{
      if (c.legacy) continue;
      const cat = CATEGORY_OF_SOURCE[c.src] || 'D';
      by_cat[cat].push(c);
    }}

    const TOP_PER_ROW = 12;  // top candidates rendered in the main row
    const MORE_PER_ROW = 36; // overflow shown inside "More" expansion

    function cardHtml(c) {{
      const isSel = (c.lp === d.sp);
      const cls = ['card', isSel ? 'selected' : '', c.legacy ? 'legacy' : ''].filter(Boolean).join(' ');
      const dataAttrs = `data-asset-id="${{escapeHtml(String(c.id))}}" data-lp="${{escapeHtml(c.lp)}}"${{c.legacy ? ' data-legacy="1"' : ''}}`;
      const imgSrc = c.legacy ? ('/' + c.lp) : thumbUrl(c.id);
      return `<div class="${{cls}}" ${{dataAttrs}} title="${{escapeHtml(c.sg)}} · score ${{(c.sc || 0).toFixed(2)}}">
        <img class="card-img" src="${{imgSrc}}" alt="${{escapeHtml(c.sg)}}" loading="lazy"
          onerror="this.onerror=null;this.src='/'+this.dataset.lp;">
      </div>`;
    }}

    let html = '';
    for (const cat of CATEGORIES) {{
      const items = by_cat[cat.key];
      const top = items.slice(0, TOP_PER_ROW);
      const more = items.slice(TOP_PER_ROW, TOP_PER_ROW + MORE_PER_ROW);
      html += `<div class="cat-row">
        <div class="cat-row-label">
          <span class="cat-emoji">${{cat.emoji}}</span>
          <span>${{escapeHtml(cat.label)}}</span>
          <span class="cat-count">${{items.length}} matches</span>
          ${{more.length ? `<button class="cat-more-toggle" data-cat="${{cat.key}}">+ ${{more.length}} more</button>` : ''}}
        </div>
        <div class="cat-row-content">
          <div class="cat-row-cards">
            ${{top.map(cardHtml).join('')}}
            ${{top.length === 0 ? '<div style="color:#666;font-size:11px;padding:8px;">(aucun match)</div>' : ''}}
          </div>
          ${{more.length ? `<div class="cat-more-cards" data-cat="${{cat.key}}">${{more.map(cardHtml).join('')}}</div>` : ''}}
        </div>
      </div>`;
    }}
    gallery.innerHTML = html;
    gallery.querySelectorAll('.card').forEach(card => {{
      card.addEventListener('click', () => previewCard(card));
    }});
    // "+ N more" toggle handlers
    gallery.querySelectorAll('.cat-more-toggle').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const cat = btn.dataset.cat;
        const target = gallery.querySelector('.cat-more-cards[data-cat="' + cat + '"]');
        if (!target) return;
        const open = target.classList.toggle('expanded');
        btn.textContent = open ? '− hide' : ('+ ' + (target.children.length) + ' more');
      }});
    }});

    // ── Left strip #2 : top-K Drawings (col 2 in the 4-col grid). Stock-
    //    only — legacy A-F GenAI cards are surfaced in the legacy-strip
    //    on col 1 (next to this one), so the user sees pure semantic-match
    //    drawings here and the GenAI history alongside.
    const stripEl = document.getElementById('drawings-strip');
    const drawingsTop = by_cat['D'].filter(c => !c.legacy).slice(0, 15);
    const dsHeader = stripEl.querySelector('.drawings-strip-header');
    stripEl.innerHTML = '';
    stripEl.appendChild(dsHeader);
    document.getElementById('ds-count').textContent =
        by_cat['D'].filter(c => !c.legacy).length + ' matches';
    for (const c of drawingsTop) {{
      const isSel = (c.lp === d.sp);
      const wrap = document.createElement('div');
      wrap.className = 'card' + (isSel ? ' selected' : '') + (c.legacy ? ' legacy' : '');
      wrap.dataset.assetId = String(c.id);
      wrap.dataset.lp = c.lp;
      if (c.legacy) wrap.dataset.legacy = '1';
      wrap.title = c.sg + ' · ' + (c.sc || 0).toFixed(2);
      const im = document.createElement('img');
      im.className = 'card-img';
      im.loading = 'lazy';
      im.src = c.legacy ? ('/' + c.lp) : thumbUrl(c.id);
      im.setAttribute('onerror', "this.onerror=null;this.src='/'+this.dataset.lp;");
      wrap.appendChild(im);
      wrap.addEventListener('click', () => previewCard(wrap));
      stripEl.appendChild(wrap);
    }}

    // ── Left strip #1 : Legacy A-F GenAI variants (vertical), with
    //    verdict color (approved/passable/rejected) + selected check.
    //    Moved out of the horizontal bar below the preview in v6 → now
    //    a side strip with the same organization as the drawings strip.
    const legStripEl = document.getElementById('legacy-strip');
    const lsHeader = legStripEl.querySelector('.legacy-strip-header');
    legStripEl.innerHTML = '';
    legStripEl.appendChild(lsHeader);
    const legList = d.legbar || [];
    document.getElementById('ls-count').textContent =
        legList.length ? legList.length + ' variants' : '—';
    if (legList.length === 0) {{
      const span = document.createElement('div');
      span.className = 'legacy-strip-empty';
      span.textContent = 'aucun GenAI Klein/Flux';
      legStripEl.appendChild(span);
    }} else {{
      for (const leg of legList) {{
        const cls = ['legacy-card'];
        if (leg.v === 'approved') cls.push('verdict-approved');
        else if (leg.v === 'passable') cls.push('verdict-passable');
        else if (leg.v === 'rejected') cls.push('verdict-rejected');
        if (leg.sel) cls.push('verdict-selected');
        const card = document.createElement('div');
        card.className = cls.join(' ');
        card.dataset.lp = leg.lp;
        card.dataset.legacy = '1';
        card.dataset.channel = leg.ch;
        if (leg.vn) card.dataset.version = leg.vn;
        // Label : "W" channel can have multiple slugged variants (e.g. 10_POMPES,
        // 1_minute) — show slug for disambiguation. A-F : channel letter + version
        // suffix (canonical = "F", v2 = "F·v2", v3 = "F·v3" etc). Fix 2026-05-19
        // expose all Klein/Flux versions, newest on top — user requested.
        let label;
        let tooltipLabel;
        if (leg.ch === 'W' && leg.slug) {{
          label = leg.slug.replace(/_/g, ' ');
          tooltipLabel = 'W · ' + leg.slug;
        }} else if (leg.vlab) {{
          label = leg.ch + '·' + leg.vlab;
          tooltipLabel = 'Channel ' + leg.ch + ' (' + leg.vlab + ')';
        }} else {{
          label = leg.ch;
          tooltipLabel = 'Channel ' + leg.ch + ' (canonical)';
        }}
        card.title = tooltipLabel + ' · ' + (leg.v || 'no verdict') + (leg.sel ? ' · SELECTED' : '');
        card.innerHTML =
          '<span class="legacy-card-label">' + label + '</span>' +
          '<img class="legacy-card-img" src="/' + leg.lp + '" loading="lazy">';
        card.addEventListener('click', () => previewCard(card));
        legStripEl.appendChild(card);
      }}
    }}
  }}

  // Audio seek (single element, no reload)
  if (!d.lc) {{
    audio.currentTime = d.as;
    _stopAt = d.ae;
    audio.play().catch(() => {{}});
    document.getElementById('audio-status').textContent = `playing ${{d.as.toFixed(1)}}s-${{d.ae.toFixed(1)}}s`;
  }} else {{
    audio.pause();
    document.getElementById('audio-status').textContent = 'list-card';
  }}

  // ── Auto-preview cascade ────────────────────────────────────────────
  // Priority order (the FIRST match wins) :
  //   1. Stock card already validated (`.card.selected` in bottom gallery)
  //   2. Legacy A-F image resolved by AssetDiscovery (`d.lap`) — what the
  //      OLD viewer / production pipeline would render. This is what the
  //      user wants to see by default : "l'image déjà validée par l'ancien
  //      viewer, lorsqu'elle existe".
  //   3. Top semantic stock match (`gallery .cat-row .card` first)
  _previewedAssetId = null;
  _previewedIsLegacy = false;
  _previewedLp = null;
  if (d.lc) {{
    document.getElementById('preview').innerHTML =
      `<div class="preview-empty">List-card shot — pas de stock image.</div>`;
    document.getElementById('preview-caption-left').textContent = 'list-card';
    document.getElementById('preview-caption-right').textContent = '';
  }} else {{
    // 1. Stock card already validated ?
    let target = gallery.querySelector('.card.selected');
    // 2. Legacy A-F resolved by AssetDiscovery — find the matching card
    //    in the legacy-strip by data-lp.
    if (!target && d.lap) {{
      target = document.querySelector(
        '.legacy-card[data-lp="' + CSS.escape(d.lap) + '"]'
      );
    }}
    // 3. Top semantic stock match
    if (!target) target = gallery.querySelector('.cat-row .card');
    if (target) {{
      const lp = target.dataset.lp;
      const assetId = target.dataset.assetId;
      const isLegacy = target.dataset.legacy === '1';
      const thumbSrc = isLegacy ? ('/' + lp) : thumbUrl(assetId);
      document.getElementById('preview').innerHTML =
        `<img class="preview-thumb-instant" src="${{thumbSrc}}" alt="instant preview">`;
      document.getElementById('preview-caption-left').textContent =
        isLegacy ? ('⏳ rendering full… (legacy ' + (target.dataset.channel || '?') + ')')
                 : '⏳ rendering full…';
      document.getElementById('preview-caption-right').textContent = '';
      // Mark which legacy card is currently the active one
      document.querySelectorAll('.legacy-card.previewed').forEach(c => c.classList.remove('previewed'));
      if (isLegacy) target.classList.add('previewed');
      setTimeout(() => previewCard(target), 50);
    }} else {{
      document.getElementById('preview').innerHTML =
        `<div class="preview-empty">Pas de match. Utilise Word image ou GenAI.</div>`;
      document.getElementById('preview-caption-left').textContent = '—';
      document.getElementById('preview-caption-right').textContent = '';
    }}
  }}

  // Update URL without reload
  const newUrl = `/studio?project=${{encodeURIComponent(project)}}&episode=${{encodeURIComponent(episode)}}&tab=select&shot=${{sid}}&filter=${{filterMode}}`;
  history.replaceState({{}}, '', newUrl);

  // Prefetch next/prev shot thumbs (idle)
  setTimeout(() => prefetchAdjacent(sid), 200);
}}

function escapeHtml(s) {{
  return String(s).replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}})[c]);
}}

function prefetchAdjacent(sid) {{
  const idx = NAV_IDS.indexOf(sid);
  const targets = [NAV_IDS[idx + 1], NAV_IDS[idx - 1]].filter(x => x !== undefined);
  for (const t of targets) {{
    const d = SHOT_BY_ID[t];
    if (!d) continue;
    for (const c of d.cands.slice(0, 24)) {{
      const img = new Image();
      img.src = thumbUrl(c.id);
    }}
  }}
}}

function navShot(target) {{
  if (target === currentShot) return;
  renderShot(target);
}}

function nextShot() {{
  const idx = NAV_IDS.indexOf(currentShot);
  if (idx >= 0 && idx + 1 < NAV_IDS.length) return NAV_IDS[idx + 1];
  return currentShot;
}}
function prevShot() {{
  const idx = NAV_IDS.indexOf(currentShot);
  if (idx > 0) return NAV_IDS[idx - 1];
  return currentShot;
}}

// Preview: REAL scene MP4
let _previewedIsLegacy = false;
let _previewedLp = null;

// Holds the AbortController of the inflight previewCard fetch. When the
// user nav Q/D before a render finishes, we cancel the old request so it
// doesn't pile up on the server side (the network-error symptom).
let _previewAbortCtrl = null;

async function previewCard(cardEl) {{
  // Abort any inflight previewCard before starting a new one.
  if (_previewAbortCtrl) {{
    try {{ _previewAbortCtrl.abort(); }} catch (e) {{}}
  }}
  _previewAbortCtrl = new AbortController();
  const localCtrl = _previewAbortCtrl;
  const shotAtStart = currentShot;

  const assetIdRaw = cardEl.dataset.assetId;
  const isLegacy = cardEl.dataset.legacy === '1';
  const lp = cardEl.dataset.lp;
  _previewedIsLegacy = isLegacy;
  _previewedLp = lp;
  _previewedAssetId = isLegacy ? null : parseInt(assetIdRaw);

  document.querySelectorAll('.card.previewed').forEach(c => c.classList.remove('previewed'));
  cardEl.classList.add('previewed');

  const cacheKey = `${{currentShot}}_${{isLegacy ? 'leg_' + lp : assetIdRaw}}`;
  const stage = document.getElementById('preview');
  const captionText = (cardEl.getAttribute('title') || cardEl.dataset.lp || '').split('·')[0].trim();

  if (_previewCache.has(cacheKey)) {{
    const url = _previewCache.get(cacheKey);
    stage.innerHTML = `<img src="${{url}}" alt="preview">`;
    document.getElementById('preview-caption-left').textContent = captionText;
    document.getElementById('preview-caption-right').textContent = 'cache';
    return;
  }}

  // Keep the thumb-instant in place ; we just label it as rendering.
  document.getElementById('preview-caption-left').textContent = '⏳ ' + captionText;

  try {{
    const apiUrl = isLegacy
      ? `/api/preview_render?project=${{encodeURIComponent(project)}}&episode=${{encodeURIComponent(episode)}}&shot=${{currentShot}}&legacy_path=${{encodeURIComponent(lp)}}`
      : `/api/preview_render?project=${{encodeURIComponent(project)}}&episode=${{encodeURIComponent(episode)}}&shot=${{currentShot}}&asset_id=${{_previewedAssetId}}`;
    const r = await fetch(apiUrl, {{signal: localCtrl.signal}});
    const j = await r.json();
    // Stale response : user has navigated away. Drop silently.
    if (currentShot !== shotAtStart) return;
    if (j.ok) {{
      const cacheBust = `${{j.preview_url}}?t=${{Date.now()}}`;
      _previewCache.set(cacheKey, cacheBust);
      stage.innerHTML = `<img src="${{cacheBust}}" alt="preview">`;
      document.getElementById('preview-caption-left').textContent = captionText;
      document.getElementById('preview-caption-right').textContent =
        j.cached ? 'cache' : (j.settled_t ? `t=${{j.settled_t.toFixed(2)}}s` : '');
    }} else {{
      stage.innerHTML = `<div class="preview-empty">Erreur : ${{j.error || '?'}}</div>`;
    }}
  }} catch (e) {{
    if (e.name === 'AbortError') return;  // expected on nav
    if (currentShot === shotAtStart) {{
      stage.innerHTML = `<div class="preview-empty">Network error</div>`;
    }}
  }}
}}

async function confirmSelection() {{
  if (!_previewedAssetId && !_previewedIsLegacy) {{ toast('Click une image d\\'abord', '#f55'); return; }}
  const payload = _previewedIsLegacy
    ? {{project, episode, shot: currentShot, channel: 'S', legacy_path: _previewedLp}}
    : {{project, episode, shot: currentShot, channel: 'S', asset_id: _previewedAssetId}};
  try {{
    const r = await fetch('/api/stock_select', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify(payload)
    }});
    const j = await r.json();
    if (j.ok) {{
      toast('✓ ' + j.source + ' · ' + j.slug);
      // Update local state so the selected mark survives SPA navigation :
      //   - clear ALL legbar.sel flags (only one card can be active)
      //   - if the new pick is a LEGACY (A-F or W) card, mark its entry sel=1
      //     + update `lap`/`lac` so the "current production" badge is correct
      //   - if STOCK pick (G/H/I source), just update `sp` (selected path)
      //
      // Without this, pressing Z on a W word-image then nav-back showed no
      // SELECTED marker — the SPA cache had cleared every flag (shot 57 v02
      // incident 2026-05-12).
      const d = SHOT_BY_ID[currentShot];
      if (d) {{
        d.sp = j.local_path;
        if (Array.isArray(d.legbar)) {{
          d.legbar.forEach(l => l.sel = 0);
          if (_previewedIsLegacy && _previewedLp) {{
            const hit = d.legbar.find(l => l.lp === _previewedLp);
            if (hit) {{
              hit.sel = 1;
              hit.v = 'approved';  // verdict_<ch>_image set to "approved" backend-side
              d.lap = _previewedLp;        // active legacy path (cascade resolver)
              d.lac = j.channel || hit.ch; // active legacy channel (A-F or W)
            }}
          }}
        }}
      }}
      setTimeout(() => navShot(nextShot()), 250);
    }} else {{
      toast('✗ ' + (j.error || 'erreur'), '#f55');
    }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

async function undoSelection() {{
  // Clear the current shot's stock selection (revert to no validated image).
  // Useful when Z was pressed by accident — no need to leave the keyboard.
  try {{
    const r = await fetch('/api/stock_unselect', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot: currentShot}})
    }});
    const j = await r.json();
    if (j.ok) {{
      toast('↩ Sélection annulée');
      const d = SHOT_BY_ID[currentShot];
      if (d) d.sp = "";
      renderShot(currentShot);  // refresh badges (gold border removed)
    }} else {{
      toast('✗ ' + (j.error || 'erreur'), '#f55');
    }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

// Audio : single element, seek only on shot change
const audio = document.getElementById('audio');
let _stopAt = null;
audio.addEventListener('timeupdate', () => {{
  if (_stopAt !== null && audio.currentTime >= _stopAt) {{
    audio.pause();
    _stopAt = null;
    document.getElementById('audio-status').textContent = 'paused';
  }}
}});

// Modals
function openWordImage() {{ document.getElementById('modal-word').classList.add('show'); document.getElementById('word-input').focus(); }}
async function openGenAI() {{
  document.getElementById('modal-genai').classList.add('show');
  const ta = document.getElementById('genai-input');
  ta.value = '⏳ Generating prompt...';
  try {{
    const r = await fetch('/api/genai_request', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot: currentShot, prompt: '__preview_only__'}})
    }});
    const j = await r.json();
    ta.value = (j.ok && j.generated_prompt) ? j.generated_prompt : 'A flat illustration of [concept], single character, transparent background.';
  }} catch (e) {{
    ta.value = 'A flat illustration of [concept], single character, transparent background.';
  }}
  ta.focus();
}}
function closeModal(name) {{ document.getElementById('modal-' + name).classList.remove('show'); }}

async function submitWordImage() {{
  const word = document.getElementById('word-input').value.trim();
  if (!word) {{ toast('Mot vide', '#f55'); return; }}
  closeModal('word');
  toast('Génération word ' + word + '...');
  try {{
    const r = await fetch('/api/word_image_generate', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot: currentShot, word}})
    }});
    const j = await r.json();
    if (j.ok || j.success) {{ toast('✓ Word généré'); setTimeout(() => navShot(nextShot()), 500); }}
    else {{ toast('✗ ' + (j.error || 'erreur'), '#f55'); }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

async function submitGenAI() {{
  const prompt = document.getElementById('genai-input').value.trim();
  if (!prompt) {{ toast('Prompt vide', '#f55'); return; }}
  closeModal('genai');
  try {{
    const r = await fetch('/api/genai_request', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot: currentShot, prompt}})
    }});
    const j = await r.json();
    toast(j.ok ? '✓ GenAI enregistré' : ('✗ ' + (j.error || 'erreur')), j.ok ? null : '#f55');
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}}

// ── Highlights editor ──────────────────────────────────────────────────
// Textarea-driven editor for `text_display` markdown (orange words).
// Auto-preview after 600ms idle, persistent save via /api/save_text_display.
// Source of truth = scripts/script_<ep>.json shots[].text_display, read by
// generate_scenes.py at production time + by /api/preview_render for live preview.
let _hlDebounce = null;
function _hlAutoPreview() {{
  // Debounced live preview using override_text_display (no save)
  if (_hlDebounce) clearTimeout(_hlDebounce);
  _hlDebounce = setTimeout(async () => {{
    const td = document.getElementById('hl-textarea').value;
    if (_previewedAssetId == null && !_previewedLp) {{
      document.getElementById('hl-status').textContent = '⚠ clique une image pour activer la live preview';
      return;
    }}
    const u = (_previewedLp
      ? `/api/preview_render?project=${{encodeURIComponent(project)}}&episode=${{encodeURIComponent(episode)}}&shot=${{currentShot}}&legacy_path=${{encodeURIComponent(_previewedLp)}}&override_text_display=${{encodeURIComponent(td)}}`
      : `/api/preview_render?project=${{encodeURIComponent(project)}}&episode=${{encodeURIComponent(episode)}}&shot=${{currentShot}}&asset_id=${{_previewedAssetId}}&override_text_display=${{encodeURIComponent(td)}}`);
    try {{
      const r = await fetch(u);
      const j = await r.json();
      if (j.ok) {{
        const preview = document.getElementById('preview');
        preview.innerHTML = `<img class="preview-img" src="${{j.preview_url}}?t=${{Date.now()}}" loading="eager">`;
        const matches = (td.match(/\\*\\*/g) || []).length / 2;
        document.getElementById('hl-status').textContent =
          `↻ live preview · ${{matches}} highlight(s) · pas encore sauvé`;
      }}
    }} catch (e) {{ document.getElementById('hl-status').textContent = '✗ preview error'; }}
  }}, 600);
}}
async function saveHighlights() {{
  const td = document.getElementById('hl-textarea').value;
  const btn = document.getElementById('hl-save-btn');
  btn.disabled = true; btn.textContent = '⏳ saving…';
  try {{
    const r = await fetch('/api/save_text_display', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot: currentShot, text_display: td}})
    }});
    const j = await r.json();
    if (j.ok) {{
      // Update local cache so nav back doesn't lose the change
      const d = SHOT_BY_ID[currentShot];
      if (d) d.td = j.text_display;
      const matches = (j.text_display.match(/\\*\\*/g) || []).length / 2;
      document.getElementById('hl-status').textContent =
        `✓ saved · ${{matches}} highlight(s) · persisted to script.json`;
      toast('✓ Highlights sauvés');
    }} else {{
      document.getElementById('hl-status').textContent = '✗ ' + (j.error || 'save error');
      toast('✗ ' + (j.error || 'save error'), '#f55');
    }}
  }} catch (e) {{ toast('✗ network', '#f55'); }}
  btn.disabled = false; btn.textContent = '💾 Sauver (persiste)';
}}
function resetHighlights() {{
  const d = SHOT_BY_ID[currentShot];
  if (!d) return;
  document.getElementById('hl-textarea').value = d.text || '';
  _hlAutoPreview();
}}
// Attach input listener once at startup (textarea reused across shots)
setTimeout(() => {{
  const ta = document.getElementById('hl-textarea');
  if (ta) ta.addEventListener('input', _hlAutoPreview);
}}, 100);

// Keyboard ZQSD
document.addEventListener('keydown', e => {{
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const tag = (e.target.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.key.toLowerCase();
  if (k === 'z') {{ e.preventDefault(); confirmSelection(); return; }}
  if (k === 'q' || e.key === 'ArrowLeft') {{ e.preventDefault(); navShot(prevShot()); return; }}
  if (k === 'd' || e.key === 'ArrowRight') {{ e.preventDefault(); navShot(nextShot()); return; }}
  if (k === 's') {{ e.preventDefault(); undoSelection(); return; }}
}});

// Initial render
audio.addEventListener('loadedmetadata', () => {{ renderShot(currentShot); }}, {{ once: true }});
// Fallback : render immediately even if metadata fires late
setTimeout(() => {{
  if (!document.querySelector('#gallery .card') && !document.querySelector('#gallery .list-card-placeholder')) {{
    renderShot(currentShot);
  }}
}}, 300);
</script>
"""


# ────────────────────────────── TAB: calibrate ──────────────────────────────
_CALIBRATE_CSS = """
.cal-shell {
  display: grid;
  grid-template-columns: 360px 1fr;
  gap: 0;
  flex: 1;
  min-height: 0;
}
.cal-side {
  background: #18181b;
  padding: 18px 20px;
  border-right: 1px solid #2a2a2a;
  overflow-y: auto;
}
.cal-side h3 {
  font-size: 11px; text-transform: uppercase; letter-spacing: .8px;
  color: #FF6A00; margin: 18px 0 8px 0; font-weight: 700;
}
.cal-side h3:first-child { margin-top: 0; }
.cal-side .ctrl {
  margin-bottom: 12px;
}
.cal-side label {
  display: block; font-size: 12px; color: #ccc;
  margin-bottom: 4px; font-weight: 500;
}
.cal-side .row {
  display: flex; align-items: center; gap: 10px;
}
.cal-side input[type=range] {
  flex: 1; accent-color: #FF6A00;
}
.cal-side .val {
  width: 56px; text-align: right; font-family: monospace;
  font-size: 12px; color: #FF6A00; font-weight: 700;
}
.cal-side input[type=text], .cal-side select {
  width: 100%; background: #0e0e10; color: #eee;
  border: 1px solid #2a2a2a; border-radius: 4px;
  padding: 6px 8px; font-size: 12px; font-family: inherit;
}
.cal-side .btn-row {
  display: flex; gap: 8px; margin-top: 16px;
}
.cal-side .btn {
  flex: 1; background: #2a2a2a; color: #eee; border: none;
  padding: 8px 12px; border-radius: 4px; font-size: 12px;
  font-weight: 600; cursor: pointer;
}
.cal-side .btn:hover { background: #3a3a3a; }
.cal-side .btn.primary { background: #FF6A00; color: #000; }
.cal-side .btn.primary:hover { background: #FF8520; }

.cal-stage {
  background: #0a0a0c;
  display: flex; align-items: center; justify-content: center;
  padding: 24px;
  position: relative;
  overflow: hidden;
}
.cal-preview {
  max-width: 100%; max-height: 100%;
  border: 1px solid #2a2a2a; border-radius: 4px;
  background: #fff;
  box-shadow: 0 4px 30px rgba(0,0,0,.4);
}
.cal-empty {
  color: #555; font-size: 14px; text-align: center;
}
.cal-loading {
  position: absolute; top: 12px; right: 12px;
  background: #FF6A00; color: #000; padding: 4px 10px;
  border-radius: 4px; font-size: 11px; font-weight: 700;
  opacity: 0; transition: opacity .15s;
}
.cal-loading.on { opacity: 1; }
.cal-stage-info {
  position: absolute; bottom: 10px; left: 14px;
  color: #555; font-size: 11px; font-family: monospace;
}
"""


# Source-of-truth defaults — must mirror shared/scene_renderer.py SceneSpec.
_CALIBRATE_DEFAULTS: dict[str, float | int | str] = {
    "image_scale_pct": 100,        # multiplier on layout image slot (UI only)
    "text_padding_px": 32,
    "text_max_lines": 4,
    "enter_duration_s": 0.50,
    "exit_duration_s": 0.35,
    "image_enter_offset_s": 0.00,
    "text_enter_offset_s": 0.10,
    "slide_distance_px": 80,
    "highlight_density": "auto",   # auto | none | low | medium | high
    "accent_color": "#FF6A00",
    "text_color": "#0F0F0F",
    "bg_color": "#FFFFFF",
    "layout": "text_below",        # most common cohabit layout — good default for tuning
}


def _load_calibration(project: str) -> dict:
    """Load saved calibration overrides for this project (or defaults)."""
    p = ROOT / "projects" / project / "calibration.json"
    if not p.exists():
        return dict(_CALIBRATE_DEFAULTS)
    saved = _read_json(p)
    merged = dict(_CALIBRATE_DEFAULTS)
    merged.update({k: v for k, v in saved.items() if k in _CALIBRATE_DEFAULTS})
    return merged


def _generate_calibrate_tab(project: str, episode: str, eps: list[str]) -> str:
    cal = _load_calibration(project)

    # Build shot dropdown across ALL episodes (sorted by episode then shot id)
    shot_opts: list[str] = [
        '<option value="__pilot__">— Pilote (cadre noir vide) —</option>'
    ]
    for ep in eps:
        script = _read_script(project, ep)
        for shot in script.get("shots", []):
            sid = int(shot.get("id", 0))
            txt = (shot.get("text_display") or shot.get("text") or "")[:60]
            shot_opts.append(
                f'<option value="{_esc(ep)}::{sid}">{_esc(ep)} · #{sid:03d} — {_esc(txt)}</option>'
            )

    # Helper for one slider control
    def slider(key: str, label: str, lo: float, hi: float, step: float, suffix: str = "") -> str:
        v = cal[key]
        return f"""
<div class="ctrl">
  <label for="cal-{key}">{label}</label>
  <div class="row">
    <input type="range" id="cal-{key}" data-cal="{key}" min="{lo}" max="{hi}" step="{step}" value="{v}">
    <span class="val" id="cal-{key}-val">{v}{suffix}</span>
  </div>
</div>"""

    def select_ctrl(key: str, label: str, options: list[tuple[str, str]]) -> str:
        v = cal[key]
        opts = "".join(
            f'<option value="{_esc(o[0])}"{" selected" if o[0] == str(v) else ""}>{_esc(o[1])}</option>'
            for o in options
        )
        return f"""
<div class="ctrl">
  <label for="cal-{key}">{label}</label>
  <select id="cal-{key}" data-cal="{key}">{opts}</select>
</div>"""

    def color_ctrl(key: str, label: str) -> str:
        v = cal[key]
        return f"""
<div class="ctrl">
  <label for="cal-{key}">{label}</label>
  <div class="row">
    <input type="color" id="cal-{key}" data-cal="{key}" value="{v}" style="width:48px;height:30px;border:1px solid #2a2a2a;background:transparent;cursor:pointer;">
    <span class="val" id="cal-{key}-val">{v}</span>
  </div>
</div>"""

    sliders_image = (
        slider("image_scale_pct", "Taille zone image (%)", 60, 150, 1, "%")
        + slider("image_enter_offset_s", "Décalage entrée image (s)", 0, 1.0, 0.05, "s")
    )
    sliders_text = (
        slider("text_padding_px", "Padding texte (px)", 8, 64, 1, "px")
        + slider("text_max_lines", "Max lignes", 1, 6, 1)
        + slider("text_enter_offset_s", "Décalage entrée texte (s)", 0, 1.0, 0.05, "s")
    )
    sliders_trans = (
        slider("enter_duration_s", "Durée entrée (s)", 0.10, 1.2, 0.05, "s")
        + slider("exit_duration_s", "Durée sortie (s)", 0.10, 1.2, 0.05, "s")
        + slider("slide_distance_px", "Distance slide (px)", 0, 200, 4, "px")
    )

    highlight_ctrl = select_ctrl(
        "highlight_density", "Fréquence mots orange",
        [("auto", "Auto (script)"), ("none", "Aucun (override)"),
         ("low", "Faible (1/scene)"), ("medium", "Moyenne"), ("high", "Élevée")]
    )
    # Layout picker — used to PREVIEW the result on each layout variant.
    # The slider "Taille zone image" only applies to cohabitation layouts
    # (text_below / image_below / text_left / text_right) ; for full_image
    # and the overlay variants the image is full-bleed by design.
    layout_ctrl = select_ctrl(
        "layout", "Layout testé",
        [("text_below", "Texte dessous (par défaut)"),
         ("image_below", "Image dessous"),
         ("text_right", "Texte à droite"),
         ("text_left", "Texte à gauche"),
         ("full_image", "Image plein écran (slider sans effet)"),
         ("text_overlay_bottom", "Overlay bas (slider sans effet)"),
         ("text_overlay_top", "Overlay haut (slider sans effet)")]
    )
    colors = (
        color_ctrl("accent_color", "Couleur accent (highlights)")
        + color_ctrl("text_color", "Couleur texte")
        + color_ctrl("bg_color", "Couleur fond")
    )

    return f"""
{_topbar_html(project, episode, eps)}
{_tabs_html(project, episode, "calibrate")}
<div class="cal-shell">
  <aside class="cal-side">
    <h3>Shot de test</h3>
    <div class="ctrl">
      <select id="cal-shot-picker">{"".join(shot_opts)}</select>
    </div>

    <h3>Image</h3>
    {sliders_image}
    {layout_ctrl}

    <h3>Texte</h3>
    {sliders_text}

    <h3>Highlights orange</h3>
    {highlight_ctrl}

    <h3>Transitions</h3>
    {sliders_trans}

    <h3>Couleurs</h3>
    {colors}

    <div class="btn-row">
      <button class="btn" id="cal-reset">Reset défauts</button>
      <button class="btn primary" id="cal-save">Sauvegarder</button>
    </div>
    <div style="color:#666;font-size:11px;margin-top:10px;">
      Les paramètres sont stockés dans <code style="color:#888;">projects/{_esc(project)}/calibration.json</code> et lus par <code style="color:#888;">render_scenes.py</code>.
    </div>
  </aside>

  <div class="cal-stage">
    <img class="cal-preview" id="cal-preview" alt="preview">
    <div class="cal-loading" id="cal-loading">RENDU…</div>
    <div class="cal-stage-info" id="cal-info">pilote</div>
  </div>
</div>

<div class="toast" id="toast"></div>

<script>
const PROJECT = {json.dumps(project)};
let renderInFlight = false;
let pendingRender = false;
let debounceTimer = null;

function toast(msg, color) {{
  const el = document.getElementById('toast');
  if (color) el.style.background = color; else el.style.background = '#00d56a';
  el.textContent = msg;
  el.classList.add('show');
  setTimeout(() => el.classList.remove('show'), 1600);
}}

function gatherParams() {{
  const out = {{}};
  document.querySelectorAll('[data-cal]').forEach(el => {{
    const k = el.dataset.cal;
    let v = el.value;
    if (el.type === 'range' || el.type === 'number') v = parseFloat(v);
    out[k] = v;
  }});
  out.shot_pick = document.getElementById('cal-shot-picker').value;
  return out;
}}

async function rerender() {{
  if (renderInFlight) {{ pendingRender = true; return; }}
  renderInFlight = true;
  document.getElementById('cal-loading').classList.add('on');
  const params = gatherParams();
  try {{
    const r = await fetch('/api/calibrate_preview', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project: PROJECT, params}})
    }});
    if (r.ok) {{
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      document.getElementById('cal-preview').src = url;
      const info = (params.shot_pick === '__pilot__')
        ? 'pilote 1920×1080'
        : params.shot_pick.replace('::', ' · shot #');
      document.getElementById('cal-info').textContent = info;
    }} else {{
      const j = await r.json().catch(() => ({{}}));
      toast('✗ ' + (j.error || 'render error'), '#f55');
    }}
  }} catch (e) {{
    toast('✗ network', '#f55');
  }} finally {{
    renderInFlight = false;
    document.getElementById('cal-loading').classList.remove('on');
    if (pendingRender) {{ pendingRender = false; rerender(); }}
  }}
}}

function scheduleRender() {{
  if (debounceTimer) clearTimeout(debounceTimer);
  debounceTimer = setTimeout(rerender, 180);
}}

// Layouts where image_size_pct has no effect (image is full-bleed).
const _FULL_BLEED_LAYOUTS = new Set([
  'full_image', 'text_overlay_bottom', 'text_overlay_top'
]);

function _refreshImageSizeAvailability() {{
  const layout = document.querySelector('[data-cal="layout"]').value;
  const slider = document.getElementById('cal-image_scale_pct');
  const valEl = document.getElementById('cal-image_scale_pct-val');
  const disabled = _FULL_BLEED_LAYOUTS.has(layout);
  slider.disabled = disabled;
  slider.style.opacity = disabled ? '0.4' : '1';
  if (valEl) valEl.style.opacity = disabled ? '0.4' : '1';
  // Label hint
  const label = slider.parentElement.parentElement.querySelector('label');
  if (label) {{
    label.textContent = disabled
      ? 'Taille zone image (%) — N/A pour ce layout'
      : 'Taille zone image (%)';
  }}
}}

document.querySelectorAll('[data-cal]').forEach(el => {{
  el.addEventListener('input', () => {{
    const valEl = document.getElementById(el.id + '-val');
    if (valEl) {{
      let suffix = valEl.textContent.replace(/^[\\-\\d.]+/, '');
      valEl.textContent = el.value + suffix;
    }}
    if (el.dataset.cal === 'layout') _refreshImageSizeAvailability();
    scheduleRender();
  }});
}});
document.getElementById('cal-shot-picker').addEventListener('change', scheduleRender);
_refreshImageSizeAvailability();

document.getElementById('cal-save').addEventListener('click', async () => {{
  const params = gatherParams();
  delete params.shot_pick;
  try {{
    const r = await fetch('/api/calibrate_save', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project: PROJECT, params}})
    }});
    const j = await r.json();
    toast(j.ok ? '✓ Sauvegardé' : ('✗ ' + (j.error || 'erreur')), j.ok ? null : '#f55');
  }} catch (e) {{ toast('✗ network', '#f55'); }}
}});

document.getElementById('cal-reset').addEventListener('click', () => {{
  const D = {json.dumps(_CALIBRATE_DEFAULTS)};
  Object.entries(D).forEach(([k, v]) => {{
    const el = document.querySelector('[data-cal="' + k + '"]');
    if (!el) return;
    el.value = v;
    const valEl = document.getElementById('cal-' + k + '-val');
    if (valEl) {{
      let suffix = valEl.textContent.replace(/^[\\-\\d.#a-fA-F]+/, '');
      valEl.textContent = v + suffix;
    }}
  }});
  scheduleRender();
  toast('↺ Reset (non sauvé)');
}});

// Initial render
rerender();
</script>
"""


# ────────────────────────────── Top-level dispatch ──────────────────────────────
def generate_studio_page(project: str, episode: str | None = None, tab: str = "select", shot: int | None = None, filter_mode: str = "all") -> str:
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
    elif tab == "calibrate":
        body = _generate_calibrate_tab(project, episode, eps)
    else:
        body = _generate_select_tab(project, episode, eps, shot, filter_mode)

    return f"""<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Studio — {_esc(project)} · {_esc(episode)} · {_esc(tab)}</title>
<style>{_CSS}{_SCRIPT_CSS}{_AUDIO_CSS}{_SELECT_CSS}{_CALIBRATE_CSS}</style>
</head>
<body>
{body}
</body>
</html>"""

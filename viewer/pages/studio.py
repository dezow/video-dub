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
    """Shots that already have a selected_image_file (any channel)."""
    p = ROOT / "projects" / project / "tracking.json"
    if not p.exists():
        return set()
    try:
        t = _read_json(p)
        out: set[int] = set()
        lines = t.get("episodes", {}).get(episode, {}).get("lines", {})
        for k, line in lines.items():
            if line.get("selected_image_file"):
                out.add(int(k) + 1)  # tracking is 0-indexed, shot id 1-indexed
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
  flex-grow: 1; display: grid; grid-template-columns: 1fr 380px;
  min-height: 0; overflow: hidden;
}
.gallery {
  background: #0a0a0c; padding: 8px; overflow-y: auto;
  display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px;
  align-content: start;
}
@media (min-width: 1600px) { .gallery { grid-template-columns: repeat(10, 1fr); } }
@media (min-width: 2000px) { .gallery { grid-template-columns: repeat(12, 1fr); } }
.card {
  background: #fafafa; aspect-ratio: 1 / 1;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer; border: 3px solid transparent; border-radius: 4px;
  overflow: hidden; position: relative; transition: transform .08s, border-color .1s;
}
.card:hover { transform: translateY(-2px); border-color: #FF6A00; z-index: 5; }
.card.selected { border-color: #00d56a; border-width: 3px; }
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
  content: "✓ SELECTED"; position: absolute; top: 4px; right: 4px;
  background: #00d56a; color: #000; padding: 2px 6px; border-radius: 3px;
  font-size: 9px; font-weight: 700; pointer-events: none;
}

.list-card-placeholder {
  background: #FF6A00; color: #000; padding: 40px; border-radius: 8px;
  margin: 24px; text-align: center;
}
.list-card-placeholder h2 { font-size: 24px; margin-bottom: 8px; }
.list-card-placeholder p { font-size: 14px; opacity: 0.85; }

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


def _generate_select_tab(project: str, episode: str, eps: list[str], shot: int | None = None, filter_mode: str = "all") -> str:
    matches = _read_matches(project, episode)
    shots_data = matches.get("shots", {})
    if not shots_data:
        return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#666;'>Pas de stock_matches.json pour {_esc(episode)}.<br>Lance <code>scripts/stock/03_match_episode.py --episode {_esc(episode)}</code></div>"

    all_shot_ids = sorted(int(k) for k in shots_data.keys())
    list_card_ids = _list_card_intro_shot_ids(project, episode)
    selected_ids = _selected_shots_for(project, episode)

    # Skip list-card shots from navigation entirely — they don't need stock
    nav_ids_full = [s for s in all_shot_ids if s not in list_card_ids]
    # Filter "todo" = shots not yet validated AND not list-card intros
    nav_ids_todo = [s for s in nav_ids_full if s not in selected_ids]

    nav_ids = nav_ids_todo if filter_mode == "todo" else nav_ids_full
    if not nav_ids:
        # All shots are validated under current filter
        if filter_mode == "todo":
            return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#0d6;'><h2>🎉 Tous les shots sont validés !</h2><p style='margin-top:12px;color:#999;'>Bascule sur <a style='color:#FF6A00' href='/studio?project={_esc(project)}&episode={_esc(episode)}&tab=select&filter=all'>filter=all</a> pour re-naviguer.</p></div>"
        return f"{_topbar_html(project, episode, eps)}{_tabs_html(project, episode, 'select')}<div style='padding:60px;text-align:center;color:#999;'>Aucun shot disponible.</div>"

    if shot is None or shot not in nav_ids:
        shot = nav_ids[0]

    is_list_card = shot in list_card_ids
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

    tr = _read_tracking_line(project, episode, shot)
    selected_path = (tr.get("selected_image_file") or "").lstrip("/")
    selected_source = tr.get("selected_image_source", "")

    # Reorder candidates : already-selected first
    selected_idx = None
    for i, c in enumerate(merged):
        if c.get("local_path") == selected_path:
            selected_idx = i
            break
    if selected_idx is not None:
        sel = merged.pop(selected_idx)
        merged.insert(0, sel)
    elif selected_path:
        # Selected asset isn't in current candidates pool — inject it at top
        # so user sees what's already chosen even if not in matches
        from shared.stock.catalog import db as _db
        with _db() as conn:
            row = conn.execute("SELECT id, source, slug, local_path FROM assets WHERE local_path = ?", (selected_path,)).fetchone()
        if row:
            merged.insert(0, {
                "id": row["id"], "source": row["source"], "slug": row["slug"],
                "local_path": row["local_path"], "score": 999,  # high score for sorting
            })

    GALLERY_LIMIT = 100
    gallery = merged[:GALLERY_LIMIT]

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

    # Nav helpers respecting filter
    cur_idx = nav_ids.index(shot)
    prev_shot = nav_ids[max(0, cur_idx - 1)]
    next_shot = nav_ids[min(len(nav_ids) - 1, cur_idx + 1)]

    nav_progress = f"{cur_idx + 1} / {len(nav_ids)}"
    todo_count = len(nav_ids_todo)
    full_count = len(nav_ids_full)
    n_total_candidates = len(merged)

    js_data = {
        "candidates": [_compact_candidate(c) for c in gallery],
    }

    list_card_msg = ""
    if is_list_card:
        list_card_msg = f"""
<div class="list-card-placeholder">
  <h2>📋 List-card shot</h2>
  <p>Ce shot ("{_esc(sd.get('text', '')[:80])}…") est une intro section "Technique numéro X".<br>
  Il est rendu automatiquement par <code style='background:rgba(0,0,0,.2);padding:2px 6px;border-radius:3px;'>list_card_renderer</code> (animation MP4 séparée).<br>
  <strong>Aucune image stock requise.</strong> Press <kbd style='background:#000;color:#FF6A00;padding:2px 6px;border-radius:3px;'>D</kbd> pour passer au suivant.</p>
</div>
"""

    # Build gallery cards server-side
    gallery_html_parts = []
    for c in gallery:
        is_sel = (c.get("local_path") == selected_path)
        cls = "card selected" if is_sel else "card"
        gallery_html_parts.append(
            f'<div class="{cls}" data-asset-id="{c["id"]}" data-lp="{_esc(c["local_path"])}">'
            f'<img class="card-img" src="/{_esc(c["local_path"])}" alt="{_esc(c.get("slug", ""))}" loading="lazy">'
            f'<div class="card-meta">{_esc(c.get("source", ""))} · {_esc(c.get("slug", ""))}</div>'
            f'</div>'
        )
    gallery_html = "".join(gallery_html_parts)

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
  <span class="shot-pos">Shot #{shot} · {nav_progress}{" · LIST-CARD" if is_list_card else ""}</span>
  <span class="shot-section">{_esc(sd.get('section', ''))}</span>
  <span class="shot-text">{_esc(sd.get('text', ''))}</span>
  <span class="shot-query">→ {_esc(sd.get('query_en', ''))}</span>
  <span class="shot-audio">
    <audio id="audio" src="{audio_url}" preload="auto"></audio>
    🔊 <span id="audio-status">ready</span>
  </span>
</div>

<div class="filter-bar">
  {filter_btn_html}
  <span class="filter-info">{n_total_candidates} candidats · 🟢 sélectionné en premier</span>
</div>

<div class="main-area">
  {('<div class="gallery">' + gallery_html + '</div>') if not is_list_card else list_card_msg}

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
    Click une image = preview · Z confirme · {n_total_candidates} candidats affichés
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

<!-- GenAI modal — auto-generated prompt -->
<div class="modal-bg" id="modal-genai">
  <div class="modal">
    <h3>🤖 GenAI request — prompt auto-généré</h3>
    <label>Prompt Klein/Flux généré par le viewer (texte du shot + concepts EN extraits) :</label>
    <textarea id="genai-input" placeholder="Loading auto-generated prompt..." rows="6"></textarea>
    <p style="font-size:11px;color:#888;margin-bottom:12px;">
      Tu peux ajuster avant d'envoyer. Sera ajouté à <code>_genai_queue.json</code>.
      Génération réelle = pipeline existant (generate_images_fe.py) à lancer ensuite.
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
const shot = {shot};
const navIds = {json.dumps(nav_ids)};
const filterMode = {json.dumps(filter_mode)};
const selectedPath = {json.dumps(selected_path)};
const shotStart = {shot_start};
const shotEnd = {shot_end};
const isListCard = {json.dumps(is_list_card)};

let _previewedAssetId = null;
let _previewedPath = null;

function toast(msg, color) {{
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.background = color || '#00d56a';
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 1300);
}}

function navShot(target) {{
  if (target === shot) return;
  window.location.href = `/studio?project=${{encodeURIComponent(project)}}` +
    `&episode=${{encodeURIComponent(episode)}}&tab=select&shot=${{target}}&filter=${{filterMode}}`;
}}

function nextShot() {{
  const idx = navIds.indexOf(shot);
  if (idx >= 0 && idx + 1 < navIds.length) return navIds[idx + 1];
  return shot;
}}
function prevShot() {{
  const idx = navIds.indexOf(shot);
  if (idx > 0) return navIds[idx - 1];
  return shot;
}}

// Preview: render REAL scene MP4 with image + subtitle + shot audio
function previewCard(cardEl) {{
  const assetId = parseInt(cardEl.dataset.assetId);
  const lp = cardEl.dataset.lp;
  _previewedAssetId = assetId;
  _previewedPath = lp;

  // Visual : mark this card as previewed
  document.querySelectorAll('.card.previewed').forEach(c => c.classList.remove('previewed'));
  cardEl.classList.add('previewed');

  const stage = document.getElementById('preview');
  stage.innerHTML = `<div class="preview-empty">⏳ Rendering scene MP4...</div>`;

  fetch(`/api/preview_render?project=${{encodeURIComponent(project)}}` +
        `&episode=${{encodeURIComponent(episode)}}&shot=${{shot}}` +
        `&asset_id=${{assetId}}`)
    .then(r => r.json())
    .then(j => {{
      if (j.ok) {{
        const t = Date.now();
        stage.innerHTML = `<video src="${{j.preview_url}}?t=${{t}}" autoplay muted controls playsinline style="max-width:100%;max-height:100%;"></video>`;
        document.getElementById('preview-caption-left').textContent =
          cardEl.querySelector('.card-meta').textContent;
        document.getElementById('preview-caption-right').textContent = `${{j.duration ? j.duration.toFixed(2)+'s' : ''}}`;
      }} else {{
        stage.innerHTML = `<div class="preview-empty">Erreur preview : ${{j.error || '?'}}</div>`;
      }}
    }})
    .catch(() => {{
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
async function openGenAI() {{
  document.getElementById('modal-genai').classList.add('show');
  const ta = document.getElementById('genai-input');
  ta.value = '⏳ Génération du prompt sur mesure ...';
  // Hit the API immediately with empty prompt to get an auto-suggestion
  try {{
    const r = await fetch('/api/genai_request', {{
      method: 'POST', headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{project, episode, shot, prompt: '__preview_only__'}})
    }});
    const j = await r.json();
    if (j.ok && j.generated_prompt) {{
      ta.value = j.generated_prompt;
    }} else {{
      ta.value = 'A flat illustration of [shot concept], single character, transparent background.';
    }}
  }} catch (e) {{
    ta.value = 'A flat illustration of [shot concept], single character, transparent background.';
  }}
  ta.focus();
}}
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

// Gallery card clicks
document.querySelectorAll('.card').forEach(card => {{
  card.addEventListener('click', () => previewCard(card));
}});

// Keyboard ZQSD — Q/D nav, Z confirm, S skip
document.addEventListener('keydown', e => {{
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const tag = (e.target.tagName || '').toUpperCase();
  if (tag === 'INPUT' || tag === 'TEXTAREA') return;
  const k = e.key.toLowerCase();
  if (k === 'z') {{ e.preventDefault(); confirmSelection(); return; }}
  if (k === 'q' || e.key === 'ArrowLeft') {{ navShot(prevShot()); return; }}
  if (k === 'd' || e.key === 'ArrowRight') {{ navShot(nextShot()); return; }}
  if (k === 's') {{ skipShot(); return; }}
}});

// If a card is already selected, auto-preview it so user sees current pick
const _selCard = document.querySelector('.card.selected');
if (_selCard && !isListCard) {{
  setTimeout(() => previewCard(_selCard), 100);
}}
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
    else:
        body = _generate_select_tab(project, episode, eps, shot, filter_mode)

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

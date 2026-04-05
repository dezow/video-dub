#!/usr/bin/env python3
"""
storyboard_viewer.py — Prévisualisation BD / storyboard multi-projet dans le navigateur.

Navigation entre projets et versions de scripts.
Deux modes : squelette (prompts) et preview (images + audio).

Usage :
  python storyboard_viewer.py --port 8765
  # → http://localhost:8765 — index de tous les projets
"""
import json
import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import soundfile as sf

ROOT = Path(__file__).resolve().parent
PROJECTS_DIR = ROOT / "projects"

LTX_LIPSYNC_SUFFIX = (
    " The character's mouth opens and closes as they talk, visible lip movements "
    "synchronized with speech. Animated facial expressions. "
    "Expressive body language, gestures with hands, slight head turns. "
    "Static camera, very slow subtle zoom in. No lateral movement."
)


def list_projects() -> list:
    """List all projects with their available scripts."""
    projects = []
    for pdir in sorted(PROJECTS_DIR.iterdir()):
        if not pdir.is_dir():
            continue
        config_path = pdir / "config.json"
        if not config_path.exists():
            continue
        config = json.loads(config_path.read_text(encoding="utf-8"))

        # Find scripts with metadata — check scripts/ dir first, then root
        scripts = []
        seen = set()
        scripts_dir = pdir / "scripts"
        script_files = []
        if scripts_dir.exists():
            script_files += list(scripts_dir.glob("*.json"))
        script_files += list(pdir.glob("script_*.json"))

        from datetime import datetime
        for sf_path in sorted(script_files):
            name = sf_path.stem.replace("script_", "")
            if name in seen:
                continue
            # Hide optionB/optionC from menu — they show as columns in the base script's page
            if "optionB" in name or "optionC" in name:
                continue
            # Hide v1/v2/v3 variants if base episode script exists at root
            import re as _re3
            v_match = _re3.match(r"(s\d+e\d+)_v\d+", name)
            if v_match:
                base_script = pdir / f"script_{v_match.group(1)}.json"
                if base_script.exists():
                    continue
            seen.add(name)
            try:
                data = json.loads(sf_path.read_text(encoding="utf-8"))
                title = data.get("title", data.get("author", ""))
                scenes = data.get("scenes", [])
                lines = data.get("lines", [])
                segments = data.get("segments", [])
                n_scenes = len(scenes)
                if scenes:
                    n_lines = sum(len(sc.get("lines", [])) for sc in scenes)
                    fmt = "scenes"
                elif segments:
                    n_lines = len(segments)
                    fmt = "segments"
                else:
                    n_lines = len(lines)
                    fmt = "lines"
            except Exception:
                title, n_scenes, n_lines, fmt = "", 0, 0, "?"
            mtime = sf_path.stat().st_mtime
            date_str = datetime.fromtimestamp(mtime).strftime("%d/%m %H:%M")
            is_s00 = name.startswith("s00")
            scripts.append({
                "name": name,
                "title": title,
                "n_scenes": n_scenes,
                "n_lines": n_lines,
                "format": fmt,
                "date": date_str,
                "is_s00": is_s00,
                "sort_key": ("0" if is_s00 else "1") + name,
            })
        scripts.sort(key=lambda s: s["sort_key"])

        # Find storyboard versions
        storyboards = []
        sb_dir = pdir / "storyboards"
        if sb_dir.exists():
            for sdir in sorted(sb_dir.iterdir()):
                if sdir.is_dir():
                    n_images = len(list(sdir.glob("scene_*.png")))
                    n_audio = len(list(sdir.glob("*.wav")))
                    storyboards.append({"name": sdir.name, "images": n_images, "audio": n_audio})

        projects.append({
            "id": pdir.name,
            "title": config.get("title", pdir.name),
            "style": config.get("style", ""),
            "scripts": scripts,
            "storyboards": storyboards,
        })
    return projects


def find_script(project_id: str, script_name: str) -> dict:
    """Find and load a script JSON."""
    pdir = PROJECTS_DIR / project_id
    # Check scripts/ dir (with and without script_ prefix)
    path = pdir / "scripts" / f"{script_name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    path = pdir / "scripts" / f"script_{script_name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    # Then root with script_ prefix
    path = pdir / f"script_{script_name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    # Then root exact name
    path = pdir / f"{script_name}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def find_assets_dir(project_id: str, script_name: str) -> Path:
    """Find the storyboard assets directory for a script version."""
    pdir = PROJECTS_DIR / project_id
    # Check storyboards/{script_name}
    sb_dir = pdir / "storyboards" / script_name
    if sb_dir.exists():
        return sb_dir
    # Fallback to segments/{script_name} (exact match first)
    seg_dir = pdir / "segments" / script_name
    if seg_dir.exists():
        return seg_dir
    # Fallback to segments/{episode} (extract episode prefix: s01e01 from s01e01_v3_xxx)
    import re
    m = re.match(r"(s\d+e\d+)", script_name)
    episode = m.group(1) if m else script_name
    seg_dir = pdir / "segments" / episode
    if seg_dir.exists():
        return seg_dir
    return sb_dir  # Return expected path even if not exists


def generate_index_html(projects: list) -> str:
    """Generate the project index page."""
    cards = ""
    for p in projects:
        scripts_html = ""
        for s in p["scripts"]:
            meta = f'{s["n_lines"]} répliques'
            if s["n_scenes"]:
                meta = f'{s["n_scenes"]} scènes, {s["n_lines"]} répliques'
            link_class = "script-link script-s00" if s.get("is_s00") else "script-link"

            # Build display name: episode number + title + variant
            import re
            ep_match = re.match(r"(s\d+e\d+)", s["name"])
            ep_code = ep_match.group(1).upper() if ep_match else ""
            variant = ""
            if "optionB" in s["name"]:
                variant = " [B seeds]"
            elif "optionC" in s["name"]:
                variant = " [C poses]"
            elif "v1" in s["name"] or "v2" in s["name"] or "v3" in s["name"]:
                v_match = re.search(r"(v\d+)", s["name"])
                if v_match:
                    variant = f" [{v_match.group(1)}]"

            # Clean title: remove "(Option B/C — ...)" from title since variant tag shows it
            clean_title = s['title'] or s['name']
            clean_title = re.sub(r'\s*\(Option [BC] — [^)]+\)', '', clean_title)

            if s.get("is_s00"):
                display_name = f"S00 PRÉSENTATION — {clean_title}{variant}"
            else:
                display_name = f"{ep_code} — {clean_title}{variant}"

            scripts_html += (
                f'<a href="/storyboard?project={p["id"]}&script={s["name"]}" class="{link_class}">'
                f'<div class="script-title">{display_name}</div>'
                f'<div class="script-meta">{meta} · {s["date"]}</div>'
                f'</a>'
            )

        sb_html = ""
        for sb in p["storyboards"]:
            sb_html += f'<span class="sb-badge">{sb["name"]} ({sb["images"]} img, {sb["audio"]} audio)</span>'

        cards += f"""
        <div class="project-card">
          <h2>{p['title']}</h2>
          <div class="project-id">{p['id']}</div>
          <div class="project-style">{p['style']}</div>
          <div class="scripts-section">
            <h3>Scripts</h3>
            {scripts_html or '<span class="empty">Aucun script</span>'}
          </div>
          <div class="storyboards-section">
            <h3>Storyboards</h3>
            {sb_html or '<span class="empty">Aucun storyboard généré</span>'}
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8">
<title>Storyboard Viewer — Index</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #1a1a2e; color: #e0e0e0; padding: 30px; }}
  h1 {{ text-align: center; font-size: 1.8em; color: #fff; margin-bottom: 30px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(350px, 1fr)); gap: 20px; max-width: 1200px; margin: 0 auto; }}
  .project-card {{ background: #16213e; border: 2px solid #334155; border-radius: 12px; padding: 20px; transition: border-color 0.2s; }}
  .project-card:hover {{ border-color: #6366f1; }}
  .project-card h2 {{ font-size: 1.3em; color: #fff; margin-bottom: 4px; }}
  .project-id {{ font-size: 0.8em; color: #6366f1; font-family: monospace; margin-bottom: 8px; }}
  .project-style {{ font-size: 0.85em; color: #888; margin-bottom: 12px; }}
  .scripts-section, .storyboards-section {{ margin-top: 10px; }}
  h3 {{ font-size: 0.8em; color: #666; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 6px; }}
  .script-link {{ display: block; background: #1e293b; color: #fff; padding: 8px 12px; border-radius: 8px; font-size: 0.85em; text-decoration: none; margin: 4px 0; transition: background 0.2s; border-left: 3px solid #6366f1; }}
  .script-link:hover {{ background: #334155; }}
  .script-s00 {{ border-left-color: #f59e0b; background: #1c1510; }}
  .script-s00:hover {{ background: #2a1f14; }}
  .script-s00 .script-title {{ color: #fbbf24; }}
  .script-title {{ font-weight: 600; }}
  .script-meta {{ font-size: 0.72em; color: #94a3b8; margin-top: 2px; }}
  .sb-badge {{ display: inline-block; background: #1e3a5f; color: #94a3b8; padding: 3px 10px; border-radius: 6px; font-size: 0.75em; margin: 2px; }}
  .empty {{ color: #555; font-size: 0.8em; font-style: italic; }}
</style>
</head><body>
<div style="text-align:center;margin-bottom:20px"><a href="/status" style="color:#58a6ff;text-decoration:none;font-size:0.9em;padding:6px 16px;border:1px solid #30363d;border-radius:6px;">Pipeline Status</a></div>
<h1>Storyboard Viewer</h1>
<div class="grid">{cards}</div>
</body></html>"""


def generate_page_html(project_id: str, script_name: str) -> str:
    """Unified page renderer for ALL project types.
    Uses AssetDiscovery to auto-discover assets regardless of project type."""
    sys.path.insert(0, str(ROOT))
    from shared.asset_discovery import AssetDiscovery
    from shared.tracking import load_tracking, get_verdict, get_line_data
    import re as _re

    disco = AssetDiscovery(project_id, script_name)
    if not disco.script:
        return f"<h1>Script not found: {project_id}/{script_name}</h1>"

    shots = disco.get_shots()
    if not shots:
        # Fallback for overview-only scripts (no content to render)
        return f"<h1>{disco.config.get('title', project_id)} — {script_name}</h1><p>No shots/scenes/segments found in script.</p>"

    title = disco.script.get("title", disco.script.get("author", script_name))
    tracking = load_tracking(project_id)
    ep_match = _re.match(r"(s\d+e\d+)", script_name)
    tracking_ep = ep_match.group(1) if ep_match else script_name

    # Discover global data
    voice_refs = disco.get_voice_refs()
    voices = disco.get_voices()
    scripts_nav = disco.list_scripts()
    cut_segments = disco.get_cut_segments()
    speakers = disco.speakers
    colors = ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a78bfa", "#f97316", "#06b6d4"]
    speaker_colors = {sid: colors[i % len(colors)] for i, sid in enumerate(speakers)}

    # ── Build voice refs bar ─────────────────────────────────────────
    vref_html = ""
    if voice_refs:
        items = "".join(
            f'<div class="vref-item"><span class="vref-name" style="color:{vr.color}">{vr.character.replace("_"," ").title()}</span>'
            f'<audio controls preload="none" src="/{vr.rel}"></audio></div>'
            for vr in voice_refs
        )
        vref_html = f'<div class="vbar"><span class="vbar-label">Voice Refs</span>{items}</div>'

    # ── Build voice selector ─────────────────────────────────────────
    voice_sel_html = ""
    if voices:
        opts = "".join(
            f'<label class="vopt"><input type="radio" name="voice" value="/{v.global_sample or ""}" '
            f'data-voicename="{v.name}" {"checked" if i==0 else ""}>{v.display}</label>'
            for i, v in enumerate(voices)
        )
        voice_sel_html = f'<div class="vbar"><span class="vbar-label">Voix</span>{opts}<audio id="voicePlayer" preload="auto"></audio></div>'

    # ── Build sidebar nav ────────────────────────────────────────────
    nav_html = ""
    if scripts_nav:
        items = "".join(
            f'<a href="/storyboard?project={project_id}&script={s["name"]}" '
            f'class="snav{"  active" if s["active"] else ""}">{s["title"][:45]}</a>'
            for s in scripts_nav
        )
        nav_html = f'<div class="sidebar"><h3>Scripts</h3>{items}</div>'

    # ── Build shot panels ────────────────────────────────────────────
    panels_html = ""
    prev_section = ""
    for shot in shots:
        sid = shot.id
        idx = sid - 1  # 0-based for tracking

        # Section divider
        if shot.section and shot.section != prev_section:
            label = shot.section.upper().replace("_", " ")
            panels_html += f'<div class="section-div">{label}</div>'
            prev_section = shot.section
        elif shot.scene_desc and shot.scene_desc != prev_section:
            panels_html += f'<div class="section-div">Scene {shot.scene_id} — {shot.scene_desc[:60]}</div>'
            prev_section = shot.scene_desc

        # Discover assets for this shot
        images = disco.get_images(sid)
        videos = disco.get_videos(sid)
        audio = disco.get_audio(sid)

        # Per-shot audio map for JS
        audio_map = {}
        for v in voices:
            a = disco.get_audio(sid, v.name)
            if a:
                audio_map[v.name] = f"/{a.rel}"
        audio_json = json.dumps(audio_map).replace('"', "&quot;") if audio_map else ""

        # Speaker color
        sp_color = speaker_colors.get(shot.speaker, "#888")
        sp_name = speakers.get(shot.speaker, {}).get("name", shot.speaker) if isinstance(speakers.get(shot.speaker), dict) else shot.speaker

        # Build variant columns (images)
        variants_html = ""
        variant_letters = sorted(images.keys()) if images else []
        for letter in variant_letters:
            img_list = images[letter]
            if not img_list:
                continue
            img = img_list[0]  # Take first (highest version)
            v = get_verdict(tracking, tracking_ep, idx, letter, "image") or ""
            cls = f"variant-{v}" if v in ("approved", "passable", "rejected") else "variant-new"

            variants_html += f'''<div class="var-card {cls}" data-variant="{letter}">
              <div class="var-label">{letter}</div>
              <img src="/{img.rel}" loading="lazy" class="var-img">
              <div class="var-meta">{img.style or ""} {("s"+img.seed) if img.seed else img.version or ""}</div>
              <div class="var-btns">
                <button class="vbtn vbtn-ok" data-line="{idx}" data-var="{letter}">✓</button>
                <button class="vbtn vbtn-mid" data-line="{idx}" data-var="{letter}">~</button>
                <button class="vbtn vbtn-no" data-line="{idx}" data-var="{letter}">✗</button>
              </div>
            </div>'''

        # Build video variants (episode projects)
        videos_html = ""
        if videos:
            for letter, vid_list in sorted(videos.items()):
                if not vid_list:
                    continue
                vid = vid_list[0]
                v = get_verdict(tracking, tracking_ep, idx, letter, "video") or ""
                cls = f"variant-{v}" if v in ("approved", "passable", "rejected") else ("variant-new" if True else "")
                # Version buttons
                ver_btns = ""
                if len(vid_list) > 1:
                    ver_btns = '<div class="ver-sel">' + "".join(
                        f'<button class="ver-btn{" active" if j==0 else ""}" data-src="{vv.rel}">{vv.version}</button>'
                        for j, vv in enumerate(vid_list)
                    ) + '</div>'
                videos_html += f'''<div class="var-card {cls}" data-variant="{letter}" data-video-src="{vid.rel}">
                  <div class="var-label">{letter}</div>
                  <video src="/{vid.rel}" muted loop playsinline class="var-img"></video>
                  {ver_btns}
                  <div class="var-btns">
                    <button class="vbtn vbtn-ok" data-line="{idx}" data-var="{letter}" data-type="video">✓</button>
                    <button class="vbtn vbtn-mid" data-line="{idx}" data-var="{letter}" data-type="video">~</button>
                    <button class="vbtn vbtn-no" data-line="{idx}" data-var="{letter}" data-type="video">✗</button>
                  </div>
                </div>'''

        # Duration badge
        dur = f'{shot.duration_est}s' if shot.duration_est else ""
        has_audio = "✓" if audio else ""

        panels_html += f'''<div class="shot" data-shot="{sid}" data-audio-map="{audio_json}"
             {'data-audio="/' + audio.rel + '"' if audio else ''}>
          <div class="shot-head" style="border-left:3px solid {sp_color}">
            <span class="shot-id">#{sid}</span>
            <span class="shot-speaker" style="color:{sp_color}">{sp_name}</span>
            {f'<span class="shot-dur">{dur}</span>' if dur else ''}
            {f'<span class="badge-audio">♪</span>' if has_audio else ''}
            <button class="rej-all" data-shot="{sid}">✗ tout</button>
          </div>
          <div class="shot-text">« {shot.text} »</div>
          {f'<div class="shot-prompt">{shot.image_prompt[:150]}</div>' if shot.image_prompt else ''}
          {f'<div class="shot-row">{variants_html}</div>' if variants_html else ''}
          {f'<div class="shot-row">{videos_html}</div>' if videos_html else ''}
        </div>'''

    # ── Cut segments (LinkedIn) ──────────────────────────────────────
    cut_html = ""
    if cut_segments:
        cut_items = ""
        for cs in cut_segments:
            cut_items += f'''<div class="cut-seg">
              <div class="cut-text">{cs["text"]}</div>
              {f'<audio controls preload="none" src="/{cs["tts"]}"></audio>' if cs["tts_exists"] else ''}
              {f'<video controls preload="none" src="/{cs["video"]}" class="cut-vid"></video>' if cs["video_exists"] else ''}
            </div>'''
        cut_html = f'<div class="section-box"><h3>Cut Segments ({len(cut_segments)})</h3>{cut_items}</div>'

    # ── Assemble page ────────────────────────────────────────────────
    has_sidebar = bool(nav_html)
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>{title}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:#0d1117;color:#c9d1d9;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}}
.top{{padding:8px 16px;background:#161b22;border-bottom:1px solid #30363d;display:flex;align-items:center;gap:16px}}
.top a{{color:#58a6ff;text-decoration:none;font-size:.85em}}
.top h1{{font-size:1.1em;color:#fff;flex:1}}
.top .stats{{font-size:.72em;color:#6e7681}}
.vbar{{padding:6px 16px;background:#0d1117;border-bottom:1px solid #21262d;display:flex;align-items:center;gap:10px;flex-wrap:wrap;position:sticky;top:0;z-index:10}}
.vbar-label{{font-size:.75em;font-weight:700;color:#6e7681}}
.vopt{{font-size:.72em;color:#c9d1d9;cursor:pointer;padding:2px 8px;border-radius:5px;background:#21262d}}
.vopt:has(input:checked){{background:#1f6feb;color:#fff}}
.vopt input{{display:none}}
.vref-item{{display:flex;align-items:center;gap:6px}}
.vref-name{{font-size:.8em;font-weight:600}}
.vref-item audio{{height:28px;max-width:180px}}
.layout{{display:flex}}
.sidebar{{width:220px;padding:10px;background:#161b22;border-right:1px solid #30363d;min-height:calc(100vh - 80px);overflow-y:auto}}
.sidebar h3{{font-size:.7em;color:#6e7681;text-transform:uppercase;margin-bottom:6px}}
.snav{{display:block;padding:4px 8px;margin:1px 0;border-radius:4px;color:#c9d1d9;text-decoration:none;font-size:.75em}}
.snav:hover{{background:#21262d}}
.snav.active{{background:#1f6feb33;border-left:3px solid #58a6ff}}
.main{{flex:1;padding:12px 16px;overflow-y:auto}}
.section-div{{background:#1a1a3e;color:#a78bfa;padding:6px 14px;border-radius:6px;font-size:.8em;font-weight:700;margin:14px 0 6px;text-transform:uppercase}}
.shot{{background:#161b22;border:1px solid #30363d;border-radius:8px;margin-bottom:10px;overflow:hidden}}
.shot-head{{display:flex;align-items:center;gap:8px;padding:6px 12px;background:#21262d}}
.shot-id{{font-weight:700;color:#58a6ff;font-size:.9em}}
.shot-speaker{{font-size:.8em;font-weight:600}}
.shot-dur{{font-size:.65em;color:#6e7681;background:#0d1117;padding:1px 5px;border-radius:3px}}
.badge-audio{{font-size:.7em;color:#22c55e}}
.rej-all{{margin-left:auto;padding:2px 8px;border-radius:4px;border:1px solid #ef4444;background:rgba(239,68,68,.15);color:#ef4444;cursor:pointer;font-size:.68em;font-weight:600}}
.rej-all:hover{{background:#ef4444;color:#fff}}
.shot-text{{padding:8px 12px;font-size:.85em;line-height:1.5;color:#e6edf3;border-bottom:1px solid #21262d;font-style:italic}}
.shot-prompt{{padding:4px 12px;font-size:.62em;font-family:monospace;color:#6e7681;border-bottom:1px solid #21262d;max-height:32px;overflow:hidden}}
.shot-row{{display:flex;gap:4px;padding:6px;overflow-x:auto}}
.var-card{{flex:0 0 auto;width:180px;border-radius:6px;overflow:hidden;position:relative;border:3px solid transparent;transition:border .2s,box-shadow .2s}}
.var-card.variant-new{{border:4px solid #d4a017;box-shadow:0 0 8px rgba(212,160,23,.4)}}
.var-card.variant-approved{{border:4px solid #22c55e;box-shadow:0 0 10px rgba(34,197,94,.5)}}
.var-card.variant-passable{{border:4px solid #f59e0b;box-shadow:0 0 8px rgba(245,158,11,.4);opacity:.7}}
.var-card.variant-rejected{{border:4px solid #ef4444;box-shadow:0 0 6px rgba(239,68,68,.3);opacity:.35}}
.var-label{{position:absolute;top:3px;left:3px;background:rgba(0,0,0,.7);color:#fff;font-size:.6em;font-weight:700;padding:1px 5px;border-radius:3px;z-index:1}}
.var-img{{width:100%;height:auto;display:block;cursor:pointer}}
.var-meta{{font-size:.6em;color:#6e7681;padding:2px 6px;background:#0d1117;text-align:center}}
.var-btns{{display:flex;gap:3px;padding:4px;background:#0d1117;justify-content:center}}
.vbtn{{width:22px;height:22px;border-radius:50%;border:2px solid rgba(255,255,255,.3);cursor:pointer;font-size:11px;font-weight:bold;display:flex;align-items:center;justify-content:center;transition:transform .15s}}
.vbtn:hover{{transform:scale(1.2)}}
.vbtn-ok{{background:rgba(34,197,94,.8);color:#fff}}
.vbtn-mid{{background:rgba(245,158,11,.8);color:#fff}}
.vbtn-no{{background:rgba(239,68,68,.8);color:#fff}}
.ver-sel{{display:flex;gap:2px;padding:2px 4px;flex-wrap:wrap}}
.ver-btn{{padding:1px 4px;font-size:.5em;font-weight:700;border:1px solid rgba(255,255,255,.3);border-radius:3px;cursor:pointer;background:rgba(0,0,0,.6);color:#aaa}}
.ver-btn.active{{background:#6366f1;color:#fff;border-color:#6366f1}}
.section-box{{margin:16px 0;padding:14px;background:#161b22;border-radius:8px;border:1px solid #30363d}}
.section-box h3{{font-size:.85em;color:#8b949e;text-transform:uppercase;margin-bottom:8px}}
.cut-seg{{padding:8px;margin:4px 0;background:#0d1117;border-radius:4px;border-left:3px solid #58a6ff}}
.cut-text{{font-size:.8em;color:#8b949e;margin-bottom:4px}}
.cut-vid{{max-width:280px;border-radius:4px}}
.lightbox{{display:none;position:fixed;top:0;left:0;width:100vw;height:100vh;background:rgba(0,0,0,.92);z-index:100;justify-content:center;align-items:center;cursor:pointer}}
.lightbox img{{max-width:95vw;max-height:95vh;border-radius:8px}}
</style>
</head><body>
<div class="top">
  <a href="/">← Index</a>
  <h1>{title}</h1>
  <span class="stats">{len(shots)} plans · {disco.format}</span>
</div>
{vref_html}
{voice_sel_html}
<div class="layout">
  {nav_html}
  <div class="main">
    {panels_html}
    {cut_html}
  </div>
</div>
<div class="lightbox" id="lb"><img id="lbImg"></div>
<script>
const vp=document.getElementById('voicePlayer');
let curShot=-1;
// Click image = play per-shot audio (toggle pause)
document.addEventListener('click',(e)=>{{
  const img=e.target.closest('.var-img');
  if(img){{
    e.preventDefault();
    const panel=img.closest('.shot');
    const shotId=panel?parseInt(panel.dataset.shot):-1;
    if(vp&&!vp.paused&&!vp.ended&&curShot===shotId){{vp.pause();return;}}
    const sel=document.querySelector('input[name=voice]:checked');
    if(!sel||!vp)return;
    const vname=sel.dataset.voicename||'';
    let url='';
    if(panel&&panel.dataset.audioMap){{
      try{{const m=JSON.parse(panel.dataset.audioMap.replace(/&quot;/g,'"'));if(vname&&m[vname])url=m[vname];}}catch(ex){{}}
    }}
    if(!url&&panel&&panel.dataset.audio)url=panel.dataset.audio;
    if(!url)url=sel.value;
    vp.src=url;curShot=shotId;vp.play();
  }}
}});
// Double-click = lightbox
document.addEventListener('dblclick',(e)=>{{
  const img=e.target.closest('.var-img');
  if(img){{document.getElementById('lbImg').src=img.src;document.getElementById('lb').style.display='flex';}}
}});
document.getElementById('lb').addEventListener('click',()=>{{document.getElementById('lb').style.display='none';}});
// Reject-all
document.addEventListener('click',(e)=>{{
  const btn=e.target.closest('.rej-all');
  if(btn){{
    const panel=btn.closest('.shot');if(!panel)return;
    const line=parseInt(panel.dataset.shot)-1;
    panel.querySelectorAll('.var-card').forEach(v=>{{
      v.classList.remove('variant-approved','variant-passable','variant-new');
      v.classList.add('variant-rejected');
      fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{project:'{project_id}',episode:'{tracking_ep}',line:line,variant:v.dataset.variant,verdict:'rejected',asset_type:'image'}})
      }});
    }});
  }}
}});
// Verdict buttons
document.addEventListener('click',(e)=>{{
  const btn=e.target.closest('.vbtn');if(!btn)return;
  const card=btn.closest('.var-card');if(!card)return;
  const isOk=btn.classList.contains('vbtn-ok');
  const isMid=btn.classList.contains('vbtn-mid');
  const verdict=isOk?'approved':isMid?'passable':'rejected';
  const atype=btn.dataset.type||'image';
  card.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
  card.classList.add('variant-'+verdict);
  const line=parseInt(btn.dataset.line);
  const variant=btn.dataset.var;
  const payload={{project:'{project_id}',episode:'{tracking_ep}',line:line,variant:variant,verdict:verdict,asset_type:atype}};
  if(verdict==='rejected'){{
    const notes=prompt('Raison (optionnel):','');
    if(notes)payload.notes=notes;
  }}
  fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(payload)}});
}});
// Version selector (videos)
document.addEventListener('click',(e)=>{{
  const btn=e.target.closest('.ver-btn');if(!btn)return;
  e.stopPropagation();
  const card=btn.closest('.var-card');if(!card)return;
  const video=card.querySelector('video');
  if(video){{video.src='/'+btn.dataset.src;video.play();}}
  card.dataset.videoSrc=btn.dataset.src;
  card.querySelectorAll('.ver-btn').forEach(b=>b.classList.remove('active'));
  btn.classList.add('active');
}});
</script>
</body></html>"""




# ── Old renderers removed (1744 lines) — replaced by generate_page_html() ──



def generate_status_html() -> str:
    """Generate global project status dashboard."""
    from shared.project_state import get_global_state

    state = get_global_state()
    total_assets = sum(p["asset_stats"]["total_assets"] for p in state.values())
    total_size = sum(p["asset_stats"]["total_size_mb"] for p in state.values())

    projects_html = ""
    for pid, pdata in state.items():
        episodes_html = ""
        for eid, edata in sorted(pdata["episodes"].items()):
            c = edata["completion"]
            seg = edata["segments"]
            status_cls = {"in_progress": "status-wip", "completed": "status-done",
                          "untracked": "status-unknown"}.get(edata["status"], "status-unknown")
            fixes_html = ""
            for fix in edata.get("fixes", []):
                fixes_html += (
                    f'<div class="fix-item">L{fix["line"]} {fix["variant"]}/{fix["asset_type"]}: '
                    f'{fix["notes"][:80]}</div>'
                )

            episodes_html += f"""
            <div class="episode-row">
              <span class="ep-name {status_cls}">{eid}</span>
              <div class="ep-bar">
                <div class="ep-fill" style="width:{c['pct']}%"></div>
                <span class="ep-pct">{c['pct']}%</span>
              </div>
              <span class="ep-stats">{c['approved']}/{c['total_lines']}</span>
              <span class="ep-assets">img:{seg['images']} aud:{seg['audio']} vid:{seg['video']}</span>
              {f'<span class="ep-fixes">{edata["pending_fixes"]} fixes</span>' if edata["pending_fixes"] else ''}
            </div>
            {f'<div class="fixes-list">{fixes_html}</div>' if fixes_html else ''}"""

        outputs_html = ""
        if pdata["outputs"]:
            total_out_mb = sum(o["size_mb"] for o in pdata["outputs"])
            outputs_html = f'<div class="project-outputs">{len(pdata["outputs"])} outputs ({total_out_mb:.0f} MB)</div>'

        projects_html += f"""
        <div class="project-card">
          <div class="project-header">
            <h2>{pdata['title']}</h2>
            <div class="project-meta">
              {pdata['asset_stats']['total_assets']} assets
              ({pdata['asset_stats']['total_size_mb']} MB)
              | {pdata['voices_locked']} voices locked
            </div>
          </div>
          <div class="episodes">{episodes_html}</div>
          {outputs_html}
        </div>"""

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Pipeline Status</title>
<style>
  body {{ background: #0d1117; color: #e6edf3; font-family: -apple-system, sans-serif; margin: 0; padding: 20px; }}
  .nav {{ background: #161b22; padding: 10px 20px; margin: -20px -20px 20px; display: flex; gap: 15px; align-items: center; }}
  .nav a {{ color: #58a6ff; text-decoration: none; }}
  h1 {{ text-align: center; color: #58a6ff; }}
  .summary {{ text-align: center; color: #8b949e; margin-bottom: 30px; }}
  .project-card {{ background: #161b22; border: 1px solid #30363d; border-radius: 10px; padding: 20px; margin-bottom: 20px; max-width: 900px; margin-left: auto; margin-right: auto; }}
  .project-header h2 {{ margin: 0 0 5px; color: #f0f6fc; }}
  .project-meta {{ color: #8b949e; font-size: 0.85em; }}
  .project-outputs {{ color: #8b949e; font-size: 0.8em; margin-top: 8px; padding-top: 8px; border-top: 1px solid #21262d; }}
  .episode-row {{ display: flex; align-items: center; gap: 10px; padding: 6px 0; }}
  .ep-name {{ font-weight: 600; min-width: 100px; font-size: 0.9em; }}
  .status-wip {{ color: #d29922; }}
  .status-done {{ color: #3fb950; }}
  .status-unknown {{ color: #8b949e; }}
  .ep-bar {{ flex: 1; background: #21262d; border-radius: 6px; height: 20px; position: relative; overflow: hidden; }}
  .ep-fill {{ background: #238636; height: 100%; border-radius: 6px; transition: width 0.3s; }}
  .ep-pct {{ position: absolute; right: 8px; top: 2px; font-size: 0.75em; color: #e6edf3; }}
  .ep-stats {{ font-size: 0.8em; color: #8b949e; min-width: 50px; }}
  .ep-assets {{ font-size: 0.75em; color: #6e7681; font-family: monospace; }}
  .ep-fixes {{ font-size: 0.75em; color: #f85149; font-weight: 600; }}
  .fixes-list {{ padding: 4px 0 4px 110px; }}
  .fix-item {{ font-size: 0.8em; color: #f85149; padding: 2px 0; }}
</style>
</head><body>
<div class="nav">
  <a href="/">Index</a>
  <a href="/status" style="font-weight:bold">Status</a>
</div>
<h1>Pipeline Status</h1>
<div class="summary">{total_assets} assets | {total_size:.0f} MB | {len(state)} projects</div>
{projects_html}
</body></html>"""


class ViewerHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path == "/index.html":
            html = generate_index_html(list_projects())
            self._send_html(html)
        elif parsed.path == "/status":
            html = generate_status_html()
            self._send_html(html)
        elif parsed.path == "/ab_test":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            folder = params.get("folder", [""])[0]
            if project and folder:
                html = generate_ab_test_html(project, folder)
                self._send_html(html)
            else:
                self._send_html("<h1>Usage: /ab_test?project=...&folder=...</h1>")
        elif parsed.path == "/storyboard":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            script = params.get("script", [""])[0]
            if project and script:
                html = generate_page_html(project, script)
                self._send_html(html)
            else:
                self._send_html("<h1>Missing project or script parameter</h1>")
        else:
            self.directory = str(ROOT)
            super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)

        if parsed.path == "/api/verdict":
            try:
                data = json.loads(body)
                project = data["project"]
                episode = data["episode"]
                line = data["line"]
                variant = data["variant"]
                verdict = data.get("verdict")  # "approved" | "rejected" | null
                notes = data.get("notes", "")
                fix_action = data.get("fix_action", "")

                from shared.tracking import (
                    load_tracking, save_tracking, update_verdict, reject_with_notes,
                )
                asset_type = data.get("asset_type", "image")
                tracking = load_tracking(project)

                if verdict == "rejected" and (notes or fix_action):
                    reject_with_notes(tracking, episode, line, variant,
                                      asset_type, notes, fix_action)
                else:
                    update_verdict(tracking, episode, line, variant, verdict, asset_type)

                # Save version info on EVERY verdict (approved + rejected)
                version = data.get("version", "")
                version_file = data.get("version_file", "")
                from shared.tracking import get_line_data
                line_data = get_line_data(tracking, episode, line)
                if version and verdict:
                    vkey = f"verdict_{variant}_{asset_type}"
                    line_data[f"{vkey}_version"] = version
                    line_data[f"{vkey}_file"] = version_file
                    if verdict in ("approved", "passable"):
                        line_data[f"selected_{asset_type}_version"] = version
                        line_data[f"selected_{asset_type}_file"] = version_file

                # Save lineage (sources) from asset_registry on video approval/passable
                if verdict in ("approved", "passable") and asset_type == "video" and version_file:
                    try:
                        from shared.asset_registry import AssetRegistry
                        registry = AssetRegistry(project)
                        rel = version_file.replace(f"projects/{project}/", "")
                        asset_entry = registry.get_latest(rel)
                        if asset_entry and asset_entry.get("sources"):
                            line_data[f"selected_{asset_type}_sources"] = asset_entry["sources"]
                    except Exception:
                        pass  # registry lookup is best-effort

                save_tracking(project, tracking)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": True}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        elif parsed.path == "/api/pending_fixes":
            try:
                data = json.loads(body)
                project = data.get("project", "")
                episode = data.get("episode", "")

                from shared.tracking import load_tracking, get_pending_fixes
                tracking = load_tracking(project)
                fixes = get_pending_fixes(tracking, episode)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"fixes": fixes}).encode())
            except Exception as e:
                self.send_response(400)
                self.end_headers()
                self.wfile.write(str(e).encode())
        else:
            self.send_response(404)
            self.end_headers()

    def _send_html(self, html):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def log_message(self, format, *args):
        pass


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Storyboard viewer — multi-projet")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    server = HTTPServer(("127.0.0.1", args.port), ViewerHandler)
    print(f"Storyboard Viewer: http://localhost:{args.port}")
    print(f"Projects: {', '.join(p.name for p in PROJECTS_DIR.iterdir() if p.is_dir() and (p / 'config.json').exists())}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
        server.server_close()


if __name__ == "__main__":
    main()

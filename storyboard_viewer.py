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
                title = data.get("title", "")
                scenes = data.get("scenes", [])
                lines = data.get("lines", [])
                n_scenes = len(scenes)
                n_lines = sum(len(sc.get("lines", [])) for sc in scenes) if scenes else len(lines)
                fmt = "scenes" if scenes else "lines"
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


def generate_storyboard_html(project_id: str, script_name: str) -> str:
    """Generate storyboard page for a specific script version."""
    pdir = PROJECTS_DIR / project_id
    config = json.loads((pdir / "config.json").read_text(encoding="utf-8"))
    script = find_script(project_id, script_name)
    if not script:
        return f"<h1>Script not found: {project_id}/{script_name}</h1>"

    assets_dir = find_assets_dir(project_id, script_name)
    speakers = config.get("speakers", {})

    # Support both scene-based and line-based scripts
    scenes = script.get("scenes", [])
    if scenes:
        lines = []
        for sc in scenes:
            for ln in sc["lines"]:
                lines.append({**ln, "_scene": sc})
    else:
        lines = script.get("lines", [])
        for ln in lines:
            ln["_scene"] = None

    ltx_prompt_base = config.get("ltx_prompt", "")

    # Load tracking.json for verdicts
    sys.path.insert(0, str(ROOT))
    from shared.tracking import load_tracking, get_verdict
    tracking = load_tracking(project_id)
    # Extract base episode for tracking lookup
    import re as _re_track
    _ep_match = _re_track.match(r"(s\d+e\d+)", script_name)
    tracking_episode = _ep_match.group(1) if _ep_match else script_name
    colors = ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a78bfa", "#f97316", "#06b6d4"]
    speaker_colors = {sid: colors[i % len(colors)] for i, sid in enumerate(speakers)}

    # Calculate durations
    total_duration = 0
    for i, line in enumerate(lines):
        sid = line["speaker"]
        audio_path = assets_dir / f"{i:03d}_{sid}.wav"
        if audio_path.exists():
            try:
                info = sf.info(str(audio_path))
                total_duration += info.duration
            except Exception:
                pass
    est_duration = sum(len(l["text"]) for l in lines) / 15 if total_duration == 0 else total_duration

    # List all available scripts for nav dropdown (with titles)
    all_scripts = []
    seen_scripts = set()
    scripts_dir = pdir / "scripts"
    script_files = list(scripts_dir.glob("*.json")) if scripts_dir.exists() else []
    script_files += list(pdir.glob("script_*.json"))
    for sf_path in sorted(script_files):
        name = sf_path.stem.replace("script_", "")
        if name in seen_scripts:
            continue
        # Hide optionB/optionC and old versions from dropdown
        if "optionB" in name or "optionC" in name:
            continue
        # Hide v1/v2/v3 variants if the base episode script exists at root
        import re as _re2
        v_match = _re2.match(r"(s\d+e\d+)_v\d+", name)
        if v_match:
            base_script = pdir / f"script_{v_match.group(1)}.json"
            if base_script.exists():
                continue  # base exists, skip the versioned one
        seen_scripts.add(name)
        try:
            title = json.loads(sf_path.read_text(encoding="utf-8")).get("title", name)
        except Exception:
            title = name
        all_scripts.append({"name": name, "title": title})

    nav_options = "".join(
        f'<option value="{s["name"]}" {"selected" if s["name"] == script_name else ""}>{s["title"]} ({s["name"]})</option>'
        for s in all_scripts
    )

    # All projects for project nav
    all_projects = [p.name for p in sorted(PROJECTS_DIR.iterdir())
                    if p.is_dir() and (p / "config.json").exists()]
    project_options = "".join(
        f'<option value="{p}" {"selected" if p == project_id else ""}>{p}</option>'
        for p in all_projects
    )

    # Build panels
    panels_html = ""
    prev_scene_id = None
    for i, line in enumerate(lines):
        sid = line["speaker"]
        sp = speakers.get(sid, {"name": sid})
        color = speaker_colors.get(sid, "#888")

        scene = line.get("_scene")
        scene_id = scene["scene_id"] if scene else 0
        scene_desc = scene["description"] if scene else ""

        # Show scene header only on first line of each scene
        show_scene_header = scene and scene_id != prev_scene_id
        prev_scene_id = scene_id

        # Image — column A always from BASE episode dir, B/C from variant dirs
        import re as _re
        base_ep_match = _re.match(r"(s\d+e\d+)", script_name)
        base_ep = base_ep_match.group(1) if base_ep_match else script_name
        # Strip optionB/optionC/v3 etc to find the canonical base dir
        base_dir_name = base_ep
        # Check possible base dir names: s01e01, s01e01_presentation, etc
        base_assets_dir = pdir / "segments" / base_ep
        if not base_assets_dir.exists():
            # Try with _presentation suffix for S00
            for suffix in ["_presentation", ""]:
                candidate = pdir / "segments" / f"{base_ep}{suffix}"
                if candidate.exists():
                    base_assets_dir = candidate
                    break

        if scene:
            img_filename = f"scene_{scene_id:02d}.png"
            img_prompt = scene.get("image_prompt", "N/A")
            img_seed = scene.get("image_seed", "?")
        else:
            img_filename = f"speaker_{sid}.png"
            img_prompt = sp.get("image_prompt", "N/A")
            img_seed = sp.get("image_seed", "?")

        # Column A: always from base dir
        img_path = base_assets_dir / img_filename
        if not img_path.exists():
            img_path = assets_dir / img_filename  # fallback to current dir
        img_exists = img_path.exists()
        img_rel = os.path.relpath(img_path, ROOT) if img_exists else ""

        # Columns B/C: from variant dirs, indexed by LINE number (1 scene per line in B/C)
        img_b_rel = ""
        img_c_rel = ""
        for variant, suffix in [("optionB_seeds", "B"), ("optionC_poses", "C")]:
            variant_dir = pdir / "segments" / f"{base_ep}_{variant}"
            if not variant_dir.exists():
                # Try with _presentation for S00
                variant_dir = pdir / "segments" / f"{script_name}_{variant}"
            variant_img = variant_dir / f"scene_{i+1:02d}.png"
            if variant_img.exists():
                if suffix == "B":
                    img_b_rel = os.path.relpath(variant_img, ROOT)
                else:
                    img_c_rel = os.path.relpath(variant_img, ROOT)

        # Audio
        audio_path = assets_dir / f"{i:03d}_{sid}.wav"
        audio_exists = audio_path.exists()
        audio_rel = os.path.relpath(audio_path, ROOT) if audio_exists else ""

        # Video A (LTX rendered) — collect ALL versions for version selector
        video_versions_a = []  # list of (label, rel_path)
        for vdir in [base_assets_dir, assets_dir]:
            for vsuffix, vlabel in [
                ("_ltx_v6.mp4", "v6"), ("_ltx_v6a.mp4", "v6a"), ("_ltx_v6b.mp4", "v6b"), ("_ltx_v6c.mp4", "v6c"),
                ("_ltx_v5_clean.mp4", "v5c"), ("_ltx_v5.mp4", "v5"),
                ("_ltx_v4.mp4", "v4"), ("_ltx_v3_clean.mp4", "v3c"),
                ("_ltx_v3.mp4", "v3"), ("_ltx_hd_clean.mp4", "hdc"),
                ("_ltx_hd.mp4", "hd"), ("_ltx.mp4", "v1"),
            ]:
                candidate = vdir / f"{i:03d}_{sid}{vsuffix}"
                if candidate.exists():
                    rel = os.path.relpath(candidate, ROOT)
                    # Avoid duplicates (same file found in both dirs)
                    if not any(r == rel for _, r in video_versions_a):
                        video_versions_a.append((vlabel, rel))
        video_path = None
        video_rel = ""
        video_exists = False
        if video_versions_a:
            video_rel = video_versions_a[0][1]  # best version = first
            video_path = ROOT / video_rel
            video_exists = True

        # Videos B/C — from variant dirs
        vid_b_rel = ""
        vid_c_rel = ""
        for variant, suffix in [("optionB_seeds", "B"), ("optionC_poses", "C")]:
            variant_dir = pdir / "segments" / f"{base_ep}_{variant}"
            for vid_suffix in ["_ltx_v5.mp4", "_ltx_v4.mp4", "_ltx_v3.mp4", "_ltx_hd.mp4", "_ltx.mp4"]:
                variant_vid = variant_dir / f"{i:03d}_{sid}{vid_suffix}"
                if variant_vid.exists():
                    if suffix == "B":
                        vid_b_rel = os.path.relpath(variant_vid, ROOT)
                    else:
                        vid_c_rel = os.path.relpath(variant_vid, ROOT)
                    break

        # LTX prompt
        if scene and scene.get("ltx_prompt"):
            ltx_prompt = scene["ltx_prompt"]
        else:
            ltx_prompt = f"{sp['name']} speaks. {ltx_prompt_base} {LTX_LIPSYNC_SUFFIX}"

        # TTS info
        tts_instruct = sp.get("instruct", "N/A")

        # Scene header
        scene_header = ""
        if show_scene_header:
            scene_header = f'<div class="scene-divider"><span>Scene {scene_id}</span> {scene_desc}</div>'

        panels_html += f"""
        {scene_header}
        <div class="panel" style="border-color: {color}" data-audio="{audio_rel}" data-video="{video_rel}" data-line="{i}" data-vimg-a="{get_verdict(tracking, tracking_episode, i, 'A', 'image')}" data-vimg-b="{get_verdict(tracking, tracking_episode, i, 'B', 'image')}" data-vimg-c="{get_verdict(tracking, tracking_episode, i, 'C', 'image')}" data-vvid-a="{get_verdict(tracking, tracking_episode, i, 'A', 'video')}" data-vvid-b="{get_verdict(tracking, tracking_episode, i, 'B', 'video')}" data-vvid-c="{get_verdict(tracking, tracking_episode, i, 'C', 'video')}">
          <div class="panel-header" style="background: {color}20">
            <span class="speaker-name" style="color: {color}">{sp['name']}</span>
            <span class="panel-num">#{i+1}</span>
            {'<span class="badge badge-ok">Audio</span>' if audio_exists else ''}
            {'<span class="badge badge-ok">Image</span>' if img_exists else ''}
            {'<span class="badge badge-ok">Video</span>' if video_exists else ''}
          </div>
          <div class="mode-skeleton">
            <div class="prompt-section">
              <div class="prompt-value dialogue">« {line['text']} »</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">Image (seed {img_seed})</div>
              <div class="prompt-value prompt-text">{img_prompt[:200]}{'...' if len(img_prompt) > 200 else ''}</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">LTX</div>
              <div class="prompt-value prompt-text">{ltx_prompt[:150]}{'...' if len(ltx_prompt) > 150 else ''}</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">TTS</div>
              <div class="prompt-value prompt-text">{tts_instruct[:100]}{'...' if len(tts_instruct) > 100 else ''}</div>
            </div>
          </div>
          <div class="mode-preview-images" style="display:none">
            <div class="panel-images-row">
              <div class="panel-image-variant" data-variant="A" data-video-src="{video_rel}">
                <div class="variant-label">A</div>
                {'<img src="/' + img_rel + '">' if img_exists else '<div class="no-image">A</div>'}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
              <div class="panel-image-variant" data-variant="B" data-video-src="{vid_b_rel}" {'style="display:none"' if not img_b_rel else ''}>
                <div class="variant-label">B</div>
                {'<img src="/' + img_b_rel + '">' if img_b_rel else ''}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
              <div class="panel-image-variant" data-variant="C" data-video-src="{vid_c_rel}" {'style="display:none"' if not img_c_rel else ''}>
                <div class="variant-label">C</div>
                {'<img src="/' + img_c_rel + '">' if img_c_rel else ''}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
            </div>
            <div class="panel-text"><p>« {line['text']} »</p></div>
          </div>
          <div class="mode-preview-videos" style="display:none">
            <div class="panel-images-row">
              <div class="panel-image-variant" data-variant="A" data-video-src="{video_rel}">
                <div class="variant-label">A</div>
                {'<video src="/' + video_rel + '" muted loop playsinline></video>' if video_rel else '<div class="no-image">-</div>'}
                {'<div class="version-selector">' + ''.join(f'<button class="ver-btn{" active" if j==0 else ""}" data-src="{vrel}">{vlbl}</button>' for j,(vlbl,vrel) in enumerate(video_versions_a)) + '</div>' if len(video_versions_a) > 1 else ''}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
              <div class="panel-image-variant" data-variant="B" data-video-src="{vid_b_rel}" {'style="display:none"' if not vid_b_rel and not img_b_rel else ''}>
                <div class="variant-label">B</div>
                {'<video src="/' + vid_b_rel + '" muted loop playsinline></video>' if vid_b_rel else '<div class="no-image">-</div>'}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
              <div class="panel-image-variant" data-variant="C" data-video-src="{vid_c_rel}" {'style="display:none"' if not vid_c_rel and not img_c_rel else ''}>
                <div class="variant-label">C</div>
                {'<video src="/' + vid_c_rel + '" muted loop playsinline></video>' if vid_c_rel else '<div class="no-image">-</div>'}
                <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
              </div>
            </div>
            <div class="panel-text"><p>« {line['text']} »</p></div>
          </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="UTF-8">
<title>{config.get('title', project_id)} — {script.get('title', script_name)}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #1a1a2e; color: #e0e0e0; padding: 20px; }}
  .nav {{ display: flex; align-items: center; gap: 12px; margin-bottom: 20px; flex-wrap: wrap; }}
  .nav a {{ color: #6366f1; text-decoration: none; font-size: 0.9em; }}
  .nav select {{ background: #16213e; color: #e0e0e0; border: 1px solid #334155; padding: 6px 12px; border-radius: 6px; font-size: 0.9em; }}
  .header {{ text-align: center; padding: 10px; margin-bottom: 15px; }}
  .header h1 {{ font-size: 1.6em; color: #fff; }}
  .header h2 {{ font-size: 1.1em; color: #888; font-weight: normal; }}
  .header .stats {{ color: #666; font-size: 0.85em; margin-top: 6px; }}
  .mode-toggle {{ display: flex; justify-content: center; gap: 0; margin-bottom: 15px; }}
  .mode-btn {{ padding: 8px 24px; border: 2px solid #6366f1; background: transparent; color: #6366f1; cursor: pointer; font-size: 0.9em; font-weight: 600; }}
  .mode-btn:first-child {{ border-radius: 8px 0 0 8px; }}
  .mode-btn:last-child {{ border-radius: 0 8px 8px 0; }}
  .mode-btn.active {{ background: #6366f1; color: #fff; }}
  .scene-divider {{ background: #2a1a4e; color: #c4b5fd; padding: 8px 14px; border-radius: 8px; font-size: 0.85em; font-weight: 600; margin: 12px 0 6px; grid-column: 1 / -1; }}
  .scene-divider span {{ background: #6366f1; color: #fff; padding: 2px 8px; border-radius: 4px; margin-right: 8px; }}
  .grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; max-width: 1200px; margin: 0 auto; }}
  .panel {{ background: #16213e; border: 3px solid #333; border-radius: 10px; overflow: hidden; cursor: pointer; transition: transform 0.15s; }}
  .panel:hover {{ transform: scale(1.01); }}
  .panel.playing {{ box-shadow: 0 0 15px rgba(255,255,255,0.3); }}
  .panel-header {{ display: flex; justify-content: space-between; align-items: center; padding: 6px 10px; gap: 6px; }}
  .speaker-name {{ font-weight: bold; font-size: 0.9em; }}
  .panel-num {{ color: #555; font-size: 0.75em; }}
  .badge {{ font-size: 0.6em; padding: 2px 6px; border-radius: 8px; }}
  .badge-ok {{ background: #065f46; color: #34d399; }}
  .prompt-section {{ padding: 5px 10px; border-bottom: 1px solid #1a1a2e; }}
  .prompt-label {{ font-size: 0.65em; color: #666; text-transform: uppercase; }}
  .prompt-value.dialogue {{ font-size: 0.95em; font-style: italic; color: #fff; padding: 3px 0; }}
  .prompt-value.prompt-text {{ color: #8b8fa3; font-family: monospace; font-size: 0.68em; max-height: 60px; overflow-y: auto; line-height: 1.3; }}
  .panel-images-row {{ display: flex; gap: 2px; width: 100%; }}
  .panel-image-variant {{ flex: 1; aspect-ratio: 9/16; overflow: hidden; background: #0a0a1a; position: relative; }}
  .panel-image-variant img {{ width: 100%; height: 100%; object-fit: cover; }}
  .variant-label {{ position: absolute; top: 4px; left: 4px; background: rgba(0,0,0,0.7); color: #fff; font-size: 0.6em; font-weight: 700; padding: 1px 6px; border-radius: 4px; z-index: 1; }}
  .panel-image-variant {{ position: relative; transition: border 0.2s, box-shadow 0.2s, opacity 0.2s; border: 2px solid transparent; }}
  .panel-image-variant.variant-approved {{ border: 3px solid #22c55e; box-shadow: 0 0 12px rgba(34,197,94,0.6); }}
  .panel-image-variant.variant-rejected {{ border: 3px solid #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.4); opacity: 0.4; }}
  .panel-image-variant video {{ width: 100%; height: 100%; object-fit: cover; }}
  .variant-actions {{ position: absolute; bottom: 6px; right: 6px; display: flex; gap: 4px; z-index: 2; }}
  .variant-btn {{ width: 26px; height: 26px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); cursor: pointer; font-size: 13px; font-weight: bold; display: flex; align-items: center; justify-content: center; transition: transform 0.15s; }}
  .variant-btn:hover {{ transform: scale(1.2); }}
  .variant-btn-approve {{ background: rgba(34,197,94,0.8); color: white; }}
  .variant-btn-approve:hover {{ background: #22c55e; }}
  .variant-btn-reject {{ background: rgba(239,68,68,0.8); color: white; }}
  .variant-btn-reject:hover {{ background: #ef4444; }}
  .version-selector {{ position: absolute; top: 4px; right: 4px; display: flex; gap: 2px; z-index: 3; flex-wrap: wrap; max-width: 120px; justify-content: flex-end; }}
  .ver-btn {{ padding: 1px 5px; font-size: 0.55em; font-weight: 700; border: 1px solid rgba(255,255,255,0.3); border-radius: 3px; cursor: pointer; background: rgba(0,0,0,0.6); color: #aaa; }}
  .ver-btn:hover {{ background: rgba(99,102,241,0.8); color: #fff; }}
  .ver-btn.active {{ background: #6366f1; color: #fff; border-color: #6366f1; }}
  .panel-image {{ width: 100%; aspect-ratio: 9/16; overflow: hidden; background: #0a0a1a; }}
  .panel-image img {{ width: 100%; height: 100%; object-fit: cover; }}
  .no-image {{ display: flex; align-items: center; justify-content: center; height: 100%; color: #444; font-size: 0.85em; }}
  .panel-text {{ padding: 8px 10px; font-size: 0.85em; font-style: italic; }}
  .now-playing {{ position: fixed; bottom: 15px; right: 15px; background: #16213e; border: 2px solid #4ecdc4; border-radius: 8px; padding: 10px 16px; font-size: 0.85em; display: none; z-index: 100; }}
  .video-overlay {{ position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.85); display: flex; align-items: center; justify-content: center; z-index: 200; }}
  .video-close {{ position: fixed; top: 20px; right: 30px; color: #fff; font-size: 1.5em; cursor: pointer; z-index: 201; background: #333; width: 36px; height: 36px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }}
  .video-close:hover {{ background: #ef4444; }}
  @media (max-width: 800px) {{ .grid {{ grid-template-columns: 1fr; }} }}
</style>
</head><body>
  <div class="nav">
    <a href="/">Index</a>
    <select onchange="window.location='/storyboard?project='+this.value+'&script={all_scripts[0]["name"] if all_scripts else ''}'">
      {project_options}
    </select>
    <select onchange="window.location='/storyboard?project={project_id}&script='+this.value">
      {nav_options}
    </select>
  </div>
  <div class="header">
    <h1>{config.get('title', project_id)}</h1>
    <h2>{script.get('title', script_name)}</h2>
    <div class="stats">{len(lines)} répliques · {len(set(l['speaker'] for l in lines))} personnages · ~{round(est_duration)}s · Assets: {assets_dir.name}</div>
  </div>
  <div class="mode-toggle">
    <button class="mode-btn active" onclick="setMode('skeleton')">Prompts</button>
    <button class="mode-btn" onclick="setMode('preview_images')">Images</button>
    <button class="mode-btn" onclick="setMode('preview_videos')">Vidéos</button>
  </div>
  <div class="grid">{panels_html}</div>
  <div class="now-playing" id="np"></div>
  <div class="video-overlay" id="videoOverlay" style="display:none">
    <video id="videoPlayer" controls autoplay style="max-width:90vw;max-height:80vh;border-radius:10px;"></video>
    <div class="video-close" onclick="closeVideo()">X</div>
  </div>
  <script>
    const modes=['skeleton','preview_images','preview_videos'];
    let modeIdx=0, audio=null;
    function setMode(m) {{
      modeIdx=modes.indexOf(m);
      document.querySelectorAll('.mode-btn').forEach((b,i)=>b.classList.toggle('active',i===modeIdx));
      document.querySelectorAll('.mode-skeleton').forEach(e=>e.style.display=m==='skeleton'?'block':'none');
      document.querySelectorAll('.mode-preview-images').forEach(e=>e.style.display=m==='preview_images'?'block':'none');
      document.querySelectorAll('.mode-preview-videos').forEach(e=>{{
        e.style.display=m==='preview_videos'?'block':'none';
        // Autoplay videos when entering video mode
        if(m==='preview_videos') e.querySelectorAll('video').forEach(v=>v.play());
        else e.querySelectorAll('video').forEach(v=>v.pause());
      }});
    }}
    // Middle-click cycles through 3 modes
    document.addEventListener('mousedown',(e)=>{{
      if(e.button===1){{e.preventDefault();modeIdx=(modeIdx+1)%modes.length;setMode(modes[modeIdx]);}}
    }});
    document.addEventListener('auxclick',(e)=>{{if(e.button===1)e.preventDefault();}});

    // Version selector — switch video source on click
    document.addEventListener('click',(e)=>{{
      const btn=e.target.closest('.ver-btn');
      if(!btn) return;
      e.stopPropagation(); e.stopImmediatePropagation(); e.preventDefault();
      const container=btn.closest('.panel-image-variant');
      if(!container) return;
      const video=container.querySelector('video');
      if(video) {{
        video.src='/'+btn.dataset.src;
        video.play();
      }}
      // Also update data-video-src for right-click fullscreen
      container.dataset.videoSrc=btn.dataset.src;
      container.querySelectorAll('.ver-btn').forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
    }});

    // Verdict system — ✓/✗ buttons on each variant
    // Verdicts are per asset TYPE (image vs video), not shared
    document.addEventListener('click',(e)=>{{
      const btn=e.target.closest('.variant-btn');
      if(!btn) return;
      e.stopPropagation();
      e.stopImmediatePropagation();
      e.preventDefault();
      const variantEl=btn.closest('.panel-image-variant');
      const panel=btn.closest('.panel');
      if(!variantEl||!panel) return;
      const lineIdx=parseInt(panel.dataset.line);
      const variant=variantEl.dataset.variant;
      // Determine asset type from which mode section we're in
      const modeSection=variantEl.closest('.mode-preview-images,.mode-preview-videos');
      const assetType=modeSection&&modeSection.classList.contains('mode-preview-videos')?'video':'image';
      const isApprove=btn.classList.contains('variant-btn-approve');
      const isReject=btn.classList.contains('variant-btn-reject');
      let verdict=null;
      if(isApprove) {{
        verdict=variantEl.classList.contains('variant-approved')?null:'approved';
      }} else if(isReject) {{
        verdict=variantEl.classList.contains('variant-rejected')?null:'rejected';
      }}
      // Clear verdicts ONLY in the SAME mode section (not cross-mode)
      const sameSection=modeSection;
      if(sameSection) {{
        // Clear this variant in this section only
        sameSection.querySelectorAll('.panel-image-variant[data-variant="'+variant+'"]').forEach(v=>{{
          v.classList.remove('variant-approved','variant-rejected');
        }});
        // If approving, clear other approvals in same section (1 approved per line per asset type)
        if(verdict==='approved') {{
          sameSection.querySelectorAll('.panel-image-variant').forEach(v=>{{
            if(v.dataset.variant!==variant) v.classList.remove('variant-approved');
          }});
        }}
      }}
      // Apply verdict to THIS element only
      if(verdict) {{
        variantEl.classList.add(verdict==='approved'?'variant-approved':'variant-rejected');
      }}
      // Save via API with asset type
      if(verdict==='rejected') {{
        // Show notes prompt for rejection
        const notes=prompt('Raison du rejet (optionnel):','');
        const fixAction=notes?prompt('Action corrective (optionnel):',''):'';
        fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{project:'{project_id}',episode:'{tracking_episode}',line:lineIdx,variant:variant,verdict:verdict,asset_type:assetType,notes:notes||'',fix_action:fixAction||''}})
        }});
      }} else {{
        fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{project:'{project_id}',episode:'{tracking_episode}',line:lineIdx,variant:variant,verdict:verdict,asset_type:assetType}})
        }});
      }}
    }});
    // Apply initial verdicts from tracking.json — separate for images and videos
    document.querySelectorAll('.panel').forEach(p=>{{
      for(const v of ['a','b','c']) {{
        const variant=v.toUpperCase();
        // Image verdicts (data-vimg-a, data-vimg-b, data-vimg-c)
        const imgVal=p.getAttribute('data-vimg-'+v);
        if(imgVal) {{
          const cls=imgVal==='approved'?'variant-approved':imgVal==='rejected'?'variant-rejected':'';
          if(cls) p.querySelectorAll('.mode-preview-images .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>el.classList.add(cls));
        }}
        // Video verdicts (data-vvid-a, data-vvid-b, data-vvid-c)
        const vidVal=p.getAttribute('data-vvid-'+v);
        if(vidVal) {{
          const cls=vidVal==='approved'?'variant-approved':vidVal==='rejected'?'variant-rejected':'';
          if(cls) p.querySelectorAll('.mode-preview-videos .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>el.classList.add(cls));
        }}
      }}
    }});
    // Right-click on variant = play THAT variant's video (not just A)
    document.addEventListener('contextmenu',(e)=>{{
      const variantEl=e.target.closest('.panel-image-variant');
      if(variantEl) {{
        e.preventDefault();
        const src=variantEl.dataset.videoSrc;
        if(!src) return;
        const overlay=document.getElementById('videoOverlay');
        const player=document.getElementById('videoPlayer');
        player.src='/'+src;
        overlay.style.display='flex';
        player.play();
        return;
      }}
      // Fallback: right-click on panel plays A video
      const panel=e.target.closest('.panel');
      if(panel) {{
        e.preventDefault();
        const src=panel.dataset.video;
        if(!src) return;
        const overlay=document.getElementById('videoOverlay');
        const player=document.getElementById('videoPlayer');
        player.src='/'+src;
        overlay.style.display='flex';
        player.play();
      }}
    }});
    function closeVideo(){{
      const overlay=document.getElementById('videoOverlay');
      const player=document.getElementById('videoPlayer');
      player.pause(); player.src='';
      overlay.style.display='none';
    }}
    document.getElementById('videoOverlay').addEventListener('click',(e)=>{{
      if(e.target===document.getElementById('videoOverlay'))closeVideo();
    }});
    // Left-click on panel = play audio
    // Left-click = play/pause audio (toggle)
    let currentPanel=null;
    document.querySelectorAll('.panel').forEach(p=>p.addEventListener('click',()=>{{
      const src=p.dataset.audio; if(!src)return;
      // If clicking same panel that's playing, toggle pause
      if(audio && currentPanel===p && !audio.paused){{
        audio.pause();
        p.classList.remove('playing');
        document.getElementById('np').textContent='⏸ '+src.split('/').pop();
        return;
      }}
      if(audio && currentPanel===p && audio.paused){{
        audio.play();
        p.classList.add('playing');
        document.getElementById('np').textContent=src.split('/').pop();
        return;
      }}
      // New panel
      if(audio){{audio.pause();document.querySelectorAll('.panel').forEach(x=>x.classList.remove('playing'));}}
      audio=new Audio('/'+src); audio.play(); p.classList.add('playing'); currentPanel=p;
      document.getElementById('np').style.display='block';
      document.getElementById('np').textContent=src.split('/').pop();
      audio.onended=()=>{{document.getElementById('np').style.display='none';document.querySelectorAll('.panel').forEach(x=>x.classList.remove('playing'));currentPanel=null;}}
    }}));
  </script>
</body></html>"""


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
        elif parsed.path == "/storyboard":
            params = parse_qs(parsed.query)
            project = params.get("project", [""])[0]
            script = params.get("script", [""])[0]
            if project and script:
                html = generate_storyboard_html(project, script)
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

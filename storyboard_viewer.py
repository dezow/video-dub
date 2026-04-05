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
    from shared.tracking import load_tracking, get_verdict, get_line_data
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

    # ── Voice references bar (top of page) ──────────────────────────
    voice_refs_bar = ""
    vref_files = sorted(assets_dir.glob("voice_ref_*.wav"))
    if vref_files:
        vref_items = ""
        for vf in vref_files:
            char_name = vf.stem.replace("voice_ref_", "").replace("_", " ").title()
            vf_rel = os.path.relpath(vf, ROOT)
            try:
                vf_dur = f"{sf.info(str(vf)).duration:.1f}s"
            except Exception:
                vf_dur = ""
            char_color = speaker_colors.get(vf.stem.replace("voice_ref_", ""), "#888")
            vref_items += f'<div class="vref-item"><span class="vref-name" style="color:{char_color}">{char_name}</span><audio controls preload="none" src="/{vf_rel}"></audio><span class="vref-dur">{vf_dur}</span></div>'
        voice_refs_bar = f'<div class="vref-bar"><div class="vref-title">Voice References</div>{vref_items}</div>'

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

        # Get tracking data for this line (used by both image and video version selectors)
        line_trk = get_line_data(tracking, tracking_episode, i)

        # Column A: collect ALL image versions for version selector
        img_base = img_filename.replace(".png", "")  # e.g. "scene_05"
        image_versions_a = []  # list of (label, rel_path)
        for idir in [base_assets_dir, assets_dir]:
            for isuffix, ilabel in [
                ("_v7.png", "v7"), ("_v6.png", "v6"), ("_v5.png", "v5"),
                ("_v4.png", "v4"), ("_v3.png", "v3"), ("_v2.png", "v2"),
                (".png", "v1"),
            ]:
                candidate = idir / f"{img_base}{isuffix}"
                if candidate.exists():
                    rel = os.path.relpath(candidate, ROOT)
                    if not any(r == rel for _, r in image_versions_a):
                        image_versions_a.append((ilabel, rel))

        # Determine which image version to pre-select (from tracking)
        saved_img_version = line_trk.get("selected_image_version", "")
        active_img_idx = 0
        if saved_img_version and image_versions_a:
            for idx, (lbl, _) in enumerate(image_versions_a):
                if lbl == saved_img_version:
                    active_img_idx = idx
                    break

        img_path = None
        img_exists = False
        img_rel = ""
        if image_versions_a:
            img_rel = image_versions_a[active_img_idx][1]
            img_path = ROOT / img_rel
            img_exists = True
        else:
            # Fallback: direct file lookup
            img_path = base_assets_dir / img_filename
            if not img_path.exists():
                img_path = assets_dir / img_filename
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
                ("_ltx_v9.mp4", "v9"), ("_ltx_v9_clean.mp4", "v9c"),
                ("_ltx_v8.mp4", "v8"), ("_ltx_v8_clean.mp4", "v8c"),
                ("_ltx_v7.mp4", "v7"), ("_ltx_v7_clean.mp4", "v7c"),
                ("_ltx_v6.mp4", "v6"), ("_ltx_v6a.mp4", "v6a"), ("_ltx_v6b.mp4", "v6b"), ("_ltx_v6c.mp4", "v6c"),
                ("_ltx_v5_clean.mp4", "v5c"), ("_ltx_v5.mp4", "v5"),
                ("_ltx_v4.mp4", "v4"), ("_ltx_v3_clean.mp4", "v3c"),
                ("_ltx_v3.mp4", "v3"), ("_ltx_v2_clean.mp4", "v2c"),
                ("_ltx_v2.mp4", "v2"), ("_ltx_hd_clean.mp4", "hdc"),
                ("_ltx_hd.mp4", "hd"), ("_ltx.mp4", "v1"),
            ]:
                candidate = vdir / f"{i:03d}_{sid}{vsuffix}"
                if candidate.exists():
                    rel = os.path.relpath(candidate, ROOT)
                    # Avoid duplicates (same file found in both dirs)
                    if not any(r == rel for _, r in video_versions_a):
                        video_versions_a.append((vlabel, rel))
        # Determine which video version to pre-select (from tracking, or first by default)
        saved_vid_version = line_trk.get("selected_video_version", "")
        active_ver_idx = 0
        if saved_vid_version and video_versions_a:
            for idx, (lbl, _) in enumerate(video_versions_a):
                if lbl == saved_vid_version:
                    active_ver_idx = idx
                    break

        video_path = None
        video_rel = ""
        video_exists = False
        if video_versions_a:
            video_rel = video_versions_a[active_ver_idx][1]  # saved version or first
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

        # Compute verdicts — only show if version matches what's currently displayed
        def _verdict_for_display(variant, asset_type, displayed_ver):
            """Return verdict only if it was given on the currently displayed version."""
            v = get_verdict(tracking, tracking_episode, i, variant, asset_type)
            if not v:
                return ""
            verdict_ver = line_trk.get(f"verdict_{variant}_{asset_type}_version", "")
            if displayed_ver and (not verdict_ver or verdict_ver != displayed_ver):
                return ""  # verdict is for a different version — don't show
            return v

        # Get displayed versions for A
        displayed_vid_ver = video_versions_a[active_ver_idx][0] if video_versions_a else ""
        displayed_img_ver = image_versions_a[active_img_idx][0] if image_versions_a else ""

        # Build verdict JSON per variant+type for JS version switching
        import json as _json
        verdict_map = {}
        for vrt in ("A", "B", "C"):
            for atype in ("image", "video"):
                vrd = get_verdict(tracking, tracking_episode, i, vrt, atype)
                vrd_ver = line_trk.get(f"verdict_{vrt}_{atype}_version", "")
                if vrd:
                    verdict_map[f"{vrt}_{atype}"] = {"verdict": vrd, "version": vrd_ver}
        verdict_json = _json.dumps(verdict_map).replace('"', "&quot;") if verdict_map else ""

        panels_html += f"""
        {scene_header}
        <div class="panel" style="border-color: {color}" data-audio="{audio_rel}" data-video="{video_rel}" data-line="{i}" data-vimg-a="{_verdict_for_display('A', 'image', displayed_img_ver)}" data-vimg-b="{get_verdict(tracking, tracking_episode, i, 'B', 'image')}" data-vimg-c="{get_verdict(tracking, tracking_episode, i, 'C', 'image')}" data-vvid-a="{_verdict_for_display('A', 'video', displayed_vid_ver)}" data-vvid-b="{get_verdict(tracking, tracking_episode, i, 'B', 'video')}" data-vvid-c="{get_verdict(tracking, tracking_episode, i, 'C', 'video')}" data-verdict-map="{verdict_json}">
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
                <div class="variant-toolbar">
                  {'<div class="version-selector">' + ''.join(f'<button class="ver-btn img-ver-btn{" active" if j==active_img_idx else ""}" data-img-src="{irel}">{ilbl}</button>' for j,(ilbl,irel) in enumerate(image_versions_a)) + '</div>' if len(image_versions_a) > 1 else '<div></div>'}
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
              </div>
              <div class="panel-image-variant" data-variant="B" data-video-src="{vid_b_rel}" {'style="display:none"' if not img_b_rel else ''}>
                <div class="variant-label">B</div>
                {'<img src="/' + img_b_rel + '">' if img_b_rel else ''}
                <div class="variant-toolbar">
                  <div></div>
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
              </div>
              <div class="panel-image-variant" data-variant="C" data-video-src="{vid_c_rel}" {'style="display:none"' if not img_c_rel else ''}>
                <div class="variant-label">C</div>
                {'<img src="/' + img_c_rel + '">' if img_c_rel else ''}
                <div class="variant-toolbar">
                  <div></div>
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
              </div>
            </div>
            <div class="panel-text"><p>« {line['text']} »</p></div>
          </div>
          <div class="mode-preview-videos" style="display:none">
            <div class="panel-images-row">
              <div class="panel-image-variant" data-variant="A" data-video-src="{video_rel}">
                <div class="variant-label">A</div>
                {'<video src="/' + video_rel + '" muted loop playsinline></video>' if video_rel else '<div class="no-image">-</div>'}
                <div class="variant-toolbar">
                  {'<div class="version-selector">' + ''.join(f'<button class="ver-btn{" active" if j==active_ver_idx else ""}" data-src="{vrel}">{vlbl}</button>' for j,(vlbl,vrel) in enumerate(video_versions_a)) + '</div>' if len(video_versions_a) > 1 else '<div></div>'}
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
              </div>
              <div class="panel-image-variant" data-variant="B" data-video-src="{vid_b_rel}" {'style="display:none"' if not vid_b_rel and not img_b_rel else ''}>
                <div class="variant-label">B</div>
                {'<video src="/' + vid_b_rel + '" muted loop playsinline></video>' if vid_b_rel else '<div class="no-image">-</div>'}
                <div class="variant-toolbar">
                  <div></div>
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
              </div>
              <div class="panel-image-variant" data-variant="C" data-video-src="{vid_c_rel}" {'style="display:none"' if not vid_c_rel and not img_c_rel else ''}>
                <div class="variant-label">C</div>
                {'<video src="/' + vid_c_rel + '" muted loop playsinline></video>' if vid_c_rel else '<div class="no-image">-</div>'}
                <div class="variant-toolbar">
                  <div></div>
                  <div class="variant-actions"><button class="variant-btn variant-btn-approve" title="Garder">✓</button><button class="variant-btn variant-btn-passable" title="Passable">~</button><button class="variant-btn variant-btn-reject" title="Rejeter">✗</button></div>
                </div>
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
  .vref-bar {{ background: #1a1a2e; border: 1px solid #30363d; border-radius: 8px; padding: 8px 14px; margin-bottom: 12px; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }}
  .vref-title {{ font-size: 0.7em; font-weight: 700; color: #6e7681; text-transform: uppercase; letter-spacing: 0.05em; margin-right: 8px; }}
  .vref-item {{ display: flex; align-items: center; gap: 6px; }}
  .vref-name {{ font-size: 0.8em; font-weight: 600; }}
  .vref-item audio {{ height: 28px; max-width: 180px; }}
  .vref-dur {{ font-size: 0.7em; color: #6e7681; }}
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
  .panel-image-variant {{ flex: 1; overflow: visible; background: #0a0a1a; position: relative; display: flex; flex-direction: column; }}
  .panel-image-variant img {{ width: 100%; aspect-ratio: 9/16; object-fit: cover; }}
  .variant-label {{ position: absolute; top: 4px; left: 4px; background: rgba(0,0,0,0.7); color: #fff; font-size: 0.6em; font-weight: 700; padding: 1px 6px; border-radius: 4px; z-index: 1; }}
  .panel-image-variant {{ position: relative; transition: border 0.2s, box-shadow 0.2s, opacity 0.2s; border: 3px solid transparent; }}
  .panel-image-variant.variant-approved {{ border: 4px solid #22c55e; box-shadow: 0 0 12px rgba(34,197,94,0.6); }}
  .panel-image-variant.variant-passable {{ border: 4px solid #f59e0b; box-shadow: 0 0 10px rgba(245,158,11,0.5); opacity: 0.7; }}
  .panel-image-variant.variant-rejected {{ border: 4px solid #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.4); opacity: 0.4; }}
  .panel-image-variant.variant-new {{ border: 4px solid #d4a017; box-shadow: 0 0 10px rgba(212,160,23,0.5); }}
  .panel-image-variant video {{ width: 100%; aspect-ratio: 9/16; object-fit: cover; }}
  .variant-toolbar {{ display: flex; align-items: center; justify-content: space-between; padding: 3px 6px; background: #0d1117; min-height: 28px; }}
  .variant-actions {{ display: flex; gap: 4px; }}
  .variant-btn {{ width: 24px; height: 24px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); cursor: pointer; font-size: 12px; font-weight: bold; display: flex; align-items: center; justify-content: center; transition: transform 0.15s; }}
  .variant-btn:hover {{ transform: scale(1.2); }}
  .variant-btn-approve {{ background: rgba(34,197,94,0.8); color: white; }}
  .variant-btn-approve:hover {{ background: #22c55e; }}
  .variant-btn-passable {{ background: rgba(245,158,11,0.8); color: white; }}
  .variant-btn-passable:hover {{ background: #f59e0b; }}
  .variant-btn-reject {{ background: rgba(239,68,68,0.8); color: white; }}
  .variant-btn-reject:hover {{ background: #ef4444; }}
  .version-selector {{ display: flex; gap: 2px; flex-wrap: wrap; }}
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
  {voice_refs_bar}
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

    // Helper: update verdict display based on version match
    function updateVerdictForVersion(container, variant, assetType, newVersion) {{
      const panel=container.closest('.panel');
      if(!panel) return;
      const mapStr=panel.dataset.verdictMap;
      container.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
      if(!mapStr) {{ if(container.querySelector('img,video')) container.classList.add('variant-new'); return; }}
      try {{
        const map=JSON.parse(mapStr.replace(/&quot;/g,'"'));
        const key=variant+'_'+assetType;
        const entry=map[key];
        if(entry && entry.version && entry.version===newVersion) {{
          const cls=entry.verdict==='approved'?'variant-approved':entry.verdict==='passable'?'variant-passable':entry.verdict==='rejected'?'variant-rejected':'';
          if(cls) container.classList.add(cls);
        }} else if(container.querySelector('img,video')) {{
          container.classList.add('variant-new');
        }}
      }} catch(e) {{}}
    }}

    // Version selector — switch video OR image source on click
    document.addEventListener('click',(e)=>{{
      const btn=e.target.closest('.ver-btn');
      if(!btn) return;
      e.stopPropagation(); e.stopImmediatePropagation(); e.preventDefault();
      const container=btn.closest('.panel-image-variant');
      if(!container) return;
      const variant=container.dataset.variant||'A';
      const newVersion=btn.textContent;
      // Image version button (has data-img-src)
      if(btn.dataset.imgSrc) {{
        const img=container.querySelector('img');
        if(img) img.src='/'+btn.dataset.imgSrc;
        container.querySelectorAll('.img-ver-btn').forEach(b=>b.classList.remove('active'));
        btn.classList.add('active');
        updateVerdictForVersion(container, variant, 'image', newVersion);
        return;
      }}
      // Video version button (has data-src)
      const video=container.querySelector('video');
      if(video) {{
        video.src='/'+btn.dataset.src;
        video.play();
      }}
      container.dataset.videoSrc=btn.dataset.src;
      container.querySelectorAll('.ver-btn:not(.img-ver-btn)').forEach(b=>b.classList.remove('active'));
      btn.classList.add('active');
      updateVerdictForVersion(container, variant, 'video', newVersion);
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
      const isPassable=btn.classList.contains('variant-btn-passable');
      const isReject=btn.classList.contains('variant-btn-reject');
      let verdict=null;
      if(isApprove) {{
        verdict=variantEl.classList.contains('variant-approved')?null:'approved';
      }} else if(isPassable) {{
        verdict=variantEl.classList.contains('variant-passable')?null:'passable';
      }} else if(isReject) {{
        verdict=variantEl.classList.contains('variant-rejected')?null:'rejected';
      }}
      // Clear verdicts ONLY in the SAME mode section (not cross-mode)
      const sameSection=modeSection;
      if(sameSection) {{
        // Clear this variant in this section only
        sameSection.querySelectorAll('.panel-image-variant[data-variant="'+variant+'"]').forEach(v=>{{
          v.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
        }});
        // If approving or passable, clear other approvals in same section (1 selected per line per asset type)
        if(verdict==='approved'||verdict==='passable') {{
          sameSection.querySelectorAll('.panel-image-variant').forEach(v=>{{
            if(v.dataset.variant!==variant) v.classList.remove('variant-approved','variant-passable');
          }});
        }}
      }}
      // Apply verdict to THIS element only
      if(verdict) {{
        const cls=verdict==='approved'?'variant-approved':verdict==='passable'?'variant-passable':'variant-rejected';
        variantEl.classList.add(cls);
      }}
      // Detect active version (from ver-btn.active in this variant)
      // For videos: .ver-btn.active (not .img-ver-btn), for images: .img-ver-btn.active
      let activeVerBtn, activeVersion, activeFile;
      if(assetType==='image') {{
        activeVerBtn=variantEl.querySelector('.img-ver-btn.active');
        activeVersion=activeVerBtn?activeVerBtn.textContent:'';
        activeFile=activeVerBtn?activeVerBtn.dataset.imgSrc:'';
      }} else {{
        activeVerBtn=variantEl.querySelector('.ver-btn.active:not(.img-ver-btn)');
        activeVersion=activeVerBtn?activeVerBtn.textContent:'';
        activeFile=activeVerBtn?activeVerBtn.dataset.src:'';
      }}
      // Save via API with asset type + version
      if(verdict==='rejected') {{
        const notes=prompt('Raison du rejet (optionnel):','');
        const fixAction=notes?prompt('Action corrective (optionnel):',''):'';
        fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{project:'{project_id}',episode:'{tracking_episode}',line:lineIdx,variant:variant,verdict:verdict,asset_type:assetType,version:activeVersion,version_file:activeFile,notes:notes||'',fix_action:fixAction||''}})
        }});
      }} else {{
        fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{project:'{project_id}',episode:'{tracking_episode}',line:lineIdx,variant:variant,verdict:verdict,asset_type:assetType,version:activeVersion,version_file:activeFile}})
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
          const cls=imgVal==='approved'?'variant-approved':imgVal==='passable'?'variant-passable':imgVal==='rejected'?'variant-rejected':'';
          if(cls) p.querySelectorAll('.mode-preview-images .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>el.classList.add(cls));
          else p.querySelectorAll('.mode-preview-images .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>{{ if(el.querySelector('img')) el.classList.add('variant-new'); }});
        }} else {{
          p.querySelectorAll('.mode-preview-images .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>{{ if(el.querySelector('img')) el.classList.add('variant-new'); }});
        }}
        // Video verdicts (data-vvid-a, data-vvid-b, data-vvid-c)
        const vidVal=p.getAttribute('data-vvid-'+v);
        if(vidVal) {{
          const cls=vidVal==='approved'?'variant-approved':vidVal==='passable'?'variant-passable':vidVal==='rejected'?'variant-rejected':'';
          if(cls) p.querySelectorAll('.mode-preview-videos .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>el.classList.add(cls));
          else p.querySelectorAll('.mode-preview-videos .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>{{ if(el.querySelector('video')) el.classList.add('variant-new'); }});
        }} else {{
          p.querySelectorAll('.mode-preview-videos .panel-image-variant[data-variant="'+variant+'"]').forEach(el=>{{ if(el.querySelector('video')) el.classList.add('variant-new'); }});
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
    // SKIP if click came from a button (verdict, version selector)
    let currentPanel=null;
    document.querySelectorAll('.panel').forEach(p=>p.addEventListener('click',(e)=>{{
      if(e.target.closest('.variant-btn,.ver-btn,.variant-toolbar')) return;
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


def generate_linkedin_html(project_id: str, script_name: str) -> str:
    """Generate LinkedIn-specific viewer page for a person/post."""
    pdir = PROJECTS_DIR / project_id
    config = json.loads((pdir / "config.json").read_text(encoding="utf-8"))
    script = find_script(project_id, script_name)
    if not script:
        return f"<h1>Script not found: {project_id}/{script_name}</h1>"

    assets_dir = find_assets_dir(project_id, script_name)
    author = script.get("author", script_name.replace("_", " ").title())
    source_url = script.get("source_url", "")
    segments = script.get("segments", [])
    ltx_prompt = script.get("ltx_prompt", config.get("ltx_prompt_default", ""))

    # Load tracking
    sys.path.insert(0, str(ROOT))
    from shared.tracking import load_tracking, get_verdict, get_line_data
    tracking = load_tracking(project_id)

    # ── Discover assets ──────────────────────────────────────────────────
    # Selfie
    selfie_files = []
    for pattern in ["selfie*.jpeg", "selfie*.jpg", "selfie*.png"]:
        selfie_files.extend(assets_dir.glob(pattern))
    selfie_files = [f for f in selfie_files if "_ltx" not in f.name]
    selfie_ltx = list(assets_dir.glob("selfie*_ltx.png"))
    # Per-segment images
    seg_images = {}
    for seg_i, seg in enumerate(segments):
        if seg.get("image"):
            img_path = assets_dir / seg["image"]
            if img_path.exists():
                seg_images[seg_i] = img_path

    # Voice reference
    voice_refs = sorted(assets_dir.glob("voice_ref*.*"))
    voice_refs = [f for f in voice_refs if f.suffix in (".wav", ".mp3", ".flac")]

    # TTS variants (root level, not cut_segments)
    tts_root = sorted(assets_dir.glob("tts_*.wav"))
    tts_root = [f for f in tts_root if "padded" not in f.name and "cut_segments" not in str(f)]

    # Videos (root level)
    videos_root = sorted(assets_dir.glob("seg_*.mp4"))

    # Cut segments
    cut_dir = assets_dir / "cut_segments"
    cut_segments_data = []
    if cut_dir.exists():
        cut_json = cut_dir / "segments.json"
        if cut_json.exists():
            cut_segments_data = json.loads(cut_json.read_text(encoding="utf-8"))
        # Discover per-cut-segment assets
        cut_tts = sorted(cut_dir.glob("tts_*.wav"))
        cut_tts = [f for f in cut_tts if "padded" not in f.name]
        cut_ltx = sorted(cut_dir.glob("ltx_*.mp4"))
        cut_depadded = sorted(cut_dir.glob("depadded_*_clean.mp4"))
        if not cut_depadded:
            cut_depadded = sorted(cut_dir.glob("depadded_*.mp4"))

    # Final outputs
    output_dir = pdir / "output"
    finals = sorted(output_dir.glob(f"{script_name}*.*")) if output_dir.exists() else []
    finals = [f for f in finals if f.suffix in (".mp4", ".wav")]

    # ── Helper: relative path for serving ─────────────────────────────
    def rel(p):
        return os.path.relpath(p, ROOT)

    # ── Helper: audio duration ────────────────────────────────────────
    def audio_dur(p):
        try:
            import soundfile as _sf
            return f"{_sf.info(str(p)).duration:.1f}s"
        except Exception:
            return "?"

    # ── Helper: file modification date ────────────────────────────────
    def file_date(p):
        try:
            from datetime import datetime as _dt
            return _dt.fromtimestamp(p.stat().st_mtime).strftime("%d/%m %H:%M")
        except Exception:
            return ""

    # ── Build HTML ────────────────────────────────────────────────────
    # Selfie section — group JPEG + LTX pairs, avoid duplicates
    selfie_html = ""
    shown_stems = set()
    for sf_path in selfie_files:
        stem = sf_path.stem  # e.g. "selfie_2"
        if stem in shown_stems:
            continue
        shown_stems.add(stem)
        ltx_path = assets_dir / f"{stem}_ltx.png"
        if ltx_path.exists():
            selfie_html += f'<img src="/{rel(ltx_path)}" class="li-selfie" title="{stem} (LTX-ready)">'
        else:
            selfie_html += f'<img src="/{rel(sf_path)}" class="li-selfie" title="{stem}">'

    # Segments text
    text_html = ""
    for si, seg in enumerate(segments):
        emotion = seg.get("emotion", "")
        em_badge = f' <span class="li-emotion">{emotion}</span>' if emotion else ""
        img_tag = ""
        if si in seg_images:
            img_tag = f'<img src="/{rel(seg_images[si])}" class="li-seg-img">'
        text_html += f'<div class="li-segment"><span class="li-seg-num">§{si+1}</span> {seg["text"]}{em_badge}{img_tag}</div>'

    # Voice references
    voiceref_html = ""
    for vr in voice_refs:
        voiceref_html += f'''<div class="li-asset-row">
            <span class="li-asset-name">{vr.name}</span>
            <audio controls preload="none" src="/{rel(vr)}"></audio>
            <span class="li-dur">{audio_dur(vr)}</span>
            <span class="li-date">{file_date(vr)}</span>
        </div>'''

    # Root TTS variants
    tts_html = ""
    for tf in tts_root:
        tts_html += f'''<div class="li-asset-row">
            <span class="li-asset-name">{tf.name}</span>
            <audio controls preload="none" src="/{rel(tf)}"></audio>
            <span class="li-dur">{audio_dur(tf)}</span>
            <span class="li-date">{file_date(tf)}</span>
        </div>'''

    # Root videos
    vid_html = ""
    for vf in videos_root:
        sz = vf.stat().st_size / (1024 * 1024)
        vid_html += f'''<div class="li-asset-row li-video-row">
            <span class="li-asset-name">{vf.name} <span class="li-dur">({sz:.1f} MB)</span></span>
            <video controls preload="none" src="/{rel(vf)}" class="li-video-inline"></video>
            <span class="li-date">{file_date(vf)}</span>
        </div>'''

    # Cut segments
    cut_html = ""
    if cut_dir.exists() and cut_segments_data:
        for ci, cseg in enumerate(cut_segments_data):
            text_preview = cseg.get("text", "")[:120] + ("..." if len(cseg.get("text", "")) > 120 else "")
            est = cseg.get("est_duration", 0)

            # Find matching assets
            tts_file = cut_dir / f"tts_{ci:03d}.wav"
            ltx_file = cut_dir / f"ltx_{ci:03d}.mp4"
            dep_file = cut_dir / f"depadded_{ci:03d}_clean.mp4"
            if not dep_file.exists():
                dep_file = cut_dir / f"depadded_{ci:03d}.mp4"

            tts_tag = f'<audio controls preload="none" src="/{rel(tts_file)}"></audio> <span class="li-dur">{audio_dur(tts_file)}</span>' if tts_file.exists() else '<span class="li-missing">pas de TTS</span>'
            ltx_tag = f'<video controls preload="none" src="/{rel(ltx_file)}" class="li-cut-video"></video>' if ltx_file.exists() else ''
            dep_tag = f'<video controls preload="none" src="/{rel(dep_file)}" class="li-cut-video"></video>' if dep_file.exists() else ''

            # Verdict from tracking
            v_tts = get_verdict(tracking, script_name, ci, "A", "image") or ""
            v_vid = get_verdict(tracking, script_name, ci, "A", "video") or ""
            tts_cls = f"variant-{v_tts}" if v_tts in ("approved", "passable", "rejected") else "variant-new" if tts_file.exists() else ""
            vid_cls = f"variant-{v_vid}" if v_vid in ("approved", "passable", "rejected") else "variant-new" if (ltx_file.exists() or dep_file.exists()) else ""

            cut_html += f'''<div class="li-cut-seg">
                <div class="li-cut-header">
                    <span class="li-seg-num">Seg {ci+1}</span>
                    <span class="li-cut-text">{text_preview}</span>
                    <span class="li-dur">(~{est:.0f}s)</span>
                </div>
                <div class="li-cut-assets">
                    <div class="li-cut-col {tts_cls}" data-line="{ci}" data-asset="tts">
                        <div class="li-cut-label">TTS</div>
                        {tts_tag}
                        <div class="li-verdict-btns" data-line="{ci}" data-type="image">
                            <button class="variant-btn variant-btn-approve" title="Approuver">✓</button>
                            <button class="variant-btn variant-btn-passable" title="Passable">~</button>
                            <button class="variant-btn variant-btn-reject" title="Rejeter">✗</button>
                        </div>
                    </div>
                    <div class="li-cut-col {vid_cls}" data-line="{ci}" data-asset="video">
                        <div class="li-cut-label">LTX</div>
                        {dep_tag or ltx_tag}
                        <div class="li-verdict-btns" data-line="{ci}" data-type="video">
                            <button class="variant-btn variant-btn-approve" title="Approuver">✓</button>
                            <button class="variant-btn variant-btn-passable" title="Passable">~</button>
                            <button class="variant-btn variant-btn-reject" title="Rejeter">✗</button>
                        </div>
                    </div>
                </div>
            </div>'''

    # Final outputs
    final_html = ""
    for ff in finals:
        sz = ff.stat().st_size / (1024 * 1024)
        if ff.suffix == ".mp4":
            final_html += f'''<div class="li-asset-row li-video-row">
                <span class="li-asset-name">{ff.name} ({sz:.1f} MB)</span>
                <video controls preload="none" src="/{rel(ff)}" class="li-video-inline"></video>
            </div>'''

    # ── Assemble page ─────────────────────────────────────────────────
    return f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<title>LinkedIn — {author}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: #0d1117; color: #c9d1d9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  .nav {{ padding: 8px 16px; background: #161b22; display: flex; gap: 16px; align-items: center; border-bottom: 1px solid #30363d; }}
  .nav a {{ color: #58a6ff; text-decoration: none; font-size: 0.85em; }}
  .nav a:hover {{ text-decoration: underline; }}
  .li-page {{ max-width: 1100px; margin: 0 auto; padding: 16px; }}
  .li-header {{ display: flex; gap: 20px; margin-bottom: 20px; align-items: flex-start; }}
  .li-selfies {{ display: flex; gap: 8px; flex-shrink: 0; }}
  .li-selfie {{ width: 160px; height: auto; border-radius: 8px; border: 2px solid #30363d; }}
  .li-seg-img {{ width: 80px; height: auto; border-radius: 4px; margin-left: 8px; vertical-align: middle; }}
  .li-info {{ flex: 1; }}
  .li-author {{ font-size: 1.4em; font-weight: 700; color: #fff; margin-bottom: 4px; }}
  .li-source {{ font-size: 0.75em; color: #58a6ff; word-break: break-all; }}
  .li-prompt {{ font-size: 0.7em; color: #6e7681; font-family: monospace; margin-top: 8px; padding: 6px 8px; background: #161b22; border-radius: 4px; max-height: 60px; overflow-y: auto; }}
  .li-segment {{ padding: 8px 12px; margin: 4px 0; background: #161b22; border-radius: 6px; font-size: 0.9em; line-height: 1.5; border-left: 3px solid #58a6ff; }}
  .li-seg-num {{ font-weight: 700; color: #58a6ff; margin-right: 6px; }}
  .li-emotion {{ font-size: 0.75em; color: #f59e0b; background: rgba(245,158,11,0.15); padding: 1px 6px; border-radius: 8px; margin-left: 6px; }}

  .li-section {{ margin: 16px 0; padding: 12px; background: #161b22; border-radius: 8px; border: 1px solid #30363d; }}
  .li-section-title {{ font-size: 0.85em; font-weight: 700; color: #8b949e; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 10px; padding-bottom: 6px; border-bottom: 1px solid #21262d; }}
  .li-asset-row {{ display: flex; align-items: center; gap: 10px; padding: 6px 0; border-bottom: 1px solid #21262d; }}
  .li-asset-row:last-child {{ border-bottom: none; }}
  .li-asset-name {{ font-family: monospace; font-size: 0.8em; color: #c9d1d9; min-width: 220px; }}
  .li-dur {{ font-size: 0.75em; color: #6e7681; }}
  .li-missing {{ font-size: 0.75em; color: #f85149; font-style: italic; }}
  .li-date {{ font-size: 0.7em; color: #484f58; font-family: monospace; margin-left: auto; }}
  audio {{ height: 32px; max-width: 300px; }}
  .li-video-inline {{ max-width: 200px; max-height: 360px; border-radius: 4px; }}
  .li-video-row {{ align-items: flex-start; }}

  /* Cut segments */
  .li-cut-seg {{ margin: 8px 0; padding: 10px; background: #0d1117; border-radius: 6px; border: 1px solid #21262d; }}
  .li-cut-header {{ display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }}
  .li-cut-text {{ font-size: 0.8em; color: #8b949e; flex: 1; }}
  .li-cut-assets {{ display: flex; gap: 12px; }}
  .li-cut-col {{ flex: 1; padding: 8px; border-radius: 6px; border: 3px solid transparent; transition: border 0.2s, box-shadow 0.2s; }}
  .li-cut-col.variant-approved {{ border: 4px solid #22c55e; box-shadow: 0 0 10px rgba(34,197,94,0.4); }}
  .li-cut-col.variant-passable {{ border: 4px solid #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.4); opacity: 0.7; }}
  .li-cut-col.variant-rejected {{ border: 4px solid #ef4444; box-shadow: 0 0 8px rgba(239,68,68,0.3); opacity: 0.4; }}
  .li-cut-col.variant-new {{ border: 4px solid #d4a017; box-shadow: 0 0 8px rgba(212,160,23,0.4); }}
  .li-cut-label {{ font-size: 0.7em; font-weight: 700; color: #6e7681; text-transform: uppercase; margin-bottom: 4px; }}
  .li-cut-video {{ width: 100%; max-width: 280px; border-radius: 4px; }}

  /* Verdict buttons */
  .li-verdict-btns {{ display: flex; gap: 4px; margin-top: 6px; }}
  .variant-btn {{ width: 24px; height: 24px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); cursor: pointer; font-size: 12px; font-weight: bold; display: flex; align-items: center; justify-content: center; transition: transform 0.15s; }}
  .variant-btn:hover {{ transform: scale(1.2); }}
  .variant-btn-approve {{ background: rgba(34,197,94,0.8); color: white; }}
  .variant-btn-approve:hover {{ background: #22c55e; }}
  .variant-btn-passable {{ background: rgba(245,158,11,0.8); color: white; }}
  .variant-btn-passable:hover {{ background: #f59e0b; }}
  .variant-btn-reject {{ background: rgba(239,68,68,0.8); color: white; }}
  .variant-btn-reject:hover {{ background: #ef4444; }}
</style>
</head><body>
<div class="nav">
  <a href="/">← Index</a>
  <a href="/storyboard?project={project_id}&script={script_name}" style="font-weight:bold; color:#fff">LinkedIn: {author}</a>
  <a href="/status">Status</a>
</div>
<div class="li-page">
  <div class="li-header">
    <div class="li-selfies">{selfie_html}</div>
    <div class="li-info">
      <div class="li-author">{author}</div>
      {'<a class="li-source" href="' + source_url + '" target="_blank">' + source_url[:80] + '...</a>' if source_url else ''}
      <div style="margin-top:10px">{text_html}</div>
      <div class="li-prompt">LTX: {ltx_prompt[:200]}</div>
    </div>
  </div>

  {'<div class="li-section"><div class="li-section-title">Voice Reference</div>' + voiceref_html + '</div>' if voiceref_html else ''}

  {'<div class="li-section"><div class="li-section-title">TTS Variants (' + str(len(tts_root)) + ')</div>' + tts_html + '</div>' if tts_html else ''}

  {'<div class="li-section"><div class="li-section-title">Videos</div>' + vid_html + '</div>' if vid_html else ''}

  {'<div class="li-section"><div class="li-section-title">Cut Segments (' + str(len(cut_segments_data)) + ' segments)</div>' + cut_html + '</div>' if cut_html else ''}

  {'<div class="li-section"><div class="li-section-title">Final Output</div>' + final_html + '</div>' if final_html else ''}
</div>
<script>
    // Verdict system for LinkedIn cut segments
    document.querySelectorAll('.li-verdict-btns').forEach(btns=>{{
      btns.addEventListener('click',(e)=>{{
        const btn=e.target.closest('.variant-btn');
        if(!btn) return;
        const lineIdx=parseInt(btns.dataset.line);
        const assetType=btns.dataset.type;
        const isApprove=btn.classList.contains('variant-btn-approve');
        const isPassable=btn.classList.contains('variant-btn-passable');
        const isReject=btn.classList.contains('variant-btn-reject');
        let verdict=null;
        if(isApprove) verdict='approved';
        else if(isPassable) verdict='passable';
        else if(isReject) verdict='rejected';
        // Update visual
        const col=btns.closest('.li-cut-col');
        if(col) {{
          col.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
          if(verdict) col.classList.add('variant-'+verdict);
        }}
        // Persist
        let notes='';
        let fixAction='';
        if(verdict==='rejected') {{
          notes=prompt('Raison du rejet (optionnel):','');
          fixAction=notes?prompt('Action corrective (optionnel):',''):'';
        }}
        const payload={{project:'{project_id}',episode:'{script_name}',line:lineIdx,variant:'A',verdict:verdict,asset_type:assetType}};
        if(notes) payload.notes=notes;
        if(fixAction) payload.fix_action=fixAction;
        fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(payload)}});
      }});
    }});
    // Stop all audio/video when clicking play on another
    document.querySelectorAll('audio, video').forEach(el=>{{
      el.addEventListener('play',()=>{{
        document.querySelectorAll('audio, video').forEach(other=>{{
          if(other!==el && !other.paused) other.pause();
        }});
      }});
    }});
</script>
</body></html>"""


def _generate_shots_storyboard(project_id: str, script_name: str, script: dict,
                                config: dict, pdir: Path) -> str:
    """Render a shots-based script as a storyboard with A-F variants per shot.
    A/B/C/D = SDXL seeds, E/F = SVG variants. Same UX as the standard episode viewer."""
    shots = script["shots"]
    title = script.get("title", script_name)
    assets_dir = find_assets_dir(project_id, script_name)

    # ── Variant definitions (A-F) ────────────────────────────────────
    # Map variant letter → (suffix_pattern, label)
    VARIANTS = [
        ("A", "doodle_s42", "Doodle s42"),
        ("B", "doodle_s333", "Doodle s333"),
        ("C", "doodle_s888", "Doodle s888"),
        ("D", "doodle_s1234", "Doodle s1234"),
        ("E", "svg_v1", "SVG v1"),
        ("F", "svg_v2", "SVG v2"),
    ]

    # ── Discover voice samples ───────────────────────────────────────
    voice_dir = pdir / "segments" / "voice_samples"
    voice_files = sorted(f for f in voice_dir.glob("*.wav") if "_clone" not in f.name) if voice_dir.exists() else []

    # ── Discover per-shot TTS clips ──────────────────────────────────
    # Pattern: shot_NN_voice_{voicename}.wav in assets_dir
    per_shot_voices = {}  # voicename → {shot_id → rel_path}
    for wav in sorted(assets_dir.glob("shot_*_voice_*.wav")):
        # Parse: shot_01_voice_podcast100.wav
        parts = wav.stem.split("_voice_")
        if len(parts) == 2:
            vname = parts[1]
            try:
                shot_id = int(parts[0].replace("shot_", ""))
            except ValueError:
                continue
            if vname not in per_shot_voices:
                per_shot_voices[vname] = {}
            per_shot_voices[vname][shot_id] = os.path.relpath(wav, ROOT)

    # ── Load tracking ────────────────────────────────────────────────
    sys.path.insert(0, str(ROOT))
    from shared.tracking import load_tracking, get_verdict
    tracking = load_tracking(project_id)

    # ── Build panels ─────────────────────────────────────────────────
    panels_html = ""
    prev_section = None
    for shot in shots:
        sid = shot["id"]
        section = shot.get("section", "")
        text = shot.get("text", "")
        img_prompt = shot.get("image_prompt", "")
        dur = shot.get("duration_est", 0)

        # Section header
        section_header = ""
        if section != prev_section:
            section_label = section.upper().replace("TECHNIQUE", "TECHNIQUE ").strip()
            section_header = f'<div class="shot-section-divider">{section_label}</div>'
            prev_section = section

        # Build variant columns
        variants_html = ""
        for var_letter, suffix, label in VARIANTS:
            # Find image: shot_NN_{suffix}.png
            img_path = assets_dir / f"shot_{sid:02d}_{suffix}.png"
            img_rel = os.path.relpath(img_path, ROOT) if img_path.exists() else ""
            img_exists = img_path.exists()

            # Verdict
            v = get_verdict(tracking, script_name, sid - 1, var_letter, "image") or ""
            border_cls = f"variant-{v}" if v in ("approved", "passable", "rejected") else ("variant-new" if img_exists else "")

            if img_exists:
                img_tag = f'<img src="/{img_rel}" loading="lazy" class="shot-img">'
            else:
                img_tag = f'<div class="shot-no-img">{var_letter}</div>'

            variants_html += f'''<div class="shot-variant {border_cls}" data-variant="{var_letter}">
              <div class="shot-var-label">{var_letter}</div>
              {img_tag}
              <div class="shot-var-actions">
                <button class="vbtn vbtn-approve" data-line="{sid-1}" data-var="{var_letter}">✓</button>
                <button class="vbtn vbtn-passable" data-line="{sid-1}" data-var="{var_letter}">~</button>
                <button class="vbtn vbtn-reject" data-line="{sid-1}" data-var="{var_letter}">✗</button>
              </div>
            </div>'''

        # Per-shot audio map: {voicename: "/rel/path.wav"}
        shot_audio_map = {}
        for vname, shots_map in per_shot_voices.items():
            if sid in shots_map:
                shot_audio_map[vname] = "/" + shots_map[sid]
        shot_audio_json = json.dumps(shot_audio_map).replace('"', "&quot;") if shot_audio_map else ""

        text_escaped = text.replace('"', '&quot;').replace("'", "&#39;")
        panels_html += f"""{section_header}
        <div class="shot-panel" data-shot="{sid}" data-shot-text="{text_escaped}" data-shot-audio="{shot_audio_json}">
          <div class="shot-header">
            <span class="shot-num">#{sid}</span>
            <span class="shot-dur">{dur}s</span>
            <button class="reject-all-btn" data-shot="{sid}" title="Rejeter toutes les variantes">✗ tout</button>
          </div>
          <div class="shot-text">{text}</div>
          <div class="shot-prompt">{img_prompt[:150]}</div>
          <div class="shot-variants">{variants_html}</div>
        </div>"""

    # ── Voice selector ───────────────────────────────────────────────
    voice_html = ""
    if voice_files or per_shot_voices:
        voice_opts = ""
        # Prefer per-shot voices if available, fall back to global samples
        if per_shot_voices:
            for i, vname in enumerate(sorted(per_shot_voices.keys())):
                display = vname.replace("_", " ").title()
                # Find the global ref for fallback
                ref_candidates = [vf for vf in voice_files if vname in vf.stem]
                fallback = f"/{os.path.relpath(ref_candidates[0], ROOT)}" if ref_candidates else ""
                checked = "checked" if i == 0 else ""
                voice_opts += f'<label class="vsel-opt"><input type="radio" name="voice" value="{fallback}" data-voicename="{vname}" {checked}>{display}</label>'
        else:
            for i, vf in enumerate(voice_files):
                display = vf.stem.replace("v3_design_", "").replace("_", " ").title()
                vrel = os.path.relpath(vf, ROOT)
                checked = "checked" if i == 0 else ""
                voice_opts += f'<label class="vsel-opt"><input type="radio" name="voice" value="/{vrel}" {checked}>{display}</label>'
        voice_html = f'<div class="vsel-bar"><span class="vsel-label">Voix :</span>{voice_opts}<audio id="voicePlayer" preload="auto"></audio></div>'

    # ── Navigation sidebar ───────────────────────────────────────────
    scripts_dir = pdir / "scripts"
    nav_items = ""
    if scripts_dir.exists():
        for sf in sorted(scripts_dir.glob("*.json")):
            sn = sf.stem.replace("script_", "")
            try:
                sd = json.loads(sf.read_text(encoding="utf-8"))
                st = sd.get("title", sn)[:45]
            except Exception:
                st = sn
            active = " active" if sn == script_name else ""
            nav_items += f'<a href="/storyboard?project={project_id}&script={sn}" class="snav-item{active}">{st}</a>'

    return f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: #0d1117; color: #c9d1d9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  .top-bar {{ padding: 8px 16px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; align-items: center; gap: 16px; }}
  .top-bar a {{ color: #58a6ff; text-decoration: none; font-size: 0.85em; }}
  .top-bar h1 {{ font-size: 1.1em; color: #fff; flex: 1; }}
  .top-bar .stats {{ font-size: 0.75em; color: #6e7681; }}

  .vsel-bar {{ padding: 6px 16px; background: #0d1117; border-bottom: 1px solid #21262d; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; position: sticky; top: 0; z-index: 10; }}
  .vsel-label {{ font-size: 0.75em; font-weight: 700; color: #6e7681; }}
  .vsel-opt {{ font-size: 0.72em; color: #c9d1d9; cursor: pointer; padding: 2px 8px; border-radius: 5px; background: #21262d; }}
  .vsel-opt:has(input:checked) {{ background: #1f6feb; color: #fff; }}
  .vsel-opt input {{ display: none; }}

  .layout {{ display: flex; }}
  .sidebar {{ width: 220px; padding: 10px; background: #161b22; border-right: 1px solid #30363d; min-height: calc(100vh - 80px); overflow-y: auto; }}
  .sidebar h3 {{ font-size: 0.7em; color: #6e7681; text-transform: uppercase; margin-bottom: 6px; }}
  .snav-item {{ display: block; padding: 4px 8px; margin: 1px 0; border-radius: 4px; color: #c9d1d9; text-decoration: none; font-size: 0.75em; }}
  .snav-item:hover {{ background: #21262d; }}
  .snav-item.active {{ background: #1f6feb33; border-left: 3px solid #58a6ff; }}
  .main {{ flex: 1; padding: 12px 16px; overflow-y: auto; }}

  .shot-section-divider {{ background: #1a1a3e; color: #a78bfa; padding: 6px 14px; border-radius: 6px; font-size: 0.8em; font-weight: 700; margin: 14px 0 6px; text-transform: uppercase; letter-spacing: 0.04em; }}

  .shot-panel {{ background: #161b22; border: 1px solid #30363d; border-radius: 8px; margin-bottom: 10px; overflow: hidden; }}
  .shot-header {{ display: flex; align-items: center; gap: 10px; padding: 6px 12px; background: #21262d; }}
  .reject-all-btn {{ margin-left: auto; padding: 2px 10px; border-radius: 4px; border: 1px solid #ef4444; background: rgba(239,68,68,0.15); color: #ef4444; cursor: pointer; font-size: 0.7em; font-weight: 600; }}
  .reject-all-btn:hover {{ background: #ef4444; color: #fff; }}
  .shot-num {{ font-weight: 700; color: #58a6ff; font-size: 0.9em; }}
  .shot-dur {{ font-size: 0.7em; color: #6e7681; background: #0d1117; padding: 1px 6px; border-radius: 4px; }}
  .shot-text {{ padding: 8px 12px; font-size: 0.85em; line-height: 1.5; color: #e6edf3; border-bottom: 1px solid #21262d; }}
  .shot-prompt {{ padding: 4px 12px; font-size: 0.65em; font-family: monospace; color: #6e7681; border-bottom: 1px solid #21262d; max-height: 36px; overflow: hidden; }}

  .shot-variants {{ display: flex; gap: 4px; padding: 6px; overflow-x: auto; }}
  .shot-variant {{ flex: 0 0 auto; width: 180px; border-radius: 6px; overflow: hidden; transition: border 0.2s, box-shadow 0.2s; position: relative; border: 3px solid transparent; }}
  .shot-variant.variant-new {{ border: 4px solid #d4a017; box-shadow: 0 0 8px rgba(212,160,23,0.4); }}
  .shot-variant.variant-approved {{ border: 4px solid #22c55e; box-shadow: 0 0 10px rgba(34,197,94,0.5); }}
  .shot-variant.variant-passable {{ border: 4px solid #f59e0b; box-shadow: 0 0 8px rgba(245,158,11,0.4); opacity: 0.7; }}
  .shot-variant.variant-rejected {{ border: 4px solid #ef4444; box-shadow: 0 0 6px rgba(239,68,68,0.3); opacity: 0.35; }}
  .shot-var-label {{ position: absolute; top: 3px; left: 3px; background: rgba(0,0,0,0.7); color: #fff; font-size: 0.6em; font-weight: 700; padding: 1px 5px; border-radius: 3px; z-index: 1; }}
  .shot-img {{ width: 100%; height: auto; display: block; cursor: pointer; }}
  .shot-no-img {{ width: 100%; height: 100px; background: #21262d; display: flex; align-items: center; justify-content: center; color: #484f58; font-size: 1.2em; font-weight: 700; }}
  .shot-var-actions {{ display: flex; gap: 3px; padding: 4px; background: #0d1117; justify-content: center; }}
  .vbtn {{ width: 22px; height: 22px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.3); cursor: pointer; font-size: 11px; font-weight: bold; display: flex; align-items: center; justify-content: center; transition: transform 0.15s; }}
  .vbtn:hover {{ transform: scale(1.2); }}
  .vbtn-approve {{ background: rgba(34,197,94,0.8); color: white; }}
  .vbtn-passable {{ background: rgba(245,158,11,0.8); color: white; }}
  .vbtn-reject {{ background: rgba(239,68,68,0.8); color: white; }}

  .lightbox {{ display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.92); z-index: 100; justify-content: center; align-items: center; cursor: pointer; }}
  .lightbox img {{ max-width: 95vw; max-height: 95vh; border-radius: 8px; }}
</style>
</head><body>
<div class="top-bar">
  <a href="/">← Index</a>
  <h1>{title}</h1>
  <span class="stats">{len(shots)} plans · ~{sum(s.get('duration_est',0) for s in shots)}s · 6 variants (A-D SDXL, E-F SVG)</span>
</div>
{voice_html}
<div class="layout">
  <div class="sidebar">
    <h3>Scripts</h3>
    {nav_items}
  </div>
  <div class="main">
    {panels_html}
  </div>
</div>
<div class="lightbox" id="lightbox"><img id="lightboxImg"></div>
<script>
// Voice play/pause on image click — plays per-shot audio if available
const vp=document.getElementById('voicePlayer');
let currentShotPlaying=-1;
document.addEventListener('click',(e)=>{{
  const img=e.target.closest('.shot-img');
  if(img) {{
    e.preventDefault();
    const panel=img.closest('.shot-panel');
    const shotId=panel?parseInt(panel.dataset.shot):-1;
    // If same shot is playing, toggle pause
    if(vp && !vp.paused && !vp.ended && currentShotPlaying===shotId) {{
      vp.pause();
      return;
    }}
    // Find the right audio for this shot
    const sel=document.querySelector('input[name=voice]:checked');
    if(!sel || !vp) return;
    const voiceName=sel.dataset.voicename||'';
    // Try per-shot audio map first
    let audioUrl='';
    if(panel && panel.dataset.shotAudio) {{
      try {{
        const audioMap=JSON.parse(panel.dataset.shotAudio.replace(/&quot;/g,'"'));
        if(voiceName && audioMap[voiceName]) {{
          audioUrl=audioMap[voiceName];
        }}
      }} catch(ex) {{}}
    }}
    // Fallback to global voice sample
    if(!audioUrl) audioUrl=sel.value;
    vp.src=audioUrl;
    currentShotPlaying=shotId;
    vp.play();
  }}
}});
// Double-click = lightbox
document.addEventListener('dblclick',(e)=>{{
  const img=e.target.closest('.shot-img');
  if(img) {{ document.getElementById('lightboxImg').src=img.src; document.getElementById('lightbox').style.display='flex'; }}
}});
document.getElementById('lightbox').addEventListener('click',()=>{{ document.getElementById('lightbox').style.display='none'; }});
// Reject-all button
document.addEventListener('click',(e)=>{{
  const rejectBtn=e.target.closest('.reject-all-btn');
  if(rejectBtn) {{
    const panel=rejectBtn.closest('.shot-panel');
    if(!panel) return;
    const shotLine=parseInt(panel.dataset.shot)-1;
    panel.querySelectorAll('.shot-variant').forEach(v=>{{
      v.classList.remove('variant-approved','variant-passable','variant-new');
      v.classList.add('variant-rejected');
      const variant=v.dataset.variant;
      fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{project:'{project_id}',episode:'{script_name}',line:shotLine,variant:variant,verdict:'rejected',asset_type:'image'}})
      }});
    }});
  }}
}});
// Verdict buttons
document.addEventListener('click',(e)=>{{
  const btn=e.target.closest('.vbtn');
  if(!btn) return;
  const card=btn.closest('.shot-variant');
  if(!card) return;
  const isA=btn.classList.contains('vbtn-approve');
  const isP=btn.classList.contains('vbtn-passable');
  const verdict=isA?'approved':isP?'passable':'rejected';
  card.classList.remove('variant-approved','variant-passable','variant-rejected','variant-new');
  card.classList.add('variant-'+verdict);
  // Persist
  const line=parseInt(btn.dataset.line);
  const variant=btn.dataset.var;
  fetch('/api/verdict',{{method:'POST',headers:{{'Content-Type':'application/json'}},
    body:JSON.stringify({{project:'{project_id}',episode:'{script_name}',line:line,variant:variant,verdict:verdict,asset_type:'image'}})
  }});
}});
</script>
</body></html>"""


def generate_microlearning_html(project_id: str, script_name: str) -> str:
    """Generate micro-learning viewer page. If script has scenes, use the standard storyboard.
    Otherwise show a project overview with guide and script metadata."""
    pdir = PROJECTS_DIR / project_id
    config = json.loads((pdir / "config.json").read_text(encoding="utf-8"))
    script = find_script(project_id, script_name)
    if not script:
        return f"<h1>Script not found: {project_id}/{script_name}</h1>"

    # If script has scenes with lines, render using the standard storyboard engine
    if script.get("scenes") and any(sc.get("lines") for sc in script["scenes"]):
        return generate_storyboard_html(project_id, script_name)

    # If script has shots[], render storyboard with A-F variants per shot
    if script.get("shots"):
        return _generate_shots_storyboard(project_id, script_name, script, config, pdir)

    # Otherwise show overview page
    title = script.get("title", script_name)
    status = script.get("status", "draft")
    duration = script.get("duration_target", "?")
    thumb = script.get("thumbnail_concept", "")
    desc = script.get("description_template", "")
    hashtags = script.get("hashtags", "")
    segments = script.get("segments", [])

    # Read guide if exists
    guide_path = pdir / "GUIDE_PRODUCTION.md"
    guide_excerpt = ""
    if guide_path.exists():
        raw = guide_path.read_text(encoding="utf-8")
        # First 3000 chars as excerpt
        guide_excerpt = raw[:3000].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    # List all scripts for navigation
    scripts_dir = pdir / "scripts"
    all_scripts = []
    if scripts_dir.exists():
        for sf in sorted(scripts_dir.glob("*.json")):
            sname = sf.stem.replace("script_", "")
            try:
                sdata = json.loads(sf.read_text(encoding="utf-8"))
                stitle = sdata.get("title", sname)
                sstatus = sdata.get("status", "")
            except Exception:
                stitle, sstatus = sname, ""
            active = "active" if sname == script_name else ""
            badge_cls = "ml-status-ready" if sstatus == "ready" else "ml-status-wip" if sstatus == "wip" else "ml-status-draft"
            all_scripts.append(f'<a href="/storyboard?project={project_id}&script={sname}" class="ml-nav-item {active}"><span class="{badge_cls}">{sstatus or "draft"}</span> {stitle[:50]}</a>')
    nav_html = "\n".join(all_scripts)

    # Segments text preview
    seg_html = ""
    for si, seg in enumerate(segments):
        seg_html += f'<div class="ml-seg">§{si+1} — {seg.get("text", "")[:200]}</div>'

    status_color = "#22c55e" if status == "ready" else "#f59e0b" if status == "wip" else "#6e7681"

    return f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<title>Micro-Learning — {title}</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: #0d1117; color: #c9d1d9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  .nav {{ padding: 8px 16px; background: #161b22; display: flex; gap: 16px; align-items: center; border-bottom: 1px solid #30363d; }}
  .nav a {{ color: #58a6ff; text-decoration: none; font-size: 0.85em; }}
  .ml-layout {{ display: flex; max-width: 1400px; margin: 0 auto; }}
  .ml-sidebar {{ width: 280px; padding: 12px; background: #161b22; border-right: 1px solid #30363d; min-height: calc(100vh - 40px); overflow-y: auto; }}
  .ml-sidebar h3 {{ font-size: 0.8em; color: #8b949e; text-transform: uppercase; margin-bottom: 8px; }}
  .ml-nav-item {{ display: block; padding: 6px 10px; margin: 2px 0; border-radius: 6px; color: #c9d1d9; text-decoration: none; font-size: 0.8em; }}
  .ml-nav-item:hover {{ background: #21262d; }}
  .ml-nav-item.active {{ background: #1f6feb33; border-left: 3px solid #58a6ff; }}
  .ml-status-draft {{ font-size: 0.65em; padding: 1px 5px; border-radius: 4px; background: #30363d; color: #8b949e; margin-right: 6px; }}
  .ml-status-wip {{ font-size: 0.65em; padding: 1px 5px; border-radius: 4px; background: #f59e0b33; color: #f59e0b; margin-right: 6px; }}
  .ml-status-ready {{ font-size: 0.65em; padding: 1px 5px; border-radius: 4px; background: #22c55e33; color: #22c55e; margin-right: 6px; }}
  .ml-main {{ flex: 1; padding: 20px; overflow-y: auto; }}
  .ml-header {{ margin-bottom: 20px; }}
  .ml-title {{ font-size: 1.6em; font-weight: 700; color: #fff; }}
  .ml-meta {{ display: flex; gap: 16px; margin-top: 8px; font-size: 0.8em; color: #8b949e; }}
  .ml-meta span {{ padding: 2px 8px; border-radius: 4px; background: #21262d; }}
  .ml-section {{ margin: 16px 0; padding: 14px; background: #161b22; border-radius: 8px; border: 1px solid #30363d; }}
  .ml-section-title {{ font-size: 0.85em; font-weight: 700; color: #8b949e; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 10px; border-bottom: 1px solid #21262d; padding-bottom: 6px; }}
  .ml-thumb {{ font-size: 0.85em; color: #f59e0b; line-height: 1.5; }}
  .ml-desc {{ font-size: 0.8em; color: #c9d1d9; white-space: pre-line; line-height: 1.6; max-height: 300px; overflow-y: auto; }}
  .ml-tags {{ font-size: 0.75em; color: #58a6ff; margin-top: 8px; }}
  .ml-seg {{ padding: 6px 10px; margin: 4px 0; background: #0d1117; border-radius: 4px; font-size: 0.8em; border-left: 3px solid #58a6ff; }}
  .ml-guide {{ font-family: monospace; font-size: 0.72em; color: #8b949e; white-space: pre-wrap; line-height: 1.5; max-height: 500px; overflow-y: auto; }}
</style>
</head><body>
<div class="nav">
  <a href="/">← Index</a>
  <a href="/storyboard?project={project_id}&script={script_name}" style="font-weight:bold; color:#fff">Micro-Learning</a>
  <a href="/status">Status</a>
</div>
<div class="ml-layout">
  <div class="ml-sidebar">
    <h3>Épisodes</h3>
    {nav_html}
  </div>
  <div class="ml-main">
    <div class="ml-header">
      <div class="ml-title">{title}</div>
      <div class="ml-meta">
        <span style="color:{status_color}">{status}</span>
        <span>Durée: {duration}</span>
        <span>Script: {script_name}</span>
      </div>
    </div>

    {'<div class="ml-section"><div class="ml-section-title">Concept Thumbnail</div><div class="ml-thumb">' + thumb + '</div></div>' if thumb else ''}

    {'<div class="ml-section"><div class="ml-section-title">Description YouTube</div><div class="ml-desc">' + desc.replace(chr(10), "<br>") + '</div><div class="ml-tags">' + hashtags + '</div></div>' if desc else ''}

    {'<div class="ml-section"><div class="ml-section-title">Segments (' + str(len(segments)) + ')</div>' + seg_html + '</div>' if seg_html else ''}

    {'<div class="ml-section"><div class="ml-section-title">Guide de Production (extrait)</div><div class="ml-guide">' + guide_excerpt + '</div></div>' if guide_excerpt else ''}
  </div>
</div>
</body></html>"""


def generate_ab_test_html(project_id: str, folder: str) -> str:
    """Generate A/B test page: each tab = 1 complete video proposal.
    Shows all scenes in order with narration text, image prompt, and matched image.
    Voice selector plays audio on image click (no new tab)."""
    pdir = PROJECTS_DIR / project_id
    test_dir = pdir / folder

    if not test_dir.exists():
        return f"<h1>Folder not found: {project_id}/{folder}</h1>"

    from collections import OrderedDict
    from datetime import datetime as _dt
    from urllib.parse import parse_qs, urlparse

    # ── Load script to get scene narration + image prompts ───────────
    # Try to find the script from folder name (e.g., segments/v02_dopamine/ab_test_v2 → v02_dopamine)
    folder_parts = folder.strip("/").split("/")
    script_name = ""
    for part in folder_parts:
        if part.startswith("v0") or part.startswith("s0"):
            script_name = part
            break
    script = find_script(project_id, script_name) if script_name else {}
    scenes_data = []
    if script.get("shots"):
        # New format: flat array of shots with per-shot image_prompt
        for shot in script["shots"]:
            scenes_data.append({
                "text": shot.get("text", ""),
                "speaker": shot.get("section", ""),
                "image_prompt": shot.get("image_prompt", ""),
                "scene_id": shot.get("id", 0),
                "scene_desc": shot.get("section", ""),
            })
    elif script.get("scenes"):
        for sc in script["scenes"]:
            for ln in sc.get("lines", []):
                scenes_data.append({
                    "text": ln.get("text", ""),
                    "speaker": ln.get("speaker", ""),
                    "image_prompt": sc.get("image_prompt", ""),
                    "scene_id": sc.get("scene_id", 0),
                    "scene_desc": sc.get("description", ""),
                })

    # ── Discover images, group by concept_lora_seed ──────────────────
    images = sorted(test_dir.glob("*.png"))
    # Parse: {concept}_{lora}_s{seed}.png
    concepts = OrderedDict()  # concept → {lora → [images]}
    loras_seen = OrderedDict()
    for img in images:
        name = img.stem
        # Parse seed
        parts = name.rsplit("_s", 1)
        if len(parts) == 2 and parts[1].isdigit():
            base = parts[0]
            seed = parts[1]
        else:
            base = name
            seed = "0"
        # Parse lora from base: concept_lora
        for lora_key in ["doodle", "sketch", "raw", "svg"]:
            if base.endswith(f"_{lora_key}"):
                concept = base[: -len(f"_{lora_key}")]
                lora = lora_key
                break
        else:
            # SVG scenes or unknown
            concept = base
            lora = "svg" if base.startswith("svg_") else "other"
            if lora == "svg":
                concept = base[4:]  # strip "svg_"
        if concept not in concepts:
            concepts[concept] = OrderedDict()
        if lora not in concepts[concept]:
            concepts[concept][lora] = []
        loras_seen[lora] = True
        concepts[concept][lora].append({
            "rel": os.path.relpath(img, ROOT),
            "seed": seed,
            "name": img.name,
        })

    lora_list = list(loras_seen.keys())

    # ── Discover voice samples ───────────────────────────────────────
    voice_dir = pdir / "segments" / "voice_samples"
    voice_files = sorted(voice_dir.glob("*.wav")) if voice_dir.exists() else []
    voice_rels = [(vf.stem.replace("voice_", "").replace("_", " ").title(),
                   os.path.relpath(vf, ROOT)) for vf in voice_files]

    # ── Build proposal tabs ──────────────────────────────────────────
    # Each tab = 1 lora + 1 seed = complete video storyboard
    proposals = []
    for lora in lora_list:
        # Collect all seeds available for this lora
        all_seeds = set()
        for concept, lora_imgs in concepts.items():
            for img in lora_imgs.get(lora, []):
                all_seeds.add(img["seed"])
        for seed in sorted(all_seeds):
            label = f"{lora.upper()} s{seed}" if seed != "0" else lora.upper()
            proposals.append({"lora": lora, "seed": seed, "label": label})

    # Build tab buttons
    tabs_html = ""
    for pi, prop in enumerate(proposals):
        active = "active" if pi == 0 else ""
        tabs_html += f'<button class="prop-tab {active}" data-tab="{pi}">{prop["label"]}</button>'

    # Build tab content (one per proposal)
    panels_html = ""
    concept_list = list(concepts.keys())
    for pi, prop in enumerate(proposals):
        display = "block" if pi == 0 else "none"
        scenes_html = ""
        for ci, concept in enumerate(concept_list):
            # Find image for this concept + lora + seed
            imgs = concepts[concept].get(prop["lora"], [])
            matched = [im for im in imgs if im["seed"] == prop["seed"]]
            if not matched and imgs:
                matched = [imgs[0]]  # fallback to first available seed
            img_tag = f'<img src="/{matched[0]["rel"]}" class="prop-img" loading="lazy">' if matched else '<div class="prop-no-img">pas d\'image</div>'

            # Scene text from script
            narration = ""
            img_prompt = ""
            scene_desc = ""
            if ci < len(scenes_data):
                narration = scenes_data[ci]["text"]
                img_prompt = scenes_data[ci]["image_prompt"]
                scene_desc = scenes_data[ci]["scene_desc"]

            scenes_html += f'''<div class="prop-scene" data-scene="{ci}">
              <div class="prop-scene-header">Scene {ci+1}{(' — ' + scene_desc[:60]) if scene_desc else ''}</div>
              <div class="prop-scene-body">
                <div class="prop-scene-visual">{img_tag}</div>
                <div class="prop-scene-info">
                  <div class="prop-narration">
                    <div class="prop-info-label">NARRATION</div>
                    <div class="prop-info-text">{narration[:300] if narration else '<em>pas de texte</em>'}</div>
                  </div>
                  <div class="prop-prompt">
                    <div class="prop-info-label">PROMPT IMAGE</div>
                    <div class="prop-info-text prompt-text">{img_prompt[:200] if img_prompt else (matched[0]["name"] if matched else '')}</div>
                  </div>
                </div>
              </div>
            </div>'''

        panels_html += f'<div class="prop-panel" data-panel="{pi}" style="display:{display}">{scenes_html}</div>'

    return f"""<!DOCTYPE html>
<html><head>
<meta charset="utf-8">
<title>A/B Test — Propositions complètes</title>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: #0d1117; color: #c9d1d9; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; }}
  .top-bar {{ padding: 8px 16px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; align-items: center; gap: 16px; }}
  .top-bar a {{ color: #58a6ff; text-decoration: none; font-size: 0.85em; }}
  .top-bar h1 {{ font-size: 1.1em; color: #fff; flex: 1; }}

  .voice-bar {{ padding: 8px 16px; background: #0d1117; border-bottom: 1px solid #21262d; display: flex; align-items: center; gap: 12px; flex-wrap: wrap; position: sticky; top: 0; z-index: 10; }}
  .voice-label {{ font-size: 0.8em; font-weight: 700; color: #6e7681; }}
  .voice-opt {{ font-size: 0.78em; color: #c9d1d9; cursor: pointer; padding: 3px 10px; border-radius: 6px; background: #21262d; }}
  .voice-opt:has(input:checked) {{ background: #1f6feb; color: #fff; }}
  .voice-opt input {{ display: none; }}

  .tabs-bar {{ padding: 8px 16px; background: #161b22; border-bottom: 1px solid #30363d; display: flex; gap: 4px; overflow-x: auto; }}
  .prop-tab {{ padding: 6px 14px; border: 1px solid #30363d; border-radius: 6px; background: #21262d; color: #8b949e; cursor: pointer; font-size: 0.8em; font-weight: 600; white-space: nowrap; }}
  .prop-tab:hover {{ background: #30363d; color: #fff; }}
  .prop-tab.active {{ background: #1f6feb; color: #fff; border-color: #1f6feb; }}

  .prop-panel {{ padding: 16px; max-width: 1200px; margin: 0 auto; }}
  .prop-scene {{ margin-bottom: 16px; background: #161b22; border-radius: 10px; border: 1px solid #30363d; overflow: hidden; }}
  .prop-scene-header {{ padding: 8px 14px; font-size: 0.8em; font-weight: 700; color: #8b949e; background: #21262d; text-transform: uppercase; letter-spacing: 0.03em; }}
  .prop-scene-body {{ display: flex; gap: 16px; padding: 12px; align-items: flex-start; }}
  .prop-scene-visual {{ flex: 0 0 380px; }}
  .prop-img {{ width: 380px; height: auto; border-radius: 6px; cursor: pointer; transition: transform 0.15s; }}
  .prop-img:hover {{ transform: scale(1.02); }}
  .prop-no-img {{ width: 380px; height: 250px; background: #21262d; border-radius: 6px; display: flex; align-items: center; justify-content: center; color: #484f58; }}
  .prop-scene-info {{ flex: 1; display: flex; flex-direction: column; gap: 10px; }}
  .prop-info-label {{ font-size: 0.65em; font-weight: 700; color: #6e7681; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 2px; }}
  .prop-info-text {{ font-size: 0.85em; line-height: 1.5; color: #c9d1d9; }}
  .prompt-text {{ font-family: monospace; font-size: 0.72em; color: #8b949e; max-height: 60px; overflow-y: auto; }}

  /* Lightbox overlay */
  .lightbox {{ display: none; position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.9); z-index: 100; justify-content: center; align-items: center; cursor: pointer; }}
  .lightbox img {{ max-width: 95vw; max-height: 95vh; border-radius: 8px; }}
</style>
</head><body>
<div class="top-bar">
  <a href="/">← Index</a>
  <h1>Propositions V02 — Dopamine</h1>
  <span style="font-size:0.75em;color:#6e7681">{len(proposals)} propositions · {len(concept_list)} scènes · cliquer image = voix</span>
</div>

<div class="voice-bar">
  <span class="voice-label">Voix :</span>
  {''.join(f'<label class="voice-opt"><input type="radio" name="voice" value="/{vrel}" {"checked" if i==0 else ""}> {vname}</label>' for i,(vname,vrel) in enumerate(voice_rels))}
  <audio id="voicePlayer" preload="auto"></audio>
</div>

<div class="tabs-bar">{tabs_html}</div>
{panels_html}

<div class="lightbox" id="lightbox"><img id="lightboxImg"></div>

<script>
// Tab switching
document.querySelectorAll('.prop-tab').forEach(tab=>{{
  tab.addEventListener('click',()=>{{
    document.querySelectorAll('.prop-tab').forEach(t=>t.classList.remove('active'));
    tab.classList.add('active');
    document.querySelectorAll('.prop-panel').forEach(p=>p.style.display='none');
    const panel=document.querySelector('.prop-panel[data-panel="'+tab.dataset.tab+'"]');
    if(panel) panel.style.display='block';
  }});
}});

// Click image = play voice (NO new tab), double-click = lightbox
const voicePlayer=document.getElementById('voicePlayer');
const lightbox=document.getElementById('lightbox');
const lightboxImg=document.getElementById('lightboxImg');
document.addEventListener('click',(e)=>{{
  const img=e.target.closest('.prop-img');
  if(img) {{
    e.preventDefault();
    if(voicePlayer && !voicePlayer.paused && !voicePlayer.ended) {{
      voicePlayer.pause();
    }} else {{
      const sel=document.querySelector('input[name=voice]:checked');
      if(sel && voicePlayer) {{
        if(voicePlayer.src !== location.origin+'/'+sel.value.replace(/^\\//, '')) {{
          voicePlayer.src=sel.value;
        }}
        voicePlayer.play();
      }}
    }}
  }}
}});
document.addEventListener('dblclick',(e)=>{{
  const img=e.target.closest('.prop-img');
  if(img) {{
    lightboxImg.src=img.src;
    lightbox.style.display='flex';
  }}
}});
lightbox.addEventListener('click',()=>{{ lightbox.style.display='none'; }});

// Keyboard: left/right to switch tabs
document.addEventListener('keydown',(e)=>{{
  if(e.key==='ArrowRight'||e.key==='ArrowLeft') {{
    const tabs=[...document.querySelectorAll('.prop-tab')];
    const active=tabs.findIndex(t=>t.classList.contains('active'));
    const next=e.key==='ArrowRight'?Math.min(active+1,tabs.length-1):Math.max(active-1,0);
    tabs[next].click();
  }}
}});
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
                # Route to LinkedIn viewer if project_type is "linkedin"
                pdir = PROJECTS_DIR / project
                config = json.loads((pdir / "config.json").read_text(encoding="utf-8")) if (pdir / "config.json").exists() else {}
                if config.get("project_type") == "linkedin":
                    html = generate_linkedin_html(project, script)
                elif config.get("project_type") == "microlearning":
                    html = generate_microlearning_html(project, script)
                else:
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

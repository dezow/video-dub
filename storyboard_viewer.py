#!/usr/bin/env python3
"""
storyboard_viewer.py — Prévisualisation BD / storyboard dans le navigateur.

Deux modes :
  - Squelette : affiche les prompts (image, LTX, TTS) — valider AVANT de générer
  - Preview : affiche les images + audio générés — valider APRÈS génération

Usage :
  python storyboard_viewer.py --project fraise_vs_avocat --episode s01e01
  # Ouvre http://localhost:8765
"""
import argparse
import json
import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
PROJECTS_DIR = ROOT / "projects"

LTX_LIPSYNC_SUFFIX = (
    " The character's mouth opens and closes as they talk, visible lip movements "
    "synchronized with speech. Animated facial expressions. "
    "Expressive body language, gestures with hands, slight head turns, "
    "leans forward when making a point, shoulders move naturally. "
    "Static camera, very slow subtle zoom in. No lateral movement."
)


def generate_html(project_id: str, episode_id: str) -> str:
    """Generate the storyboard HTML page with skeleton + preview modes."""
    project_dir = PROJECTS_DIR / project_id
    config = json.loads((project_dir / "config.json").read_text(encoding="utf-8"))
    script = json.loads((project_dir / f"script_{episode_id}.json").read_text(encoding="utf-8"))
    segments_dir = project_dir / "segments" / episode_id

    speakers = config["speakers"]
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

    # Assign colors to speakers
    colors = ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a78bfa", "#f97316", "#06b6d4"]
    speaker_colors = {}
    for i, sid in enumerate(speakers):
        speaker_colors[sid] = colors[i % len(colors)]

    # Calculate durations from existing WAV files
    total_duration = 0
    durations = {}
    for i, line in enumerate(lines):
        sid = line["speaker"]
        audio_path = segments_dir / f"{i:03d}_{sid}.wav"
        if audio_path.exists():
            try:
                info = sf.info(str(audio_path))
                durations[i] = round(info.duration, 1)
                total_duration += info.duration
            except Exception:
                durations[i] = 0
        else:
            durations[i] = 0

    est_duration = sum(len(l["text"]) for l in lines) / 15 if total_duration == 0 else total_duration

    # Build panels for both modes
    panels_html = ""
    for i, line in enumerate(lines):
        sid = line["speaker"]
        sp = speakers[sid]
        color = speaker_colors[sid]

        # Scene info (if scene-based script)
        scene = line.get("_scene")
        scene_id = scene["scene_id"] if scene else 0
        scene_desc = scene["description"] if scene else ""

        # Image info — prefer scene image, fallback to speaker image
        if scene:
            img_path = segments_dir / f"scene_{scene_id:02d}.png"
            img_prompt = scene.get("image_prompt", "N/A")
            img_seed = scene.get("image_seed", "?")
        else:
            img_path = segments_dir / f"speaker_{sid}.png"
            img_prompt = sp.get("image_prompt", config.get("image_prompt", "N/A"))
            img_seed = sp.get("image_seed", config.get("image_seed", "?"))
        img_exists = img_path.exists()
        img_rel = os.path.relpath(img_path, ROOT) if img_exists else ""

        # Audio info
        audio_path = segments_dir / f"{i:03d}_{sid}.wav"
        audio_exists = audio_path.exists()
        audio_rel = os.path.relpath(audio_path, ROOT) if audio_exists else ""
        dur = durations.get(i, 0)

        # Video info
        video_path = segments_dir / f"{i:03d}_{sid}.mp4"
        has_video = video_path.exists()

        # Voice ref info
        voice_ref = segments_dir / f"voice_ref_{sid}.wav"
        has_voice_ref = voice_ref.exists()

        # TTS info
        tts_instruct = sp.get("instruct", "N/A")
        tts_seed = sp.get("seed", "?")
        tts_backend = sp.get("backend", "qwen3")

        # LTX prompt — prefer scene-specific, fallback to generated
        if scene and scene.get("ltx_prompt"):
            ltx_prompt_full = scene["ltx_prompt"]
        else:
            ltx_prompt_full = (
                f"{sp['name']} speaks directly to camera in this scene. "
                f"{ltx_prompt_base} "
                f"{LTX_LIPSYNC_SUFFIX}"
            )

        # Status icons
        status_icons = []
        if has_voice_ref:
            status_icons.append('<span class="badge badge-ok" title="Voice ref">Voice</span>')
        else:
            status_icons.append('<span class="badge badge-missing" title="No voice ref">Voice</span>')
        if audio_exists:
            status_icons.append(f'<span class="badge badge-ok" title="{dur}s">Audio {dur}s</span>')
        else:
            status_icons.append('<span class="badge badge-missing">Audio</span>')
        if img_exists:
            status_icons.append('<span class="badge badge-ok">Image</span>')
        else:
            status_icons.append('<span class="badge badge-missing">Image</span>')
        if has_video:
            status_icons.append('<span class="badge badge-ok">Video</span>')
        else:
            status_icons.append('<span class="badge badge-missing">Video</span>')

        panels_html += f"""
        <div class="panel" style="border-color: {color}" data-audio="{audio_rel}">
          <div class="panel-header" style="background: {color}20">
            <span class="speaker-name" style="color: {color}">{sp['name']}</span>
            <span class="panel-num">#{i+1}/{len(lines)}</span>
          </div>

          <!-- SKELETON MODE -->
          <div class="mode-skeleton">
            {'<div class="scene-header">Scene ' + str(scene_id) + ' — ' + scene_desc + '</div>' if scene_desc else ''}
            <div class="prompt-section">
              <div class="prompt-label">Texte</div>
              <div class="prompt-value dialogue">« {line['text']} »</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">Image Prompt (Flux 2) — seed {img_seed}</div>
              <div class="prompt-value prompt-text">{img_prompt}</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">LTX Prompt (vidéo)</div>
              <div class="prompt-value prompt-text">{ltx_prompt_full}</div>
            </div>
            <div class="prompt-section">
              <div class="prompt-label">TTS ({tts_backend}) — seed {tts_seed}</div>
              <div class="prompt-value prompt-text">{tts_instruct}</div>
            </div>
          </div>

          <!-- PREVIEW MODE -->
          <div class="mode-preview" style="display:none">
            <div class="panel-image">
              {'<img src="/' + img_rel + '" alt="' + sp['name'] + '">' if img_exists else '<div class="no-image">Image pas encore générée</div>'}
            </div>
            <div class="panel-text">
              <p>« {line['text']} »</p>
            </div>
          </div>

          <div class="panel-footer">
            {''.join(status_icons)}
          </div>
        </div>
        """

    # Speaker summary for legend
    speakers_summary = ""
    for sid, sp in speakers.items():
        color = speaker_colors[sid]
        speakers_summary += f"""
        <div class="speaker-card" style="border-color: {color}">
          <div class="speaker-name-big" style="color: {color}">{sp['name']}</div>
          <div class="speaker-detail"><b>Voix :</b> {sp.get('instruct', 'N/A')[:80]}...</div>
          <div class="speaker-detail"><b>Image :</b> {sp.get('image_prompt', 'N/A')[:80]}...</div>
        </div>
        """

    html = f"""<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <title>Storyboard — {config['title']} — {script.get('title', episode_id)}</title>
  <style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
      font-family: 'Segoe UI', system-ui, sans-serif;
      background: #1a1a2e;
      color: #e0e0e0;
      padding: 20px;
    }}
    .header {{
      text-align: center;
      padding: 20px;
      margin-bottom: 20px;
    }}
    .header h1 {{ font-size: 2em; color: #fff; margin-bottom: 5px; }}
    .header h2 {{ font-size: 1.3em; color: #888; font-weight: normal; }}
    .header .stats {{ margin-top: 10px; color: #666; font-size: 0.9em; }}

    .mode-toggle {{
      display: flex;
      justify-content: center;
      gap: 0;
      margin-bottom: 20px;
    }}
    .mode-btn {{
      padding: 10px 30px;
      border: 2px solid #6366f1;
      background: transparent;
      color: #6366f1;
      cursor: pointer;
      font-size: 1em;
      font-weight: 600;
      transition: all 0.2s;
    }}
    .mode-btn:first-child {{ border-radius: 8px 0 0 8px; }}
    .mode-btn:last-child {{ border-radius: 0 8px 8px 0; }}
    .mode-btn.active {{
      background: #6366f1;
      color: #fff;
    }}

    .speakers-row {{
      display: flex;
      gap: 15px;
      max-width: 1200px;
      margin: 0 auto 20px;
      flex-wrap: wrap;
      justify-content: center;
    }}
    .speaker-card {{
      background: #16213e;
      border: 2px solid #333;
      border-radius: 10px;
      padding: 12px 16px;
      flex: 1;
      min-width: 250px;
      max-width: 500px;
    }}
    .speaker-name-big {{ font-size: 1.1em; font-weight: bold; margin-bottom: 6px; }}
    .speaker-detail {{ font-size: 0.78em; color: #999; margin-top: 4px; line-height: 1.3; }}

    .grid {{
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 15px;
      max-width: 1200px;
      margin: 0 auto;
    }}

    .panel {{
      background: #16213e;
      border: 3px solid #333;
      border-radius: 12px;
      overflow: hidden;
      cursor: pointer;
      transition: transform 0.15s, box-shadow 0.15s;
    }}
    .panel:hover {{
      transform: scale(1.01);
      box-shadow: 0 4px 20px rgba(0,0,0,0.5);
    }}
    .panel.playing {{
      box-shadow: 0 0 20px rgba(255,255,255,0.3);
    }}
    .panel-header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 8px 12px;
    }}
    .speaker-name {{ font-weight: bold; font-size: 0.95em; }}
    .panel-num {{ color: #555; font-size: 0.8em; }}

    /* Skeleton mode */
    .scene-header {{
      background: #2a1a4e;
      color: #c4b5fd;
      padding: 6px 12px;
      font-size: 0.78em;
      font-weight: 600;
      border-bottom: 1px solid #4c1d95;
    }}
    .prompt-section {{
      padding: 6px 12px;
      border-bottom: 1px solid #1a1a2e;
    }}
    .prompt-label {{
      font-size: 0.7em;
      color: #666;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 3px;
    }}
    .prompt-value {{
      font-size: 0.82em;
      line-height: 1.4;
    }}
    .prompt-value.dialogue {{
      font-size: 1em;
      font-style: italic;
      color: #fff;
      padding: 4px 0;
    }}
    .prompt-value.prompt-text {{
      color: #8b8fa3;
      font-family: 'Menlo', 'Consolas', monospace;
      font-size: 0.72em;
      max-height: 80px;
      overflow-y: auto;
    }}

    /* Preview mode */
    .panel-image {{
      width: 100%;
      aspect-ratio: 9/16;
      overflow: hidden;
      background: #0a0a1a;
    }}
    .panel-image img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
    }}
    .no-image {{
      display: flex;
      align-items: center;
      justify-content: center;
      height: 100%;
      color: #444;
      font-size: 0.9em;
    }}
    .panel-text {{
      padding: 10px 12px;
      font-size: 0.9em;
      line-height: 1.4;
    }}
    .panel-text p {{ font-style: italic; }}

    .panel-footer {{
      display: flex;
      gap: 4px;
      padding: 6px 10px;
      flex-wrap: wrap;
      border-top: 1px solid #1a1a2e;
    }}
    .badge {{
      font-size: 0.65em;
      padding: 2px 8px;
      border-radius: 10px;
      font-weight: 600;
    }}
    .badge-ok {{ background: #065f46; color: #34d399; }}
    .badge-missing {{ background: #7f1d1d; color: #fca5a5; }}

    .now-playing {{
      position: fixed;
      bottom: 20px;
      right: 20px;
      background: #16213e;
      border: 2px solid #4ecdc4;
      border-radius: 10px;
      padding: 12px 20px;
      font-size: 0.9em;
      display: none;
      z-index: 100;
    }}

    .config-section {{
      max-width: 1200px;
      margin: 0 auto 20px;
      background: #16213e;
      border-radius: 10px;
      padding: 16px;
    }}
    .config-section h3 {{
      font-size: 0.9em;
      color: #6366f1;
      margin-bottom: 8px;
    }}
    .config-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
      gap: 8px;
    }}
    .config-item {{
      font-size: 0.78em;
      color: #999;
    }}
    .config-item b {{ color: #ccc; }}

    @media (max-width: 800px) {{
      .grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="header">
    <h1>{config['title']}</h1>
    <h2>{script.get('title', episode_id)}</h2>
    <div class="stats">
      {len(lines)} répliques · {len(speakers)} personnages ·
      {'~' + str(round(est_duration)) + 's' if total_duration > 0 else '~' + str(round(est_duration)) + 's estimé'}
      · Mode: {config.get('dialogue_mode', 'close-up')} · {config.get('image_width', 720)}x{config.get('image_height', 1280)}
    </div>
  </div>

  <div class="mode-toggle">
    <button class="mode-btn active" onclick="setMode('skeleton')">Squelette (prompts)</button>
    <button class="mode-btn" onclick="setMode('preview')">Preview (images)</button>
  </div>

  <div class="speakers-row">
    {speakers_summary}
  </div>

  <div class="config-section mode-skeleton-only">
    <h3>Configuration globale</h3>
    <div class="config-grid">
      <div class="config-item"><b>Style :</b> {config.get('style', 'N/A')}</div>
      <div class="config-item"><b>Format :</b> {config.get('image_width', 720)}x{config.get('image_height', 1280)}</div>
      <div class="config-item"><b>Mode dialogue :</b> {config.get('dialogue_mode', 'close-up')}</div>
      <div class="config-item"><b>LTX base :</b> {ltx_prompt_base[:60]}...</div>
      <div class="config-item"><b>FPS :</b> 30 (workflow default)</div>
      <div class="config-item"><b>TTS pipeline :</b> Qwen3 ref → XTTS2 clone</div>
    </div>
  </div>

  <div class="grid">
    {panels_html}
  </div>

  <div class="now-playing" id="nowPlaying">
    <span id="nowPlayingText"></span>
  </div>

  <script>
    let currentMode = 'skeleton';
    let currentAudio = null;

    function setMode(mode) {{
      currentMode = mode;
      document.querySelectorAll('.mode-btn').forEach((btn, i) => {{
        btn.classList.toggle('active', (i === 0 && mode === 'skeleton') || (i === 1 && mode === 'preview'));
      }});
      document.querySelectorAll('.mode-skeleton').forEach(el => {{
        el.style.display = mode === 'skeleton' ? 'block' : 'none';
      }});
      document.querySelectorAll('.mode-preview').forEach(el => {{
        el.style.display = mode === 'preview' ? 'block' : 'none';
      }});
      document.querySelectorAll('.mode-skeleton-only').forEach(el => {{
        el.style.display = mode === 'skeleton' ? 'block' : 'none';
      }});
    }}

    // Click to play audio
    document.querySelectorAll('.panel').forEach(panel => {{
      panel.addEventListener('click', () => {{
        const src = panel.dataset.audio;
        if (!src) return;
        if (currentAudio) {{
          currentAudio.pause();
          document.querySelectorAll('.panel').forEach(p => p.classList.remove('playing'));
        }}
        currentAudio = new Audio('/' + src);
        currentAudio.play();
        panel.classList.add('playing');
        const np = document.getElementById('nowPlaying');
        np.style.display = 'block';
        document.getElementById('nowPlayingText').textContent = src.split('/').pop();
        currentAudio.onended = () => {{
          np.style.display = 'none';
          document.querySelectorAll('.panel').forEach(p => p.classList.remove('playing'));
        }};
      }});
    }});

    // Play all sequentially
    let playQueue = [];
    let playIndex = 0;

    function playAll() {{
      playQueue = Array.from(document.querySelectorAll('.panel')).filter(p => p.dataset.audio);
      playIndex = 0;
      playNext();
    }}

    function playNext() {{
      if (playIndex >= playQueue.length) return;
      const panel = playQueue[playIndex];
      panel.click();
      if (currentAudio) {{
        currentAudio.onended = () => {{
          document.querySelectorAll('.panel').forEach(p => p.classList.remove('playing'));
          playIndex++;
          playNext();
        }};
      }}
    }}
  </script>
</body>
</html>"""
    return html


class StoryboardHandler(SimpleHTTPRequestHandler):
    """HTTP handler that serves the storyboard + project files."""

    project_id = ""
    episode_id = ""

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            html = generate_html(self.project_id, self.episode_id)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(html.encode("utf-8"))
        else:
            self.directory = str(ROOT)
            super().do_GET()

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Storyboard viewer")
    parser.add_argument("--project", required=True)
    parser.add_argument("--episode", default="s01e01")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    StoryboardHandler.project_id = args.project
    StoryboardHandler.episode_id = args.episode

    server = HTTPServer(("127.0.0.1", args.port), StoryboardHandler)
    print(f"Storyboard: http://localhost:{args.port}")
    print(f"Project: {args.project} / {args.episode}")
    print("Ctrl+C to stop")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped")
        server.server_close()


if __name__ == "__main__":
    main()

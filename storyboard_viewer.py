#!/usr/bin/env python3
"""
storyboard_viewer.py — Prévisualisation BD / storyboard dans le navigateur.

Affiche les images + audio de chaque segment d'un épisode sous forme de BD.
Permet de review avant de lancer la génération vidéo LTX (coûteuse en GPU).

Usage :
  python storyboard_viewer.py --project fraise_vs_avocat --episode s01e01
  # Ouvre http://localhost:8765

Features :
  - Affiche 2 pages côte à côte (comme une BD)
  - Chaque case = image du personnage + texte de la réplique
  - Clic sur la case = joue l'audio TTS
  - Couleur de bordure par personnage
  - Navigation épisode
"""
import argparse
import json
import os
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECTS_DIR = ROOT / "projects"


def generate_html(project_id: str, episode_id: str) -> str:
    """Generate the storyboard HTML page."""
    project_dir = PROJECTS_DIR / project_id
    config = json.loads((project_dir / "config.json").read_text(encoding="utf-8"))
    script = json.loads((project_dir / f"script_{episode_id}.json").read_text(encoding="utf-8"))
    segments_dir = project_dir / "segments" / episode_id

    speakers = config["speakers"]
    lines = script["lines"]

    # Assign colors to speakers
    colors = ["#ff6b6b", "#4ecdc4", "#ffe66d", "#a78bfa", "#f97316", "#06b6d4"]
    speaker_colors = {}
    for i, sid in enumerate(speakers):
        speaker_colors[sid] = colors[i % len(colors)]

    # Build panels
    panels_html = ""
    for i, line in enumerate(lines):
        sid = line["speaker"]
        sp = speakers[sid]
        color = speaker_colors[sid]

        # Find image
        img_path = segments_dir / f"speaker_{sid}.png"
        if not img_path.exists():
            img_path = project_dir / "scene.png"
        img_rel = os.path.relpath(img_path, ROOT) if img_path.exists() else ""

        # Find audio
        audio_path = segments_dir / f"{i:03d}_{sid}.wav"
        audio_rel = os.path.relpath(audio_path, ROOT) if audio_path.exists() else ""

        # Find video (if already generated)
        video_path = segments_dir / f"{i:03d}_{sid}.mp4"
        has_video = video_path.exists()

        panels_html += f"""
        <div class="panel" style="border-color: {color}" onclick="playAudio('{audio_rel}')">
          <div class="panel-header" style="background: {color}20">
            <span class="speaker-name" style="color: {color}">{sp['name']}</span>
            <span class="panel-num">#{i+1}</span>
            {'<span class="video-badge">🎬</span>' if has_video else '<span class="no-video">📷</span>'}
          </div>
          <div class="panel-image">
            {'<img src="/' + img_rel + '" alt="' + sp['name'] + '">' if img_rel else '<div class="no-image">No image</div>'}
          </div>
          <div class="panel-text">
            <p>« {line['text']} »</p>
          </div>
          {'<audio id="audio-' + str(i) + '" src="/' + audio_rel + '"></audio>' if audio_rel else ''}
        </div>
        """

    # Estimate durations
    total_chars = sum(len(l["text"]) for l in lines)
    est_duration = total_chars / 15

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
      margin-bottom: 30px;
    }}
    .header h1 {{
      font-size: 2em;
      color: #fff;
      margin-bottom: 5px;
    }}
    .header h2 {{
      font-size: 1.3em;
      color: #888;
      font-weight: normal;
    }}
    .header .stats {{
      margin-top: 10px;
      color: #666;
      font-size: 0.9em;
    }}
    .legend {{
      display: flex;
      justify-content: center;
      gap: 20px;
      margin-bottom: 20px;
      flex-wrap: wrap;
    }}
    .legend-item {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 0.9em;
    }}
    .legend-dot {{
      width: 12px;
      height: 12px;
      border-radius: 50%;
    }}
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
      transform: scale(1.02);
      box-shadow: 0 4px 20px rgba(0,0,0,0.5);
    }}
    .panel:active {{
      transform: scale(0.98);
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
    .speaker-name {{
      font-weight: bold;
      font-size: 0.95em;
    }}
    .panel-num {{
      color: #555;
      font-size: 0.8em;
    }}
    .video-badge {{ font-size: 0.8em; }}
    .no-video {{ font-size: 0.8em; opacity: 0.5; }}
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
    }}
    .panel-text {{
      padding: 10px 12px;
      font-size: 0.9em;
      line-height: 1.4;
      min-height: 60px;
    }}
    .panel-text p {{
      font-style: italic;
    }}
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
    @media (max-width: 800px) {{
      .grid {{ grid-template-columns: 1fr; }}
    }}
  </style>
</head>
<body>
  <div class="header">
    <h1>📖 {config['title']}</h1>
    <h2>{script.get('title', episode_id)}</h2>
    <div class="stats">
      {len(lines)} répliques · {len(speakers)} personnages · ~{est_duration:.0f}s estimé
      · Cliquer sur une case pour écouter l'audio
    </div>
  </div>

  <div class="legend">
    {"".join(f'<div class="legend-item"><div class="legend-dot" style="background:{speaker_colors[sid]}"></div>{speakers[sid]["name"]}</div>' for sid in speakers)}
  </div>

  <div class="grid">
    {panels_html}
  </div>

  <div class="now-playing" id="nowPlaying">
    🔊 <span id="nowPlayingText"></span>
  </div>

  <script>
    let currentAudio = null;
    function playAudio(src) {{
      if (!src) return;
      if (currentAudio) {{
        currentAudio.pause();
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('playing'));
      }}
      currentAudio = new Audio('/' + src);
      currentAudio.play();
      // Find the panel and highlight it
      const panels = document.querySelectorAll('.panel');
      const idx = src.match(/(\d+)/);
      if (idx) {{
        panels[parseInt(idx[1])].classList.add('playing');
      }}
      const np = document.getElementById('nowPlaying');
      np.style.display = 'block';
      document.getElementById('nowPlayingText').textContent = src.split('/').pop();
      currentAudio.onended = () => {{
        np.style.display = 'none';
        document.querySelectorAll('.panel').forEach(p => p.classList.remove('playing'));
      }};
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
            # Serve static files (images, audio) from ROOT
            self.directory = str(ROOT)
            super().do_GET()

    def log_message(self, format, *args):
        pass  # Silent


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

"""
07_videowizard/videowizard.py
──────────────────────────────
Brique 7 — Rendu sous-titres via video-wizard (Remotion / React).

Prend une vidéo propre (sans sous-titres brûlés) + le JSON de segments
Whisper et soumet des rendus au serveur Remotion de video-wizard.

Singletons module-level : le serveur Remotion et le serveur HTTP sont
démarrés une seule fois et réutilisés pour tous les templates du même job.
Appeler stop_servers() en fin de pipeline.

Usage CLI :
  python 07_videowizard/videowizard.py \\
    --clean-video  workspace/intermediate/JOBID/clean_dubbed.mp4 \\
    --segments     workspace/intermediate/JOBID/videowizard_segments.json \\
    --job-id       JOBID \\
    --template     hormozi \\
    --language     de
"""

import argparse
import json
import os
import subprocess  # ffprobe duration + Remotion server
import sys
import threading
import time
import urllib.request
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from shared.models import VideoWizardResult

# ── Singletons module-level ───────────────────────────────────────────────────

_remotion_proc: subprocess.Popen | None = None
_http_server: HTTPServer | None = None
_http_dir: Path | None = None
_http_port_used: int | None = None


# ── Serveur HTTP (sert la vidéo propre à Remotion) ────────────────────────────


class _SilentHandler(SimpleHTTPRequestHandler):
    """Handler HTTP silencieux avec répertoire fixe (sans os.chdir)."""

    _serve_dir: Path = Path(".")

    def translate_path(self, path):
        # Surcharge pour servir depuis _serve_dir sans changer le cwd
        import posixpath
        import urllib.parse

        path = posixpath.normpath(urllib.parse.unquote(path))
        parts = path.split("/")
        parts = [p for p in parts if p and p != ".."]
        return str(self._serve_dir.joinpath(*parts))

    def log_message(self, *args):
        pass


def _make_handler(directory: Path):
    """Crée un handler HTTP lié à un répertoire spécifique."""

    class Handler(_SilentHandler):
        _serve_dir = directory

    return Handler


def _ensure_http_server(directory: Path, port: int):
    """Démarre le serveur HTTP si nécessaire (singleton)."""
    global _http_server, _http_dir, _http_port_used
    if _http_server is not None and _http_dir == directory:
        return  # déjà actif sur le bon répertoire
    if _http_server is not None:
        _http_server.shutdown()
        _http_server = None
    handler = _make_handler(directory)
    _http_server = HTTPServer(("0.0.0.0", port), handler)
    _http_dir = directory
    _http_port_used = port
    t = threading.Thread(target=_http_server.serve_forever, daemon=True)
    t.start()
    print(f"[videowizard] HTTP servant {directory} → http://localhost:{port}/")


# ── Serveur Remotion ──────────────────────────────────────────────────────────


def _ensure_remotion_server(server_dir: str, port: int, startup_timeout: int):
    """Démarre le serveur Remotion si nécessaire (singleton)."""
    global _remotion_proc

    # Vérifier si déjà en cours
    if _remotion_proc is not None and _remotion_proc.poll() is None:
        return  # déjà vivant

    server_path = Path(server_dir).resolve()
    if not server_path.exists():
        raise FileNotFoundError(f"Répertoire remotion-server introuvable : {server_path}")

    env = {**os.environ, "PORT": str(port), "NODE_ENV": "development"}
    cmd = ["npx", "tsx", "server/index.ts"]
    print(f"[videowizard] Démarrage du serveur Remotion (port {port})…")
    print("[videowizard] ⏳  Bundling webpack (~30-60s)…")
    _remotion_proc = subprocess.Popen(
        cmd,
        cwd=str(server_path),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    # Attendre que le serveur soit prêt
    ready = _wait_remotion_ready(_remotion_proc, port, startup_timeout)
    if not ready:
        _remotion_proc.terminate()
        _remotion_proc = None
        raise RuntimeError(f"Le serveur Remotion n'a pas démarré en {startup_timeout}s")
    print(f"[videowizard] ✅  Remotion prêt sur http://localhost:{port}")


def _wait_remotion_ready(proc: subprocess.Popen, port: int, timeout: int) -> bool:
    """Attend que le serveur Remotion soit prêt (attend le message stdout, pas /health)."""
    bundled = False

    def _stream():
        nonlocal bundled
        for line in proc.stdout:
            sys.stdout.write(f"[remotion] {line}")
            sys.stdout.flush()
            if "Ready to accept" in line:
                bundled = True

    threading.Thread(target=_stream, daemon=True).start()

    start = time.time()
    while time.time() - start < timeout:
        if bundled:
            # Extra safety: wait 2s after "Ready" to let the server fully initialize
            time.sleep(2)
            return True
        time.sleep(1)
    return False


# ── Appels API Remotion ───────────────────────────────────────────────────────


def _submit_render(
    port: int,
    video_url: str,
    subtitles: list,
    template: str,
    duration_frames: int,
    language: str,
    aspect_ratio: str,
) -> str:
    """Soumet un job de rendu et retourne le jobId Remotion."""
    payload = json.dumps(
        {
            "compositionId": "VideoWithSubtitles",
            "inputProps": {
                "videoUrl": video_url,
                "subtitles": subtitles,
                "template": template,
                "backgroundColor": "#000000",
                "aspectRatio": aspect_ratio,
                "language": language,
                "durationInFrames": duration_frames,
            },
        }
    ).encode()
    req = urllib.request.Request(
        f"http://localhost:{port}/renders",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        body = json.load(resp)
    return body["jobId"]


def _poll_render(port: int, remotion_job_id: str, template: str, timeout: int = 600) -> dict:
    """Attend la fin du rendu et retourne le job terminé."""
    url = f"http://localhost:{port}/renders/{remotion_job_id}"
    start = time.time()
    consecutive_errors = 0
    max_errors = 10  # tolère jusqu'à 10 erreurs réseau consécutives (~30s)
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(url, timeout=10) as resp:
                job = json.load(resp)
            consecutive_errors = 0
        except Exception as e:
            consecutive_errors += 1
            if consecutive_errors >= max_errors:
                raise RuntimeError(f"Remotion poll failed {consecutive_errors} times in a row: {e}")
            time.sleep(3)
            continue
        status = job.get("status")
        if status == "completed":
            print()  # nouvelle ligne après le \r
            return job
        if status == "failed":
            raise RuntimeError(f"Remotion render failed : {job.get('error')}")
        progress = job.get("progress", 0)
        print(f"   [{template}] {status} — {int(progress * 100)}%", end="\r")
        time.sleep(3)
    raise TimeoutError(f"Render {remotion_job_id} timed out after {timeout}s")


def _download_render(port: int, job: dict, output_path: Path):
    """Télécharge la vidéo rendue."""
    video_url = job.get("videoUrl", "")
    if not video_url.startswith("http"):
        video_url = f"http://localhost:{port}{video_url}"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(video_url, str(output_path))


# ── API publique ──────────────────────────────────────────────────────────────


def render(
    clean_video_path: str,
    segments_json_path: str,
    job_id: str,
    template: str = "hormozi",
    server_dir: str = None,
    server_port: int = 3001,
    http_port: int = 8766,
    language: str = "en",
    aspect_ratio: str = "9:16",
    startup_timeout: int = 300,
    output_name: str = None,
) -> VideoWizardResult:
    """
    Rendu sous-titres via video-wizard (Remotion).

    Parameters
    ----------
    clean_video_path    : Vidéo sans sous-titres brûlés (MP4)
    segments_json_path  : JSON SubtitleSegment (videowizard_segments.json)
    job_id              : Identifiant du job pipeline
    template            : Nom du template Remotion
    server_dir          : Chemin du dossier remotion-server
    server_port         : Port du serveur Remotion (défaut 3001)
    http_port           : Port du serveur HTTP vidéo (défaut 8766)
    language            : Code langue ISO 639-1
    aspect_ratio        : Ratio vidéo ("9:16", "16:9", "1:1", "4:5")
    startup_timeout     : Timeout démarrage Remotion en secondes
    output_name         : Nom de sortie sans extension (None → {job_id}_{template}_dubbed)

    Returns
    -------
    VideoWizardResult avec chemin MP4 final
    """
    clean_video_path = Path(clean_video_path).resolve()
    segments_json_path = Path(segments_json_path).resolve()

    for p in [clean_video_path, segments_json_path]:
        if not p.exists():
            raise FileNotFoundError(f"Fichier introuvable : {p}")

    # Répertoire remotion-server par défaut
    if server_dir is None:
        server_dir = str(
            REPO_ROOT / "video_wizard_test" / "video-wizard" / "apps" / "remotion-server"
        )

    print(f"[videowizard] Template : {template}")

    # 1. Serveur HTTP pour la vidéo
    _ensure_http_server(clean_video_path.parent, http_port)
    video_url = f"http://localhost:{http_port}/{clean_video_path.name}"

    # 2. Serveur Remotion
    _ensure_remotion_server(server_dir, server_port, startup_timeout)

    # 3. Charger les segments
    with open(segments_json_path, encoding="utf-8") as f:
        subtitles = json.load(f)
    if not subtitles:
        raise ValueError("videowizard_segments.json est vide")
    last_end = subtitles[-1]["end"]

    # Durée réelle de la vidéo (le dernier sous-titre peut finir bien avant la fin
    # si le TTS a ajouté des silences ou si les segments ne couvrent pas tout l'audio)
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(clean_video_path),
        ],
        capture_output=True,
        text=True,
    )
    try:
        video_duration = float(probe.stdout.strip())
    except ValueError:
        video_duration = last_end

    fps = 30
    duration_frames = int(max(last_end, video_duration) * fps) + fps  # +1s de marge

    print(
        f"[videowizard] {len(subtitles)} segments, "
        f"subs={last_end:.1f}s, vidéo={video_duration:.1f}s → {duration_frames} frames"
    )

    # 4. Soumettre le job
    remotion_job_id = _submit_render(
        server_port,
        video_url,
        subtitles,
        template,
        duration_frames,
        language,
        aspect_ratio,
    )
    print(f"[videowizard] Job Remotion : {remotion_job_id}")

    # 5. Attendre la fin
    job = _poll_render(server_port, remotion_job_id, template)

    # 6. Télécharger
    out_name = output_name or f"{job_id}_{template}_dubbed"
    out_path = REPO_ROOT / "workspace" / "output" / f"{out_name}.mp4"
    _download_render(server_port, job, out_path)

    size_mb = out_path.stat().st_size / 1e6
    print(f"[videowizard] ✅  {out_path.name} ({size_mb:.1f} MB)")

    return VideoWizardResult(output_path=str(out_path), template=template)


def stop_servers():
    """Arrête les serveurs Remotion et HTTP (appelé par l'orchestrateur)."""
    global _remotion_proc, _http_server
    if _remotion_proc is not None:
        print("[videowizard] Arrêt du serveur Remotion…")
        _remotion_proc.terminate()
        _remotion_proc = None
    if _http_server is not None:
        print("[videowizard] Arrêt du serveur HTTP…")
        _http_server.shutdown()
        _http_server = None


# ── CLI ───────────────────────────────────────────────────────────────────────


def main():
    parser = argparse.ArgumentParser(description="Brique 7 — Rendu Remotion video-wizard")
    parser.add_argument("--clean-video", required=True, help="Vidéo propre sans sous-titres")
    parser.add_argument("--segments", required=True, help="JSON videowizard_segments.json")
    parser.add_argument("--job-id", required=True)
    parser.add_argument(
        "--template",
        default="hormozi",
        choices=[
            "hormozi",
            "hormoziemoji",
            "hyperdynamic",
            "viral",
            "mrbeastemoji",
            "minimal",
            "modern",
            "default",
            "highlight",
            "colorshift",
            "mrbeast",
        ],
    )
    parser.add_argument("--language", default="en")
    parser.add_argument("--server-dir", default=None)
    parser.add_argument("--server-port", type=int, default=3001)
    parser.add_argument("--http-port", type=int, default=8766)
    parser.add_argument("--aspect-ratio", default="9:16")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--output-name", default=None)
    args = parser.parse_args()

    try:
        result = render(
            clean_video_path=args.clean_video,
            segments_json_path=args.segments,
            job_id=args.job_id,
            template=args.template,
            server_dir=args.server_dir,
            server_port=args.server_port,
            http_port=args.http_port,
            language=args.language,
            aspect_ratio=args.aspect_ratio,
            startup_timeout=args.timeout,
            output_name=args.output_name,
        )
        print("\n─── Résultat ───────────────────────────────────")
        print(f"  sortie   : {result.output_path}")
        print(f"  template : {result.template}")
        print("────────────────────────────────────────────────")
    finally:
        stop_servers()


if __name__ == "__main__":
    main()

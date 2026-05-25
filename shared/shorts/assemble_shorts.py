"""Shorts assembler — orchestrator end-to-end.

Pipeline (no GPU, no TTS, no LLM at this stage) :
    1. Charger script JSON (`projects/<id>/scripts/<short_id>.json`)
    2. Charger config DA (`projects/<id>/config.json`)
    3. Render carte statique 1080×1920 PNG via static_card_renderer
    4. Pick une track musique depuis la library (`music_library/_manifest.json`)
       en matchant `script.music_tag`
    5. ffmpeg : loop image + extract audio segment + encode → MP4 final
    6. Génère UPLOAD pack Markdown (titre + hashtags + description vide)

Usage :
    python -m shared.shorts.assemble_shorts \\
        --project petit_sage \\
        --script shorts_001_silence_marc_aurele

L'output va dans `projects/<id>/output/<short_id>/<short_id>.mp4`
+ `UPLOAD_<short_id>.md` + `manifest.json` (lineage).
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.static_card_renderer import render_card  # noqa: E402


def _run(cmd: list[str], desc: str = "") -> None:
    """Run subprocess, raise on non-zero exit."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{desc or cmd[0]} failed: {r.stderr[-400:]}")


def _ffprobe_duration(path: Path) -> float:
    """Return duration in seconds via ffprobe."""
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ]).decode().strip()
    return float(out)


def pick_music(library_dir: Path, tag: str, target_duration_s: float,
               rng: random.Random | None = None) -> tuple[Path, float]:
    """Pick a track matching `tag`, return (path, start_offset_s).

    The offset is chosen so we sample a `target_duration_s` slice from the
    middle of the track (avoids the very first seconds which may be silent
    intro, and the tail which may fade out).
    """
    rng = rng or random.Random(42)
    manifest_path = library_dir / "_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    candidates = [t for t in manifest["tracks"] if tag in t.get("tags", [])]
    if not candidates:
        # Fallback : any track
        candidates = manifest["tracks"]
        if not candidates:
            raise FileNotFoundError(f"No tracks in {library_dir}")
    track = rng.choice(candidates)
    path = library_dir / track["file"]
    if not path.exists():
        raise FileNotFoundError(f"Track file missing : {path}")
    track_dur = track.get("duration_s") or _ffprobe_duration(path)
    # Pick offset between 20% and 70% of track to avoid intro/outro fades
    min_off = track_dur * 0.20
    max_off = max(min_off, track_dur * 0.70 - target_duration_s)
    if max_off <= min_off:
        offset = max(0, (track_dur - target_duration_s) / 2)
    else:
        offset = rng.uniform(min_off, max_off)
    return path, offset


def write_upload_pack(script: dict, mp4_path: Path, pack_path: Path) -> None:
    """Write UPLOAD_<id>.md with title + hashtags ready to paste."""
    title = script.get("title_youtube") or script.get("topic", "Untitled")
    hashtags = " ".join(script.get("hashtags", []))
    body = f"""# {script['id']} — UPLOAD pack

## ⚙ TITRE — copy-paste

```
{title}
```

Char count : {len(title)} (YouTube limit 100)

## ⚙ HASHTAGS (collés en fin de description ou de titre)

```
{hashtags}
```

## ⚙ DESCRIPTION

```
{script.get('description', '').strip()}
```

## 📋 FICHIERS À UPLOADER

- **Vidéo** : `{mp4_path.name}` (vertical 1080×1920)

## 📝 NOTES INTERNES

- Template : `{script['template']}`
- Topic : {script.get('topic', '—')}
- Music tag : {script.get('music_tag', '—')}
- Duration : {script.get('duration_s', '?')}s
"""
    pack_path.write_text(body)


def assemble(
    project: str,
    short_id: str,
    *,
    seed: int = 42,
    duration_override: float | None = None,
) -> Path:
    """Build one short end-to-end. Returns path to final MP4."""
    project_dir = ROOT / "projects" / project
    config = json.loads((project_dir / "config.json").read_text())
    script_path = project_dir / "scripts" / f"{short_id}.json"
    script = json.loads(script_path.read_text())

    # Output directory
    out_dir = project_dir / "output" / short_id
    out_dir.mkdir(parents=True, exist_ok=True)
    png_path = out_dir / f"{short_id}.png"
    mp4_path = out_dir / f"{short_id}.mp4"
    pack_path = out_dir / f"UPLOAD_{short_id}.md"
    manifest_path = out_dir / "manifest.json"

    # 1. Render card
    print(f"[1/3] Render card → {png_path.name}")
    render_card(config["da"], script, png_path, project_dir)

    # 2. Pick music
    duration_s = duration_override or float(
        script.get("duration_s", config["format"]["duration_s_default"])
    )
    library_dir = project_dir / "music_library"
    music_path, music_offset = pick_music(
        library_dir,
        tag=script.get("music_tag", "melancolic_piano"),
        target_duration_s=duration_s,
        rng=random.Random(seed),
    )
    print(f"[2/3] Music : {music_path.name} @ offset={music_offset:.1f}s, dur={duration_s}s")

    # 3. ffmpeg : loop png + audio segment + encode
    w = config["format"]["width"]
    h = config["format"]["height"]
    fps = config["format"]["fps"]
    print(f"[3/3] Encode → {mp4_path.name}")
    _run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            # Looped image
            "-loop", "1", "-framerate", str(fps), "-t", f"{duration_s:.3f}",
            "-i", str(png_path),
            # Audio segment
            "-ss", f"{music_offset:.3f}", "-t", f"{duration_s:.3f}",
            "-i", str(music_path),
            # Video filter : ensure correct size + yuv420p
            "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1:color=0x000000,setsar=1,format=yuv420p",
            # Audio filter : fade in 0.4s, fade out 0.8s + normalize to -16 LUFS shorts target
            "-af", f"afade=in:st=0:d=0.4,afade=out:st={duration_s-0.8:.2f}:d=0.8,loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-shortest",
            "-movflags", "+faststart",
            str(mp4_path),
        ],
        "ffmpeg encode",
    )

    # 4. UPLOAD pack
    write_upload_pack(script, mp4_path, pack_path)

    # 5. Manifest (lineage)
    manifest = {
        "short_id": short_id,
        "project": project,
        "rendered_at": datetime.now().isoformat(timespec="seconds"),
        "script_path": str(script_path.relative_to(ROOT)),
        "card_png": str(png_path.relative_to(ROOT)),
        "mp4": str(mp4_path.relative_to(ROOT)),
        "upload_pack": str(pack_path.relative_to(ROOT)),
        "music": {
            "file": music_path.name,
            "offset_s": music_offset,
        },
        "duration_s": duration_s,
        "resolution": f"{w}x{h}",
        "da_version": config["da"]["version"],
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))

    # 6. Report
    final_dur = _ffprobe_duration(mp4_path)
    size_mb = mp4_path.stat().st_size / 1024 / 1024
    print(f"\n✓ {mp4_path}")
    print(f"  Duration : {final_dur:.2f}s | Size : {size_mb:.1f} MB | DA : {config['da']['version']}")
    return mp4_path


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Assemble a Petit Sage short")
    ap.add_argument("--project", default="petit_sage")
    ap.add_argument("--script", required=True,
                    help="Short id (filename without .json) under projects/<id>/scripts/")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--duration", type=float, default=None,
                    help="Override script duration_s (debug)")
    args = ap.parse_args()
    assemble(args.project, args.script, seed=args.seed,
             duration_override=args.duration)


if __name__ == "__main__":
    main()

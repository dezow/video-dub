#!/usr/bin/env python3
"""
Assemble a microlearning YouTube video from continuous audio + timed images.

Uses the full_voice WAV as a single continuous audio track (no cuts = natural voice).
Images change at timestamps from voice_timings JSON. Zoom from tracking is applied.

Usage:
  python scripts/generators/assemble_microlearning.py \
    --project microlearning_youtube \
    --episode v02_dopamine \
    --voice deep800 \
    [--output output/v02_dopamine_deep800.mp4] \
    [--resolution 1920x1080] \
    [--fps 30]
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.ffmpeg_utils import get_assembly_image


def _run(cmd: list, desc: str = "") -> subprocess.CompletedProcess:
    """Run a subprocess command and raise RuntimeError on non-zero exit."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{desc or cmd[0]} failed: {r.stderr[-500:]}")
    return r


def _resolve_shot_image(disco, sid: int, line_data: dict):
    """Resolve which image file to use for a shot, honoring the verdict cascade.

    Uses AssetDiscovery.get_images(sid) for image discovery (= no glob hardcoded
    here, no path-construction duplication). Verdict cascade:

      1. `selected_image` X if `verdict_X_image == "approved"` AND the version
         declared in `verdict_X_image_file` (e.g. `_v2.png`) exists on disk.
      2. Otherwise scan F → E → D → C → B → A; pick the first channel whose
         verdict is "approved" and whose canonical/versioned file exists.
      3. Last resort (unreviewed shot): canonical/latest variant for any
         channel that exists, F first.

    Returns (Path, channel_letter) or (None, None) if nothing on disk.
    """
    images = disco.get_images(sid)  # {channel_letter: [ImageAsset, ...]}

    def _approved_file_for(channel: str) -> Path | None:
        # Honor the verdict's exact file pin (e.g. `_v2.png`) if specified
        rel = line_data.get(f"verdict_{channel}_image_file") or ""
        if rel:
            p = ROOT / rel
            if p.exists():
                return p
        # Else use AssetDiscovery's first asset for this channel (latest version)
        assets = images.get(channel, [])
        if assets:
            p = Path(assets[0].abs_path) if hasattr(assets[0], "abs_path") else Path(assets[0].path)
            return p if p.exists() else None
        return None

    sel = line_data.get("selected_image")
    if sel and line_data.get(f"verdict_{sel}_image") == "approved":
        f = _approved_file_for(sel)
        if f:
            return f, sel

    for ch in "FEDCBA":
        if line_data.get(f"verdict_{ch}_image") == "approved":
            f = _approved_file_for(ch)
            if f:
                return f, ch

    for ch in "FEDCBA":
        f = _approved_file_for(ch)
        if f:
            return f, ch
    return None, None


def assemble(
    project: str,
    episode: str,
    voice: str,
    output: Path,
    resolution: str = "1920x1080",
    fps: int = 30,
) -> Path:
    """Assemble a microlearning video from continuous audio + timed images.

    Pipeline:
      1. Load voice_timings_{voice}.json for shot start/end timestamps
      2. Load tracking.json for selected image variant + zoom level per shot
      3. For each shot: get image, apply zoom crop if locked, create video segment
      4. Concatenate segments into video-only MP4
      5. Mux with full_voice_{voice}.wav (continuous, no cuts)

    Args:
        project: Project ID (e.g. 'microlearning_youtube')
        episode: Episode ID (e.g. 'v02_dopamine')
        voice: Voice name matching full_voice_{voice}.wav and voice_timings_{voice}.json
        output: Output MP4 path
        resolution: Target resolution as 'WxH' (default 1920x1080 for YouTube 16:9)
        fps: Frame rate (default 30)

    Returns:
        Path to the generated MP4 file.
    """
    from shared.asset_discovery import AssetDiscovery

    w, h = [int(x) for x in resolution.split("x")]
    disco = AssetDiscovery(project, episode)
    seg_dir = disco.assets_dir
    tmp_dir = seg_dir / "_assembly_tmp"

    # ── 1. Load timings ──
    timings_path = seg_dir / f"voice_timings_{voice}.json"
    if not timings_path.exists():
        raise FileNotFoundError(f"Timings not found: {timings_path}")
    timings = json.loads(timings_path.read_text())
    shots = timings["shots"]
    print(f"[assemble] {len(shots)} shots, voice={voice}")

    # ── 2. Load tracking (image selections + zoom) ──
    tracking_path = ROOT / f"projects/{project}/tracking.json"
    tracking = json.loads(tracking_path.read_text()) if tracking_path.exists() else {}
    ep_lines = tracking.get("episodes", {}).get(episode, {}).get("lines", {})

    # ── 3. Full audio ──
    full_audio = seg_dir / f"full_voice_{voice}.wav"
    if not full_audio.exists():
        raise FileNotFoundError(f"Full audio not found: {full_audio}")
    print(f"[assemble] Audio: {full_audio.name} ({timings['shots'][-1]['end']:.1f}s)")

    # ── 4. Prepare images + create per-shot video segments ──
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir)
    tmp_dir.mkdir()

    segment_paths = []
    for i, shot in enumerate(shots):
        sid = shot["id"]
        start = shot["start"]
        end = shot["end"]
        duration = end - start

        if duration <= 0:
            # Skip zero-duration shots (merge with previous)
            print(f"  Shot {sid}: skip (0s)")
            continue

        line_idx = str(sid - 1)
        line_data = ep_lines.get(line_idx, {})

        img_path, selected_variant = _resolve_shot_image(disco, sid, line_data)
        if img_path is None:
            print(f"  Shot {sid}: NO IMAGE FOUND, skipping")
            continue

        zoom_key = f"zoom_{selected_variant}_image"
        zoom_level = float(line_data.get(zoom_key, 1.0))
        final_img = get_assembly_image(img_path, zoom_level)

        # Create video segment from static image
        seg_path = tmp_dir / f"seg_{i:03d}.mp4"
        _run(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                str(final_img),
                "-t",
                f"{duration:.3f}",
                "-vf",
                f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:-1:-1:color=black,"
                f"setsar=1",
                "-c:v",
                "libx264",
                "-crf",
                "18",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-r",
                str(fps),
                "-an",
                str(seg_path),
            ],
            f"Shot {sid} segment",
        )

        segment_paths.append(seg_path)
        zoom_tag = f" [z{zoom_level:.1f}]" if zoom_level > 1.0 else ""
        print(f"  Shot {sid}: {duration:.1f}s | {img_path.name}{zoom_tag}")

    # ── 5. Concat all segments ──
    print(f"[assemble] Concatenating {len(segment_paths)} segments...")
    concat_list = tmp_dir / "concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in segment_paths))
    video_only = tmp_dir / "video_only.mp4"
    _run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(video_only),
        ],
        "Concat segments",
    )

    # ── 6. Mux with full audio ──
    print("[assemble] Muxing audio...")
    _run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_only),
            "-i",
            str(full_audio),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(output),
        ],
        "Mux audio",
    )

    # ── 7. Cleanup ──
    shutil.rmtree(tmp_dir, ignore_errors=True)

    # ── 8. Report ──
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size",
            "-of",
            "csv=p=0",
            str(output),
        ],
        capture_output=True,
        text=True,
    )
    parts = probe.stdout.strip().split(",")
    dur = float(parts[0]) if parts else 0
    size_mb = int(parts[1]) / 1024 / 1024 if len(parts) > 1 else 0

    print(f"\n[assemble] ✅ {output.name}")
    print(f"  Duration: {dur:.1f}s | Size: {size_mb:.1f} MB")
    print(f"  Resolution: {w}x{h} | FPS: {fps}")
    print(f"  Voice: {voice} | Shots: {len(segment_paths)}")
    return output


def main():
    parser = argparse.ArgumentParser(description="Assemble microlearning video")
    parser.add_argument("--project", default="microlearning_youtube")
    parser.add_argument("--episode", required=True)
    parser.add_argument("--voice", required=True)
    parser.add_argument("--output", default=None)
    parser.add_argument("--resolution", default="1920x1080")
    parser.add_argument("--fps", type=int, default=30)
    args = parser.parse_args()

    if args.output:
        out = Path(args.output)
    else:
        out_dir = ROOT / f"projects/{args.project}/output"
        out_dir.mkdir(exist_ok=True)
        out = out_dir / f"{args.episode}_{args.voice}.mp4"

    assemble(args.project, args.episode, args.voice, out, args.resolution, args.fps)


if __name__ == "__main__":
    main()

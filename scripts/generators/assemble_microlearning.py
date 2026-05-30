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
import contextlib
import datetime as _dt
import fcntl
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.audio_validator import assert_no_drift
from shared.audio_lineage import (
    assert_chunks_consistent,
    ChunkLineageError,
    list_chunks,
)
from shared.ffmpeg_utils import get_assembly_image


from shared.video_padding import apply_padding as _apply_padding


def _run(cmd: list, desc: str = "") -> subprocess.CompletedProcess:
    """Run a subprocess command and raise RuntimeError on non-zero exit."""
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{desc or cmd[0]} failed: {r.stderr[-500:]}")
    return r


@contextlib.contextmanager
def _assembly_lock(project: str, episode: str):
    """Per-episode exclusive lock — prevents concurrent assemblies from
    racing on `_assembly_tmp/seg_NNN.mp4` (v06_sommeil 2026-05-22 incident
    where 2 concurrent runs produced truncated 158 s and 342 s MP4s).

    Non-blocking : if the lock is held, abort immediately with a clear
    error. The caller can retry after the in-flight run finishes.
    """
    lock_dir = ROOT / "workspace" / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock_path = lock_dir / f"assemble_{project}_{episode}.lock"
    fh = open(lock_path, "w")
    try:
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(
                f"Another assembly is already running for {project}/{episode} "
                f"(lock: {lock_path}). Wait for it to finish, or remove the "
                f"lock file if you are sure no process holds it."
            ) from None
        fh.write(f"pid={os.getpid()} started={_dt.datetime.now().isoformat()}\n")
        fh.flush()
        yield
    finally:
        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
        fh.close()


def _resolve_shot_image(disco, sid: int, line_data: dict | None = None):
    """Resolve which image file to use for a shot via the verdict cascade.

    Thin wrapper around `AssetDiscovery.selected_image_for_shot()` (T14
    2026-05-11). The `line_data` arg is kept for backward compatibility
    but no longer used — AssetDiscovery loads tracking itself with its
    own caching + warning dedup. Returns (Path, channel) or (None, None).

    W (word-image) is excluded from the cascade — handled by the
    animated scene MP4 path in `_resolve_shot_video_asset`.
    """
    return disco.selected_image_for_shot(sid)


def _resolve_shot_video_asset(seg_dir: Path, sid: int,
                              list_card_intros: dict) -> tuple[Path | None, str]:
    """Pick the best ANIMATED segment for shot `sid`.

    Priority :
      1. List-card MP4 (`list_cards/technique_<n>.mp4`) — when shot is a
         section intro per `list_card_intros[sid]`.
      2. Scene MP4 (`scenes/shot_NNN_*.mp4`) — image + subtitle + transition
         pre-rendered with the latest features (highlight orange, period
         strip, paired-direction transitions).

    Returns (path, kind) where kind is "list_card", "scene", or "" (none).
    The caller falls back to a static image when None is returned.
    """
    # 1. List-card intro
    if sid in list_card_intros:
        n = list_card_intros[sid]["n"]
        cards_dir = seg_dir / "list_cards"
        if cards_dir.exists():
            cand = cards_dir / f"technique_{n}.mp4"
            if not cand.exists():
                matches = sorted(cards_dir.glob(f"technique_{n}_*.mp4"))
                cand = matches[0] if matches else None
            if cand and cand.exists():
                return cand, "list_card"
    # 2. Scene MP4
    scenes_dir = seg_dir / "scenes"
    if scenes_dir.exists():
        matches = sorted(scenes_dir.glob(f"shot_{sid:03d}_*.mp4"))
        if matches:
            latest = max(matches, key=lambda p: p.stat().st_mtime)
            return latest, "scene"
    return None, ""


def _update_output_manifest(
    project: str, episode: str, voice: str, output: Path, speed: float
) -> None:
    """Track speed_factor + render lineage in output_manifest.json.

    The viewer / `/api/finalize_episode` reads this to know which mp4 is
    canonical and what speed was applied. Never raises — manifest is best-
    effort metadata, not load-bearing.
    """
    try:
        manifest_path = ROOT / f"projects/{project}/output/output_manifest.json"
        manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
        manifest.setdefault("episodes", {}).setdefault(episode, {})
        entry = manifest["episodes"][episode]
        entry["last_assembled"] = _dt.datetime.now().isoformat(timespec="seconds")
        entry["speed_factor"] = speed
        entry["voice"] = voice
        entry["output_path"] = str(output.relative_to(ROOT))
        if output.exists():
            entry["output_size"] = output.stat().st_size
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2)
        )
    except Exception as e:  # noqa: BLE001
        print(f"[assemble] WARN : manifest update failed: {e}")


def assemble(
    project: str,
    episode: str,
    voice: str,
    output: Path,
    resolution: str = "1920x1080",
    fps: int = 30,
    *,
    use_animated: bool = True,
    speed: float = 1.0,
    skip_drift_check: bool = False,
    pad_start_s: float = 1.0,
    pad_end_s: float = 1.0,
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

    # ── 0a. Script ↔ audio drift pre-check ──
    # Catches the v06 2026-05-22 class of bugs : shot removed/edited in
    # script but voice_timings + WAV still contain the old line → 2.34 s
    # desync from that point on. Skip only when caller is doing a forensic
    # / partial test run.
    if not skip_drift_check:
        assert_no_drift(project, episode, voice)

    # ── 0b. Chunk-session lineage pre-check ──
    # Catches the v05 2026-05-29 class of bugs : chunks of full_voice
    # generated across two TTS sessions → audible artefacts at every
    # chunk boundary. shared.audio_lineage.assert_chunks_consistent()
    # verifies all chunks share the same session_id + ref_audio_sha256
    # + tts_code_sha256, and that the current ref file matches what
    # the manifest recorded. Skip only with --skip-drift-check.
    if not skip_drift_check:
        manifest_path = (ROOT / "projects" / project / "segments" /
                         episode / f"voice_manifest_{voice}.json")
        full_voice_path = (ROOT / "projects" / project / "segments" /
                           episode / f"full_voice_{voice}.wav")
        seg_dir_lineage = manifest_path.parent
        ref_path = None
        if manifest_path.exists():
            try:
                _m = json.loads(manifest_path.read_text())
                _ra = _m.get("ref_audio")
                if _ra:
                    candidate = ROOT / "projects" / project / _ra
                    if candidate.exists():
                        ref_path = candidate
            except Exception:
                pass
        try:
            _r = assert_chunks_consistent(
                manifest_path,
                list_chunks(seg_dir_lineage, voice),
                ref_path=ref_path,
                full_voice_path=full_voice_path,
                strict=True,
            )
            if _r.get("status") == "legacy":
                print(f"[assemble] WARN : legacy voice manifest "
                      f"({manifest_path.name}) — lineage check skipped. "
                      f"Regenerate TTS to enable strict checks.")
            else:
                print(f"[assemble] lineage check : {_r}")
        except ChunkLineageError as _e:
            raise RuntimeError(
                f"Chunk lineage drift on {episode}/{voice}. Cause = mixing "
                f"TTS chunks from heterogeneous sessions → audible artefacts "
                f"at chunk boundaries. Regenerate full TTS via "
                f"`python scripts/batch/clone_icl_all.py --episode {episode} "
                f"--voice {voice} --force` then re-segment + re-assemble.\n"
                f"Details : {_e}"
            ) from _e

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

    # Detect list-card intros once for the whole episode
    list_card_intros = {}
    if use_animated:
        try:
            from shared.list_card_intro_detect import (
                list_card_intros_by_shot_id,
            )
            script_path = ROOT / f"projects/{project}/scripts/script_{episode}.json"
            if script_path.exists():
                list_card_intros = list_card_intros_by_shot_id(
                    json.loads(script_path.read_text())
                )
        except Exception as e:
            print(f"[assemble] list-card detector unavailable: {e}")

    segment_paths = []
    n_lc = n_scene = n_static = 0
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

        # 1. Try list-card MP4 / scene MP4 (animated, with subtitle + transition)
        animated_path, kind = (
            _resolve_shot_video_asset(seg_dir, sid, list_card_intros)
            if use_animated else (None, "")
        )

        seg_path = tmp_dir / f"seg_{i:03d}.mp4"
        if animated_path:
            # Trim/extend the animated clip to fit the audio segment duration.
            # `tpad=stop_mode=clone` extends the last frame if too short ; `-t`
            # truncates if too long. List-cards loop, scenes are exactly the
            # voice_timings duration so no pad needed in practice.
            _run(
                [
                    "ffmpeg", "-y",
                    "-stream_loop", "-1" if kind == "list_card" else "0",
                    "-i", str(animated_path),
                    "-t", f"{duration:.3f}",
                    "-vf",
                    f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                    f"pad={w}:{h}:-1:-1:color=white,"
                    f"setsar=1,fps={fps}",
                    "-c:v", "libx264",
                    "-crf", "18", "-preset", "fast",
                    "-pix_fmt", "yuv420p",
                    "-an",
                    str(seg_path),
                ],
                f"Shot {sid} {kind} segment",
            )
            tag = f"🃏 {animated_path.name}" if kind == "list_card" else f"🎬 {animated_path.name}"
            print(f"  Shot {sid}: {duration:.1f}s | {tag}")
            segment_paths.append(seg_path)
            if kind == "list_card":
                n_lc += 1
            else:
                n_scene += 1
            continue

        # 2. Fallback : static image (current behaviour)
        img_path, selected_variant = _resolve_shot_image(disco, sid, line_data)
        if img_path is None:
            print(f"  Shot {sid}: NO IMAGE FOUND, skipping")
            continue

        zoom_key = f"zoom_{selected_variant}_image"
        zoom_level = float(line_data.get(zoom_key, 1.0))
        final_img = get_assembly_image(img_path, zoom_level)

        _run(
            [
                "ffmpeg", "-y",
                "-loop", "1",
                "-i", str(final_img),
                "-t", f"{duration:.3f}",
                "-vf",
                f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:-1:-1:color=white,"
                f"setsar=1",
                "-c:v", "libx264",
                "-crf", "18", "-preset", "fast",
                "-pix_fmt", "yuv420p",
                "-r", str(fps),
                "-an",
                str(seg_path),
            ],
            f"Shot {sid} static segment",
        )

        segment_paths.append(seg_path)
        n_static += 1
        zoom_tag = f" [z{zoom_level:.1f}]" if zoom_level > 1.0 else ""
        print(f"  Shot {sid}: {duration:.1f}s | 🖼️ {img_path.name}{zoom_tag}")

    print(f"[assemble] segments → 🃏 list-cards: {n_lc} · 🎬 scenes: {n_scene} · 🖼️ static: {n_static}")

    # ── 5. Concat all segments ──
    print(f"[assemble] Concatenating {len(segment_paths)} segments...")
    concat_list = tmp_dir / "concat.txt"
    # ffmpeg concat demuxer : single-quoted paths. Internal `'` must be
    # escaped as `'\''` (close quote, escaped quote, reopen quote). Any
    # other character is literal. T11 fix 2026-05-11 — previously assumed
    # no quotes in paths ; a project path with `'` would break concat.
    def _ffmpeg_escape(path: str) -> str:
        return path.replace("'", r"'\''")
    concat_list.write_text("\n".join(
        f"file '{_ffmpeg_escape(str(p.resolve()))}'" for p in segment_paths
    ))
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
    # `-shortest` is correct here BUT requires video_only ≥ full_audio. If
    # Whisper underdetects the last shot's end (common when the audio tail
    # is a voiceless consonant like "changer."), voice_timings says shot
    # ends early → video_only < full_audio → -shortest cuts audio mid-word.
    # Mitigation lives in `generate_timings_all.py` : after Whisper, the
    # last shot's end is clamped to (full_audio_dur - 0.05). Verify there
    # if you see audio truncation again.
    print("[assemble] Muxing audio...")
    # If speed != 1.0, mux at base speed first to a temp file, then apply
    # the global atempo+setpts in a second pass. Two-pass keeps the
    # speedup encoder settings (CRF 18, libx264 medium) consistent with
    # what we used manually in workspace/v06_assemble_with_speedup.sh.
    mux_target = (tmp_dir / "_muxed_base.mp4") if speed != 1.0 else output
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
            str(mux_target),
        ],
        "Mux audio",
    )

    if speed != 1.0:
        if not (0.5 <= speed <= 2.0):
            raise ValueError(f"speed must be in [0.5, 2.0] (got {speed})")
        print(f"[assemble] Applying global speed-up x{speed:.2f}...")
        inv = 1.0 / speed
        # When padding is enabled, write the sped-up clip to a temp file and
        # let the padding step produce the final output. Otherwise write to
        # `output` directly.
        speedup_target = (tmp_dir / "_sped.mp4") if (pad_start_s > 0 or pad_end_s > 0) else output
        _run(
            [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(mux_target),
                "-filter_complex",
                f"[0:v]setpts={inv:.6f}*PTS[v];[0:a]atempo={speed:.6f}[a]",
                "-map", "[v]", "-map", "[a]",
                "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k",
                str(speedup_target),
            ],
            "Speed-up mux",
        )
        body_for_padding = speedup_target
    else:
        body_for_padding = mux_target

    # ── 6c. Add 1s white-silent padding intro + outro (canon 2026-05-30) ──
    # User-mandated rule applied to ALL Petit Malin videos (production + auto).
    # Visible white background + silent audio at start and end gives the viewer
    # a clean "breath" before content + a clean tail before the next video in
    # autoplay/recommended. Default 1.0s each. Set --pad-start 0 --pad-end 0
    # to disable (rarely needed — debug/forensic only).
    if pad_start_s > 0 or pad_end_s > 0:
        _apply_padding(
            body_for_padding,
            output,
            pad_start_s=pad_start_s,
            pad_end_s=pad_end_s,
            resolution=resolution,
            fps=fps,
            tmp_dir=tmp_dir,
        )
    elif body_for_padding != output:
        # No padding but body wasn't written to output directly — copy.
        shutil.copy2(body_for_padding, output)

    # ── 6b. Update output_manifest.json with speed_factor + drift status ──
    _update_output_manifest(project, episode, voice, output, speed)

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
    parser.add_argument("--no-animated", action="store_true",
                        help="Disable scene/list-card MP4 use, fall back to "
                             "static images only (legacy behaviour).")
    parser.add_argument("--speed", type=float, default=1.0,
                        help="Global playback speed factor in [0.5, 2.0]. "
                             "1.10 = 10%% faster (atempo + setpts).")
    parser.add_argument("--skip-drift-check", action="store_true",
                        help="DEBUG ONLY : skip script↔audio drift validation. "
                             "Use when forensically reassembling a known-stale "
                             "state. Never use for publication outputs.")
    parser.add_argument("--pad-start", type=float, default=1.0,
                        help="White-silence intro padding in seconds (canon "
                             "2026-05-30, ALL Petit Malin videos). Default 1.0s. "
                             "Set 0 to disable (debug only).")
    parser.add_argument("--pad-end", type=float, default=1.0,
                        help="White-silence outro padding in seconds (canon "
                             "2026-05-30, ALL Petit Malin videos). Default 1.0s. "
                             "Set 0 to disable (debug only).")
    args = parser.parse_args()

    if args.output:
        out = Path(args.output)
    else:
        out_dir = ROOT / f"projects/{args.project}/output"
        out_dir.mkdir(exist_ok=True)
        out = out_dir / f"{args.episode}_{args.voice}.mp4"

    with _assembly_lock(args.project, args.episode):
        assemble(args.project, args.episode, args.voice, out,
                 args.resolution, args.fps,
                 use_animated=not args.no_animated,
                 speed=args.speed,
                 skip_drift_check=args.skip_drift_check,
                 pad_start_s=args.pad_start,
                 pad_end_s=args.pad_end)


if __name__ == "__main__":
    main()

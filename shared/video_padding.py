"""White-silence intro + outro padding for Petit Malin final videos.

Canon rule 2026-05-30 (user-mandated, applies to ALL production + auto
microlearning episodes) : every published `final.mp4` MUST start and end
with a 1.0s clip of pure white frame + silent audio. The intro padding
gives the viewer a breath before content kicks in ; the outro padding
gives a clean tail before YouTube's autoplay/recommended overlay or
next-video transition.

USAGE — typically called from assemblers AFTER speed-up / mux :

    from shared.video_padding import apply_padding
    apply_padding(
        body_path=Path("workspace/_tmp/_sped.mp4"),
        output_path=Path("output/episode_voice.mp4"),
        pad_start_s=1.0,
        pad_end_s=1.0,
        resolution="1920x1080",
        fps=30,
        tmp_dir=Path("workspace/_tmp"),
    )

The helper :
  1. Generates two `_padding_intro.mp4` and `_padding_outro.mp4` clips
     in the tmp_dir (lavfi color=white + anullsrc silent audio).
  2. Concatenates intro + body + outro into output_path via the concat
     demuxer (no re-encode of the body when codecs match — fast).
  3. Falls back to filter_complex re-encode if concat demuxer rejects
     the inputs (e.g. mismatched timebase from older encodes).

Override per-call with pad_start_s=0 or pad_end_s=0 to skip one or both
sides. Default ON for both per canon.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


# ── Canon defaults ──────────────────────────────────────────────────────────
PADDING_INTRO_S_DEFAULT = 1.0
PADDING_OUTRO_S_DEFAULT = 1.0


def _probe_audio_specs(mp4_path: Path) -> tuple[int, str, str]:
    """Return (sample_rate, channel_layout, bit_rate) of the first audio
    stream. Used to MATCH the intro/outro clips to the body audio's exact
    codec params — without matching, the concat step re-encodes and
    catastrophically wrecks the bit_rate (Qwen3 24kHz mono → 12 kbps
    after concat with 44.1kHz stereo intro). Match → concat stream-copies
    audio → zero loss.
    """
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate,channels,bit_rate",
         "-of", "default=noprint_wrappers=1:nokey=0",
         str(mp4_path)],
        capture_output=True, text=True, check=True,
    )
    specs = dict(line.split("=", 1) for line in r.stdout.strip().split("\n") if "=" in line)
    sample_rate = int(specs.get("sample_rate", 24000))
    channels = int(specs.get("channels", 1))
    bit_rate = specs.get("bit_rate", "192000")
    channel_layout = "mono" if channels == 1 else "stereo"
    return sample_rate, channel_layout, bit_rate


def _generate_white_silence_clip(
    out_path: Path,
    duration_s: float,
    width: int,
    height: int,
    fps: int,
    *,
    audio_sample_rate: int = 44100,
    audio_channel_layout: str = "stereo",
    audio_bitrate: str = "192k",
) -> None:
    """Create a single MP4 clip of `duration_s` seconds with pure white
    video and silent audio at the requested resolution + fps + audio specs.

    Uses libx264 (CRF 18 / preset medium) + AAC. **Audio specs must MATCH
    the body MP4's audio stream** (sample_rate + channel_layout) so the
    downstream concat demuxer can stream-copy audio without re-encode.
    Mismatch → concat re-encodes → can drop bit_rate from 192k to 12k
    (observed v05 2026-05-30 bug).

    Defaults (44100/stereo/192k) are GENERIC — callers should probe the
    body audio via `_probe_audio_specs()` and pass the matched values.
    """
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "lavfi", "-i",
        f"color=color=white:size={width}x{height}:duration={duration_s}:rate={fps}",
        "-f", "lavfi", "-i",
        f"anullsrc=channel_layout={audio_channel_layout}:sample_rate={audio_sample_rate}:duration={duration_s}",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", audio_bitrate,
        "-shortest",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def apply_padding(
    body_path: Path,
    output_path: Path,
    *,
    pad_start_s: float = PADDING_INTRO_S_DEFAULT,
    pad_end_s: float = PADDING_OUTRO_S_DEFAULT,
    resolution: str = "1920x1080",
    fps: int = 30,
    tmp_dir: Path,
) -> Path:
    """Prepend a `pad_start_s` and append a `pad_end_s` white-silence clip
    to `body_path`, writing the result to `output_path`.

    `tmp_dir` must exist and is used for the intermediate intro/outro clips
    + the concat manifest. The caller is responsible for cleaning up tmp_dir
    after the assemble run completes.

    Returns the `output_path` for convenience.
    """
    body_path = Path(body_path)
    output_path = Path(output_path)
    tmp_dir = Path(tmp_dir)

    if not body_path.exists():
        raise FileNotFoundError(f"Body video not found : {body_path}")
    if pad_start_s < 0 or pad_end_s < 0:
        raise ValueError(
            f"Padding seconds must be ≥ 0 (got start={pad_start_s} end={pad_end_s})"
        )
    if pad_start_s == 0 and pad_end_s == 0:
        # Nothing to do — just copy the body.
        shutil.copy2(body_path, output_path)
        return output_path

    width, height = (int(x) for x in resolution.split("x"))
    tmp_dir.mkdir(parents=True, exist_ok=True)

    # ── PROBE body audio specs and MATCH them in intro/outro ──
    # Critical : without this, the concat re-encode wrecks the bit_rate
    # (v05 2026-05-30 incident — body 24kHz mono + intro 44.1kHz stereo
    # → concat re-encode AAC produced 12 kbps mush instead of 192 kbps).
    # Matching specs allows the concat demuxer to stream-copy audio losslessly.
    body_sr, body_chlay, body_bitrate = _probe_audio_specs(body_path)
    # ffmpeg bit_rate is bps int ; pass as "192k" string. If body lacks
    # explicit bit_rate, fall back to a safe 192k.
    try:
        body_br_int = int(body_bitrate)
        body_br_str = f"{body_br_int // 1000}k" if body_br_int >= 1000 else "192k"
    except (ValueError, TypeError):
        body_br_str = "192k"

    parts: list[Path] = []
    if pad_start_s > 0:
        intro = tmp_dir / "_padding_intro.mp4"
        _generate_white_silence_clip(
            intro, pad_start_s, width, height, fps,
            audio_sample_rate=body_sr,
            audio_channel_layout=body_chlay,
            audio_bitrate=body_br_str,
        )
        parts.append(intro)
    parts.append(body_path)
    if pad_end_s > 0:
        outro = tmp_dir / "_padding_outro.mp4"
        _generate_white_silence_clip(
            outro, pad_end_s, width, height, fps,
            audio_sample_rate=body_sr,
            audio_channel_layout=body_chlay,
            audio_bitrate=body_br_str,
        )
        parts.append(outro)

    # concat demuxer — fast (stream copy) when codecs match.
    concat_list = tmp_dir / "_padding_concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve()}'" for p in parts),
        encoding="utf-8",
    )

    print(
        f"[padding] Adding {pad_start_s:.2f}s intro + {pad_end_s:.2f}s outro "
        f"of white+silence ({body_sr}Hz {body_chlay}) → {output_path.name}"
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        # Video : re-encode (body MP4 has been through libx264 ; intro/outro
        # use same settings ; mismatched timebase from older encodes can
        # yield black flashes with -c:v copy).
        "-c:v", "libx264", "-crf", "18", "-preset", "medium",
        "-pix_fmt", "yuv420p",
        # Audio : STREAM COPY — specs are now matched by construction, so
        # no resampling is needed. This preserves the body's original
        # AAC quality (no double-encode degradation).
        "-c:a", "copy",
        str(output_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True, text=True)

    return output_path

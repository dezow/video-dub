#!/bin/bash
# Run HD — full video renders at 720x1280 (reuses existing TTS)
# Usage: bash run_overnight_hd.sh
source .venv_comfyui/bin/activate

echo "============================================================"
echo "  HD RUN (720x1280) — $(date)"
echo "============================================================"

# ── PHASE 1: Regenerate images at HD resolution ──────────────
echo ""
echo "[PHASE 1] HD Images (Flux 2, 720x1280)"

# Ensure ComfyUI is running
pkill -f "comfyui/main.py" 2>/dev/null; sleep 3
python comfyui/main.py --listen 127.0.0.1 --port 8188 --extra-model-paths-config comfyui/extra_model_paths.yaml &
for i in $(seq 1 30); do sleep 2; curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1 && break; done

# Generate HD images for each episode (skip TTS, skip voice refs)
for project_episode in \
  "fraise_vs_avocat s00e01_presentation" \
  "fraise_vs_avocat s00e01_optionB_seeds" \
  "fraise_vs_avocat s00e01_optionC_poses" \
  "bebe_animaux s00e01_presentation" \
  "bebe_animaux s01e01"; do

  proj=$(echo $project_episode | cut -d' ' -f1)
  ep=$(echo $project_episode | cut -d' ' -f2)

  # Create HD segments dir
  hd_dir="projects/$proj/segments/${ep}_hd"
  mkdir -p "$hd_dir"

  # Copy TTS from SD dir (reuse, not regenerate)
  sd_dir="projects/$proj/segments/$ep"
  for f in "$sd_dir"/0*_*.wav "$sd_dir"/voice_ref_*.wav; do
    [ -f "$f" ] && cp -n "$f" "$hd_dir/$(basename "$f")" 2>/dev/null
  done

  echo "  Generating HD images: $proj/$ep..."
  python generate_storyboard.py --project "$proj" --episode "$ep" --skip-voice-ref --skip-tts 2>/dev/null

  # Move HD images to HD dir
  for f in "$sd_dir"/scene_*.png; do
    if [ -f "$f" ]; then
      # Check if it's HD (720px wide)
      w=$(python -c "from PIL import Image; print(Image.open('$f').size[0])")
      if [ "$w" = "720" ]; then
        cp "$f" "$hd_dir/$(basename "$f")"
      fi
    fi
  done
done

echo "[PHASE 1] HD Images done"

# ── PHASE 2: LTX Video Renders at HD ─────────────────────────
echo ""
echo "[PHASE 2] LTX HD Video Renders (720x1280, 30fps)"

render_episode_hd() {
    local PROJECT=$1
    local EPISODE=$2
    local SCRIPT=$3
    local LABEL=$4

    echo "  Rendering HD $LABEL..."
    python -c "
import sys, json
sys.path.insert(0, '.')
from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import LTXWorkflowBuilder
from shared.ffmpeg_utils import extract_last_frame, pad_audio_start
from pathlib import Path
import soundfile as sf, subprocess, numpy as np

client = ComfyUIClient()
project_dir = Path('projects/$PROJECT')
script = json.loads(Path('$SCRIPT').read_text())
seg_dir = project_dir / 'segments/${EPISODE}_hd'
if not seg_dir.exists():
    seg_dir = project_dir / 'segments/$EPISODE'
out_dir = project_dir / 'output'
out_dir.mkdir(parents=True, exist_ok=True)

scenes = script.get('scenes', [])
w, h = 720, 1280

lines = []
for sc in scenes:
    for ln in sc['lines']:
        lines.append({**ln, '_scene': sc})

segment_videos = []
current_frame = None

for i, ln in enumerate(lines):
    sc = ln['_scene']
    sid = ln['speaker']
    scene_id = sc['scene_id']

    audio_path = seg_dir / f'{i:03d}_{sid}.wav'
    if not audio_path.exists():
        # Fallback to SD dir
        sd_audio = project_dir / 'segments/$EPISODE' / f'{i:03d}_{sid}.wav'
        if sd_audio.exists():
            audio_path = sd_audio
        else:
            print(f'  SKIP {i}: no audio')
            continue

    padded = seg_dir / f'{i:03d}_{sid}_padded.wav'
    pad_audio_start(audio_path, padded, pad_seconds=0.5)
    info = sf.info(str(padded))

    scene_img = seg_dir / f'scene_{scene_id:02d}.png'
    if not scene_img.exists():
        scene_img = project_dir / 'segments/$EPISODE' / f'scene_{scene_id:02d}.png'

    if current_frame is None or scene_id != lines[max(0,i-1)]['_scene']['scene_id']:
        if scene_img.exists():
            current_frame = scene_img
        else:
            print(f'  SKIP {i}: no scene image')
            continue

    seg_path = seg_dir / f'{i:03d}_{sid}_ltx_hd.mp4'
    if seg_path.exists():
        segment_videos.append(seg_path)
        frame = seg_dir / f'{i:03d}_lastframe_hd.png'
        if frame.exists(): current_frame = frame
        continue

    ltx_prompt = sc.get('ltx_prompt', 'Character speaks with visible mouth movements. Static camera.')

    print(f'  [{i+1}/{len(lines)}] HD LTX {info.duration:.1f}s: {ln[\"text\"][:30]}...')
    client.free_memory()
    img_name = client.copy_to_input(current_frame, f'hd_{i:03d}_img.png')
    aud_name = client.copy_to_input(padded, f'hd_{i:03d}_aud.wav')

    builder = LTXWorkflowBuilder()
    prompt = (builder.set_image(img_name).set_audio(aud_name)
        .set_dimensions(w, h).set_duration(info.duration)
        .set_prompt(ltx_prompt).set_fps(30).build())

    result = client.queue(prompt, timeout=900)
    client.extract_latest_video(seg_path)
    segment_videos.append(seg_path)

    frame = seg_dir / f'{i:03d}_lastframe_hd.png'
    extract_last_frame(seg_path, frame)
    current_frame = frame

if segment_videos:
    final = out_dir / '${LABEL}_hd.mp4'
    print(f'  CONCAT {len(segment_videos)} -> {final.name}')

    list_file = final.parent / 'concat_list.txt'
    list_file.write_text(chr(10).join(f\"file '{s.resolve()}'\" for s in segment_videos))
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_file), '-c', 'copy', str(final)], capture_output=True)
    list_file.unlink()

    clean_parts = []
    for i, ln in enumerate(lines):
        sid = ln['speaker']
        af = seg_dir / f'{i:03d}_{sid}_padded.wav'
        if af.exists():
            data, sr = sf.read(str(af))
            clean_parts.append(data)
    if clean_parts:
        clean_audio = np.concatenate(clean_parts)
        clean_wav = final.parent / '${LABEL}_hd_audio.wav'
        sf.write(str(clean_wav), clean_audio, sr)
        final_clean = out_dir / '${LABEL}_hd_clean.mp4'
        subprocess.run(['ffmpeg', '-y', '-i', str(final), '-i', str(clean_wav), '-c:v', 'copy', '-map', '0:v', '-map', '1:a', '-shortest', str(final_clean)], capture_output=True)
        print(f'  DONE: {final_clean.name}')

print('  Render complete')
"
}

# Fruits S00 — Options A, B, C
render_episode_hd "fraise_vs_avocat" "s00e01_presentation" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_presentation.json" "s00e01_optionA"

render_episode_hd "fraise_vs_avocat" "s00e01_optionB_seeds" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_optionB_seeds.json" "s00e01_optionB"

render_episode_hd "fraise_vs_avocat" "s00e01_optionC_poses" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_optionC_poses.json" "s00e01_optionC"

# Animaux S00 Présentation
render_episode_hd "bebe_animaux" "s00e01_presentation" \
  "projects/bebe_animaux/scripts/script_s00e01_presentation.json" "s00e01_presentation"

# Animaux S01E01 "Le Secret de Kiwi"
render_episode_hd "bebe_animaux" "s01e01" \
  "projects/bebe_animaux/script_s01e01.json" "s01e01_v3"

echo ""
echo "============================================================"
echo "  HD RUN COMPLETE — $(date)"
echo "============================================================"

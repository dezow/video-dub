#!/bin/bash
# Run overnight — full video renders for all projects
# Usage: bash run_overnight.sh
source .venv_comfyui/bin/activate

echo "============================================================"
echo "  OVERNIGHT RUN — $(date)"
echo "============================================================"

# ── PHASE 1: TTS (Qwen3 Clone, needs GPU free) ──────────────
echo ""
echo "[PHASE 1] TTS regeneration (Qwen3 Clone)"

# Kill ComfyUI for Qwen3
pkill -f "comfyui/main.py" 2>/dev/null; sleep 3

# Fraise S00 — reclone with new dialogues + Avocat v2 ref
echo "  Fraise S00..."
rm -f projects/fraise_vs_avocat/segments/s00e01_presentation/0*_*.wav
python generate_storyboard.py --project fraise_vs_avocat --episode s00e01_presentation --skip-voice-ref --skip-image

# Fraise S01E01 — reclone with Avocat v2 ref
echo "  Fraise S01E01..."
rm -f projects/fraise_vs_avocat/segments/s01e01/0*_*.wav
python generate_storyboard.py --project fraise_vs_avocat --episode s01e01 --skip-voice-ref --skip-image

# Copy TTS to Option B and C dirs (remove old symlinks first)
for d in s00e01_optionB_seeds s00e01_optionC_poses; do
  rm -f "projects/fraise_vs_avocat/segments/$d"/0*_*.wav
  for f in projects/fraise_vs_avocat/segments/s00e01_presentation/0*_*.wav; do
    cp -L "$f" "projects/fraise_vs_avocat/segments/$d/$(basename "$f")"
  done
done
echo "  TTS synced to B/C"

echo "[PHASE 1] TTS done"

# ── PHASE 2: Fix Avocat Option B scene 4 image ──────────────
echo ""
echo "[PHASE 2] Fix Avocat Option B scene 4 image"

# Start ComfyUI
python comfyui/main.py --listen 127.0.0.1 --port 8188 --extra-model-paths-config comfyui/extra_model_paths.yaml &
COMFYUI_PID=$!
for i in $(seq 1 30); do sleep 2; curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1 && break; done

# Change seed for Avocat scene 4 in Option B
python -c "
import json
from pathlib import Path
p = Path('projects/fraise_vs_avocat/scripts/script_s00e01_optionB_seeds.json')
d = json.loads(p.read_text())
# Scene 4 = Avocat first, change seed from 760 to 763
for sc in d['scenes']:
    if sc['scene_id'] == 4:
        sc['image_seed'] = 763
        break
p.write_text(json.dumps(d, indent=2, ensure_ascii=False))
print('Seed updated')
"
# Delete old scene 4 and regenerate
rm -f projects/fraise_vs_avocat/segments/s00e01_optionB_seeds/scene_04.png
python generate_storyboard.py --project fraise_vs_avocat --episode s00e01_optionB_seeds --skip-voice-ref --skip-tts --low-res

echo "[PHASE 2] Image fix done"

# ── PHASE 3: LTX Video Renders ──────────────────────────────
echo ""
echo "[PHASE 3] LTX Video Renders"

# Helper function for LTX render
render_episode() {
    local PROJECT=$1
    local EPISODE=$2
    local SCRIPT=$3
    local LABEL=$4
    
    echo "  Rendering $LABEL..."
    python -c "
import sys, json
sys.path.insert(0, '.')
from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import LTXWorkflowBuilder
from shared.ffmpeg_utils import extract_last_frame, concat_segments, pad_audio_start
from pathlib import Path
import soundfile as sf, subprocess

client = ComfyUIClient()
project_dir = Path('projects/$PROJECT')
script = json.loads(Path('$SCRIPT').read_text())
seg_dir = project_dir / 'segments/$EPISODE'
out_dir = project_dir / 'output'
out_dir.mkdir(parents=True, exist_ok=True)

scenes = script.get('scenes', [])
w, h = 352, 640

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
        print(f'  SKIP {i}: no audio')
        continue
    
    padded = seg_dir / f'{i:03d}_{sid}_padded.wav'
    pad_audio_start(audio_path, padded, pad_seconds=0.5)
    info = sf.info(str(padded))
    
    scene_img = seg_dir / f'scene_{scene_id:02d}.png'
    if current_frame is None or scene_id != lines[max(0,i-1)]['_scene']['scene_id']:
        if scene_img.exists():
            current_frame = scene_img
        else:
            print(f'  SKIP {i}: no scene image')
            continue
    
    seg_path = seg_dir / f'{i:03d}_{sid}_ltx.mp4'
    if seg_path.exists():
        segment_videos.append(seg_path)
        frame = seg_dir / f'{i:03d}_lastframe.png'
        if frame.exists(): current_frame = frame
        continue
    
    ltx_prompt = sc.get('ltx_prompt', 'Character speaks with visible mouth movements. Static camera.')
    
    print(f'  [{i+1}/{len(lines)}] LTX {info.duration:.1f}s: {ln[\"text\"][:30]}...')
    client.free_memory()
    img_name = client.copy_to_input(current_frame, f'ov_{i:03d}_img.png')
    aud_name = client.copy_to_input(padded, f'ov_{i:03d}_aud.wav')
    
    builder = LTXWorkflowBuilder()
    prompt = (builder.set_image(img_name).set_audio(aud_name)
        .set_dimensions(w, h).set_duration(info.duration)
        .set_prompt(ltx_prompt).set_fps(30).build())
    
    result = client.queue(prompt, timeout=600)
    client.extract_latest_video(seg_path)
    segment_videos.append(seg_path)
    
    frame = seg_dir / f'{i:03d}_lastframe.png'
    extract_last_frame(seg_path, frame)
    current_frame = frame

if segment_videos:
    final = out_dir / '${LABEL}_final.mp4'
    print(f'  CONCAT {len(segment_videos)} -> {final.name}')
    
    list_file = final.parent / 'concat_list.txt'
    list_file.write_text(chr(10).join(f\"file '{s.resolve()}'\" for s in segment_videos))
    subprocess.run(['ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', str(list_file), '-c', 'copy', str(final)], capture_output=True)
    list_file.unlink()
    
    # Replace audio with clean concat of original TTS
    clean_parts = []
    import numpy as np
    for i, ln in enumerate(lines):
        sid = ln['speaker']
        af = seg_dir / f'{i:03d}_{sid}_padded.wav'
        if af.exists():
            data, sr = sf.read(str(af))
            clean_parts.append(data)
    if clean_parts:
        clean_audio = np.concatenate(clean_parts)
        clean_wav = final.parent / '${LABEL}_clean_audio.wav'
        sf.write(str(clean_wav), clean_audio, sr)
        final_clean = out_dir / '${LABEL}_final_clean.mp4'
        subprocess.run(['ffmpeg', '-y', '-i', str(final), '-i', str(clean_wav), '-c:v', 'copy', '-map', '0:v', '-map', '1:a', '-shortest', str(final_clean)], capture_output=True)
        print(f'  DONE: {final_clean.name}')
    
print('  Render complete')
"
}

# Fruits S00 — Options A, B, C
render_episode "fraise_vs_avocat" "s00e01_presentation" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_presentation.json" "s00e01_optionA"

render_episode "fraise_vs_avocat" "s00e01_optionB_seeds" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_optionB_seeds.json" "s00e01_optionB"

render_episode "fraise_vs_avocat" "s00e01_optionC_poses" \
  "projects/fraise_vs_avocat/scripts/script_s00e01_optionC_poses.json" "s00e01_optionC"

# Animaux S00 Présentation
render_episode "bebe_animaux" "s00e01_presentation" \
  "projects/bebe_animaux/scripts/script_s00e01_presentation.json" "s00e01_presentation"

# Animaux S01E01 "Le Secret de Kiwi"
render_episode "bebe_animaux" "s01e01" \
  "projects/bebe_animaux/script_s01e01.json" "s01e01_v3"

echo ""
echo "============================================================"
echo "  OVERNIGHT RUN COMPLETE — $(date)"
echo "============================================================"

#!/bin/bash
# Generate complete S01E02 for both projects (TTS + Images HD + LTX HD)
source .venv_comfyui/bin/activate

echo "============================================================"
echo "  S01E02 FULL GENERATION — $(date)"
echo "============================================================"

# ── PHASE 1: TTS (Qwen3 Clone) ──────────────────────────────
echo ""
echo "[PHASE 1] TTS — Qwen3 Clone from locked voice refs"
pkill -f "comfyui/main.py" 2>/dev/null; sleep 3

for proj_ep in \
  "fraise_vs_avocat:s01e02:projects/fraise_vs_avocat/scripts/script_s01e02.json:projects/fraise_vs_avocat/segments/s01e01" \
  "bebe_animaux:s01e02:projects/bebe_animaux/scripts/script_s01e02.json:projects/bebe_animaux/segments/s01e01"; do

  proj=$(echo $proj_ep | cut -d: -f1)
  ep=$(echo $proj_ep | cut -d: -f2)
  script=$(echo $proj_ep | cut -d: -f3)
  ref_dir=$(echo $proj_ep | cut -d: -f4)
  seg_dir="projects/$proj/segments/$ep"
  mkdir -p "$seg_dir"

  echo "  $proj $ep..."
  python -c "
import json, subprocess, soundfile as sf
from pathlib import Path

script = json.loads(Path('$script').read_text())
seg_dir = Path('$seg_dir')
ref_dir = Path('$ref_dir')

lines = [ln for sc in script['scenes'] for ln in sc['lines']]
print(f'    {len(lines)} lines to clone')

for i, ln in enumerate(lines):
    sid = ln['speaker']
    out = seg_dir / f'{i:03d}_{sid}.wav'
    ref = ref_dir / f'voice_ref_{sid}.wav'
    if not ref.exists():
        print(f'    [{i+1}] SKIP — no ref for {sid}')
        continue
    if out.exists() and out.stat().st_size > 100:
        # Check if text matches (file exists from old script)
        # Always regenerate since script changed
        pass
    print(f'    [{i+1}/{len(lines)}] {sid}: {ln[\"text\"][:35]}...')
    cmd = ['.venv_qwen_tts/bin/python', '04_tts/tts_qwen_clone.py',
           '--text', ln['text'], '--ref-audio', str(ref),
           '--language', 'French', '--output', str(out),
           '--temperature', '0.9', '--repetition-penalty', '1.05', '--seed', '42']
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        print(f'    FAILED: {result.stderr[-150:]}')
        continue
    info = sf.info(str(out))
    print(f'      -> {info.duration:.1f}s')
print('    Done')
"
done
echo "[PHASE 1] TTS done"

# ── PHASE 2: Images HD (Flux 2) ─────────────────────────────
echo ""
echo "[PHASE 2] Images HD (720x1280, Flux 2)"

python comfyui/main.py --listen 127.0.0.1 --port 8188 --extra-model-paths-config comfyui/extra_model_paths.yaml &
for i in $(seq 1 30); do sleep 2; curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1 && break; done
echo "  ComfyUI ready"

python generate_storyboard.py --project fraise_vs_avocat --episode s01e02 --skip-voice-ref --skip-tts 2>/dev/null
echo "  Fraise images done"

python generate_storyboard.py --project bebe_animaux --episode s01e02 --skip-voice-ref --skip-tts 2>/dev/null
echo "  Bebe images done"

echo "[PHASE 2] Images done"

# ── PHASE 3: LTX HD Renders ─────────────────────────────────
echo ""
echo "[PHASE 3] LTX HD Video Renders (720x1280, 30fps)"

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
from shared.ffmpeg_utils import extract_last_frame, pad_audio_start
from pathlib import Path
import soundfile as sf, subprocess, numpy as np

client = ComfyUIClient()
project_dir = Path('projects/$PROJECT')
script = json.loads(Path('$SCRIPT').read_text())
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
            print(f'  SKIP {i}: no scene image {scene_id}')
            continue

    seg_path = seg_dir / f'{i:03d}_{sid}_ltx_hd.mp4'
    if seg_path.exists() and seg_path.stat().st_size > 1000:
        segment_videos.append(seg_path)
        frame = seg_dir / f'{i:03d}_lastframe_hd.png'
        if frame.exists(): current_frame = frame
        print(f'  [{i+1}/{len(lines)}] cached')
        continue

    ltx_prompt = sc.get('ltx_prompt', 'Character speaks with visible mouth movements. Static camera.')

    print(f'  [{i+1}/{len(lines)}] HD LTX {info.duration:.1f}s: {ln[\"text\"][:30]}...')
    client.free_memory()
    img_name = client.copy_to_input(current_frame, f'ep2_{i:03d}_img.png')
    aud_name = client.copy_to_input(padded, f'ep2_{i:03d}_aud.wav')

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
        probe = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(final_clean)], capture_output=True, text=True)
        dur = float(probe.stdout.strip()) if probe.returncode == 0 else 0
        print(f'  DONE: {final_clean.name} ({dur:.1f}s, {final_clean.stat().st_size / 1e6:.1f} MB)')

print('  Render complete')
"
}

render_episode "fraise_vs_avocat" "s01e02" \
  "projects/fraise_vs_avocat/scripts/script_s01e02.json" "s01e02"

render_episode "bebe_animaux" "s01e02" \
  "projects/bebe_animaux/scripts/script_s01e02.json" "s01e02_v2"

echo ""
echo "============================================================"
echo "  S01E02 GENERATION COMPLETE — $(date)"
echo "============================================================"

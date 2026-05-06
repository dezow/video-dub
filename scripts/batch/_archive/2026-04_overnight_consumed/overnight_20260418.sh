#!/bin/bash
# Overnight pipeline 2026-04-18 — Zizi Fruits S01
# Order: TTS EP01 v3 (locked) → TTS EP02-08 (locked) → Flux EP07-08 images v4
# LTX is NOT in this overnight (user handles Fraise/Banane/Melon voices tomorrow).
set +u  # allow unset array keys in sub-scripts

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"

LOG_DIR=projects/fraise_vs_avocat
mkdir -p "$LOG_DIR"

say() { echo ""; echo "============ $(date +%H:%M:%S) $* ============"; }

# Ensure ComfyUI is dead for TTS phase
say "Phase 0: kill any lingering ComfyUI (TTS needs GPU)"
pkill -f "comfyui/main.py" 2>/dev/null || true
sleep 3

# Phase 1: TTS EP01_C v3 (locked speakers, ~6 min)
say "Phase 1: TTS EP01_C v3 (locked speakers: Grenadine/Cerise/Mangue/Ananas/Citron)"
bash scripts/batch/tts_ep01_all.sh >> "$LOG_DIR/_overnight_20260418.log" 2>&1

# Phase 2: TTS EP02-08 locked speakers (~47 min)
say "Phase 2: TTS EP02-EP08 (locked speakers only, skip Fraise/Banane/Melon)"
bash scripts/batch/tts_all_eps_locked.sh >> "$LOG_DIR/_overnight_20260418.log" 2>&1

# Phase 3: Start ComfyUI (for Flux)
say "Phase 3: Starting ComfyUI for Flux image batch"
bash launch_comfyui.sh > "$LOG_DIR/_overnight_comfyui.log" 2>&1 &
disown
# Wait for ComfyUI ready
until curl -s --max-time 2 http://127.0.0.1:8188/system_stats > /dev/null 2>&1; do sleep 3; done
echo "ComfyUI ready"

# Phase 4: Flux EP07+EP08 images v4 (~11h15)
say "Phase 4: Flux batch EP07+EP08 images with v4 smooth-body prompts"
source .venv/bin/activate
python scripts/batch/generate_zizifruits_images.py >> "$LOG_DIR/_overnight_flux.log" 2>&1

say "Overnight pipeline DONE"
# Final status report
for ep in 01 02 03 04 05 06 07 08; do
  n_wav=$(ls projects/fraise_vs_avocat/segments/s01e${ep}_C/line_*.wav 2>/dev/null | wc -l)
  n_png=$(ls projects/fraise_vs_avocat/segments/s01e${ep}_C/*.png 2>/dev/null | wc -l)
  echo "EP${ep}_C: $n_wav WAV | $n_png PNG"
done

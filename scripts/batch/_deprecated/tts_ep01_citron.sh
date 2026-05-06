#!/bin/bash
# TTS EP01_C Citron (scenes 7, 8, 19, 27)
# Per config_C.json: seed 500, temp 0.95, rep-pen 1.12
set -e

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"
OUT_DIR=projects/fraise_vs_avocat/segments/s01e01_C
REF_DIR=projects/fraise_vs_avocat/segments/voice_samples
CIT_REF="$REF_DIR/ref_citron_ytb15s.wav"
CIT_TXT="$(cat $REF_DIR/ref_citron_ytb15s_transcript.txt | tr -d '\n')"

source .venv_qwen_tts/bin/activate

gen_line() {
  local scene_idx=$1
  local disp_shot=$((scene_idx + 1))
  local out="$OUT_DIR/line_$(printf '%03d' $disp_shot)_citron.wav"
  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    echo "[SKIP] $out"; return 0
  fi
  local text=$(python3 -c "
import json, sys
sys.path.insert(0, '$ROOT')
from shared.tts_text_normalizer import normalize_acronyms_for_tts
d = json.load(open('projects/fraise_vs_avocat/script_s01e01_C.json'))
print(normalize_acronyms_for_tts(d['scenes'][$scene_idx]['lines'][0]['text']))
")
  echo "[GEN] scene $disp_shot (citron) → $(basename $out)"
  python 04_tts/tts_qwen_clone.py \
    --text "$text" \
    --ref-audio "$CIT_REF" \
    --ref-text "$CIT_TXT" \
    --language French \
    --output "$out" \
    --temperature 0.95 \
    --repetition-penalty 1.12 \
    --seed 500 2>&1 | tail -3

  # Trim 0.4s attack artifact (DA rule Zizi Fruits)
  if [ -f "" ] && [ $(stat -c %s "") -gt 100 ]; then
    local tmp="${out%.wav}.tmp.wav"
    ffmpeg -y -ss 0.2 -i "" -c:a pcm_s16le "" 2>/dev/null && mv "" ""
    echo "  [TRIM] 0.4s removed"
  fi
}

# Citron scenes: 7, 8, 19, 27 (0-indexed: 6, 7, 18, 26)
for idx in 6 7 18 26; do
  gen_line "$idx"
done

echo "[DONE] 4 Citron TTS"
ls -la "$OUT_DIR"/line_*_citron.wav 2>&1

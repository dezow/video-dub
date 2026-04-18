#!/bin/bash
# TTS EP01_C Grenadine (scenes 1,2,11,14,17) + Cerise (scenes 9,10,25)
# ICL mode with ref audio + transcript per character.
#
# Per config_C.json:
#   Grenadine: seed 700, temp 0.85, rep-pen 1.05
#   Cerise:    seed 600, temp 0.80, rep-pen 1.15
set -e

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"
OUT_DIR=projects/fraise_vs_avocat/segments/s01e01_C
REF_DIR=projects/fraise_vs_avocat/segments/voice_samples
GRE_REF="$REF_DIR/ref_grenadine_ytb13s.wav"
GRE_TXT="$(cat $REF_DIR/ref_grenadine_ytb13s_transcript.txt | tr -d '\n')"
CER_REF="$REF_DIR/ref_cerise_ytb15s.wav"
CER_TXT="$(cat $REF_DIR/ref_cerise_ytb15s_transcript.txt | tr -d '\n')"

source .venv_qwen_tts/bin/activate

# Helper: extract line text from EP01_C script
gen_line() {
  local scene_idx=$1      # 0-indexed
  local speaker=$2
  local seed=$3
  local temp=$4
  local reppen=$5
  local ref_audio=$6
  local ref_text=$7
  local disp_shot=$((scene_idx + 1))
  local out="$OUT_DIR/line_$(printf '%03d' $disp_shot)_${speaker}.wav"

  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    echo "[SKIP] $out already exists"
    return 0
  fi

  # Extract text + apply acronym normalizer
  local text=$(python3 -c "
import json, sys
sys.path.insert(0, '$ROOT')
from shared.tts_text_normalizer import normalize_acronyms_for_tts
d = json.load(open('projects/fraise_vs_avocat/script_s01e01_C.json'))
t = d['scenes'][$scene_idx]['lines'][0]['text']
print(normalize_acronyms_for_tts(t))
")

  echo "[GEN] scene $disp_shot ($speaker, seed=$seed) → $(basename $out)"
  echo "  text: ${text:0:80}..."

  python 04_tts/tts_qwen_clone.py \
    --text "$text" \
    --ref-audio "$ref_audio" \
    --ref-text "$ref_text" \
    --language French \
    --output "$out" \
    --temperature "$temp" \
    --repetition-penalty "$reppen" \
    --seed "$seed" 2>&1 | tail -3
}

# Grenadine scenes: 1, 2, 11, 14, 17 (0-indexed: 0, 1, 10, 13, 16)
for idx in 0 1 10 13 16; do
  gen_line "$idx" "grenadine" 700 0.85 1.05 "$GRE_REF" "$GRE_TXT"
done

# Cerise scenes: 9, 10, 25 (0-indexed: 8, 9, 24)
for idx in 8 9 24; do
  gen_line "$idx" "cerise" 600 0.80 1.15 "$CER_REF" "$CER_TXT"
done

echo "[DONE] 8 TTS generated in $OUT_DIR/"
ls -la "$OUT_DIR"/line_*_{grenadine,cerise}.wav 2>&1

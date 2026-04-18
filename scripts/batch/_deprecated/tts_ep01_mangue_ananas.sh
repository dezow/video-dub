#!/bin/bash
# TTS EP01_C Mangue (scenes 4,5,23,26) + Ananas (scenes 12,20)
# ICL mode. Per config_C.json:
#   Mangue: seed 400, temp 0.90, rep-pen 1.08
#   Ananas: seed 300, temp 1.00, rep-pen 1.05
set -e

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"
OUT_DIR=projects/fraise_vs_avocat/segments/s01e01_C
REF_DIR=projects/fraise_vs_avocat/segments/voice_samples
MAN_REF="$REF_DIR/ref_mangue_ytb15s.wav"
MAN_TXT="$(cat $REF_DIR/ref_mangue_ytb15s_transcript.txt | tr -d '\n')"
ANA_REF="$REF_DIR/ref_ananas_ytb15s.wav"
ANA_TXT="$(cat $REF_DIR/ref_ananas_ytb15s_transcript.txt | tr -d '\n')"

source .venv_qwen_tts/bin/activate

gen_line() {
  local scene_idx=$1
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

# Mangue scenes: 4, 5, 23, 26 (0-indexed: 3, 4, 22, 25)
for idx in 3 4 22 25; do
  gen_line "$idx" "mangue" 400 0.90 1.08 "$MAN_REF" "$MAN_TXT"
done

# Ananas scenes: 12, 20 (0-indexed: 11, 19)
for idx in 11 19; do
  gen_line "$idx" "ananas" 300 1.00 1.05 "$ANA_REF" "$ANA_TXT"
done

echo "[DONE] 6 TTS generated in $OUT_DIR/"
ls -la "$OUT_DIR"/line_*_{mangue,ananas}.wav 2>&1

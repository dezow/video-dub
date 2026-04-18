#!/bin/bash
# TTS EP02-EP08 pour les speakers avec voix lockées uniquement.
# Skip Fraise / Banane / Melon (voix à locker par user).
# Applique : max_tokens 2048 + trim 0.4s auto + params config_C.json.
set -e

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"
REF_DIR=projects/fraise_vs_avocat/segments/voice_samples

source .venv_qwen_tts/bin/activate

declare -A REF=(
  [grenadine]="$REF_DIR/ref_grenadine_ytb13s.wav"
  [cerise]="$REF_DIR/ref_cerise_ytb15s.wav"
  [mangue]="$REF_DIR/ref_mangue_ytb15s.wav"
  [ananas]="$REF_DIR/ref_ananas_ytb15s.wav"
  [citron]="$REF_DIR/ref_citron_ytb15s.wav"
)
declare -A TEMP=( [grenadine]=0.95 [cerise]=0.95 [mangue]=1.00 [ananas]=1.05 [citron]=1.05 )
declare -A REPPEN=( [grenadine]=1.05 [cerise]=1.05 [mangue]=1.03 [ananas]=1.05 [citron]=1.05 )
declare -A SEED=( [grenadine]=700 [cerise]=600 [mangue]=400 [ananas]=300 [citron]=500 )

gen_line() {
  local ep=$1
  local scene_idx=$2
  local speaker=$3
  local disp_shot=$((scene_idx + 1))
  local OUT_DIR="projects/fraise_vs_avocat/segments/s01e${ep}_C"
  local out="$OUT_DIR/line_$(printf '%03d' $disp_shot)_${speaker}.wav"

  # Skip speakers without locked ref
  if [ -z "${REF[$speaker]:-}" ]; then return 0; fi
  local ref="${REF[$speaker]}"
  local txt_file="${ref%.wav}_transcript.txt"
  if [ ! -f "$ref" ] || [ ! -f "$txt_file" ]; then return 0; fi
  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    echo "[SKIP EP${ep} s${disp_shot}] $out exists"
    return 0
  fi

  local ref_txt=$(cat "$txt_file" | tr -d '\n')
  local text=$(python3 -c "
import json, sys
sys.path.insert(0, '$ROOT')
from shared.tts_text_normalizer import normalize_acronyms_for_tts
d = json.load(open('projects/fraise_vs_avocat/script_s01e${ep}_C.json'))
print(normalize_acronyms_for_tts(d['scenes'][$scene_idx]['lines'][0]['text']))
")
  echo "[GEN EP${ep} s${disp_shot} ${speaker} T=${TEMP[$speaker]}] → $(basename $out)"

  python 04_tts/tts_qwen_clone.py \
    --text "$text" \
    --ref-audio "$ref" \
    --ref-text "$ref_txt" \
    --language French \
    --output "$out" \
    --temperature "${TEMP[$speaker]}" \
    --repetition-penalty "${REPPEN[$speaker]}" \
    --max-tokens 2048 \
    --seed "${SEED[$speaker]}" 2>&1 | tail -2

  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    local tmp="${out%.wav}.tmp.wav"
    if ffmpeg -y -ss 0.4 -i "$out" -c:a pcm_s16le "$tmp" 2>/dev/null; then
      mv "$tmp" "$out"
    fi
  fi
}

# Iterate EP02-EP08
for ep in 02 03 04 05 06 07 08; do
  echo ""
  echo "======== EP${ep} ========"
  mkdir -p "projects/fraise_vs_avocat/segments/s01e${ep}_C"
  python3 -c "
import json
d = json.load(open('projects/fraise_vs_avocat/script_s01e${ep}_C.json'))
for i, s in enumerate(d['scenes']):
    print(f'{i} {s[\"lines\"][0][\"speaker\"]}')
" | while read idx sp; do
    gen_line "$ep" "$idx" "$sp"
  done
done

echo ""
echo "======== TTS EP02-08 DONE ========"
for ep in 02 03 04 05 06 07 08; do
  n=$(ls projects/fraise_vs_avocat/segments/s01e${ep}_C/line_*.wav 2>/dev/null | wc -l)
  echo "EP${ep}_C: $n WAV"
done

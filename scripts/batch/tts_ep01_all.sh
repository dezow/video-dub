#!/bin/bash
# TTS EP01_C — TOUS les speakers avec voix lockées (v2 params aggressive).
# Drama brut TikTok : temp ↑, rep_pen ↓ sur les persos qui se répètent, max_tokens 2048 (fix stretch),
# trim 0.4s auto post-gen (attack artifact Qwen3).
#
# Refs + params per config_C.json (v2 2026-04-18).
set +u  # allow unset array keys (skip speakers without locked ref)

ROOT=/media/adam/ssd1to/ClaudeCode_video-dub
cd "$ROOT"
OUT_DIR=projects/fraise_vs_avocat/segments/s01e01_C
REF_DIR=projects/fraise_vs_avocat/segments/voice_samples

source .venv_qwen_tts/bin/activate

# speaker → (ref, temp, rep_pen, seed)
declare -A REF=(
  [grenadine]="$REF_DIR/ref_grenadine_ytb13s.wav"
  [cerise]="$REF_DIR/ref_cerise_ytb15s.wav"
  [mangue]="$REF_DIR/ref_mangue_ytb15s.wav"
  [ananas]="$REF_DIR/ref_ananas_ytb15s.wav"
  [citron]="$REF_DIR/ref_citron_ytb15s.wav"
)
declare -A TEMP=( [grenadine]=0.95 [cerise]=0.95 [mangue]=1.00 [ananas]=1.05 [citron]=1.05 [fraise]=1.00 [banane]=1.00 [melon]=0.90 )
declare -A REPPEN=( [grenadine]=1.05 [cerise]=1.05 [mangue]=1.03 [ananas]=1.05 [citron]=1.05 [fraise]=1.08 [banane]=1.05 [melon]=1.05 )
declare -A SEED=( [grenadine]=700 [cerise]=600 [mangue]=400 [ananas]=300 [citron]=500 [fraise]=200 [banane]=350 [melon]=450 )

gen_line() {
  local scene_idx=$1         # 0-indexed scene array position
  local speaker=$2
  local disp_shot=$((scene_idx + 1))
  local out="$OUT_DIR/line_$(printf '%03d' $disp_shot)_${speaker}.wav"
  local ref="${REF[$speaker]:-}"
  if [ -z "$ref" ]; then
    echo "[SKIP] $speaker: voice not locked yet (scene $disp_shot)"
    return 0
  fi
  local txt_file="${ref%.wav}_transcript.txt"
  if [ ! -f "$ref" ]; then
    echo "[SKIP] $speaker: ref $ref missing"
    return 0
  fi
  if [ ! -f "$txt_file" ]; then
    echo "[SKIP] $speaker: transcript $txt_file missing"
    return 0
  fi
  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    echo "[SKIP] $out already exists"
    return 0
  fi

  local ref_txt=$(cat "$txt_file" | tr -d '\n')
  local text=$(python3 -c "
import json, sys
sys.path.insert(0, '$ROOT')
from shared.tts_text_normalizer import normalize_acronyms_for_tts
d = json.load(open('projects/fraise_vs_avocat/script_s01e01_C.json'))
print(normalize_acronyms_for_tts(d['scenes'][$scene_idx]['lines'][0]['text']))
")
  echo "[GEN] scene $disp_shot ($speaker, seed=${SEED[$speaker]} temp=${TEMP[$speaker]} rp=${REPPEN[$speaker]}) → $(basename $out)"

  python 04_tts/tts_qwen_clone.py \
    --text "$text" \
    --ref-audio "$ref" \
    --ref-text "$ref_txt" \
    --language French \
    --output "$out" \
    --temperature "${TEMP[$speaker]}" \
    --repetition-penalty "${REPPEN[$speaker]}" \
    --max-tokens 2048 \
    --seed "${SEED[$speaker]}" 2>&1 | tail -3

  # Trim 0.4s attack artifact (règle feedback_voicedesign_quality.md)
  if [ -f "$out" ] && [ $(stat -c %s "$out") -gt 100 ]; then
    local tmp="${out%.wav}.tmp.wav"
    if ffmpeg -y -ss 0.2 -i "$out" -c:a pcm_s16le "$tmp" 2>/dev/null; then
      mv "$tmp" "$out"
      echo "  [TRIM] 0.4s attack removed"
    fi
  fi
}

# Run through all EP01_C scenes via readarray (avoids pipeline subshell bugs)
readarray -t LINES < <(python3 -c "
import json
d = json.load(open('projects/fraise_vs_avocat/script_s01e01_C.json'))
for i, s in enumerate(d['scenes']):
    print(f'{i} {s[\"lines\"][0][\"speaker\"]}')
")
for line in "${LINES[@]}"; do
  idx=$(echo "$line" | cut -d' ' -f1)
  sp=$(echo "$line" | cut -d' ' -f2)
  gen_line "$idx" "$sp"
done

echo ""
echo "[DONE] EP01_C TTS pass"
ls -la "$OUT_DIR"/line_*.wav 2>&1 | wc -l

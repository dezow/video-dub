#!/usr/bin/env bash
# Identity-preservation matrix for sosie Brigitte Macron — 2026-04-30
#
# Tests 3 strategies (A: strip-prompt + low strength, B: multi-ref PuLID,
# C: face-swap post-gen) on the same scene to compare identity fidelity.
#
# Run with steps=20 for speed (vs default 28). Final winner gets re-rendered
# at full quality.

set -euo pipefail
cd "$(dirname "$0")/../../.."

PYBIN=".venv/bin/python"
GEN="$PYBIN projects/sosie_instagram/scripts/generate_sosie_post.py --personality brigitte_macron"
SWAP="$PYBIN projects/sosie_instagram/scripts/face_swap.py"

REF2_WIKI="ref2_wikipedia_highres-official.png"   # v2/, 2.25 MP, Tier-1
REF1_JDF="ref1_jdf_webres-portrait.jpg"           # v2/, 1.5 MP, Tier-2
REF1_V1="ref1_closer_06_2024.jpg"                 # v1/, paparazzi, legacy

SEED=9090
STEPS=20
# Lowered from 1080×1352 (Insta) to 768×960 (4:5 ratio kept) to reduce
# attention-memory peak. Mistral text encoder + Flux2 transformer + PuLID
# already saturate 24 GB on RTX 3090; 1080 caused consecutive-OOM even with /free.
# Final winner gets re-rendered at 1080×1352 for production quality.
WIDTH=768
HEIGHT=960

log() { echo -e "\n\033[1;36m[$(date +%H:%M:%S)] $*\033[0m"; }

# Free ComfyUI's VRAM between gens. PuLID + Flux 2 Dev FP8 + Mistral text encoder
# fills ~21 GB on a 24 GB card; consecutive gens OOM unless we unload between.
# Unloading models adds ~30 s per sample (reload from disk) — acceptable tradeoff.
free_vram() {
  curl -s -X POST http://127.0.0.1:8188/free \
       -H "Content-Type: application/json" \
       -d '{"unload_models": true, "free_memory": true}' >/dev/null || true
  sleep 2
}

####################
# TEST A — strip prompt + low PuLID strength
# 1 scene × 2 char_blocks (MIN, MED) × 3 strengths = 6 samples
####################
log "=== Test A — strip-prompt × low-strength ==="

for VAR in MIN MED; do
  for STR in 0.5 0.7 0.9; do
    log "A: post_01 / variant=$VAR / strength=$STR / ref=$REF2_WIKI"
    free_vram
    $GEN --post post_01 --variant "$VAR" --pulid-ref "$REF2_WIKI" \
         --pulid-strength "$STR" --seed $SEED --steps $STEPS --width $WIDTH --height $HEIGHT
  done
done

####################
# TEST B — multi-ref PuLID averaging
# 1 scene × 2 multi-ref configs = 2 samples
####################
log "=== Test B — multi-ref PuLID averaging ==="

log "B: post_01 / 2-ref (Wiki+JDF) / strength=0.6 / variant=MED"
free_vram
$GEN --post post_01 --variant MED \
     --pulid-refs "$REF2_WIKI,$REF1_JDF" \
     --pulid-strength 0.6 --seed $SEED --steps $STEPS --width $WIDTH --height $HEIGHT

log "B: post_01 / 3-ref (Wiki+JDF+v1_closer) / strength=0.5 / variant=MED"
free_vram
$GEN --post post_01 --variant MED \
     --pulid-refs "$REF2_WIKI,$REF1_JDF,$REF1_V1" \
     --pulid-strength 0.5 --seed $SEED --steps $STEPS --width $WIDTH --height $HEIGHT

####################
# TEST C — face-swap post-generation
# 3 scenes × GEN char_block × no PuLID = 3 base samples + 3 swaps
####################
log "=== Test C — face-swap post-generation ==="

# Base scenes (no PuLID, neutral character_block GEN)
for POST in post_01 post_05 post_07; do
  log "C-base: $POST / variant=GEN / no PuLID"
  free_vram
  $GEN --post "$POST" --variant GEN --seed $SEED --steps $STEPS --width $WIDTH --height $HEIGHT
done

# Face-swap each base with ref2 Wikipedia
SOURCE="projects/sosie_instagram/_pulid_refs/v2/$REF2_WIKI"
SEG="projects/sosie_instagram/segments/brigitte_macron"

for ENTRY in "post_01:macarons_pierre_herme" "post_05:pilates_studio_post_workout" "post_07:luxembourg_automne_chair_iconique"; do
  POST="${ENTRY%%:*}"
  SLUG="${ENTRY#*:}"
  TARGET="$SEG/${POST}_${SLUG}_GEN_F.png"
  OUTPUT="$SEG/${POST}_${SLUG}_GEN_swap_F.png"
  log "C-swap: $TARGET → $OUTPUT"
  $SWAP --source "$SOURCE" --target "$TARGET" --output "$OUTPUT"
done

log "=== Matrix done. Total samples: 6 (A) + 2 (B) + 3 base + 3 swaps = 14 ==="
echo "Results in projects/sosie_instagram/segments/brigitte_macron/"
echo "Compare via the viewer at /sosie or /sosie/compare"

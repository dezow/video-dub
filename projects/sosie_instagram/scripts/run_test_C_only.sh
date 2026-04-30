#!/usr/bin/env bash
# Test C ONLY — face-swap post-gen pipeline, no PuLID required.
# Decouples identity from generation, side-steps the consecutive-PuLID OOM
# issue we hit in the full matrix on 24 GB.

set -euo pipefail
cd "$(dirname "$0")/../../.."

PYBIN=".venv/bin/python"
GEN="$PYBIN projects/sosie_instagram/scripts/generate_sosie_post.py --personality brigitte_macron"
SWAP="$PYBIN projects/sosie_instagram/scripts/face_swap.py"
SEG="projects/sosie_instagram/segments/brigitte_macron"
SOURCE="projects/sosie_instagram/_pulid_refs/v2/ref2_wikipedia_highres-official.png"

SEED=9090
STEPS=20
WIDTH=1080
HEIGHT=1352   # full Insta resolution — no PuLID = no OOM at 1080

log() { echo -e "\n\033[1;36m[$(date +%H:%M:%S)] $*\033[0m"; }

free_vram() {
  curl -s -X POST http://127.0.0.1:8188/free \
       -H "Content-Type: application/json" \
       -d '{"unload_models": true, "free_memory": true}' >/dev/null || true
  sleep 2
}

log "=== Test C — face-swap post-generation (3 base + 3 swaps) ==="

for POST in post_01 post_05 post_07; do
  log "C-base: $POST / variant=GEN / no PuLID @ 1080×1352"
  free_vram
  $GEN --post "$POST" --variant GEN --seed $SEED --steps $STEPS \
       --width $WIDTH --height $HEIGHT
done

log "--- Face-swap pass (CPU, ~1s each) ---"
for ENTRY in "post_01:macarons_pierre_herme" "post_05:pilates_studio_post_workout" "post_07:luxembourg_automne_chair_iconique"; do
  POST="${ENTRY%%:*}"
  SLUG="${ENTRY#*:}"
  TARGET="$SEG/${POST}_${SLUG}_GEN_F.png"
  OUTPUT="$SEG/${POST}_${SLUG}_GEN_swap_F.png"
  if [[ -f "$TARGET" ]]; then
    log "C-swap: $TARGET"
    .venv_comfyui/bin/python projects/sosie_instagram/scripts/face_swap.py \
        --source "$SOURCE" --target "$TARGET" --output "$OUTPUT" \
        --provider CPUExecutionProvider
  else
    echo "  ⚠ skipping — base not found: $TARGET"
  fi
done

log "=== Test C done. Compare _GEN_F.png (no identity) vs _GEN_swap_F.png (real face stamped) ==="

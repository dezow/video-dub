#!/bin/bash
# run_overnight.sh — Lance les épisodes de nuit
#
# Pré-requis : ComfyUI doit être lancé SANS --lowvram pour permettre
# le chargement/déchargement dynamique des modèles (TTS + LTX alternent sur le GPU)
#
# Usage :
#   bash run_overnight.sh
#
# Durée estimée :
#   fraise_vs_avocat s01e01 (12 lignes) : ~2h
#   fraise_vs_avocat s01e02 (23 lignes) : ~4h
#   bebe_animaux s01e01 (14 lignes) : ~2.5h
#   bebe_animaux s01e02 (26 lignes) : ~5h
#   Total : ~13.5h

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

export HF_HOME="/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/huggingface"
export TORCH_HOME="/media/adam/ssd1to/ClaudeCode_video-dub/workspace/.cache/torch"

# Kill any existing ComfyUI and restart WITHOUT --lowvram
pkill -f "python.*main.py" 2>/dev/null || true
sleep 3

echo "[overnight] Starting ComfyUI (dynamic VRAM mode)..."
source .venv_comfyui/bin/activate
python comfyui/main.py \
  --listen 127.0.0.1 --port 8188 \
  --extra-model-paths-config comfyui/extra_model_paths.yaml \
  > /tmp/comfyui_overnight.log 2>&1 &

# Wait for server
for i in $(seq 1 30); do
    sleep 2
    curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1 && break
done
echo "[overnight] ComfyUI ready"

# Run projects sequentially
echo "[overnight] Starting fraise_vs_avocat s01e01..."
python generate_project.py --project fraise_vs_avocat --episode s01e01 --skip-image --start-from 1 2>&1 | tee projects/fraise_vs_avocat/output/s01e01.log

echo "[overnight] Starting fraise_vs_avocat s01e02..."
python generate_project.py --project fraise_vs_avocat --episode s01e02 2>&1 | tee projects/fraise_vs_avocat/output/s01e02.log

echo "[overnight] Starting bebe_animaux s01e01..."
python generate_project.py --project bebe_animaux --episode s01e01 2>&1 | tee projects/bebe_animaux/output/s01e01.log

echo "[overnight] Starting bebe_animaux s01e02..."
python generate_project.py --project bebe_animaux --episode s01e02 2>&1 | tee projects/bebe_animaux/output/s01e02.log

echo "[overnight] ALL DONE $(date)"

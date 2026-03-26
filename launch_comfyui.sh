#!/bin/bash
# Launch ComfyUI standalone server
# Access at: http://localhost:8188

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

source .venv_comfyui/bin/activate

python comfyui/main.py \
  --listen 127.0.0.1 \
  --port 8188 \
  --extra-model-paths-config comfyui/extra_model_paths.yaml

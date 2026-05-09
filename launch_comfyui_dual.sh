#!/bin/bash
# Launch 2 ComfyUI instances pinned to GPU 0 and GPU 1 (dual-3090 config since 2026-05-07)
#
# Instance A: port 8188, GPU 0 (bottom card, PCIe x16, cooler workhorse)
# Instance B: port 8189, GPU 1 (top card, PCIe x4, runs warmer — secondary)
#
# Both share the same ComfyUI install + model cache. Only the queue/port differ.
#
# Use the existing single-GPU launch_comfyui.sh when you only need one instance
# (saves power, simpler debugging).

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Sanity: 2 GPUs visible?
N_GPUS=$(nvidia-smi --query-gpu=index --format=csv,noheader,nounits 2>/dev/null | wc -l)
if [ "$N_GPUS" -lt 2 ]; then
    echo "[launch_comfyui_dual] WARNING: only $N_GPUS GPU(s) detected, expected 2"
    echo "[launch_comfyui_dual] Falling back to single-instance launch on port 8188"
    exec ./launch_comfyui.sh
fi

echo "[launch_comfyui_dual] Spawning 2 instances …"
echo "[launch_comfyui_dual]   A: GPU 0 → http://127.0.0.1:8188"
echo "[launch_comfyui_dual]   B: GPU 1 → http://127.0.0.1:8189"

# Per-instance log files on the SSD (never on /tmp or OS disk)
LOG_A="$SCRIPT_DIR/projects/_comfyui_dual_A.log"
LOG_B="$SCRIPT_DIR/projects/_comfyui_dual_B.log"

# Instance A — GPU 0
CUDA_VISIBLE_DEVICES=0 \
    .venv_comfyui/bin/python comfyui/main.py \
        --listen 127.0.0.1 \
        --port 8188 \
        --extra-model-paths-config comfyui/extra_model_paths.yaml \
        > "$LOG_A" 2>&1 &
PID_A=$!
echo "[launch_comfyui_dual] A pid=$PID_A → $LOG_A"

# Instance B — GPU 1
CUDA_VISIBLE_DEVICES=1 \
    .venv_comfyui/bin/python comfyui/main.py \
        --listen 127.0.0.1 \
        --port 8189 \
        --extra-model-paths-config comfyui/extra_model_paths.yaml \
        > "$LOG_B" 2>&1 &
PID_B=$!
echo "[launch_comfyui_dual] B pid=$PID_B → $LOG_B"

# Forward SIGTERM/SIGINT so a single Ctrl-C kills both
cleanup() {
    echo "[launch_comfyui_dual] cleaning up (pid_A=$PID_A pid_B=$PID_B) …"
    kill -TERM "$PID_A" "$PID_B" 2>/dev/null
    wait
}
trap cleanup INT TERM

wait

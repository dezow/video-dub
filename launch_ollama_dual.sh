#!/usr/bin/env bash
# Launch dual Ollama endpoints for vision captioning + matching workloads.
#
# - 11434 / GPU 0 : kept as-is (system service `/etc/systemd/system/ollama.service`)
# - 11435 / GPU 1 : spawned here as the current user (adam) with explicit CUDA_VISIBLE_DEVICES=1
#
# Why two endpoints rather than `OLLAMA_NUM_PARALLEL=4` on a single one :
# gemma3:12b is small enough to fit on ONE GPU (~11 GB), so a second instance
# on the other GPU gives true data-parallel (round-robin per-request), measured
# 2.0× throughput vs single-endpoint (see memory/tech_ollama_dual.md).
#
# Pitfalls handled :
# - The adam instance is started with OLLAMA_NUM_PARALLEL=1 → keeps `--ctx-size`
#   small enough for full GPU offload (49 layers). With parallel=2 ctx=8192,
#   Ollama auto-decides 1 layer must go to CPU on the PCIe x4 GPU 1 — kills
#   throughput by ~10× because every token traverses PCIe to CPU. The client
#   script (`scripts/stock/04_vision_caption.py`) also passes `num_gpu=49` in
#   request options as defense-in-depth.
# - OLLAMA_KEEP_ALIVE=24h prevents model unload between bursts.
#
# Usage :
#   bash launch_ollama_dual.sh           # idempotent — won't relaunch if 11435 already up
#   bash launch_ollama_dual.sh --restart # kill existing adam ollama first
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$PROJECT_ROOT/workspace/logs"

# Step 1 — ensure system ollama (11434/GPU 0) is up. We don't control it (root-managed),
# just check it's responding.
if ! curl -sf --max-time 3 http://127.0.0.1:11434/api/tags > /dev/null; then
    echo "✗ System ollama on 11434 not responding. Check 'sudo systemctl status ollama'." >&2
    exit 1
fi
echo "✓ System ollama OK on 11434 (GPU 0)"

# Step 2 — handle the adam ollama on 11435.
# Restart if --restart flag passed OR if endpoint is currently dead.
EXISTING_PID=""
if pgrep -u "$USER" -f "ollama serve" > /dev/null 2>&1; then
    EXISTING_PID=$(pgrep -u "$USER" -f "ollama serve" | head -1)
fi

NEED_LAUNCH=1
if [[ -n "$EXISTING_PID" ]] && curl -sf --max-time 3 http://127.0.0.1:11435/api/tags > /dev/null; then
    if [[ "${1:-}" == "--restart" ]]; then
        echo "Restarting adam ollama (PID $EXISTING_PID)…"
        kill -TERM "$EXISTING_PID" 2>/dev/null || true
        sleep 3
        kill -0 "$EXISTING_PID" 2>/dev/null && kill -KILL "$EXISTING_PID"
        sleep 2
    else
        echo "✓ Adam ollama already running on 11435 (PID $EXISTING_PID), skip launch."
        NEED_LAUNCH=0
    fi
fi

if [[ $NEED_LAUNCH -eq 1 ]]; then
    TS=$(date +%Y%m%d_%H%M%S)
    LOG="$PROJECT_ROOT/workspace/logs/ollama_11435_${TS}.log"
    echo "Launching adam ollama → port 11435 / GPU 1 / parallel=1 / log=$LOG"
    OLLAMA_HOST=127.0.0.1:11435 \
      CUDA_VISIBLE_DEVICES=1 \
      OLLAMA_MODELS=/usr/share/ollama/.ollama/models \
      OLLAMA_NUM_PARALLEL=1 \
      OLLAMA_KEEP_ALIVE=24h \
      nohup ollama serve > "$LOG" 2>&1 &
    PID=$!
    echo "$PID" > "$PROJECT_ROOT/workspace/.cache/ollama_11435.pid"
    echo "  PID=$PID"
    sleep 5
fi

# Step 3 — warm up both endpoints with num_gpu=49 to force full-GPU runner reload
# (without this, the GPU 1 runner will auto-offload 1 layer to CPU on first prod request).
echo "Warming up both endpoints (forces full GPU offload)…"
python3 - <<'PY'
import base64, json, time, urllib.request
from pathlib import Path

ROOT = Path("/media/adam/ssd1to/ClaudeCode_video-dub")
thumbs = list((ROOT / "workspace/.cache/stock_thumbs").rglob("*.png"))[:1]
if not thumbs:
    print("  (no thumb cache, skipping warmup)")
    raise SystemExit

img = base64.b64encode(thumbs[0].read_bytes()).decode()
body = json.dumps({
    "model": "gemma3:12b",
    "prompt": "Describe in 5 words.",
    "images": [img], "stream": False,
    "options": {"num_predict": 16, "temperature": 0.0, "num_gpu": 49},
}).encode()

for port in (11434, 11435):
    t0 = time.time()
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/api/generate", body, timeout=120).read()
        print(f"  port {port} warmed in {time.time()-t0:.1f}s")
    except Exception as e:
        print(f"  port {port} WARM FAILED: {e}")
PY

echo ""
echo "Runner state :"
ps -eo pid,user,cmd | grep "ollama runner" | grep -v grep | awk '{print "  "$1" "$2" "substr($0, index($0, "--ctx"))}'
echo ""
echo "Done. Round-robin via:  OLLAMA_HOSTS=127.0.0.1:11434,127.0.0.1:11435"

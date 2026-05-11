#!/bin/bash
# Clone CC0 illustration repos (Open Peeps, Humaaans, Open Doodles, etc.)
set -e
cd /media/adam/ssd1to/ClaudeCode_video-dub

RAW="workspace/.cache/stock/S/_raw_clones"
LOG="workspace/logs/stock"
mkdir -p "$RAW" "$LOG"

clone_repo() {
  local name="$1"; local url="$2"
  if [ -d "$RAW/$name" ]; then
    echo "[$name] already cloned, skipping"
    return
  fi
  echo "[$name] cloning $url"
  git clone --depth 1 "$url" "$RAW/$name" > "$LOG/${name}_clone.log" 2>&1 &
}

# Modular character builders (CC0)
clone_repo open_peeps      https://github.com/CGoIT/openpeeps.git
clone_repo humaaans        https://github.com/pablostanley/humaaans.git
clone_repo open_doodles    https://github.com/lukekoz/open-doodles.git
# Note: open-doodles official source is https://opendoodles.com/ — github mirrors exist

wait
echo "ILLUSTRATIONS CLONE DONE $(date)"

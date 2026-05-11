#!/bin/bash
# Mass-clone icon repos to workspace/.cache/stock/I/_raw_clones/
# Then we'll extract just the SVGs to the named subdirs.
set -e
cd /media/adam/ssd1to/ClaudeCode_video-dub

RAW="workspace/.cache/stock/I/_raw_clones"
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

# Pair 1: small/medium repos (parallel)
clone_repo lucide          https://github.com/lucide-icons/lucide.git
clone_repo heroicons       https://github.com/tailwindlabs/heroicons.git
clone_repo feather         https://github.com/feathericons/feather.git
clone_repo iconoir         https://github.com/iconoir-icons/iconoir.git
clone_repo bootstrap-icons https://github.com/twbs/icons.git
clone_repo tabler          https://github.com/tabler/tabler-icons.git
clone_repo phosphor-core   https://github.com/phosphor-icons/core.git
clone_repo remixicon       https://github.com/Remix-Design/RemixIcon.git

wait
echo "PAIR 1 DONE $(date)"

# Material Symbols is huge (~1.5 GB), separate
clone_repo material        https://github.com/google/material-design-icons.git
wait
echo "ALL DONE $(date)"

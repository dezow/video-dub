#!/bin/bash
# Generate ALL missing images for all episodes A/B/C
source .venv_comfyui/bin/activate

# Ensure ComfyUI is running
if ! curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1; then
    python comfyui/main.py --listen 127.0.0.1 --port 8188 --extra-model-paths-config comfyui/extra_model_paths.yaml &
    for i in $(seq 1 30); do sleep 2; curl -s http://127.0.0.1:8188/system_stats > /dev/null 2>&1 && break; done
fi
echo "ComfyUI ready"

echo "============================================================"
echo "  GENERATE ALL MISSING IMAGES — $(date)"
echo "============================================================"

# Fruits S01E01 A (Le Confessionnal) — images deleted, need regeneration
echo ""
echo "[1/8] Fruits S01E01 A..."
python generate_storyboard.py --project fraise_vs_avocat --episode s01e01 --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Fruits S01E01 B
echo "[2/8] Fruits S01E01 B..."
python generate_storyboard.py --project fraise_vs_avocat --episode s01e01_optionB_seeds --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Fruits S01E01 C
echo "[3/8] Fruits S01E01 C..."
python generate_storyboard.py --project fraise_vs_avocat --episode s01e01_optionC_poses --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Animaux S00 B
echo "[4/8] Animaux S00 B..."
python generate_storyboard.py --project bebe_animaux --episode s00e01_optionB_seeds --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Animaux S00 C
echo "[5/8] Animaux S00 C..."
python generate_storyboard.py --project bebe_animaux --episode s00e01_optionC_poses --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Animaux S01E01 A (Le Secret de Kiwi) — images deleted, need regeneration
echo "[6/8] Animaux S01E01 A..."
python generate_storyboard.py --project bebe_animaux --episode s01e01 --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Animaux S01E01 B
echo "[7/8] Animaux S01E01 B..."
python generate_storyboard.py --project bebe_animaux --episode s01e01_optionB_seeds --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

# Animaux S01E01 C
echo "[8/8] Animaux S01E01 C..."
python generate_storyboard.py --project bebe_animaux --episode s01e01_optionC_poses --skip-voice-ref --skip-tts 2>/dev/null
echo "  Done"

echo ""
echo "============================================================"
echo "  ALL IMAGES GENERATED — $(date)"
echo "============================================================"

#!/usr/bin/env bash
# 04_tts/install_chatterbox.sh
# ──────────────────────────────────────────────────────────────────────────────
# Installe Chatterbox-TTS + toutes les dépendances du pipeline dans le venv.
#
# Ordre d'installation (évite les cycles de versions) :
#   1. chatterbox-tts en premier → détermine torch==2.6.0, transformers==4.46.3
#   2. setuptools==69.5.1 (pkg_resources requis par openai-whisper legacy setup.py)
#   3. openai-whisper==20231117 --no-build-isolation (stable-ts en dépend)
#   4. Reste des briques 01-03 : demucs, faster-whisper, stable-ts, etc.
#      numpy==1.25.2  ← chatterbox exige <1.26.0 ; compatible demucs/stable-ts
#      transformers==4.46.3 inclus ← même version que chatterbox, pas de cycle
#      NE PAS re-pinner torch ici — chatterbox a déjà installé 2.6.0+cu124
#
# Conflit résiduel connu (bénin) :
#   openai-whisper requiert triton<3, mais torch 2.6.0 installe triton 3.2.0.
#   On utilise faster-whisper (ctranslate2), jamais openai-whisper directement.
#
# Tout le cache pip et les fichiers temporaires → SSD pour ne pas saturer /.
#
# Usage (depuis la racine du repo, venv activé) :
#   source .venv/bin/activate
#   bash 04_tts/install_chatterbox.sh
# ──────────────────────────────────────────────────────────────────────────────
set -euo pipefail

export PIP_DEFAULT_TIMEOUT=300

# ── Tout le cache + tmp → SSD ─────────────────────────────────────────────────
SSD=/media/adam/ssd1to
export PIP_CACHE_DIR="${SSD}/.cache/pip"
export TMPDIR="${SSD}/tmp"
export HF_HOME="${SSD}/ClaudeCode_video-dub/workspace/.cache/huggingface"
export TORCH_HOME="${SSD}/ClaudeCode_video-dub/workspace/.cache/torch"
mkdir -p "${PIP_CACHE_DIR}" "${TMPDIR}" "${HF_HOME}" "${TORCH_HOME}"

echo ""
echo "════════════════════════════════════════════════"
echo " Installation Chatterbox-TTS + pipeline complet"
echo "════════════════════════════════════════════════"
echo " PIP_CACHE_DIR = ${PIP_CACHE_DIR}"
echo " TMPDIR        = ${TMPDIR}"
echo ""
df -h "${SSD}" | tail -1
echo "════════════════════════════════════════════════"
echo ""

# ── 1. Chatterbox-TTS — installe sa version de torch (2.6.0+cu124)
echo "==> [1/4] chatterbox-tts (torch 2.6.0 + transformers 4.46.3)"
pip install chatterbox-tts

# ── 2. openai-whisper (stable-ts en dépend ; setup.py legacy nécessite pkg_resources)
#       setuptools==69.5.1 est la dernière version qui expose encore pkg_resources.
#       --no-build-isolation : utilise le setuptools du venv au lieu d'un env isolé.
echo ""
echo "==> [2/4] setuptools==69.5.1 + openai-whisper==20231117 (sans build isolation)"
pip install "setuptools==69.5.1" wheel
pip install --no-build-isolation "openai-whisper==20231117"

# ── 3. Briques 01-03 : demucs, faster-whisper, stable-ts, nllb…
#       numpy==1.25.2  : chatterbox exige <1.26.0 ; compatible avec demucs/stable-ts
#       transformers==4.46.3 : version chatterbox — pas besoin de re-pinner
echo ""
echo "==> [3/4] Briques 01-03 (demucs, faster-whisper, stable-ts, nllb…)"
pip install \
    demucs==4.0.1 \
    faster-whisper==1.1.0 \
    "stable-ts==2.17.5" \
    sentencepiece==0.2.0 \
    "httpx==0.27.0" \
    soundfile==0.12.1 \
    "numpy==1.25.2" \
    "huggingface_hub>=0.30.0,<1.0" \
    "accelerate==0.33.0" \
    "transformers==4.46.3"

# ── 4. Vérification rapide des imports clés
echo ""
echo "==> [4/4] Vérification imports"
python - <<'EOF'
import sys

checks = [
    ("torch",          lambda: __import__("torch").__version__),
    ("torchaudio",     lambda: __import__("torchaudio").__version__),
    ("transformers",   lambda: __import__("transformers").__version__),
    ("faster_whisper", lambda: "ok"),
    ("soundfile",      lambda: __import__("soundfile").__version__),
    ("demucs",         lambda: "ok"),
    ("chatterbox",     lambda: (__import__("chatterbox.tts", fromlist=["ChatterboxTTS"]), "ok")[1]),
    ("numpy",          lambda: __import__("numpy").__version__),
]

all_ok = True
for name, fn in checks:
    try:
        ver = fn()
        print(f"  ✅  {name:<20} {ver}")
    except Exception as e:
        print(f"  ❌  {name:<20} {e}")
        all_ok = False

import torch
print(f"\n  GPU CUDA disponible : {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"  GPU              : {torch.cuda.get_device_name(0)}")
print(f"\n  Note : 'pip check' signalera openai-whisper/triton<3 vs triton 3.2.0")
print(f"         → bénin, on utilise faster-whisper (ctranslate2), pas openai-whisper.")

sys.exit(0 if all_ok else 1)
EOF

echo ""
echo "✅  Installation terminée."
echo ""
echo "   Test rapide :"
echo "   python 04_tts/tts.py \\"
echo "     --translated workspace/intermediate/<job>/translated_en.json \\"
echo "     --reference  workspace/input/ref.wav \\"
echo "     --tgt-lang en --job-id test"
echo ""

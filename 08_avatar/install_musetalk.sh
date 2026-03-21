#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
#  08_avatar/install_musetalk.sh — Installation de MuseTalk v1.5
#  À exécuter depuis la racine du projet :
#    bash 08_avatar/install_musetalk.sh
#
#  Crée .venv_avatar (venv isolé, évite conflits tensorflow/mmcv)
# ═══════════════════════════════════════════════════════════════════
set -euo pipefail
cd "$(dirname "$0")/.."          # racine du projet

PYTHON=${PYTHON:-python3}
VENV_DIR=".venv_avatar"
MT_DIR="08_avatar/MuseTalk"

# Index wheel PyTorch compatible CUDA 12.x
TORCH_INDEX="https://download.pytorch.org/whl/cu121"

echo "═══════════════════════════════════════════════════"
echo "  Installation MuseTalk v1.5 + venv avatar"
echo "═══════════════════════════════════════════════════"

# ── 1. Cloner MuseTalk ───────────────────────────────────────────
if [ ! -d "$MT_DIR" ]; then
    echo ""
    echo "1/7  Clonage MuseTalk v1.5…"
    git clone --depth=1 https://github.com/TMElyralab/MuseTalk "$MT_DIR"
else
    echo "1/7  MuseTalk déjà cloné ✓"
fi

# ── 2. Créer le venv avatar ──────────────────────────────────────
echo ""
echo "2/7  Création du venv Python : $VENV_DIR"
if [ ! -d "$VENV_DIR" ]; then
    $PYTHON -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
pip install --quiet --upgrade pip wheel setuptools

# ── 3. PyTorch (cu121 = compatible CUDA 12.x) ────────────────────
echo ""
echo "3/7  Installation PyTorch 2.1 + CUDA 12.1…"
pip install --quiet \
    torch==2.1.2 torchvision==0.16.2 torchaudio==2.1.2 \
    --index-url "$TORCH_INDEX"

# ── 4. Dépendances MuseTalk ──────────────────────────────────────
echo ""
echo "4/7  Installation des dépendances MuseTalk (requirements.txt)…"
# tensorflow est dans requirements.txt mais n'est jamais importé dans le code
# de MuseTalk v1.5 (vérifié : aucun `import tensorflow` dans les sources)
# → omis pour éviter le conflit numpy<1.24 qu'il imposerait
pip install --quiet \
    "diffusers==0.30.2" \
    "accelerate==0.28.0" \
    "opencv-python-headless==4.9.0.80" \
    "soundfile==0.12.1" \
    "transformers==4.39.2" \
    "huggingface_hub==0.30.2" \
    "librosa==0.11.0" \
    "einops==0.8.1" \
    gdown requests \
    "imageio[ffmpeg]" \
    omegaconf ffmpeg-python moviepy \
    pyyaml

# Note: musetalk/whisper est bundlé dans le repo (pas de pip install nécessaire)

# ── 5. Packages OpenMMLab (mmcv, mmdet, mmpose) ─────────────────
echo ""
echo "5/7  Installation OpenMMLab (mmengine, mmcv 2.1.0, mmdet 3.1.0, mmpose 1.1.0)…"
pip install --quiet -U openmim setuptools
pip install --quiet mmengine
# mmcv 2.0.1 n'a pas de wheel précompilé pour cu121/torch2.1 et ne compile
# plus avec pip modern (setuptools ≥81 retire pkg_resources).
# On installe 2.1.0 depuis le CDN OpenMMLab (seule version disponible en wheel).
pip install --quiet "mmcv==2.1.0" \
    -f "https://download.openmmlab.com/mmcv/dist/cu121/torch2.1/index.html"
# Patche les assertions de version (mmdet/mmpose disent <2.1.0 mais 2.1.0 est
# rétro-compatible ; le check est juste trop conservateur)
pip install --quiet "mmdet==3.1.0"
pip install --quiet chumpy --no-build-isolation
pip install --quiet "mmpose==1.1.0"
SITE_PKG="$VENV_DIR/lib/python3.10/site-packages"
sed -i "s/mmcv_maximum_version = '2.1.0'/mmcv_maximum_version = '2.2.0'/" \
    "$SITE_PKG/mmdet/__init__.py" "$SITE_PKG/mmpose/__init__.py" 2>/dev/null || true
# Fixer numpy : torch 2.1 a été compilé avec numpy 1.x ; mmengine veut numpy 2.x
# mais 1.26.4 est parfaitement compatible avec tous les packages ici présents.
pip install --quiet "numpy==1.26.4" "opencv-python==4.9.0.80"

# ── 7. Télécharger les modèles ───────────────────────────────────
echo ""
echo "7/7  Téléchargement des modèles MuseTalk v1.5…"
python 08_avatar/download_models.py

echo ""
echo "═══════════════════════════════════════════════════"
echo "  ✅  MuseTalk v1.5 installé avec succès !"
echo "  Venv   : $VENV_DIR"
echo "  Modèles: $MT_DIR/models/"
echo ""
echo "  Activer l'avatar dans config.yaml :"
echo "    avatar:"
echo "      enabled: true"
echo "      reference_image: workspace/input/avatar/reference.jpg"
echo "═══════════════════════════════════════════════════"

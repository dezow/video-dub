#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════════
#  09_echomimic/install_echomimic.sh — Installation EchoMimic V2
#  A exécuter depuis la racine du projet :
#    bash 09_echomimic/install_echomimic.sh
#
#  Crée .venv_echomimic (venv isolé, torch 2.5.1 / CUDA 12.4)
# ═══════════════════════════════════════════════════════════════════
set -euo pipefail
cd "$(dirname "$0")/.."          # racine du projet

PYTHON=${PYTHON:-python3}
VENV_DIR=".venv_echomimic"
EMI_DIR="09_echomimic/EchoMimicV2"

TORCH_INDEX="https://download.pytorch.org/whl/cu124"

echo "═══════════════════════════════════════════════════"
echo "  Installation EchoMimic V2 + venv echomimic"
echo "═══════════════════════════════════════════════════"

# ── 1. EchoMimicV2 déjà cloné à l'étape précédente ──────────────
if [ ! -d "$EMI_DIR" ]; then
    echo ""
    echo "1/6  Clonage EchoMimic V2…"
    git clone --depth=1 https://github.com/antgroup/echomimic_v2 "$EMI_DIR"
else
    echo "1/6  EchoMimic V2 déjà cloné ✓"
fi

# ── 2. Créer le venv echomimic ───────────────────────────────────
echo ""
echo "2/6  Création du venv Python : $VENV_DIR"
if [ ! -d "$VENV_DIR" ]; then
    $PYTHON -m venv "$VENV_DIR"
fi
source "$VENV_DIR/bin/activate"
pip install --quiet --upgrade pip wheel
# Fixer setuptools < 81 : le package 'clip' dans requirements.txt utilise
# pkg_resources qui a été retiré de setuptools >= 81
pip install --quiet "setuptools<81"

# ── 3. PyTorch 2.5.1 (cu124) ────────────────────────────────────
echo ""
echo "3/6  Installation PyTorch 2.5.1 + CUDA 12.4…"
pip install --quiet \
    torch==2.5.1 torchvision==0.20.1 torchaudio==2.5.1 \
    xformers==0.0.28.post3 \
    --index-url "$TORCH_INDEX"

# ── 4. Dépendances EchoMimic V2 ─────────────────────────────────
echo ""
echo "4/6  Installation des dépendances EchoMimic V2…"

# openai/CLIP a un setup.py qui utilise pkg_resources (retiré dans setuptools>=81).
# L'isolation de build pip crée un env temporaire avec setuptools récent → erreur.
# Solution : installer CLIP sans isolation de build, en utilisant nos propres setuptools.
pip install --quiet "setuptools<81"
pip install --quiet --no-build-isolation \
    "clip @ https://github.com/openai/CLIP/archive/d50d76daa670286dd6cacf3bcd80b5e4823fc8e1.zip"

# Installer le reste de requirements.txt en excluant la ligne clip
# (torchao n'est utilisé que dans app.py/Gradio, pas dans infer_acc.py — omis)
grep -v "^clip" "$EMI_DIR/requirements.txt" | pip install --quiet -r /dev/stdin
pip install --quiet --no-deps facenet_pytorch==2.6.0
pip install --quiet pyyaml huggingface_hub

# Fixer numpy (requirements.txt pin numpy==1.26.4, compatibilité torch 2.5)
pip install --quiet "numpy==1.26.4"

# ── 5. Télécharger les modèles ───────────────────────────────────
echo ""
echo "5/6  Téléchargement des modèles EchoMimic V2…"
python 09_echomimic/download_models.py

# ── 6. Vérification ─────────────────────────────────────────────
echo ""
echo "6/6  Vérification de l'installation…"
python -c "import torch; print(f'   torch {torch.__version__}, CUDA: {torch.cuda.is_available()}')"
python -c "import diffusers; print(f'   diffusers {diffusers.__version__}')"
python -c "import onnxruntime; print(f'   onnxruntime {onnxruntime.__version__}')"

echo ""
echo "═══════════════════════════════════════════════════"
echo "  EchoMimic V2 installé avec succès !"
echo "  Venv   : $VENV_DIR"
echo "  Modèles: $EMI_DIR/pretrained_weights/"
echo ""
echo "  Activer dans config.yaml :"
echo "    echomimic:"
echo "      enabled: true"
echo "      reference_image: workspace/input/avatar/reference_echomimic.jpg"
echo "═══════════════════════════════════════════════════"

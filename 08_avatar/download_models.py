"""
08_avatar/download_models.py — Téléchargement des modèles MuseTalk v1.5
────────────────────────────────────────────────────────────────────────
Suit exactement le script officiel download_weights.sh de MuseTalk.

Usage (depuis la racine du projet) :
    python 08_avatar/download_models.py

Les modèles sont placés dans 08_avatar/MuseTalk/models/
(chemin relatif attendu par les scripts d'inférence MuseTalk).
"""
import os
import sys
import subprocess
import urllib.request
from pathlib import Path

ROOT       = Path(__file__).resolve().parent.parent
AVATAR_DIR = Path(__file__).resolve().parent
MT_DIR     = AVATAR_DIR / "MuseTalk"
MODELS_DIR = MT_DIR / "models"

# Rediriger le cache HF vers workspace/.cache/
HF_CACHE = ROOT / "workspace" / ".cache" / "huggingface"
HF_CACHE.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("HF_HOME", str(HF_CACHE))


def _hf_download(repo_id: str, local_dir: Path, include: list[str] | None = None):
    """
    Télécharge depuis HuggingFace.

    Note importante sur les paths :
    snapshot_download préserve la structure du dépôt HF à l'intérieur de local_dir.
    Ex: snapshot_download("TMElyralab/MuseTalk", local_dir=MODELS_DIR,
                          allow_patterns=["musetalk/*"])
    → fichiers placés dans MODELS_DIR/musetalk/musetalk.json  (chemin préservé)

    Donc pour les sous-dossiers du repo MuseTalk, on passe local_dir=MODELS_DIR
    et allow_patterns filtre les fichiers voulus.
    Pour les autres dépôts (sd-vae, whisper…), local_dir = sous-dossier cible.
    """
    local_dir.mkdir(parents=True, exist_ok=True)
    from huggingface_hub import snapshot_download
    kwargs: dict = {"local_dir": str(local_dir)}
    if include:
        kwargs["allow_patterns"] = include
    snapshot_download(repo_id, **kwargs)


def _wget(url: str, dst: Path):
    """Télécharge un fichier via urllib (avec fallback curl)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 1000:
        print(f"   ✓  {dst.name} (déjà présent)")
        return
    print(f"   ↓  {url.split('/')[-1]}…", end=" ", flush=True)
    try:
        urllib.request.urlretrieve(url, str(dst))
        print(f"✓  ({dst.stat().st_size // 1024 // 1024} Mo)")
    except Exception:
        print(f"⚠ urllib échoué, fallback curl…")
        subprocess.run(["curl", "-L", url, "-o", str(dst)], check=True)


def _gdown(file_id: str, dst: Path):
    """Télécharge depuis Google Drive via gdown."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 1000:
        print(f"   ✓  {dst.name} (déjà présent)")
        return
    print(f"   ↓  Google Drive {file_id}…")
    subprocess.run([sys.executable, "-m", "gdown", "--id", file_id, "-O", str(dst)], check=True)


if __name__ == "__main__":
    if not MT_DIR.exists():
        print(f"❌  MuseTalk non cloné. Exécutez : bash 08_avatar/install_musetalk.sh")
        sys.exit(1)

    print(f"\n📦  Téléchargement des modèles MuseTalk v1.5")
    print(f"   Destination : {MODELS_DIR}\n")

    # Créer les sous-dossiers
    for d in ["musetalk", "musetalkV15", "dwpose", "face-parse-bisent", "sd-vae", "whisper"]:
        (MODELS_DIR / d).mkdir(parents=True, exist_ok=True)

    # 1 & 2. MuseTalk v1.0 + v1.5 — depuis le même dépôt HF
    # On passe local_dir=MODELS_DIR : snapshot_download préserve la structure HF
    # → musetalk/musetalk.json    → models/musetalk/musetalk.json
    # → musetalkV15/unet.pth      → models/musetalkV15/unet.pth
    print("1/6  MuseTalk v1.0 (musetalk.json + pytorch_model.bin)…")
    _hf_download(
        "TMElyralab/MuseTalk",
        MODELS_DIR,   # NE PAS passer un sous-dossier ici
        include=["musetalk/musetalk.json", "musetalk/pytorch_model.bin"],
    )

    # 2. MuseTalk v1.5 (modèle principal)
    print("2/6  MuseTalk v1.5 (unet.pth + musetalk.json)…")
    _hf_download(
        "TMElyralab/MuseTalk",
        MODELS_DIR,   # idem
        include=["musetalkV15/musetalk.json", "musetalkV15/unet.pth"],
    )

    # 3. SD VAE
    print("3/6  SD VAE (stabilityai/sd-vae-ft-mse)…")
    _hf_download(
        "stabilityai/sd-vae-ft-mse",
        MODELS_DIR / "sd-vae",
        include=["config.json", "diffusion_pytorch_model.bin"],
    )

    # 4. Whisper tiny (format transformers)
    print("4/6  Whisper tiny (openai/whisper-tiny)…")
    _hf_download(
        "openai/whisper-tiny",
        MODELS_DIR / "whisper",
        include=["config.json", "pytorch_model.bin", "preprocessor_config.json"],
    )

    # 5. DWPose
    print("5/6  DWPose (dw-ll_ucoco_384.pth)…")
    _hf_download(
        "yzd-v/DWPose",
        MODELS_DIR / "dwpose",
        include=["dw-ll_ucoco_384.pth"],
    )

    # 6. Face Parse Bisent (Google Drive + PyTorch CDN)
    print("6/6  Face Parse Bisent…")
    _gdown(
        "154JgKpzCPW82qINcVieuPH3fZ2e0P812",
        MODELS_DIR / "face-parse-bisent" / "79999_iter.pth",
    )
    _wget(
        "https://download.pytorch.org/models/resnet18-5c106cde.pth",
        MODELS_DIR / "face-parse-bisent" / "resnet18-5c106cde.pth",
    )

    print(f"\n✅  Tous les modèles téléchargés dans : {MODELS_DIR}")

    # Vérifie les fichiers attendus
    required = [
        MODELS_DIR / "musetalkV15" / "unet.pth",
        MODELS_DIR / "dwpose"      / "dw-ll_ucoco_384.pth",
        MODELS_DIR / "whisper"     / "pytorch_model.bin",
        MODELS_DIR / "sd-vae"      / "config.json",
        MODELS_DIR / "face-parse-bisent" / "79999_iter.pth",
    ]
    missing = [p for p in required if not p.exists()]
    if missing:
        print(f"\n⚠  Fichiers manquants :")
        for p in missing:
            print(f"   {p}")
        sys.exit(1)

    print("   Vérification : tous les modèles requis sont présents ✓")

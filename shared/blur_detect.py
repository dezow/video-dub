"""
shared/blur_detect.py
─────────────────────
Détection automatique des zones de flou dans une vidéo verticale (9:16).

Analyse N frames réparties dans la vidéo, calcule la variance du Laplacien
par bande horizontale pour distinguer zones nettes vs floues.

Usage CLI :
  python shared/blur_detect.py workspace/input/downloads/VIDEO.mp4
  python shared/blur_detect.py VIDEO.mp4 --margin 10 --samples 7 --debug
"""

import argparse
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np


def detect_blur_zones(
    video_path: str,
    n_samples: int = 5,
    margin: int = 5,
    band_height: int = 8,
    blur_threshold: float = 100.0,
) -> dict:
    """
    Détecte les zones de flou haut/bas d'une vidéo verticale.

    Parameters
    ----------
    video_path      : chemin vers la vidéo
    n_samples       : nombre de frames à analyser
    margin          : pixels de marge de sécurité (ajoutés dans la zone de flou)
    band_height     : hauteur des bandes horizontales pour le calcul de netteté
    blur_threshold  : seuil de variance du Laplacien (en dessous = flou)

    Returns
    -------
    {
        "top_y": int,        # fin de la zone de flou haute (début de la zone nette)
        "bottom_y": int,     # début de la zone de flou basse (fin de la zone nette)
        "center_h": int,     # hauteur de la zone nette (bottom_y - top_y)
        "width": int,        # largeur vidéo
        "height": int,       # hauteur vidéo
        "blur_top_h": int,   # hauteur zone flou haute
        "blur_bottom_h": int # hauteur zone flou basse
    }
    """
    video_path = str(Path(video_path).resolve())

    # Extraire N frames via ffmpeg
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            video_path,
        ],
        capture_output=True,
        text=True,
    )
    duration = float(probe.stdout.strip()) if probe.returncode == 0 else 10.0

    # Timestamps à échantillonner (répartis uniformément, éviter début/fin exacts)
    percentages = [i / (n_samples + 1) for i in range(1, n_samples + 1)]
    timestamps = [duration * p for p in percentages]

    frames = []
    for ts in timestamps:
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.close()
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.2f}",
                "-i",
                video_path,
                "-frames:v",
                "1",
                "-q:v",
                "2",
                tmp.name,
            ],
            capture_output=True,
        )
        img = cv2.imread(tmp.name, cv2.IMREAD_GRAYSCALE)
        if img is not None:
            frames.append(img)
        try:
            Path(tmp.name).unlink()
        except OSError:
            pass

    if not frames:
        raise RuntimeError(f"Impossible d'extraire des frames de {video_path}")

    h, w = frames[0].shape
    n_bands = h // band_height

    # Pour chaque frame, calculer la sharpness par bande
    all_top_y = []
    all_bottom_y = []

    for frame in frames:
        sharpness = np.zeros(n_bands)
        for i in range(n_bands):
            y_start = i * band_height
            band = frame[y_start : y_start + band_height, :]
            laplacian = cv2.Laplacian(band, cv2.CV_64F)
            sharpness[i] = laplacian.var()

        # Trouver la transition flou → net (haut → bas)
        top_y = 0
        for i in range(n_bands):
            if sharpness[i] > blur_threshold:
                top_y = i * band_height
                break

        # Trouver la transition net → flou (bas → haut)
        bottom_y = h
        for i in range(n_bands - 1, -1, -1):
            if sharpness[i] > blur_threshold:
                bottom_y = (i + 1) * band_height
                break

        all_top_y.append(top_y)
        all_bottom_y.append(bottom_y)

    # Prendre le plus restrictif (top le plus bas, bottom le plus haut)
    top_y = max(all_top_y) + margin
    bottom_y = min(all_bottom_y) - margin

    # Sanity check
    if bottom_y <= top_y:
        print(f"[blur-detect] WARNING: zones incohérentes ({top_y} >= {bottom_y}), fallback 656px")
        top_y = 656
        bottom_y = h - 656

    center_h = bottom_y - top_y

    return {
        "top_y": top_y,
        "bottom_y": bottom_y,
        "center_h": center_h,
        "width": w,
        "height": h,
        "blur_top_h": top_y,
        "blur_bottom_h": h - bottom_y,
    }


def main():
    parser = argparse.ArgumentParser(description="Détection zones de flou vidéo")
    parser.add_argument("video", help="Chemin vidéo")
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--margin", type=int, default=5)
    parser.add_argument("--threshold", type=float, default=100.0)
    args = parser.parse_args()

    result = detect_blur_zones(
        args.video, n_samples=args.samples, margin=args.margin, blur_threshold=args.threshold
    )

    print(f"Vidéo : {args.video}")
    print(f"Dimensions : {result['width']}×{result['height']}")
    print(f"Zone flou haute  : y=0 → y={result['top_y']} ({result['blur_top_h']}px)")
    print(
        f"Zone nette centre : y={result['top_y']} → y={result['bottom_y']} ({result['center_h']}px)"
    )
    print(
        f"Zone flou basse  : y={result['bottom_y']} → y={result['height']} ({result['blur_bottom_h']}px)"
    )


if __name__ == "__main__":
    main()

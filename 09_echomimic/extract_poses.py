"""
09_echomimic/extract_poses.py — Extraction de poses DWPose depuis une vidéo.

Usage (appelé en subprocess depuis echomimic.py) :
    python extract_poses.py --video <input.mp4> --output <pose_dir/> [--max-frames N]

Produit un fichier .npy par frame dans <pose_dir/>.
Requires: .venv_echomimic (onnxruntime-gpu, decord, opencv)
"""
from __future__ import annotations

import argparse
import os
import sys
import numpy as np
from pathlib import Path

# Ajouter EchoMimicV2 au path pour ses imports internes
EMI_DIR = Path(__file__).resolve().parent / "EchoMimicV2"
sys.path.insert(0, str(EMI_DIR))

from src.models.dwpose.dwpose_detector import DWposeDetector
from src.utils.img_utils import pils_from_video


def extract_poses(
    video_path: str,
    output_dir: str,
    dwpose_det: str,
    dwpose_pose: str,
    max_frames: int = 0,
    sample_stride: int = 1,
    target_size: int = 768,
):
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    # Check existing frames
    existing = sorted(output_path.glob("*.npy"))
    if existing:
        print(f"[extract_poses] {len(existing)} poses déjà extraites, skip.")
        return

    print(f"[extract_poses] Chargement DWPose…")
    detector = DWposeDetector(
        model_det=dwpose_det,
        model_pose=dwpose_pose,
        device="cuda",
    )

    print(f"[extract_poses] Lecture vidéo : {video_path}")
    import decord
    vr = decord.VideoReader(video_path, ctx=decord.cpu(0))
    avg_fps = vr.get_avg_fps()
    stride = sample_stride * max(1, int(avg_fps / 24))
    indices = list(range(0, len(vr), stride))
    if max_frames > 0:
        indices = indices[:max_frames]

    frames = vr.get_batch(indices).asnumpy()
    print(f"[extract_poses] {len(frames)} frames à traiter…")

    for i, frame in enumerate(frames):
        pose = detector(frame)
        # Compute canvas params for infer_acc.py compatibility
        # Must match target_size (model resolution, e.g. 768) not original frame size
        H, W, _ = frame.shape
        if H > W:
            imh_new = target_size
            imw_new = int(round(W / H * target_size))
        else:
            imw_new = target_size
            imh_new = int(round(H / W * target_size))
        half = target_size // 2
        half_h = imh_new // 2
        half_w = imw_new // 2
        rb = half - half_h
        re = rb + imh_new
        cb = half - half_w
        ce = cb + imw_new

        pose["draw_pose_params"] = (imh_new, imw_new, rb, re, cb, ce)
        np.save(str(output_path / f"{i}.npy"), pose)

    detector.release_memory()
    print(f"[extract_poses] {len(frames)} poses sauvegardées dans {output_dir}")


def main():
    parser = argparse.ArgumentParser(description="Extraction de poses DWPose depuis une vidéo")
    parser.add_argument("--video",       required=True, help="Vidéo source")
    parser.add_argument("--output",      required=True, help="Dossier de sortie des .npy")
    parser.add_argument("--dwpose-det",  required=True, help="Chemin yolox_l.onnx")
    parser.add_argument("--dwpose-pose", required=True, help="Chemin dw-ll_ucoco_384.onnx")
    parser.add_argument("--max-frames",  type=int, default=0, help="Limite frames (0=tout)")
    parser.add_argument("--stride",      type=int, default=1)
    parser.add_argument("--target-size", type=int, default=768, help="Model target resolution (default 768)")
    args = parser.parse_args()

    extract_poses(
        video_path=args.video,
        output_dir=args.output,
        dwpose_det=args.dwpose_det,
        dwpose_pose=args.dwpose_pose,
        max_frames=args.max_frames,
        sample_stride=args.stride,
        target_size=args.target_size,
    )


if __name__ == "__main__":
    main()

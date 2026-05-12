#!/usr/bin/env python3
"""Face-swap post-generation pipeline for sosie Instagram posts.

Takes a target image (Flux 2 generated scene with a generic face) and replaces
the detected face with one from a high-res source reference image (e.g. the
Wikipedia/Getty photo of the real person). Uses InsightFace's inswapper_128
ONNX model (deepinsight/insightface library, weights from ezioruan/inswapper_128.onnx).

Trade-offs vs PuLID/ReferenceLatent:
  + Identity preservation ~98% (pixels of the actual face are warped onto target)
  + No prompt-vs-embedding conflict — prompt can be as long/detailed as desired
  + No style/lighting bleed (only the face region is touched)
  - Quality of the blend depends on alignment (frontal works best, profile fails)
  - Lower resolution face (128×128 internal) — heavy upscale needed for HD output
  - Skin tone matching across the seam can show

Usage:
    python projects/sosie_instagram/scripts/face_swap.py \
        --source projects/sosie_instagram/_pulid_refs/v2/ref2_wikipedia_highres-official.png \
        --target projects/sosie_instagram/segments/brigitte_macron/post_01_macarons_pierre_herme_GEN_F.png \
        --output projects/sosie_instagram/segments/brigitte_macron/post_01_macarons_pierre_herme_GEN_swap_F.png

The target's first detected face is replaced with the source's first detected face.
A `_swap_manifest.json` is written next to the output for lineage.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
INSWAPPER_PATH = ROOT / "workspace/.cache/insightface_swapper/inswapper_128.onnx"
INSIGHTFACE_ROOT = (
    ROOT / "workspace/.cache/insightface_swapper"
)  # buffalo_l models live in models/buffalo_l/ here


def swap(
    source_path: Path,
    target_path: Path,
    output_path: Path,
    provider: str = "CUDAExecutionProvider",
    source_face_index: int = 0,
    target_face_index: int = 0,
) -> dict:
    """Swap a face from source onto target. Returns lineage dict."""
    if not INSWAPPER_PATH.exists():
        sys.exit(f"❌ inswapper_128.onnx not found at {INSWAPPER_PATH}")
    if not source_path.exists():
        sys.exit(f"❌ source not found: {source_path}")
    if not target_path.exists():
        sys.exit(f"❌ target not found: {target_path}")

    import cv2
    from insightface import model_zoo
    from insightface.app import FaceAnalysis

    # FaceAnalysis uses buffalo_l (det+rec). Antelopev2 is what PuLID uses; either works for detection.
    # root= overrides the default ~/.insightface/ location to keep weights on ssd1to.
    app = FaceAnalysis(
        name="buffalo_l", root=str(INSIGHTFACE_ROOT), providers=[provider, "CPUExecutionProvider"]
    )
    app.prepare(ctx_id=0, det_size=(640, 640))

    swapper = model_zoo.get_model(str(INSWAPPER_PATH), providers=[provider, "CPUExecutionProvider"])

    src_img = cv2.imread(str(source_path))
    tgt_img = cv2.imread(str(target_path))
    if src_img is None or tgt_img is None:
        sys.exit("❌ failed to read source or target image (cv2 returned None)")

    src_faces = app.get(src_img)
    tgt_faces = app.get(tgt_img)
    if not src_faces:
        sys.exit(f"❌ no face detected in source: {source_path.name}")
    if not tgt_faces:
        sys.exit(f"❌ no face detected in target: {target_path.name}")
    if source_face_index >= len(src_faces):
        sys.exit(
            f"❌ source has only {len(src_faces)} face(s), --source-face-index {source_face_index} OOB"
        )
    if target_face_index >= len(tgt_faces):
        sys.exit(
            f"❌ target has only {len(tgt_faces)} face(s), --target-face-index {target_face_index} OOB"
        )

    src_face = src_faces[source_face_index]
    tgt_face = tgt_faces[target_face_index]

    print(f"  source faces detected: {len(src_faces)}  (using #{source_face_index})")
    print(f"  target faces detected: {len(tgt_faces)}  (using #{target_face_index})")
    print(f"  source bbox: {src_face.bbox.astype(int).tolist()}")
    print(f"  target bbox: {tgt_face.bbox.astype(int).tolist()}")

    t0 = time.time()
    result = swapper.get(tgt_img, tgt_face, src_face, paste_back=True)
    elapsed = time.time() - t0

    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), result)
    print(f"  ✓ swapped → {output_path.name}  ({elapsed:.1f}s)")

    return {
        "source_image": str(source_path.relative_to(ROOT)),
        "target_image": str(target_path.relative_to(ROOT)),
        "output_image": str(output_path.relative_to(ROOT)),
        "source_face_index": source_face_index,
        "target_face_index": target_face_index,
        "n_source_faces_detected": len(src_faces),
        "n_target_faces_detected": len(tgt_faces),
        "swap_model": "inswapper_128.onnx",
        "swap_model_path": str(INSWAPPER_PATH.relative_to(ROOT)),
        "detection_model": "buffalo_l (insightface)",
        "provider": provider,
        "swap_elapsed_s": round(elapsed, 2),
        "performed_at": datetime.now().isoformat(timespec="seconds"),
    }


def main():
    p = argparse.ArgumentParser(
        description="Face-swap a target image with a source face via InsightFace inswapper_128"
    )
    p.add_argument("--source", required=True, help="path to source image (high-res face reference)")
    p.add_argument("--target", required=True, help="path to target image (Flux 2 generated scene)")
    p.add_argument("--output", required=True, help="path to output PNG")
    p.add_argument("--source-face-index", type=int, default=0)
    p.add_argument("--target-face-index", type=int, default=0)
    p.add_argument(
        "--provider",
        default="CUDAExecutionProvider",
        choices=["CUDAExecutionProvider", "CPUExecutionProvider"],
    )
    args = p.parse_args()

    source = Path(args.source).resolve()
    target = Path(args.target).resolve()
    output = Path(args.output).resolve()

    lineage = swap(
        source,
        target,
        output,
        provider=args.provider,
        source_face_index=args.source_face_index,
        target_face_index=args.target_face_index,
    )

    manifest = output.parent / f"{output.stem}_manifest.json"
    # If a target manifest exists, preserve its lineage chain
    target_manifest = target.parent / f"{target.stem.replace('_F', '')}_manifest.json"
    base_lineage = {}
    if target_manifest.exists():
        try:
            base_lineage = {"target_lineage": json.loads(target_manifest.read_text())}
        except Exception:
            pass
    out = {**base_lineage, "face_swap": lineage}
    manifest.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"  manifest → {manifest.name}")


if __name__ == "__main__":
    main()

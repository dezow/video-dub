"""
shared/vision_describer.py
──────────────────────────
Description de frames vidéo via Ollama vision model.

Usage :
  from shared.vision_describer import describe_frame, describe_frames_batch
  desc = describe_frame("frame.png", model="gemma3:12b")
"""

import base64
import json
import os as _os
from pathlib import Path

import requests

OLLAMA_HOST = _os.getenv("OLLAMA_HOST", "http://localhost:11434")

DESCRIPTION_PROMPT = """Describe this frame from an animated video in extreme detail for an AI image generator to recreate it. Structure your response as follows:

CHARACTERS: Who is visible, their appearance (species/type, clothing, accessories, expression, pose), their position in frame (left/right/center, size relative to frame)
SETTING: Background, location, objects, furniture, props
LIGHTING: Type, color, direction, mood
CAMERA: Angle (close-up/medium/wide), perspective (low/eye/high level)
ACTION: What is happening, gestures, who appears to be speaking
STYLE: 3D/2D, realistic/cartoon, art style, rendering quality

Be extremely specific and visual. Use cinematography vocabulary. Focus on details that would help recreate this exact frame."""

RECONSTRUCTION_PROMPT = """Based on your description of this frame, write a single detailed prompt for an AI image generator (Flux 2) to recreate this frame in vertical 9:16 format. The prompt should be in English, extremely detailed, include style keywords (8K, ultra-realistic, etc.), and be ready to use directly. Start with "Vertical 9:16" and focus on the most important visual elements."""


def describe_frame(
    image_path: str,
    model: str = "gemma3:12b",
    host: str = OLLAMA_HOST,
) -> dict:
    """
    Describe a single frame using Ollama vision model.

    Returns {"description": str, "reconstruction_prompt": str}
    """
    image_path = Path(image_path)
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")

    # Encode image to base64
    with open(image_path, "rb") as f:
        img_b64 = base64.b64encode(f.read()).decode("utf-8")

    # Step 1: Describe the frame
    resp = requests.post(
        f"{host}/api/generate",
        json={
            "model": model,
            "prompt": DESCRIPTION_PROMPT,
            "images": [img_b64],
            "stream": False,
            "options": {"temperature": 0.3, "num_predict": 1024},
        },
        timeout=120,
    )
    resp.raise_for_status()
    description = resp.json().get("response", "").strip()

    # Step 2: Generate reconstruction prompt
    resp2 = requests.post(
        f"{host}/api/generate",
        json={
            "model": model,
            "prompt": f"Here is a detailed description of a video frame:\n\n{description}\n\n{RECONSTRUCTION_PROMPT}",
            "stream": False,
            "options": {"temperature": 0.2, "num_predict": 512},
        },
        timeout=60,
    )
    resp2.raise_for_status()
    reconstruction = resp2.json().get("response", "").strip()

    return {
        "description": description,
        "reconstruction_prompt": reconstruction,
    }


def describe_frames_batch(
    frames: list[dict],
    model: str = "gemma3:12b",
    host: str = OLLAMA_HOST,
    skip_existing: bool = True,
    results_path: str = "",
) -> list[dict]:
    """
    Describe multiple frames, saving results incrementally.

    frames: list of {"index": int, "timestamp": float, "path": str}
    Returns enriched list with "description" and "reconstruction_prompt" added.
    """
    # Load existing results if resuming
    existing = {}
    if results_path and Path(results_path).exists():
        existing_data = json.loads(Path(results_path).read_text(encoding="utf-8"))
        for seg in existing_data.get("segments", []):
            if seg.get("description"):
                existing[seg.get("frame_path", "")] = seg

    results = []
    total = len(frames)

    for i, frame in enumerate(frames):
        path = frame["path"]

        # Skip if already described
        if skip_existing and path in existing:
            results.append({**frame, **existing[path]})
            print(f"  [{i + 1}/{total}] cached: {Path(path).name}")
            continue

        print(f"  [{i + 1}/{total}] describing {Path(path).name}...", end=" ", flush=True)
        try:
            desc = describe_frame(path, model=model, host=host)
            results.append({**frame, **desc})
            print(f"OK ({len(desc['description'])} chars)")
        except Exception as e:
            print(f"FAILED: {e}")
            results.append({**frame, "description": "", "reconstruction_prompt": ""})

        # Save incrementally
        if results_path:
            _save_results(results, results_path)

    return results


def _save_results(results: list, path: str):
    """Save results to JSON incrementally."""
    Path(path).write_text(
        json.dumps({"segments": results}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

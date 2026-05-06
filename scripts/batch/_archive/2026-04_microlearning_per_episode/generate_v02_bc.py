#!/usr/bin/env python3
"""Generate missing Flux B and C images for V02 Dopamine.

Strategy: process shot by shot (B then C) so user gets rapid C feedback.
- B (seed=500): extreme close-up, spiral LEFT, no desk
- C (seed=700): flipped notebook, spiral RIGHT, 25° tilt, thin desk strip

Uses exact same pipeline as run_overnight_microlearning.py:
  1024x576, 20 steps, CFG 3.5, euler/simple sampler
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

SCRIPT_PATH = ROOT / "projects/microlearning_youtube/scripts/script_v02_dopamine.json"
OUT_DIR = ROOT / "projects/microlearning_youtube/segments/v02_dopamine"

# Generation parameters (same as overnight batch)
WIDTH = 1024
HEIGHT = 576
STEPS = 20
CFG = 3.5
SEED_B = 500
SEED_C = 700
TIMEOUT = 900


def generate_image(client: ComfyUIClient, prompt_text: str, seed: int,
                   output_path: Path, label: str) -> bool:
    """Generate a single Flux 2 image via ComfyUI with queue management.

    Clears the ComfyUI queue and frees VRAM before each generation to prevent
    orphan prompts and OOM. Skips if output file already exists.

    Args:
        client: ComfyUIClient instance connected to ComfyUI server
        prompt_text: Full Flux 2 prompt text for the image
        seed: Deterministic seed (500 for B, 700 for C)
        output_path: Where to save the PNG (1024x576)
        label: Human-readable label for logging

    Returns:
        True if image was generated or already existed, False on failure.
    """
    if output_path.exists():
        size_kb = output_path.stat().st_size // 1024
        print(f"  SKIP {label}: already exists ({size_kb}K)")
        return True

    # Best practice: clear queue + free memory before each generation
    client.clear_queue()
    time.sleep(2)
    client.free_memory()
    time.sleep(3)

    wf = Flux2PromptBuilder.image(
        text=prompt_text,
        width=WIDTH,
        height=HEIGHT,
        seed=seed,
        steps=STEPS,
        cfg=CFG,
        filename_prefix=output_path.stem,
    )

    try:
        result = client.queue(wf, timeout=TIMEOUT)
        client.extract_image(result, "8", output_path)
        size_kb = output_path.stat().st_size // 1024
        print(f"  OK {label} ({size_kb}K)")
        return True
    except Exception as e:
        print(f"  FAILED {label}: {e}")
        return False


def main():
    client = ComfyUIClient()

    # Verify ComfyUI is up
    try:
        import requests
        r = requests.get("http://127.0.0.1:8188/system_stats", timeout=5)
        stats = r.json()
        vram_free = stats["devices"][0]["vram_free"] // 1024 // 1024
        print(f"ComfyUI: UP | VRAM free: {vram_free}MB")
    except Exception as e:
        print(f"ComfyUI not reachable: {e}")
        sys.exit(1)

    # Load script
    script = json.loads(SCRIPT_PATH.read_text())
    shots = script["shots"]
    print(f"Loaded {len(shots)} shots from V02 Dopamine\n")

    # Load tracking to skip shots that already have a validated (green) image
    tracking_path = ROOT / "projects/microlearning_youtube/tracking.json"
    approved_shots = set()
    if tracking_path.exists():
        tracking = json.loads(tracking_path.read_text())
        v02_lines = tracking.get("episodes", {}).get("v02_dopamine", {}).get("lines", {})
        for line_idx, data in v02_lines.items():
            has_approved = any(
                v == "approved" for k, v in data.items()
                if k.startswith("verdict_") and k.endswith("_image")
            )
            if has_approved:
                approved_shots.add(int(line_idx) + 1)  # line_idx is 0-based, shot.id is 1-based
        if approved_shots:
            print(f"Skipping {len(approved_shots)} shots with approved images: {sorted(approved_shots)}")

    # Determine what's missing (skip approved shots AND existing files)
    existing_b = set()
    existing_c = set()
    for shot in shots:
        sid = shot["id"]
        b_path = OUT_DIR / f"shot_{sid:02d}_flux_B.png"
        c_path = OUT_DIR / f"shot_{sid:02d}_flux_C.png"
        if b_path.exists() or sid in approved_shots:
            existing_b.add(sid)
        if c_path.exists() or sid in approved_shots:
            existing_c.add(sid)

    need_b = [s for s in shots if s["id"] not in existing_b and s.get("flux_prompt_B")]
    need_c = [s for s in shots if s["id"] not in existing_c and s.get("flux_prompt_C")]

    print(f"B existing/approved: {len(existing_b)}/24 | need: {len(need_b)}")
    print(f"C existing/approved: {len(existing_c)}/24 | need: {len(need_c)}")
    print(f"Total generations: {len(need_b) + len(need_c)}\n")

    ok_count = 0
    fail_count = 0
    total = len(need_b) + len(need_c)

    # Process shot by shot: B then C for each shot
    for shot in shots:
        sid = shot["id"]
        needs_b = sid not in existing_b and shot.get("flux_prompt_B")
        needs_c = sid not in existing_c and shot.get("flux_prompt_C")

        if not needs_b and not needs_c:
            continue

        section = shot.get("section", "?")
        print(f"═══ Shot {sid:02d} [{section}] ═══")

        if needs_b:
            b_path = OUT_DIR / f"shot_{sid:02d}_flux_B.png"
            success = generate_image(
                client, shot["flux_prompt_B"], SEED_B, b_path,
                f"shot_{sid:02d}_flux_B (close-up, seed={SEED_B})")
            if success:
                ok_count += 1
            else:
                fail_count += 1

        if needs_c:
            c_path = OUT_DIR / f"shot_{sid:02d}_flux_C.png"
            success = generate_image(
                client, shot["flux_prompt_C"], SEED_C, c_path,
                f"shot_{sid:02d}_flux_C (flipped, seed={SEED_C})")
            if success:
                ok_count += 1
            else:
                fail_count += 1

        print(f"  Progress: {ok_count + fail_count}/{total} "
              f"(OK: {ok_count}, FAIL: {fail_count})\n")

    print(f"\n{'═' * 40}")
    print(f"DONE: {ok_count} OK, {fail_count} FAILED out of {total}")

    # Final inventory
    final_b = sum(1 for s in shots if (OUT_DIR / f"shot_{s['id']:02d}_flux_B.png").exists())
    final_c = sum(1 for s in shots if (OUT_DIR / f"shot_{s['id']:02d}_flux_C.png").exists())
    print(f"Final: A=24/24, B={final_b}/24, C={final_c}/24")


if __name__ == "__main__":
    main()

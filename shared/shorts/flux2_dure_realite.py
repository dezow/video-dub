"""Flux 2 wrapper pour Dure Réalité — 4 méthodes visuelles.

Méthodes verrouillées (audit user 2026-05-23) :
  A — Seamless atmospheric  (réf Marc Aurèle/Nietzsche/Freud)
  B — Split franc + blend   (réf greek_philosopher_turq)
  C — Torn parchment edges  (réf african_sage_blue)
  D — Parchment-dominant    (réf v0_s100)

Chaque méthode = prompt template paramétré par `subject` + `palette` (+ détails
spécifiques).

Public API :
    build_prompt(method: str, subject: str, palette: str | None = None) → str
    generate_one(method, subject, palette, seed, endpoint, out_dir, manifest_dir) → Path
    generate_batch(figures: list[dict]) → list[Path]   # dispatch parallèle 2 GPUs

Where `figures` is :
    [{"id": "lao_tseu", "subject": "Lao Tzu ...", "method": "A", "palette": "...", "seed": 2100}, ...]

Dispatcher impose 1 prompt par endpoint à la fois (pas de queue serial) en
groupant les figures par paires (one for :8188, one for :8189) puis attendant
les 2 avant de lancer la paire suivante.
"""
from __future__ import annotations

import sys
import threading
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient  # noqa: E402
from shared.shorts._image_manifest import register_image  # noqa: E402
from shared.workflow_builder import Flux2PromptBuilder  # noqa: E402


# ---------------------------------------------------------------------------
# Prompt templates per method
# ---------------------------------------------------------------------------

_TEMPLATE_A = (
    "Vintage cinematic oil painting in the style of a classical 17th century "
    "masterpiece. Painted brushwork visible, museum quality fine art. "
    "On the FAR RIGHT EDGE of the frame: {subject}. "
    "The figure is SMALL, occupying only the right 25% of the canvas "
    "(tight chest-up framing, not full body). "
    "Three-quarter view, face turned 30 degrees toward camera with light "
    "catching the cheek. "
    "The LEFT 75% of the frame is intentionally empty negative space: "
    "soft atmospheric darkness with subtle gradient, deep warm shadows, "
    "no other subjects. "
    "SEAMLESS atmospheric background, NO torn paper edge, NO parchment cutout "
    "boundary. The subject blends naturally into the dark atmospheric space. "
    "Deep dramatic chiaroscuro shadows in the style of Rembrandt and Caravaggio. "
    "{palette} Tall vertical 9:16 portrait composition. "
    "The figure is far right, small, dignified, recognizable, charismatic."
)

# IMPORTANT — TEMPLATE B IS SACRED.
# This is the verbatim prompt that produced Plato (v13_platon, seed 2600).
# DO NOT add `EXTREMELY SOFT`, `IRREGULAR CLOUDLIKE`, `NOT vertical line`,
# `SERIOUS THEMATIC SCENE`, or other intensifiers — they degrade Flux 2
# output (negations get reinforced, attention budget gets dispersed).
# To produce a NEW figure : vary ONLY {subject}, {bg_detail}, {palette}.
# Never touch the compositional scaffold. See RECIPE.md §Prompt-stability.
_TEMPLATE_B = (
    "Vintage cinematic oil painting masterpiece. "
    "On the RIGHT half of the frame: {subject}. "
    "The figure is MAGNIFIED, TALL, IMPOSING — a magnified figure of authority "
    "filling the right portion vertically, chest-up framing in three-quarter view. "
    "The LEFT half of the frame is a contrasting void: an aged parchment-coloured "
    "background with {bg_detail}. "
    "A SOFT VERTICAL BLEND zone between the two halves — sharp visual division "
    "but smoothly painted, no harsh cutout, no torn edge. "
    "{palette} Tall vertical 9:16 portrait. "
    "Dignified figure of authority on the right, atmospheric parchment void on the left."
)

_TEMPLATE_C = (
    "Vintage cinematic oil painting (reference: African sage bg_v2 canon). "
    "The painting is FRAMED by a LIGHT, DISCREET, NARROW torn parchment border — "
    "the parchment edges are subtle (only ~5% of the canvas at the edges), "
    "thin ragged organic strips along the rim, like a barely-visible paper margin. "
    "The PAINTED INTERIOR fills 90% of the canvas. "
    "INSIDE the painting: on the FAR RIGHT EDGE, {subject}, occupying ONLY 25-30% "
    "of the canvas width, chest-up framing, three-quarter view "
    "(NOT profile, NOT full body, NOT centered). "
    "On the LEFT 70% of the painting: a deep saturated atmospheric void with "
    "{bg_detail} — soft painterly mist and gradients, ideal for text overlay. "
    "{palette} Tall vertical 9:16 portrait composition. "
    "Painted brushwork, baroque chiaroscuro, museum quality. "
    "Subject confined to the right edge, wide negative space on the left, "
    "discreet light torn parchment margin all around."
)

_TEMPLATE_D = (
    "Vintage manuscript-style oil painting on a large aged torn parchment field. "
    "The parchment is large and dominant, filling most of the canvas, irregular "
    "ragged edges visible. "
    "On the RIGHT portion of the parchment, painted in baroque oil style: "
    "{subject}, chest-up framing, three-quarter view facing the camera "
    "(NOT profile, NOT full body), recognizable historical figure. "
    "The LEFT half of the parchment has soft atmospheric glow and gentle texture "
    "(negative space). "
    "{palette} Aged paper texture visible. "
    "Tall vertical 9:16 portrait composition. "
    "The figure feels like a portrait emerging from an ancient illuminated manuscript."
)

# TEMPLATE E — THE REAL CANON.
# Verbatim scaffold from v3_greek_philosopher_turq (seed 700, approved) and
# v2_african_sage_blue (seed 600, approved). Both share this identical
# structure. The blend between figure and background is ORGANIC — no
# "SOFT VERTICAL BLEND zone", no "contrasting void", no "RIGHT half".
# The figure is SMALL (25-30%), the bg is described naturally, and the
# transition happens implicitly. This is what the user validated as the
# best composition across all iterations.
# Vary ONLY {subject}, {bg_detail}, {palette}. Never touch the scaffold.
_TEMPLATE_E = (
    "Vintage cinematic oil painting in baroque chiaroscuro style. "
    "Painted brushwork visible, masterful renaissance fine art. "
    "{subject} positioned at the FAR RIGHT EDGE of the frame, "
    "occupying only the right 20% of the canvas (right margin). "
    "Chest-up framing (American shot / waist-up). "
    "Three-quarter view, the subject's face turned toward camera "
    "with light catching the cheek. "
    "The figure gradually emerges from the atmospheric background. "
    "{bg_detail}. "
    "The LEFT 80% of the frame is intentionally empty negative space "
    "(textured atmospheric background, no other subjects). "
    "Painted parchment texture on the edges. "
    "{palette} Tall vertical 9:16 portrait composition. Deep dramatic shadows."
)

_TEMPLATES = {
    "A": _TEMPLATE_A,
    "B": _TEMPLATE_B,
    "C": _TEMPLATE_C,
    "D": _TEMPLATE_D,
    "E": _TEMPLATE_E,
}

_METHOD_FULL_NAME = {
    "A": "A_seamless",
    "B": "B_split_franc",
    "C": "C_torn_parchment",
    "D": "D_parchment_dominant",
    "E": "E_organic_blend",
}


def build_prompt(method: str, subject: str, palette: str = "",
                 bg_detail: str = "") -> str:
    """Build the Flux 2 prompt for the given method."""
    method = method.upper()
    if method not in _TEMPLATES:
        raise ValueError(f"Unknown method {method!r}, must be A/B/C/D/E")
    tpl = _TEMPLATES[method]
    return tpl.format(subject=subject, palette=palette, bg_detail=bg_detail)


def generate_one(
    figure: dict,
    out_dir: Path,
    manifest_dir: Path,
    *,
    width: int = 1024,
    height: int = 1792,
    steps: int = 18,
    cfg: float = 4.5,
    timeout: int = 600,
) -> Path | None:
    """Generate one image and register it in the manifest."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    method = figure["method"]
    prompt = build_prompt(
        method, figure["subject"], figure.get("palette", ""),
        figure.get("bg_detail", ""),
    )
    seed = figure["seed"]
    image_id = figure["id"]
    filename_prefix = f"dr_{image_id}"

    wf = Flux2PromptBuilder.image(
        text=prompt, width=width, height=height, seed=seed,
        steps=steps, cfg=cfg, filename_prefix=filename_prefix,
    )
    endpoint = figure["endpoint"]
    client = ComfyUIClient(api_url=endpoint)
    print(f"  [{image_id}] method={method} → {endpoint}")
    try:
        result = client.queue(wf, timeout=timeout)
        out_path = out_dir / f"bg_{image_id}.png"
        client.extract_image(result, "8", out_path)
    except Exception as e:
        print(f"    ✗ {image_id} failed: {e}")
        return None
    # Register in manifest
    register_image(manifest_dir, {
        "id": image_id,
        "file": out_path.name,
        "method": _METHOD_FULL_NAME[method],
        "subject": figure["subject"],
        "model": "flux2_dev_fp8mixed",
        "prompt": prompt,
        "seed": seed,
        "steps": steps,
        "cfg": cfg,
        "width": width,
        "height": height,
        "endpoint": endpoint,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": "pending",
    })
    print(f"    ✓ {out_path}")
    return out_path


def generate_batch(
    figures: list[dict],
    out_dir: Path,
    manifest_dir: Path,
    **kwargs,
) -> list[Path]:
    """Dispatch figures across the 2 GPU endpoints in pairs.

    `figures[i]['endpoint']` is set automatically by alternating, unless
    already provided.
    """
    EP = ["http://127.0.0.1:8188", "http://127.0.0.1:8189"]
    out = []
    # Assign endpoints if not set
    for i, fig in enumerate(figures):
        fig.setdefault("endpoint", EP[i % 2])
    # Process in pairs
    for i in range(0, len(figures), 2):
        pair = figures[i : i + 2]
        threads = []
        results = [None] * len(pair)

        def _run(idx, f):
            results[idx] = generate_one(f, out_dir, manifest_dir, **kwargs)

        for j, f in enumerate(pair):
            t = threading.Thread(target=_run, args=(j, f))
            t.start()
            threads.append(t)
        for t in threads:
            t.join()
        out.extend([r for r in results if r])
    return out

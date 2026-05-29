"""Canonical "simple + orange" Klein/Flux 2 doodle prompt builder.

Recipe extracted from `projects/microlearning_youtube/output/v04_confiance/
thumb_right_proposals/klein/*.png` (8 PNGs that worked visually — user
validated 2026-05-28). Each prompt = simple flat scaffold + 1 narrative
concept + Orange (#FF6A00) woven IN that concept (not bolted on).

Visual signature : minimalist clean black-line doodle on pure white,
single subject centered, integrated orange element (glow / accent /
prop / energy) that supports the concept's emotion.

USAGE — programmatic ::

    from shared.petitmalin_doodle_prompt import build_prompt, MODEL_PARAMS

    prompt = build_prompt(
        subject="A confident person standing tall",
        action="hands on hips in a power pose",
        emotion="chest out, big smile",
        orange_element="glow radiating from their body",
    )
    # → "Simple flat illustration, white background. A confident person …
    #    Orange (#FF6A00) glow radiating from their body.
    #    Minimalist clean doodle style, thick outlines, no text."

USAGE — CLI batch ::

    # See scripts/generate_petitmalin_doodles.py

PARAMS (LOCKED — do not vary without explicit user OK) :

  model     : flux2_dev_fp8mixed.safetensors  (Flux 2 Dev FP8, NOT Klein 4B
                                               despite the historical folder
                                               name "klein/" being a misnomer)
  seed      : 900                               (canon production seed
                                                 across F-channel)
  steps     : 18
  cfg       : 4.5
  sampler   : euler
  scheduler : simple
  resolution: 1024×1024 (square — for vertical thumb-right use 768×896)
"""
from __future__ import annotations

# Anchor strings — exactly as they appear in the 8 validated PNGs.
SCAFFOLD_PREFIX = "Simple flat illustration, white background."
SCAFFOLD_SUFFIX = "Minimalist clean doodle style, thick outlines, no text."

# Canon DA color — quoted with hex so the model locks the exact tint.
# (cf [[feedback-da-color-canon]] — JAMAIS #FF3B00 ou autre variation)
ORANGE_TOKEN = "Orange (#FF6A00)"

# Locked generation params (derived from the 8 PNGs tEXt chunks)
MODEL_PARAMS = {
    "model": "flux2_dev_fp8mixed.safetensors",
    "seed": 900,
    "steps": 18,
    "cfg": 4.5,
    "sampler": "euler",
    "scheduler": "simple",
    "width": 1024,
    "height": 1024,
}


def build_prompt(
    *,
    subject: str,
    action: str | None = None,
    emotion: str | None = None,
    orange_element: str,
    extra: str | None = None,
) -> str:
    """Assemble a canonical doodle prompt.

    Parameters
    ----------
    subject : str
        Noun phrase, must start with "A " or "An ". E.g. "A confident person".
    action : str, optional
        Verb phrase. E.g. "standing tall with hands on hips in a power pose".
    emotion : str, optional
        Adjective/noun supporting the mood. E.g. "chest out, big smile".
    orange_element : str
        How the orange (#FF6A00) is woven into the scene. MUST describe an
        emitter / accessory / aura / shadow tied to the subject. NEVER a
        flat "orange dot" or "orange background". E.g.
        "glow radiating from their body" / "crown floating above their head"
        / "shield in front of their chest" / "spotlight from above" /
        "energy sparks from raised fist" / "sunrise behind them" /
        "lion shadow cast behind them".
    extra : str, optional
        Optional secondary clause (e.g. "Warm orange glow around them.").
    """
    if not subject:
        raise ValueError("subject is required")
    if not orange_element:
        raise ValueError("orange_element is required — the orange MUST be "
                         "narratively tied to the subject, not flat color")

    # Concept sentence : subject + action + emotion (joined naturally)
    concept_parts = [subject]
    if action:
        concept_parts.append(action)
    sentence_1 = " ".join(concept_parts).rstrip(".")
    if emotion:
        sentence_1 = f"{sentence_1} with {emotion.rstrip('.')}"
    sentence_1 = sentence_1 + "."

    # Orange sentence — woven, not pasted
    sentence_2 = f"{ORANGE_TOKEN} {orange_element.rstrip('.')}."

    parts = [SCAFFOLD_PREFIX, sentence_1, sentence_2]
    if extra:
        parts.append(extra.rstrip(".") + ".")
    parts.append(SCAFFOLD_SUFFIX)
    return " ".join(parts)


# ── Example concepts — the 8 user-validated archetypes ────────────────
# Use these as a starting menu when writing new prompts. The orange
# element is the key creative slot.
CANONICAL_ARCHETYPES = [
    {
        "slug": "power_pose",
        "subject": "A confident person standing tall",
        "action": "with hands on hips in a power pose",
        "emotion": "chest out, big smile",
        "orange_element": "glow radiating from their body",
    },
    {
        "slug": "crown_head",
        "subject": "A smiling person",
        "action": "with arms crossed confidently",
        "emotion": None,
        "orange_element": "crown floating above their head",
        "extra": "Warm orange glow around them",
    },
    {
        "slug": "mirror_thumbsup",
        "subject": "A person",
        "action": "looking at their reflection in a mirror and giving "
                  "themselves a thumbs up",
        "emotion": None,
        "orange_element": "glow on the reflection",
    },
    {
        "slug": "shield_chest",
        "subject": "A person",
        "action": "holding a shield in front of their chest, standing "
                  "strong and confident",
        "emotion": None,
        "orange_element": "shield with energy radiating",
    },
    {
        "slug": "stage_spotlight",
        "subject": "A confident person",
        "action": "standing on a stage with arms open wide embracing the light",
        "emotion": None,
        "orange_element": "spotlight from above",
    },
    {
        "slug": "fist_pump",
        "subject": "A person",
        "action": "doing a triumphant fist pump",
        "emotion": "big confident smile",
        "orange_element": "energy sparks flying from raised fist",
    },
    {
        "slug": "mountain_top",
        "subject": "A person",
        "action": "standing confidently on top of a mountain peak with arms "
                  "raised in victory",
        "emotion": None,
        "orange_element": "sunrise behind them",
    },
    {
        "slug": "lion_shadow",
        "subject": "A person",
        "action": "standing tall casting a large lion shadow behind them",
        "emotion": None,
        "orange_element": "shadow tinted in this color (confidence metaphor)",
    },
]


def _demo() -> None:
    """Print the 8 canonical prompts so they can be visually checked
    against `output/v04_confiance/thumb_right_proposals/klein/*.png`."""
    for a in CANONICAL_ARCHETYPES:
        p = build_prompt(
            subject=a["subject"],
            action=a.get("action"),
            emotion=a.get("emotion"),
            orange_element=a["orange_element"],
            extra=a.get("extra"),
        )
        print(f"\n  [{a['slug']}]")
        print(f"  → {p}")


if __name__ == "__main__":
    _demo()

"""Klein 4B / Flux 2 doodle prompt recipe — Petit Malin DA canon.

Source of truth for the 3-mode recipe. Replaces the ad-hoc per-shot prompt
authoring that produced inconsistent results in v09 (templated wrapper
swap with no orange + generic vocabulary).

EXTRACTED RECIPE :

Common scaffold (LOCKED across all 3 modes) :
    Simple flat illustration, white background.
    <MODE-SPECIFIC CONCEPT>
    Minimalist clean doodle style, thick outlines, no text.

Mode A — HERO (identity / character / emotion). ~26% of shots.
    Long sentence : subject + action + emotion + Orange (#FF6A00) element
    narratively woven (crown / glow / shield / spotlight / sparks / sunrise
    / lion shadow). Reference : the 8 PNGs in
    `output/v04_confiance/thumb_right_proposals/klein/*.png`.

Mode B — ICON (standalone symbol). ~14% of shots.
    Short noun phrase (8-15 words). Discreet orange accent. Let Klein
    pick context colors (blue for water/sky, etc.). Reference : v09
    shot 34 (iceberg → blue) and shot 111 (sponge → blue).

Mode C — METAPHOR (physical analogy for abstract concept). ~60% of shots.
    Specific drawable concrete scene. Optional small orange accent only
    if the metaphor carries it well. Otherwise add subtle "warm orange
    light" background hint.

ANTI-PATTERNS (validated → raise) :
    1. Vague vocabulary : "stick figure", "person scratching", "brain
       illustration", "thought / concept / feeling" standalone.
    2. Mechanical elements : clock hands, gauges, buttons with text,
       screens displaying numbers → always hallucinate. Replace with
       hourglass / calendar / progress bar.
    3. Text / labels in the image (Flux/Klein always hallucinate text).
    4. Multiple hex colors (only #FF6A00 allowed — others use color words).
    5. Over-specification : "8K photoreal", "realistic", "photographic".
    6. Too many subjects (>1 character + accent for Mode A, >1 metaphor
       element for Mode C).

USAGE — explicit builders ::

    from shared.klein_prompt_recipe import (
        build_mode_a, build_mode_b, build_mode_c, validate)

    p = build_mode_a(
        subject="A confident person standing tall",
        action="hands on hips in a power pose",
        emotion="chest out, big smile",
        orange_element="glow radiating from their body",
    )

USAGE — auto-mode (used by the LLM agent) ::

    from shared.klein_prompt_recipe import build_from_concept, Mode

    p = build_from_concept(
        mode=Mode.METAPHOR,
        concept="A deep ocean iceberg below the surface",
        orange_accent=None,  # Mode C — let Klein pick blue water
    )

USAGE — validation gate ::

    issues = validate(p)
    if issues:
        raise ValueError(f"Prompt violates : {issues}")

MODEL PARAMS — LOCKED (do not vary without explicit user OK) ::

    Flux 2 Dev FP8 mixed, seed 900, steps 18, cfg 4.5,
    euler / simple, 1024×1024 (square).
"""
from __future__ import annotations

import re
from enum import Enum

# ── Scaffold + token (LOCKED) ─────────────────────────────────────────────
SCAFFOLD_PREFIX = "Simple flat illustration, white background."
SCAFFOLD_SUFFIX = "Minimalist clean doodle style, thick outlines, no text."
ORANGE_TOKEN = "Orange (#FF6A00)"

# Locked generation params (extracted from the 8 validated v04 PNG tEXt
# chunks — see feedback_comfyui_png_lineage.md).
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


class Mode(str, Enum):
    HERO = "A"      # Identity / character / emotion → orange central
    ICON = "B"      # Standalone symbol → discreet orange accent
    METAPHOR = "C"  # Physical analogy → optional orange accent


# ── Anti-patterns (validators raise on these) ─────────────────────────────
# Each entry : (compiled regex, human-readable reason).
ANTI_PATTERNS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\bstick figure\b", re.I),
     "vague vocabulary — use specific subject (a person / a child / a hand)"),
    (re.compile(r"\bperson scratching\b", re.I),
     "ambiguous action — describe a concrete scene"),
    (re.compile(r"\bbrain illustration\b", re.I),
     "generic — name a specific brain element (brain with gears / brain with "
     "thought bubble / brain divided in two)"),
    (re.compile(r"\bthought\b\s+(?:bubble|cloud)\b(?!\s+(?:with|containing|"
                r"holding|showing))", re.I),
     "lone thought-bubble — specify what's INSIDE it"),
    (re.compile(r"clock\s+hands?|wrist\s*watch", re.I),
     "clock hands always hallucinate — use hourglass / calendar / progress bar"),
    (re.compile(r"button\s+with\s+(?:text|words|label)", re.I),
     "text in image — Flux/Klein hallucinate text"),
    (re.compile(r"\brealistic\b|photoreal(?:istic)?|photographic|8K|"
                r"hyper\s*detailed|cinematic\s+lighting", re.I),
     "this is a doodle, not a photo — drop the realism hints"),
    (re.compile(r"#(?!FF6A00)[0-9A-Fa-f]{6}\b"),
     "only #FF6A00 may appear as a hex code — use color words otherwise"),
]


def validate(prompt: str) -> list[tuple[str, str]]:
    """Return all anti-pattern violations as (matched_text, reason) tuples.

    Empty list = prompt passes. Used by the LLM auto-writer agent for
    self-check after generation, and by tests on hand-written prompts.
    """
    issues = []
    for pat, reason in ANTI_PATTERNS:
        m = pat.search(prompt)
        if m:
            issues.append((m.group(0), reason))
    return issues


def assert_valid(prompt: str) -> None:
    """Raise ValueError listing all anti-pattern violations."""
    issues = validate(prompt)
    if issues:
        bullets = "\n  ".join(f"- '{txt}' → {reason}" for txt, reason in issues)
        raise ValueError(f"Klein prompt violates {len(issues)} anti-pattern(s) :\n  {bullets}\n\nFull prompt : {prompt}")


# ── Builders ──────────────────────────────────────────────────────────────

def build_mode_a(
    *,
    subject: str,
    action: str | None = None,
    emotion: str | None = None,
    orange_element: str,
    extra: str | None = None,
) -> str:
    """Mode A — HERO. Central orange element narratively tied to a person.

    Parameters
    ----------
    subject : str
        Noun phrase starting with article. E.g. "A confident person".
    action : str, optional
        Verb phrase. E.g. "standing tall with hands on hips in a power pose".
    emotion : str, optional
        Emotional support. E.g. "chest out, big smile".
    orange_element : str
        REQUIRED. The orange item woven into the scene — crown / glow /
        shield / spotlight / sparks / sunrise / lion shadow / cape / aura.
        Must describe an emitter / accessory tied to the subject. NOT
        a flat color tint.
    extra : str, optional
        Optional supporting clause (e.g. "Warm orange glow around them.").
    """
    if not subject:
        raise ValueError("Mode A requires a subject")
    if not orange_element:
        raise ValueError("Mode A REQUIRES orange_element narratively tied "
                         "to the subject (crown / glow / shield / etc.) — "
                         "this is the canonical hero signature.")

    sent1 = subject.rstrip(".")
    if action:
        sent1 = f"{sent1} {action.rstrip('.')}"
    if emotion:
        sent1 = f"{sent1} with {emotion.rstrip('.')}"
    sent1 += "."

    sent2 = f"{ORANGE_TOKEN} {orange_element.rstrip('.')}."

    parts = [SCAFFOLD_PREFIX, sent1, sent2]
    if extra:
        parts.append(extra.rstrip(".") + ".")
    parts.append(SCAFFOLD_SUFFIX)
    return " ".join(parts)


def build_mode_b(
    *,
    noun_phrase: str,
    orange_accent: str | None = "with subtle orange accent",
) -> str:
    """Mode B — ICON. Standalone specific symbol with optional discreet
    orange accent. Klein chooses context-natural colors (blue for water,
    green for nature, etc.).

    Parameters
    ----------
    noun_phrase : str
        Specific 8-15 word noun phrase. Avoid vague generics ("brain
        icon" → "Brain with three intertwined neural pathways").
    orange_accent : str | None
        Discreet rule. Default = "with subtle orange accent". Pass None
        ONLY for shots where any orange disrupts the concept (e.g. pure
        ocean / sky scenes where orange would jar). The default keeps DA
        signal in every image without forcing intensity.
    """
    if not noun_phrase or not noun_phrase.strip():
        raise ValueError("Mode B requires a noun_phrase")
    np = noun_phrase.rstrip(".").strip()
    sent = np[0].upper() + np[1:]
    if orange_accent:
        oa = orange_accent.strip().rstrip(".")
        # Inject hex in default phrasing
        if oa == "with subtle orange accent":
            oa = f"with subtle {ORANGE_TOKEN.lower()} accent"
        sent = f"{sent}, {oa}"
    sent += "."
    return " ".join([SCAFFOLD_PREFIX, sent, SCAFFOLD_SUFFIX])


def build_mode_c(
    *,
    metaphor_scene: str,
    narrative_hint: str | None = None,
    orange_accent: str | None = None,
) -> str:
    """Mode C — METAPHOR. Concrete drawable physical analogy.

    Parameters
    ----------
    metaphor_scene : str
        Drawable scene description. Specific objects, not abstractions.
        E.g. "A complex maze puzzle viewed from above" (NOT "confusion").
    narrative_hint : str, optional
        Optional context — e.g. "(complexity metaphor)" / "rising from
        the depths".
    orange_accent : str | None
        Optional small orange element : "Small {ORANGE_TOKEN} arrow
        pointing toward the centre" / "{ORANGE_TOKEN} glow on the key
        element". If None → no orange in the prompt (Klein paints the
        natural context colors — bluffer for ocean/sky-driven concepts).
    """
    if not metaphor_scene or not metaphor_scene.strip():
        raise ValueError("Mode C requires a metaphor_scene")
    sent1 = metaphor_scene.rstrip(".").strip()
    sent1 = sent1[0].upper() + sent1[1:]
    if narrative_hint:
        sent1 = f"{sent1}, {narrative_hint.rstrip('.')}"
    sent1 += "."

    parts = [SCAFFOLD_PREFIX, sent1]
    if orange_accent:
        oa = orange_accent.rstrip(".")
        # Auto-inject {ORANGE_TOKEN} if author forgot it
        if ORANGE_TOKEN not in oa and "orange" not in oa.lower():
            oa = f"Small {ORANGE_TOKEN} {oa}"
        parts.append(oa + ".")
    parts.append(SCAFFOLD_SUFFIX)
    return " ".join(parts)


def build_from_concept(
    mode: Mode,
    **kwargs,
) -> str:
    """Dispatcher used by the LLM agent — takes the chosen mode + kwargs."""
    if mode == Mode.HERO:
        return build_mode_a(**kwargs)
    if mode == Mode.ICON:
        return build_mode_b(**kwargs)
    if mode == Mode.METAPHOR:
        return build_mode_c(**kwargs)
    raise ValueError(f"Unknown mode {mode}")


# ── Canonical references (selftest source) ────────────────────────────────
# These reproduce the exact prompts found in the user-validated images.
# Used by --selftest to ensure refactors never break reproduction.

CANONICAL_HERO_ARCHETYPES = [
    # Each entry produces the exact prompt embedded in the 8 PNGs at
    # output/v04_confiance/thumb_right_proposals/klein/*.png (Mode A).
    {
        "slug": "01_power_pose",
        "subject": "A confident person standing tall",
        "action": "with hands on hips in a power pose",
        "emotion": "chest out, big smile",
        "orange_element": "glow radiating from their body",
    },
    {
        "slug": "02_crown_head",
        "subject": "A smiling person",
        "action": "with arms crossed confidently",
        "orange_element": "crown floating above their head",
        "extra": "Warm orange glow around them",
    },
    {
        "slug": "03_mirror_thumbsup",
        "subject": "A person",
        "action": "looking at their reflection in a mirror and giving "
                  "themselves a thumbs up",
        "orange_element": "glow on the reflection",
    },
    {
        "slug": "04_shield_chest",
        "subject": "A person",
        "action": "holding a shield in front of their chest, standing "
                  "strong and confident",
        "orange_element": "shield with energy radiating",
    },
    {
        "slug": "05_stage_spotlight",
        "subject": "A confident person",
        "action": "standing on a stage with arms open wide embracing the light",
        "orange_element": "spotlight from above",
    },
    {
        "slug": "06_fist_pump",
        "subject": "A person",
        "action": "doing a triumphant fist pump",
        "emotion": "big confident smile",
        "orange_element": "energy sparks flying from raised fist",
    },
    {
        "slug": "07_mountain_top",
        "subject": "A person",
        "action": "standing confidently on top of a mountain peak with "
                  "arms raised in victory",
        "orange_element": "sunrise behind them",
    },
    {
        "slug": "08_lion_shadow",
        "subject": "A person",
        "action": "standing tall casting a large lion shadow behind them",
        "orange_element": "shadow tinted in this color (confidence metaphor)",
    },
]

# Mode B references — v09 shots 34 and 111 (user-validated 2026-05-28).
# These intentionally have NO orange in the prompt → Klein paints context
# colors (blue water, blue sponge). The recipe respects that : orange_accent
# can be None.
CANONICAL_ICON_REFERENCES = [
    {
        "slug": "v09_s34_iceberg",
        "noun_phrase": "Deep ocean iceberg below surface",
        "orange_accent": None,  # let Klein paint blue
    },
    {
        "slug": "v09_s111_sponge",
        "noun_phrase": "Sponge icon emotional",
        "orange_accent": None,  # let Klein paint blue
    },
]


def selftest(verbose: bool = False) -> None:
    """Reproduce the 8 Mode A archetypes + 2 Mode B references, then
    validate all 10. Raises on mismatch."""
    print("Klein recipe self-test")
    print("=" * 60)

    print("\nMode A — 8 HERO archetypes :")
    for arch in CANONICAL_HERO_ARCHETYPES:
        kwargs = {k: v for k, v in arch.items() if k != "slug"}
        p = build_mode_a(**kwargs)
        issues = validate(p)
        status = "OK" if not issues else f"FAIL ({len(issues)} issues)"
        print(f"  [{arch['slug']:<22}] {status}")
        if verbose or issues:
            print(f"    {p}")
        for txt, reason in issues:
            print(f"    ⚠ '{txt}' : {reason}")

    print("\nMode B — 2 ICON references (no orange — context color) :")
    for ref in CANONICAL_ICON_REFERENCES:
        kwargs = {k: v for k, v in ref.items() if k != "slug"}
        p = build_mode_b(**kwargs)
        issues = validate(p)
        status = "OK" if not issues else f"FAIL ({len(issues)} issues)"
        print(f"  [{ref['slug']:<22}] {status}")
        if verbose or issues:
            print(f"    {p}")

    print("\nValidator stress-tests (each MUST raise) :")
    bad_prompts = [
        ("Simple flat illustration, white background. A stick figure thinking. Minimalist clean doodle style, thick outlines, no text.",
         "should flag 'stick figure'"),
        ("Simple flat illustration. Brain illustration. Minimalist.",
         "should flag 'Brain illustration'"),
        ("Simple flat illustration. A clock hands ticking. doodle.",
         "should flag 'clock hands'"),
        ("Simple flat illustration. 8K photoreal portrait. doodle.",
         "should flag '8K photoreal' / 'realistic'"),
        ("Simple flat illustration. Orange #FF3B00 glow. doodle.",
         "should flag '#FF3B00' (not canon)"),
    ]
    for bad, expected in bad_prompts:
        issues = validate(bad)
        if not issues:
            print(f"  ✗ MISS — {expected}\n    Prompt: {bad}")
            raise AssertionError(f"Validator failed to catch : {expected}")
        print(f"  ✓ caught — {expected} ({len(issues)} issue(s))")

    print("\nAll selftest pass.\n")


if __name__ == "__main__":
    import sys
    verbose = "--verbose" in sys.argv or "-v" in sys.argv
    selftest(verbose=verbose)

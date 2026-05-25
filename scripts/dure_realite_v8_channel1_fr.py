"""Channel 1 (seamless dark) — 8 French authority figures.

Template A (seamless atmospheric), short descriptions, varied seeds.
Figures: De Gaulle, Napoleon, Hugo, Pasteur, Molière, Jeanne d'Arc,
Marie Curie, Clemenceau.
Hugo + Napoleon already exist (v30/v31 pending) — skip if present.
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

FIGURES = [
    {
        "id": "v76_de_gaulle_ch1", "method": "A",
        "subject": (
            "Charles de Gaulle, tall imposing man with large nose, "
            "military kepi hat, dark uniform with medals, stern gaze"
        ),
        "palette": "Cool grey and navy blue with dim warm highlights.",
        "seed": 7100,
    },
    {
        "id": "v77_napoleon_ch1", "method": "A",
        "subject": (
            "Napoleon Bonaparte, stern slim man, dark hair, iconic "
            "black bicorne hat, green military uniform with medals"
        ),
        "palette": "Deep navy blue and gold with cream highlights.",
        "seed": 7200,
    },
    {
        "id": "v78_hugo_ch1", "method": "A",
        "subject": (
            "Victor Hugo, elderly man with full thick white beard "
            "and wild white hair, intense visionary gaze, dark coat"
        ),
        "palette": "Cool grey and ivory with dim warm highlights.",
        "seed": 7300,
    },
    {
        "id": "v79_pasteur_ch1", "method": "A",
        "subject": (
            "Louis Pasteur, mature man with full grey beard, "
            "serious gaze, dark 19th century formal coat"
        ),
        "palette": "Warm sepia and copper with dark shadows.",
        "seed": 7400,
    },
    {
        "id": "v80_moliere", "method": "A",
        "subject": (
            "Molière, the French playwright, mature man with "
            "dark curly hair, thin moustache, 17th century lace collar"
        ),
        "palette": "Deep burgundy and warm gold with dark shadows.",
        "seed": 7500,
    },
    {
        "id": "v81_jeanne_darc", "method": "A",
        "subject": (
            "Joan of Arc, young woman with short hair, "
            "medieval armor, determined fierce expression"
        ),
        "palette": "Steel grey and gold with warm candlelight.",
        "seed": 7600,
    },
    {
        "id": "v82_marie_curie_ch1", "method": "A",
        "subject": (
            "Marie Curie, mature woman with hair in a bun, "
            "determined expression, simple dark Victorian dress"
        ),
        "palette": "Deep emerald green and warm sepia with soft glow.",
        "seed": 7700,
    },
    {
        "id": "v83_clemenceau", "method": "A",
        "subject": (
            "Georges Clemenceau, elderly man with thick white "
            "walrus moustache, round skull cap, dark formal coat"
        ),
        "palette": "Cool grey and dark blue with warm highlights.",
        "seed": 7800,
    },
]


def main():
    print(f"=== Channel 1 FR — {len(FIGURES)} images ===")
    print("Template A (seamless atmospheric) — French authority figures")
    for f in FIGURES:
        print(f"  {f['method']} {f['id']:<25} (seed {f['seed']})")
    print()
    out = generate_batch(
        FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
        steps=18, cfg=4.5, timeout=600,
    )
    print(f"\n=== Done — {len(out)} images saved ===")


if __name__ == "__main__":
    main()

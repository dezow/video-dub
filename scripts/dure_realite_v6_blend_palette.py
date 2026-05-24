"""Dure Réalité v6 — fix blend + palettes variées.

Corrections appliquées :
- Template E : ajout "The figure gradually emerges from the atmospheric background"
- Palettes variées (plus de turquoise unique) — chaque figure a sa couleur
- Ratio 20/80 conservé (validé v5)
- Descriptions courtes conservées
- Seeds variées pour explorer

Test : 3 figures problématiques (Descartes, Pasteur, Spinoza) x2 palettes
     + 2 figures validées (Voltaire, Sénèque) avec nouvelles palettes
     = 8 images total
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

FIGURES = [
    # --- Descartes : 2 palettes ---
    {
        "id": "v60_descartes_v8", "method": "E",
        "subject": (
            "René Descartes, mature man with wavy dark brown hair, "
            "fine moustache, dark 17th century coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded geometric diagram hints"
        ),
        "palette": "Deep wine red and warm cream with aged gold accents.",
        "seed": 700,
    },
    {
        "id": "v61_descartes_v9", "method": "E",
        "subject": (
            "René Descartes, mature man with wavy dark brown hair, "
            "fine moustache, dark 17th century coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded geometric diagram hints"
        ),
        "palette": "Burnt sienna and warm umber with parchment cream highlights.",
        "seed": 2600,
    },
    # --- Pasteur : 2 palettes ---
    {
        "id": "v62_pasteur_v6", "method": "E",
        "subject": (
            "Louis Pasteur, mature man with full grey beard, "
            "serious gaze, dark 19th century formal coat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded laboratory glassware hints"
        ),
        "palette": "Deep emerald green and aged sepia with warm gold glow.",
        "seed": 700,
    },
    {
        "id": "v63_pasteur_v7", "method": "E",
        "subject": (
            "Louis Pasteur, mature man with full grey beard, "
            "serious gaze, dark 19th century formal coat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded laboratory glassware hints"
        ),
        "palette": "Cool indigo and warm parchment cream with violet accents.",
        "seed": 2600,
    },
    # --- Spinoza : 2 palettes ---
    {
        "id": "v64_spinoza_v8", "method": "E",
        "subject": (
            "Baruch Spinoza, dark wavy long hair, fine moustache, "
            "wearing dark 17th century black coat, introspective gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded leather-bound book hints"
        ),
        "palette": "Deep burgundy red and aged parchment with gold candlelight.",
        "seed": 700,
    },
    {
        "id": "v65_spinoza_v9", "method": "E",
        "subject": (
            "Baruch Spinoza, dark wavy long hair, fine moustache, "
            "wearing dark 17th century black coat, introspective gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded leather-bound book hints"
        ),
        "palette": "Warm amber and dark olive green with cream highlights.",
        "seed": 2600,
    },
    # --- Figures validées avec nouvelles palettes ---
    {
        "id": "v66_voltaire_v6", "method": "E",
        "subject": (
            "Voltaire, elderly thin man with powdered white wig, "
            "sharp ironic smile, dark coat with lace cravat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded candlelit salon hints"
        ),
        "palette": "Deep wine red and antique gold with parchment cream.",
        "seed": 700,
    },
    {
        "id": "v67_seneque_v6", "method": "E",
        "subject": (
            "Seneca the Younger, elderly bald man with short beard, "
            "draped white Roman toga, looking thoughtful"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded Roman column hints"
        ),
        "palette": "Cool indigo and deep violet with gold accents.",
        "seed": 600,
    },
]


def main():
    print(f"=== Dure Réalité v6 blend+palette — {len(FIGURES)} images ===")
    print("Template E + 'gradually emerges' + palettes variées")
    for f in FIGURES:
        pal_short = f['palette'][:40]
        print(f"  {f['id']:<25} seed={f['seed']}  {pal_short}...")
    print()
    out = generate_batch(
        FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
        steps=18, cfg=4.5, timeout=600,
    )
    print(f"\n=== Done — {len(out)} images saved ===")


if __name__ == "__main__":
    main()

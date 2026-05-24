"""Dure Réalité v4 — seed 700 fixe + descriptions courtes (canon exact).

Reproduire greek_philosopher_turq : MÊME seed (700), MÊME longueur de
description (~80 chars sujet, ~70 chars bg_detail). Seule différence :
le nom du personnage et ses 2-3 attributs iconiques.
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
        "id": "v46_voltaire_v5", "method": "E",
        "subject": (
            "Voltaire, elderly thin man with powdered white wig, "
            "sharp ironic smile, dark coat with lace cravat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded candlelit salon hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v47_descartes_v5", "method": "E",
        "subject": (
            "René Descartes, mature man with wavy dark brown hair, "
            "fine moustache, dark 17th century coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded geometric diagram hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v48_seneque_v5", "method": "E",
        "subject": (
            "Seneca the Younger, elderly bald man with short beard, "
            "draped white Roman toga, looking thoughtful"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded Roman column hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v49_pascal_v3", "method": "E",
        "subject": (
            "Blaise Pascal, young thin man with wavy chestnut hair, "
            "melancholic gaze, simple dark coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded monastic stone wall hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v50_pasteur_v3", "method": "E",
        "subject": (
            "Louis Pasteur, mature man with full grey beard, "
            "serious gaze, dark 19th century formal coat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded laboratory glassware hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v51_spinoza_v5", "method": "E",
        "subject": (
            "Baruch Spinoza, dark wavy long hair, fine moustache, "
            "wearing dark 17th century black coat, introspective gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded leather-bound book hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v52_de_gaulle_v2", "method": "E",
        "subject": (
            "Charles de Gaulle, tall imposing man with large nose, "
            "military kepi hat, dark uniform with medals"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded tricolore flag hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
    {
        "id": "v53_marie_curie_v2", "method": "E",
        "subject": (
            "Marie Curie, mature woman with hair in a bun, "
            "determined expression, simple dark Victorian dress"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded scientific instrument hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 700,
    },
]


def main():
    print(f"=== Dure Réalité v4 canon seed — {len(FIGURES)} images ===")
    print("Seed 700 FIXE + descriptions courtes + palette canon")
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

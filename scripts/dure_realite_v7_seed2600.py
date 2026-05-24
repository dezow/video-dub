"""Dure Réalité v7 — seed 2600 systématique + palettes cool-warm variées.

Insight v6 : seed 2600 + palettes cool-warm = meilleur taux de fondu.
On exploite ce pattern pour les figures encore manquantes + retry Descartes.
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
        "id": "v68_descartes_v10", "method": "E",
        "subject": (
            "René Descartes, mature man with wavy dark brown hair, "
            "fine moustache, dark 17th century coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded geometric diagram hints"
        ),
        "palette": "Cool indigo and warm parchment cream with violet accents.",
        "seed": 2600,
    },
    {
        "id": "v69_voltaire_v7", "method": "E",
        "subject": (
            "Voltaire, elderly thin man with powdered white wig, "
            "sharp ironic smile, dark coat with lace cravat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded candlelit salon hints"
        ),
        "palette": "Deep emerald green and aged sepia with warm gold glow.",
        "seed": 2600,
    },
    {
        "id": "v70_seneque_v7", "method": "E",
        "subject": (
            "Seneca the Younger, elderly bald man with short beard, "
            "draped white Roman toga, looking thoughtful"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded Roman column hints"
        ),
        "palette": "Warm amber and dark olive green with cream highlights.",
        "seed": 2600,
    },
    {
        "id": "v71_pascal_v4", "method": "E",
        "subject": (
            "Blaise Pascal, young thin man with wavy chestnut hair, "
            "melancholic gaze, simple dark coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded monastic stone wall hints"
        ),
        "palette": "Deep burgundy red and aged parchment with gold candlelight.",
        "seed": 2600,
    },
    {
        "id": "v72_de_gaulle_v3", "method": "E",
        "subject": (
            "Charles de Gaulle, tall imposing man with large nose, "
            "military kepi hat, dark uniform with medals"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded tricolore flag hints"
        ),
        "palette": "Cool indigo and warm parchment cream with violet accents.",
        "seed": 2600,
    },
    {
        "id": "v73_marie_curie_v3", "method": "E",
        "subject": (
            "Marie Curie, mature woman with hair in a bun, "
            "determined expression, simple dark Victorian dress"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded scientific instrument hints"
        ),
        "palette": "Warm amber and dark olive green with cream highlights.",
        "seed": 2600,
    },
    {
        "id": "v74_camus", "method": "E",
        "subject": (
            "Albert Camus, handsome man with slicked-back dark hair, "
            "cigarette, trench coat, existentialist intellectual gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded Algerian sunlight hints"
        ),
        "palette": "Deep emerald green and aged sepia with warm gold glow.",
        "seed": 2600,
    },
    {
        "id": "v75_hugo_v2", "method": "E",
        "subject": (
            "Victor Hugo, elderly man with full thick white beard "
            "and wild white hair, intense visionary gaze, dark coat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded gothic cathedral hints"
        ),
        "palette": "Cool indigo and warm parchment cream with violet accents.",
        "seed": 2600,
    },
]


def main():
    print(f"=== Dure Réalité v7 seed 2600 — {len(FIGURES)} images ===")
    print("Seed 2600 fixe + palettes cool-warm variées")
    for f in FIGURES:
        pal_short = f['palette'][:45]
        print(f"  {f['id']:<25} {pal_short}...")
    print()
    out = generate_batch(
        FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
        steps=18, cfg=4.5, timeout=600,
    )
    print(f"\n=== Done — {len(out)} images saved ===")


if __name__ == "__main__":
    main()

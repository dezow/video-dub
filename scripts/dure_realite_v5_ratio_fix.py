"""Dure Réalité v5 — ratio 65/35 + retry des 3 ratés + seeds variées.

Corrections :
- Template E ajusté : perso 20% droite, fond 80% gauche (était 25-30/70)
- Retry : Pasteur, Spinoza, Descartes (v4 = coupure brusque)
- Seeds variées (pas toutes 700) : 700, 600, 2600 (les 3 seeds canon)
- Descriptions courtes inchangées
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

FIGURES = [
    # Retry des 3 ratés avec seed 700
    {
        "id": "v54_descartes_v6", "method": "E",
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
        "id": "v55_pasteur_v4", "method": "E",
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
    # Retry Spinoza avec seed 600 (canon african sage)
    {
        "id": "v56_spinoza_v6", "method": "E",
        "subject": (
            "Baruch Spinoza, dark wavy long hair, fine moustache, "
            "wearing dark 17th century black coat, introspective gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded leather-bound book hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 600,
    },
    # Retry des 3 ratés avec seed 2600 (canon Platon)
    {
        "id": "v57_descartes_v7", "method": "E",
        "subject": (
            "René Descartes, mature man with wavy dark brown hair, "
            "fine moustache, dark 17th century coat with white collar"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded geometric diagram hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 2600,
    },
    {
        "id": "v58_pasteur_v5", "method": "E",
        "subject": (
            "Louis Pasteur, mature man with full grey beard, "
            "serious gaze, dark 19th century formal coat"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded laboratory glassware hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 2600,
    },
    {
        "id": "v59_spinoza_v7", "method": "E",
        "subject": (
            "Baruch Spinoza, dark wavy long hair, fine moustache, "
            "wearing dark 17th century black coat, introspective gaze"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, "
            "faded leather-bound book hints"
        ),
        "palette": "Mixed turquoise and aged sepia, warm cream highlights.",
        "seed": 2600,
    },
]


def main():
    print(f"=== Dure Réalité v5 ratio fix — {len(FIGURES)} images ===")
    print("Template E ajusté : perso 20% droite, fond 80% gauche")
    print("Retry Descartes/Pasteur/Spinoza x2 seeds (700 + 2600/600)")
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

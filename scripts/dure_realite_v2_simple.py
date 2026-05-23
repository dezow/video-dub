"""Dure Réalité v2 — re-test 6 figures avec template B SIMPLE (Platon verbatim).

Principe prompt-stability : le scaffold Platon v13 est SACRÉ. Variations
uniquement sur subject, bg_detail, palette.

Test :
- 4 figures qui ont raté en v1 (verbose) → re-run avec prompt simple
- 2 figures FR nouvelles pour diversification

Si validation user → on stabilise sur ce template SIMPLE.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

FIGURES = [
    # Re-test des 4 v1 ratés avec prompt simple
    {
        "id": "v32_seneque_v3", "method": "B",
        "subject": (
            "Seneca the Younger, the Roman Stoic philosopher, elderly bald man "
            "with weathered features and short beard, draped white Roman toga, "
            "wisdom and resignation in his expression, recognizable classical likeness"
        ),
        "bg_detail": "ancient Roman bath chamber hints, marble columns",
        "palette": "Deep indigo and violet with gold accents.",
        "seed": 5100,
    },
    {
        "id": "v33_spinoza_v3", "method": "B",
        "subject": (
            "Baruch Spinoza, the Dutch philosopher, dark wavy long hair, fine "
            "moustache and soft beard, wearing dark 17th century black coat "
            "with white collar, introspective gaze, recognizable likeness, "
            "Dutch Golden Age portrait style"
        ),
        "bg_detail": "Dutch 17th century study hints, faded leather books",
        "palette": "Deep burgundy red and parchment cream with gold accents.",
        "seed": 5200,
    },
    {
        "id": "v34_voltaire_v3", "method": "B",
        "subject": (
            "Voltaire, the French Enlightenment writer, elderly thin man with "
            "powdered white wig, sharp ironic smile, dark 18th century coat "
            "with lace cravat, holding a quill pen, recognizable likeness "
            "from Houdon sculpture and classical portraits"
        ),
        "bg_detail": "18th century Paris salon hints, distant fireplace glow",
        "palette": "Deep wine red and antique gold with parchment cream.",
        "seed": 5300,
    },
    {
        "id": "v35_descartes_v3", "method": "B",
        "subject": (
            "René Descartes, the French philosopher and mathematician, mature man "
            "with shoulder-length wavy dark brown hair, fine moustache and soft "
            "small beard, wearing dark 17th century formal coat with white lace "
            "collar, calm analytical expression, recognizable classical likeness"
        ),
        "bg_detail": "17th century scholar study hints, geometric diagrams",
        "palette": "Deep teal blue and warm sepia with cream highlights.",
        "seed": 5400,
    },
    # 2 nouvelles figures FR pour diversification
    {
        "id": "v36_pascal", "method": "B",
        "subject": (
            "Blaise Pascal, the 17th century French mathematician and philosopher, "
            "young pale thin man with shoulder-length wavy chestnut hair, "
            "melancholic gaze, wearing simple dark coat with white collar, "
            "recognizable likeness from classical portraits"
        ),
        "bg_detail": "17th century monastic study hints, faded crucifix on wall",
        "palette": "Sepia parchment and dark umber with faint blue accents.",
        "seed": 5500,
    },
    {
        "id": "v37_pasteur", "method": "B",
        "subject": (
            "Louis Pasteur, the French chemist and microbiologist, mature man "
            "with full grey beard and grey hair, serious scientific gaze, "
            "wearing dark 19th century formal coat with white shirt, "
            "recognizable likeness from classical portraits"
        ),
        "bg_detail": "19th century laboratory hints, glass vials and a microscope",
        "palette": "Warm sepia and copper accents with parchment cream.",
        "seed": 5600,
    },
]


def main():
    print(f"=== Dure Réalité v2 simple — {len(FIGURES)} images ===")
    print("Template B SIMPLE (Platon scaffold) — variations uniquement subject/bg_detail/palette")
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

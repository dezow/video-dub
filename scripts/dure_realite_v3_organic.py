"""Dure Réalité v3 — template E (organic blend canon v3/v2).

Le VRAI scaffold validé : celui de greek_philosopher_turq (seed 700) et
african_sage_blue (seed 600). Le fondu figure/fond est ORGANIQUE, pas
spécifié. Le perso est petit (25-30%), le bg décrit naturellement.

v32-v37 (template B Platon) rejetés : coupure trop franche/nette.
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
        "id": "v38_voltaire_v4", "method": "E",
        "subject": (
            "Voltaire, the French Enlightenment writer, elderly thin man "
            "with powdered white wig, sharp ironic smile, dark 18th century "
            "coat with lace cravat, holding a quill pen, recognizable "
            "likeness from Houdon sculpture and classical portraits"
        ),
        "bg_detail": (
            "Warm sepia parchment background on the left, faded "
            "candlelit Paris salon hints, distant bookshelves"
        ),
        "palette": "Deep wine red and antique gold with parchment cream.",
        "seed": 6100,
    },
    {
        "id": "v39_descartes_v4", "method": "E",
        "subject": (
            "René Descartes, the French philosopher and mathematician, "
            "mature man with shoulder-length wavy dark brown hair, fine "
            "moustache and soft small beard, wearing dark 17th century "
            "formal coat with white lace collar, calm analytical expression, "
            "recognizable classical likeness"
        ),
        "bg_detail": (
            "Deep teal and sepia atmospheric haze on the left, "
            "faded geometric diagrams and compass hints"
        ),
        "palette": "Deep teal blue and warm sepia with cream highlights.",
        "seed": 6200,
    },
    {
        "id": "v40_seneque_v4", "method": "E",
        "subject": (
            "Seneca the Younger, the Roman Stoic philosopher, elderly bald "
            "man with weathered features and short beard, draped white Roman "
            "toga, wisdom and resignation in his expression, recognizable "
            "classical likeness"
        ),
        "bg_detail": (
            "Deep indigo and violet mystical atmosphere on the left, "
            "subtle rays of golden light, like an ancient Roman bath "
            "chamber at twilight"
        ),
        "palette": "Deep indigo and violet with gold accents.",
        "seed": 6300,
    },
    {
        "id": "v41_spinoza_v4", "method": "E",
        "subject": (
            "Baruch Spinoza, the Dutch philosopher, dark wavy long hair, "
            "fine moustache and soft beard, wearing dark 17th century "
            "black coat with white collar, introspective gaze, recognizable "
            "likeness, Dutch Golden Age portrait style"
        ),
        "bg_detail": (
            "Deep burgundy red atmospheric haze on the left, subtle gold "
            "candlelight, a faint glimpse of leather-bound books"
        ),
        "palette": "Deep burgundy red, warm parchment cream, gold accents.",
        "seed": 6400,
    },
    {
        "id": "v42_pascal_v2", "method": "E",
        "subject": (
            "Blaise Pascal, the 17th century French mathematician and "
            "philosopher, young pale thin man with shoulder-length wavy "
            "chestnut hair, melancholic gaze, wearing simple dark coat "
            "with white collar, recognizable likeness from classical portraits"
        ),
        "bg_detail": (
            "Sepia parchment background on the left, faded monastic "
            "stone wall hints, soft candlelight glow"
        ),
        "palette": "Sepia parchment and dark umber with faint blue accents.",
        "seed": 6500,
    },
    {
        "id": "v43_pasteur_v2", "method": "E",
        "subject": (
            "Louis Pasteur, the French chemist and microbiologist, mature "
            "man with full grey beard and grey hair, serious scientific "
            "gaze, wearing dark 19th century formal coat with white shirt, "
            "recognizable likeness from classical portraits"
        ),
        "bg_detail": (
            "Warm sepia and copper atmospheric haze on the left, faint "
            "glassware and scientific instruments hints"
        ),
        "palette": "Warm sepia and copper accents with parchment cream.",
        "seed": 6600,
    },
    {
        "id": "v44_de_gaulle", "method": "E",
        "subject": (
            "Charles de Gaulle, the French general and president, tall "
            "imposing man with distinctive large nose, military kepi hat, "
            "dark military uniform with medals, stern patriotic expression, "
            "recognizable likeness from photographs and official portraits"
        ),
        "bg_detail": (
            "Cool grey and navy atmospheric haze on the left, faint "
            "tricolore flag hints, soft patriotic twilight"
        ),
        "palette": "Cool navy blue and grey with faint gold accents.",
        "seed": 6700,
    },
    {
        "id": "v45_marie_curie", "method": "E",
        "subject": (
            "Marie Curie, the Polish-French physicist, mature woman with "
            "hair pulled back in a bun, serious determined expression, "
            "wearing simple dark Victorian dress with high collar, "
            "recognizable likeness from Nobel portraits"
        ),
        "bg_detail": (
            "Deep emerald green and sepia atmospheric haze on the left, "
            "faint radium glow and laboratory glass hints"
        ),
        "palette": "Deep emerald green and warm sepia with soft gold glow.",
        "seed": 6800,
    },
]


def main():
    print(f"=== Dure Réalité v3 organic — {len(FIGURES)} images ===")
    print("Template E (canon v3/v2 organic blend)")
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

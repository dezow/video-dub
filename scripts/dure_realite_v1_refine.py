"""Dure Réalité v1 — re-génère figures refine (templates B/C corrigés).

Pour matcher exactement les canons Platon (méthode B) et African sage
(méthode C), on relance avec :
- Méthode B : décor THÉMATIQUE sérieux gauche + blend en NUAGE irrégulier
- Méthode C : bord parchemin DISCRET + perso 25-30% droite (pas centré)

Et on ajoute les figures FR canon qui n'étaient pas dans le roster v0
(Hugo, Descartes, Voltaire — déjà liste, Napoléon, De Gaulle).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch  # noqa: E402

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

# 4 refine + 2 nouvelles FR + 2 méthode B figures FR fortes
FIGURES = [
    # ─── Refine méthode B (avec décor thématique + cloud blend) ──────
    {
        "id": "v24_aristote_v2", "method": "B",
        "subject": (
            "Aristotle, the ancient Greek philosopher, mature man with full short "
            "brown beard and curly hair, intelligent inquiring gaze, wearing reddish-"
            "brown Greek robes, recognizable classical likeness from Renaissance "
            "paintings"
        ),
        "bg_detail": (
            "the Lyceum garden of Athens at golden hour, classical Greek columns "
            "and olive trees in the distance, atmospheric stone path"
        ),
        "palette": "Burnt sienna and burgundy red with warm cream stone highlights.",
        "seed": 4100,
    },
    {
        "id": "v25_carl_jung_v2", "method": "B",
        "subject": (
            "Carl Jung, the Swiss psychoanalyst, older man with white hair receding, "
            "round glasses, kind but penetrating gaze, dark 20th century three-piece "
            "suit with bow tie, recognizable likeness, academic painted portrait style"
        ),
        "bg_detail": (
            "an ancient Bollingen Tower interior at dusk, candlelit alchemical "
            "manuscripts and a stained-glass mandala window, mystical atmosphere"
        ),
        "palette": "Deep forest green and warm cream with subtle gold candle glow.",
        "seed": 4200,
    },
    # ─── Refine méthode C (bord parchemin LÉGER + perso 25-30%) ──────
    {
        "id": "v26_seneque_v2", "method": "C",
        "subject": (
            "Seneca the Younger, the Roman Stoic philosopher, elderly bald man with "
            "weathered features and short beard, draped white Roman toga, "
            "wisdom and resignation in his expression, recognizable classical likeness"
        ),
        "bg_detail": (
            "deep indigo and violet mystical atmospheric mist with subtle "
            "rays of golden light, like an ancient Roman bath chamber at twilight"
        ),
        "palette": "Deep indigo, violet and gold accents.",
        "seed": 4300,
    },
    {
        "id": "v27_spinoza_v2", "method": "C",
        "subject": (
            "Baruch Spinoza, the Dutch philosopher, dark wavy long hair, fine "
            "moustache and soft beard, wearing dark 17th century black coat with "
            "white collar, introspective gaze, recognizable likeness, Dutch Golden "
            "Age portrait style"
        ),
        "bg_detail": (
            "deep burgundy red atmospheric haze with subtle gold candlelight from the "
            "left, a faint glimpse of a Dutch 17th century study"
        ),
        "palette": "Deep burgundy red, warm parchment cream, gold accents.",
        "seed": 4400,
    },
    # ─── Nouvelles figures FR fortes méthode B ───────────────────────
    {
        "id": "v28_voltaire_v2", "method": "B",
        "subject": (
            "Voltaire, the French Enlightenment writer, elderly thin man with "
            "powdered white wig, sharp ironic smile, dark 18th century coat with "
            "lace cravat, holding a quill pen, recognizable likeness from Houdon "
            "sculpture and classical portraits"
        ),
        "bg_detail": (
            "an 18th century Paris salon library with rows of bound books and a "
            "warm fireplace glow, antique writing desk, atmospheric"
        ),
        "palette": "Deep wine red and antique gold with parchment cream.",
        "seed": 4500,
    },
    {
        "id": "v29_descartes_v2", "method": "B",
        "subject": (
            "René Descartes, the French philosopher and mathematician, mature man "
            "with shoulder-length wavy dark brown hair, fine moustache and soft "
            "small beard, wearing dark 17th century formal coat with white lace "
            "collar, calm analytical expression, recognizable classical likeness"
        ),
        "bg_detail": (
            "a 17th century scholar's study with geometric diagrams on parchment, "
            "antique compass and globe on a desk, candlelit atmosphere"
        ),
        "palette": "Deep teal blue and warm sepia with cream highlights.",
        "seed": 4600,
    },
    # ─── Figures FR canon méthode A (seamless) — restes du roster ────
    {
        "id": "v30_hugo", "method": "A",
        "subject": (
            "Victor Hugo, the great French writer, elderly man with full thick white "
            "beard and wild white hair, intense visionary gaze, dark formal 19th "
            "century coat, recognizable iconic likeness from Bonnat portraits"
        ),
        "palette": "Cool grey and ivory with dim warm highlights.",
        "seed": 4700,
    },
    {
        "id": "v31_napoleon", "method": "A",
        "subject": (
            "Napoleon Bonaparte, the French Emperor, stern slim man in his early "
            "thirties, dark hair, wearing his iconic black bicorne hat and a "
            "green-and-white military uniform with Légion d'honneur star, right "
            "hand tucked inside his waistcoat, recognizable likeness from David "
            "and Ingres paintings"
        ),
        "palette": "Deep navy blue and gold with cream highlights.",
        "seed": 4800,
    },
]


def main():
    print(f"=== Dure Réalité v1 refine — {len(FIGURES)} images ===")
    for f in FIGURES:
        print(f"  {f['method']} {f['id']:<25} (seed {f['seed']})")
    print()
    out = generate_batch(FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
                        steps=18, cfg=4.5, timeout=600)
    print(f"\n=== Done — {len(out)} images saved ===")


if __name__ == "__main__":
    main()

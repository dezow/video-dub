"""Batch 16 images Dure Réalité v0 — 4 méthodes × 4 figures connues."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts.flux2_dure_realite import generate_batch

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

# ── Roster définitif (16 figures, 4 par méthode) ─────────────────────────
FIGURES = [
    # ─── Méthode A — Seamless atmospheric ─────────────────────────────
    {
        "id": "v8_lao_tseu", "method": "A",
        "subject": (
            "Lao Tzu, the ancient Chinese sage and founder of Taoism, "
            "elderly Asian wise man with long thin white beard and bald top, "
            "wearing simple traditional grey-and-cream Chinese robes, "
            "calm contemplative expression, recognizable iconic likeness, "
            "classical Chinese ink painting style adapted to oil"
        ),
        "palette": "Warm sepia, dim gold and aged cream tones.",
        "seed": 2100,
    },
    {
        "id": "v9_sun_tzu", "method": "A",
        "subject": (
            "Sun Tzu, the ancient Chinese strategist general, "
            "stern Asian warrior philosopher in ornate antique Chinese armor, "
            "small beard, piercing gaze, recognizable iconic strategist likeness, "
            "ancient Chinese painted portrait style"
        ),
        "palette": "Dark amber, bronze and deep umber tones with golden highlights.",
        "seed": 2200,
    },
    {
        "id": "v10_schopenhauer", "method": "A",
        "subject": (
            "Arthur Schopenhauer, the German pessimist philosopher, "
            "elderly man with iconic wild white side-burns and disheveled white hair, "
            "intense scowling expression, dark 19th century formal coat with cravat, "
            "recognizable likeness, academic painted portrait style"
        ),
        "palette": "Cool grey, charcoal and muted brown tones with cold light.",
        "seed": 2300,
    },
    {
        "id": "v11_bouddha", "method": "A",
        "subject": (
            "The Buddha (Gautama Siddhartha), serene Asian sage with shaved head, "
            "ushnisha crown bump, elongated ear lobes, eyes half-closed in meditation, "
            "draped saffron-orange monastic robe, gentle smile, "
            "recognizable Buddha iconography, Tibetan-Indian classical painted style"
        ),
        "palette": "Warm saffron, deep ochre and golden tones.",
        "seed": 2400,
    },

    # ─── Méthode B — Split franc + blend ──────────────────────────────
    {
        "id": "v12_socrate", "method": "B",
        "subject": (
            "Socrates, the ancient Greek philosopher, balding short curly beard, "
            "snub nose, intense penetrating eyes, wearing a draped grey-white Greek tunic, "
            "recognizable classical likeness from ancient sculpture"
        ),
        "palette": "Earthy ochre and stone-grey tones with a warm parchment accent.",
        "bg_detail": "ancient Greek faded fresco hints, columns silhouette",
        "seed": 2500,
    },
    {
        "id": "v13_platon", "method": "B",
        "subject": (
            "Plato, the ancient Greek philosopher, mature man with full grey beard and "
            "wavy long hair, dignified noble expression, wearing white Greek tunic with "
            "deep blue mantle, recognizable classical likeness"
        ),
        "palette": "Deep cerulean blue and parchment cream with stone highlights.",
        "bg_detail": "ancient Athenian academy hints, marble texture",
        "seed": 2600,
    },
    {
        "id": "v14_aristote", "method": "B",
        "subject": (
            "Aristotle, the ancient Greek philosopher, mature man with full short brown "
            "beard and curly hair, intelligent inquiring gaze, wearing reddish-brown Greek "
            "robes, recognizable classical likeness from Renaissance paintings"
        ),
        "palette": "Burnt sienna and burgundy red with cream parchment void.",
        "bg_detail": "ancient scroll texture, geometrical schematics faint",
        "seed": 2700,
    },
    {
        "id": "v15_carl_jung", "method": "B",
        "subject": (
            "Carl Jung, the Swiss psychoanalyst, older man with white hair receding, "
            "round glasses, kind but penetrating gaze, dark 20th century three-piece suit "
            "with bow tie, recognizable likeness, academic painted portrait style"
        ),
        "palette": "Deep forest green and parchment cream with subtle gold accents.",
        "bg_detail": "subtle mandala patterns, alchemy symbols faded",
        "seed": 2800,
    },

    # ─── Méthode C — Torn parchment edges ─────────────────────────────
    {
        "id": "v16_seneque", "method": "C",
        "subject": (
            "Seneca the Younger, the Roman Stoic philosopher, elderly bald man with "
            "weathered features and short beard, draped white Roman toga, "
            "wisdom and resignation in his expression, recognizable classical likeness"
        ),
        "palette": "Deep indigo and violet with parchment torn edges and gold accents.",
        "bg_detail": "rich indigo midnight gradient haze",
        "seed": 2900,
    },
    {
        "id": "v17_spinoza", "method": "C",
        "subject": (
            "Baruch Spinoza, the Dutch philosopher, dark wavy long hair, fine moustache and "
            "soft beard, wearing dark 17th century black coat with white collar, "
            "introspective gaze, recognizable likeness, Dutch Golden Age portrait style"
        ),
        "palette": "Deep burgundy red and warm parchment with torn ragged edges.",
        "bg_detail": "Dutch Golden Age interior atmospheric haze",
        "seed": 3000,
    },
    {
        "id": "v18_kant", "method": "C",
        "subject": (
            "Immanuel Kant, the German philosopher, small slim elderly man with powdered "
            "white wig, thin lipped, precise expression, dark 18th century formal coat with "
            "lace cravat, recognizable likeness, academic painted portrait"
        ),
        "palette": "Forest green and aged sepia parchment with torn edges.",
        "bg_detail": "18th century Königsberg study atmosphere",
        "seed": 3100,
    },
    {
        "id": "v19_voltaire", "method": "C",
        "subject": (
            "Voltaire, the French Enlightenment writer, elderly thin man with powdered "
            "white wig, sharp ironic smile, dark 18th century coat, holding a quill pen, "
            "recognizable likeness from Houdon sculpture and classical portraits"
        ),
        "palette": "Deep wine red and antique gold with parchment torn edges.",
        "bg_detail": "18th century Paris salon faded fresco hints",
        "seed": 3200,
    },

    # ─── Méthode D — Parchment-dominant ───────────────────────────────
    {
        "id": "v20_confucius", "method": "D",
        "subject": (
            "Confucius, the ancient Chinese sage, elderly Asian man with long thin white "
            "beard and long mustaches, wearing traditional dignified Chinese scholar robes "
            "with hat, calm composed expression, recognizable iconic Confucian likeness"
        ),
        "palette": "Aged parchment beige with red Chinese-ink accents.",
        "seed": 3300,
    },
    {
        "id": "v21_pascal", "method": "D",
        "subject": (
            "Blaise Pascal, the 17th century French mathematician and philosopher, "
            "young pale thin man with shoulder-length wavy chestnut hair, melancholic gaze, "
            "wearing simple dark coat with white collar, recognizable likeness from "
            "classical portraits"
        ),
        "palette": "Sepia parchment with dark umber and faint blue accents.",
        "seed": 3400,
    },
    {
        "id": "v22_diogene", "method": "D",
        "subject": (
            "Diogenes the Cynic, ancient Greek philosopher, weathered old man with wild "
            "unkempt grey beard and long hair, wearing tattered simple cloth robe, "
            "intense piercing gaze, holding an oil lamp, recognizable classical likeness"
        ),
        "palette": "Aged parchment yellow with dark umber and amber accents.",
        "seed": 3500,
    },
    {
        "id": "v23_epictete", "method": "D",
        "subject": (
            "Epictetus, the Stoic Greek philosopher (former slave), elderly bald man with "
            "grey curly beard, simple draped grey Greek tunic, dignified humble expression, "
            "leaning on a staff, recognizable classical likeness"
        ),
        "palette": "Aged parchment with deep teal and gold accents.",
        "seed": 3600,
    },
]


def main():
    print(f"=== Dure Réalité v0 batch — {len(FIGURES)} images ===")
    print(f"  Méthode A : 4 figures (seamless)")
    print(f"  Méthode B : 4 figures (split franc + blend)")
    print(f"  Méthode C : 4 figures (torn parchment)")
    print(f"  Méthode D : 4 figures (parchment-dominant)")
    print(f"\nDispatch 2-by-2 on ports 8188 / 8189 (dual-GPU)")
    print()
    out_paths = generate_batch(
        FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
        steps=18, cfg=4.5, timeout=600,
    )
    print(f"\n=== Done — {len(out_paths)} images saved ===")


if __name__ == "__main__":
    main()

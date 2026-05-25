"""Channel 1 FR — prompts EXACTEMENT alignés sur les approved (Marc Aurèle/Nietzsche/Freud).

Différences identifiées et corrigées :
- Descriptions sujet au MÊME niveau de détail (~120 chars, style "title + attributes + style reference")
- PAS de palette (les 3 approved n'en ont pas — le champ est vide)
- Seeds variées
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
        "id": "v84_de_gaulle_ch1v2", "method": "A",
        "subject": (
            "Charles de Gaulle the French president, tall imposing man "
            "with large nose, military kepi hat, dark uniform with medals, "
            "stern patriotic gaze, recognizable likeness, "
            "classical European painted portrait style"
        ),
        "palette": "",
        "seed": 1100,
    },
    {
        "id": "v85_napoleon_ch1v2", "method": "A",
        "subject": (
            "Napoleon Bonaparte the French Emperor, stern slim man, "
            "dark hair, iconic black bicorne hat, green military uniform "
            "with medals, right hand in waistcoat, recognizable likeness "
            "from David paintings"
        ),
        "palette": "",
        "seed": 1200,
    },
    {
        "id": "v86_hugo_ch1v2", "method": "A",
        "subject": (
            "Victor Hugo the great French writer, elderly man with full "
            "thick white beard and wild white hair, intense visionary gaze, "
            "dark formal 19th century coat, recognizable likeness, "
            "classical European painted portrait style"
        ),
        "palette": "",
        "seed": 1300,
    },
    {
        "id": "v87_pasteur_ch1v2", "method": "A",
        "subject": (
            "Louis Pasteur the French chemist, mature man with full grey "
            "beard and grey hair, serious scientific gaze, dark 19th "
            "century formal coat, recognizable likeness from classical "
            "portraits, academic painted portrait style"
        ),
        "palette": "",
        "seed": 1100,
    },
    {
        "id": "v88_moliere_ch1", "method": "A",
        "subject": (
            "Molière the French playwright, mature man with dark wavy "
            "shoulder-length hair, thin moustache, ornate 17th century "
            "coat with lace collar, sharp intelligent expression, "
            "recognizable likeness, classical painted portrait style"
        ),
        "palette": "",
        "seed": 1200,
    },
    {
        "id": "v89_jeanne_darc_ch1", "method": "A",
        "subject": (
            "Joan of Arc the French heroine, young woman with short "
            "cropped hair, medieval plate armor and chainmail, determined "
            "fierce expression, recognizable likeness from classical "
            "paintings, historical painted portrait style"
        ),
        "palette": "",
        "seed": 1300,
    },
    {
        "id": "v90_marie_curie_ch1v2", "method": "A",
        "subject": (
            "Marie Curie the French physicist, mature woman with hair "
            "pulled back in a bun, serious determined expression, simple "
            "dark Victorian dress with high collar, recognizable likeness, "
            "classical European painted portrait style"
        ),
        "palette": "",
        "seed": 1100,
    },
    {
        "id": "v91_clemenceau_ch1", "method": "A",
        "subject": (
            "Georges Clemenceau the French prime minister, elderly man "
            "with thick white walrus moustache, round skull cap, dark "
            "formal coat, stern determined expression, recognizable "
            "likeness, academic painted portrait style"
        ),
        "palette": "",
        "seed": 1200,
    },
]


def main():
    print(f"=== Channel 1 FR ALIGNED — {len(FIGURES)} images ===")
    print("Template A — descriptions alignées sur approved (Marc Aurèle/Nietzsche/Freud)")
    print("PAS de palette, descriptions ~150 chars avec 'recognizable likeness' + style ref")
    for f in FIGURES:
        subj_len = len(f["subject"])
        print(f"  {f['id']:<30} seed={f['seed']}  subject={subj_len} chars")
    print()
    out = generate_batch(
        FIGURES, out_dir=STRAT_DIR, manifest_dir=STRAT_DIR,
        steps=18, cfg=4.5, timeout=600,
    )
    print(f"\n=== Done — {len(out)} images saved ===")


if __name__ == "__main__":
    main()

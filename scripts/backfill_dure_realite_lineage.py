"""Backfill _image_manifest.json pour les bg AI déjà générés.

Reconstruit l'historique des 7 images Flux 2 produites pendant la session
2026-05-23 (verdicts user explicites inclus).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from shared.shorts._image_manifest import register_image, find_by_id, set_verdict

STRAT_DIR = ROOT / "projects/dure_realite/_strategies/B_flux2"

# Common metadata
COMMON = {
    "model": "flux2_dev_fp8mixed",
    "width": 1088,
    "height": 1920,
    "endpoint": "http://127.0.0.1:8188",
}

# Prompt verbatim used during the session (reconstructed from history)
PROMPT_SEAMLESS_GENERIC = (
    "Vintage cinematic oil painting in baroque chiaroscuro style. "
    "An old bearded wise man wearing a dark robe is positioned on the RIGHT side of the frame. "
    "He looks pensive, gazing slightly down. "
    "Warm sepia and amber tones, rich golden hour lighting. "
    "The LEFT half of the frame is dark and out of focus with rich negative space (suitable for text overlay). "
    "Deep dramatic shadows in the style of Rembrandt and Caravaggio. "
    "Aged parchment texture. Masterful painted brushwork. Vertical 9:16 portrait composition."
)
PROMPT_RIGHT_THIRD = (
    "Vintage cinematic oil painting in baroque chiaroscuro style. "
    "ON THE FAR RIGHT SIDE OF THE FRAME, an elderly bearded wise man in a dark hooded robe. "
    "He occupies ONLY the right 25-30% of the canvas, positioned at the right margin. "
    "His head and torso visible in profile, looking down to the LEFT. "
    "The LEFT 70% of the frame is intentionally empty and dark, "
    "with soft golden glow, atmospheric mist, parchment texture (negative space for text overlay). "
    "Warm sepia and amber tones. Deep dramatic shadows like Rembrandt and Caravaggio. "
    "Painted brushwork visible. Vertical 9:16 portrait composition. "
    "Wide negative space on the left, subject confined to the right edge."
)
BASE_COMPO = (
    "Vintage cinematic oil painting in baroque chiaroscuro style. "
    "Painted brushwork visible, masterful renaissance fine art. "
    "{SUBJECT} positioned at the FAR RIGHT EDGE of the frame, "
    "occupying only the right 25-30% of the canvas (right margin). "
    "Chest-up framing (American shot / waist-up). "
    "Three-quarter view, the subject's face turned toward camera with light catching the cheek. "
    "{BG_DESC} "
    "The LEFT 70% of the frame is intentionally empty negative space "
    "(textured atmospheric background, no other subjects). "
    "Painted parchment texture on the edges. {PALETTE} "
    "Tall vertical 9:16 portrait composition. Deep dramatic shadows."
)
PROMPT_NAMED_TIGHT = (
    "Vintage cinematic oil painting in the style of a classical 17th century masterpiece. "
    "Painted brushwork visible, museum quality fine art. "
    "On the FAR RIGHT EDGE of the frame: {SUBJECT}. "
    "The figure is SMALL, occupying only the right 25% of the canvas (tight chest-up framing, not full body). "
    "Three-quarter view, face turned 30 degrees toward camera with light catching the cheek. "
    "The LEFT 75% of the frame is intentionally empty negative space: "
    "soft atmospheric darkness with subtle gradient, deep warm shadows, no other subjects. "
    "SEAMLESS atmospheric background, NO torn paper edge, NO parchment cutout boundary. "
    "The subject blends naturally into the dark atmospheric space. "
    "Deep dramatic chiaroscuro shadows in the style of Rembrandt and Caravaggio. "
    "Tall vertical 9:16 portrait composition. "
    "The figure is far right, small, dignified, recognizable, charismatic."
)

ENTRIES = [
    {
        "id": "v0_s100",
        "file": "bg_flux2_s100.png",
        "method": "D_parchment_dominant",
        "subject": "Wise hooded monk (anonymous)",
        "prompt": PROMPT_RIGHT_THIRD,
        "seed": 100,
        "steps": 18,
        "cfg": 4.0,
        "verdict": "approved",
        "user_note": "REF canon méthode D — parchemin texturé, perso profil droite",
    },
    {
        "id": "v1_s200",
        "file": "bg_flux2_s200.png",
        "method": "D_parchment_dominant",
        "subject": "Wise hooded monk (anonymous)",
        "prompt": PROMPT_RIGHT_THIRD,
        "seed": 200,
        "steps": 18,
        "cfg": 4.0,
        "verdict": "pending",
    },
    {
        "id": "v2_s300",
        "file": "bg_flux2_s300.png",
        "method": "B_split_franc",
        "subject": "Wise hooded monk (anonymous)",
        "prompt": PROMPT_RIGHT_THIRD,
        "seed": 300,
        "steps": 18,
        "cfg": 4.0,
        "verdict": "refine",
        "user_note": "Rupture franche parchemin/fond très brusque — à raffiner avec figure connue",
    },
    {
        "id": "v1_elder_woman_red",
        "file": "bg_v1_elder_woman_red.png",
        "method": "B_split_franc",
        "subject": "Elderly peasant woman with grey hair and head scarf",
        "prompt": BASE_COMPO.format(
            SUBJECT="An elderly weathered peasant woman with grey hair tied back, head scarf",
            BG_DESC="Deep brick-red wall behind her, soft window light from the LEFT.",
            PALETTE="Warm rust red, sienna and amber tones, golden glow.",
        ),
        "seed": 500,
        "steps": 15,
        "cfg": 4.0,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8188",
        "verdict": "rejected",
        "user_note": "Perso 70% width (devait être 25-30%), transition parchemin/rouge brutale",
    },
    {
        "id": "v2_african_sage_blue",
        "file": "bg_v2_african_sage_blue.png",
        "method": "C_torn_parchment",
        "subject": "Elderly African wise man with grey beard, simple dark tunic",
        "prompt": BASE_COMPO.format(
            SUBJECT="An elderly African wise man with grey beard, simple dark tunic, calm pensive expression",
            BG_DESC="Indigo and midnight blue mystical atmosphere on the left, soft purple haze.",
            PALETTE="Cool indigo, deep blue and violet with gold accents.",
        ),
        "seed": 600,
        "steps": 15,
        "cfg": 4.0,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8189",
        "verdict": "approved",
        "user_note": "REF canon méthode C — torn parchment + indigo + sage convaincant",
    },
    {
        "id": "v3_greek_philosopher_turq",
        "file": "bg_v3_greek_philosopher_turq.png",
        "method": "B_split_franc",
        "subject": "Bearded Greek philosopher in a draped tunic",
        "prompt": BASE_COMPO.format(
            SUBJECT="A bearded Greek philosopher in his fifties wearing a draped tunic, looking thoughtful",
            BG_DESC="Sepia parchment background on the left, faded mythological mural hints.",
            PALETTE="Mixed turquoise and aged sepia, warm cream highlights.",
        ),
        "seed": 700,
        "steps": 15,
        "cfg": 4.0,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8188",
        "verdict": "approved",
        "user_note": "REF canon méthode B — split franc parchemin/turquoise, perso magnifié",
    },
    {
        "id": "v4_young_woman_meditative",
        "file": "bg_v4_young_woman_meditative.png",
        "method": "A_seamless",
        "subject": "Young meditative woman with long dark hair, linen dress",
        "prompt": BASE_COMPO.format(
            SUBJECT="A young woman in her thirties with long dark hair, contemplative gaze, simple linen dress",
            BG_DESC="Dark moody chapel-like atmosphere, single candle glow from the LEFT.",
            PALETTE="Warm umber, terracotta and dim gold.",
        ),
        "seed": 800,
        "steps": 15,
        "cfg": 4.0,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8189",
        "verdict": "pending",
    },
    {
        "id": "v5_marc_aurele",
        "file": "bg_v5_marc_aurele.png",
        "method": "A_seamless",
        "subject": "Marc Aurèle (Roman Emperor philosopher)",
        "prompt": PROMPT_NAMED_TIGHT.format(
            SUBJECT="Marcus Aurelius, the Roman Emperor philosopher, wearing a draped toga, "
                    "classical Roman features, calm stoic expression, short curly hair and beard, "
                    "ancient Roman painted portrait style"
        ),
        "seed": 1100,
        "steps": 18,
        "cfg": 4.5,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8188",
        "verdict": "approved",
        "user_note": "REF canon méthode A — Marc Aurèle reconnaissable + seamless atmospheric",
    },
    {
        "id": "v6_nietzsche",
        "file": "bg_v6_nietzsche.png",
        "method": "A_seamless",
        "subject": "Friedrich Nietzsche (German philosopher)",
        "prompt": PROMPT_NAMED_TIGHT.format(
            SUBJECT="Friedrich Nietzsche the German philosopher, his iconic thick walrus moustache, "
                    "dark formal 19th century jacket, intense piercing eyes, recognizable likeness, "
                    "academic painted portrait style"
        ),
        "seed": 1200,
        "steps": 18,
        "cfg": 4.5,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8189",
        "verdict": "approved",
        "user_note": "REF canon méthode A — Nietzsche moustache walrus iconique",
    },
    {
        "id": "v7_freud",
        "file": "bg_v7_freud.png",
        "method": "A_seamless",
        "subject": "Sigmund Freud (Austrian neurologist)",
        "prompt": PROMPT_NAMED_TIGHT.format(
            SUBJECT="Sigmund Freud the Austrian neurologist, his iconic white beard and round spectacles, "
                    "dark formal suit, holding a cigar in his hand, recognizable likeness, "
                    "classical European painted portrait style"
        ),
        "seed": 1300,
        "steps": 18,
        "cfg": 4.5,
        "width": 1024,
        "height": 1792,
        "endpoint": "http://127.0.0.1:8188",
        "verdict": "approved",
        "user_note": "REF canon méthode A — Freud lunettes + barbe + cigare",
    },
]


def main():
    print(f"Backfill {len(ENTRIES)} entries into {STRAT_DIR / '_image_manifest.json'}")
    for entry in ENTRIES:
        # Merge common
        full = {**COMMON, **entry}
        try:
            register_image(STRAT_DIR, full)
            print(f"  ✓ {entry['id']:<35} {entry.get('method','?'):<22} {entry.get('verdict','?')}")
        except ValueError as e:
            print(f"  ⚠ {entry['id']:<35} already exists, skipping")
    print(f"\nDone.")


if __name__ == "__main__":
    main()

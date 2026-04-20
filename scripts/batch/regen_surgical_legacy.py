#!/usr/bin/env python3
"""
Round-3 surgical regen — 12 shots EP02/05/06 using LEGACY EP01/EP02 prompt pattern.

Reference gold-standard: EP02 #23 cerise C (approved) + EP01 #15 banane C (approved).
Pattern: negation tripartite + face affirmation + body uniformity triple.

PREVIOUS ATTEMPTS FAILED (archived):
- Round-1 v2 (overnight): v5 "PLAIN matte" prefix → stripped fruit identity (disease-fix but doll-bodied)
- Round-2 v2/v3 (this script's predecessor): custom "NOT a round human head" → induced human rendering

This round uses the legacy EP01/EP02 pattern that produced approved images.

Usage:
    python scripts/batch/regen_surgical_legacy.py [--dry-run]
"""
import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

from shared.comfyui_client import ComfyUIClient
from shared.workflow_builder import Flux2PromptBuilder

PROJECT_DIR = ROOT / "projects" / "fraise_vs_avocat"
SEED_OFFSETS = {"A": 42, "B": 500, "C": 700}


# (ep, shot_num_1idx, speaker, base_seed, prompt)
# Suffix is always _v2 for the round — except EP02 #14 which uses _v3 (v2 exists from regen_ep02_surgical.py)
SHOTS = [

    # ───────── EP02 #14 banane (v3, v2 exists from earlier surgical) ─────────
    ("02", 14, "banane", "v3", 1113, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium shot. Luxury villa bathroom: blurred gilded mirror in background, marble counter, warm amber sconce lighting. "
        "An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, slightly peeled at the top "
        "revealing creamy white inner skin like a styled quiff hairstyle. Heavy-lidded bedroom eyes with thick dark lashes, "
        "permanent suggestive half-smile, one dimple. The fruit color and texture covers the ENTIRE body uniformly. "
        "Lean but defined muscles, visible abs, narrow waist. His entire body from face to fingers to toes is uniformly "
        "smooth bright yellow banana material on all skin. Shirtless, bare bright yellow banana chest and abs visible, "
        "tight white swim trunks with fabric clearly visible. One bright yellow banana hand running through his creamy white quiff. "
        "He leans against the marble counter with a suggestive half-smile. Warm amber sconce light, golden glow on his banana-yellow skin. "
        "Vain fuckboy energy."
    )),

    # ───────── EP05 #7 fraise (close-up, add sexy top) ─────────
    ("05", 7, "fraise", "v2", 1406, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Tight medium close-up framing shoulders-to-chin. "
        "An anthropomorphic strawberry character — NOT a human girl, NOT a girl with strawberry accessories, "
        "NOT a person wearing strawberry clothing. She IS literally a living strawberry fruit: her head is a smooth red "
        "strawberry with a small green leaf crown on top. Her face IS a strawberry-shaped face (not a human face). "
        "Large expressive green cartoon eyes with long black eyelashes blazing with righteous fury, jaw clenched. "
        "Her entire body is sculpted from smooth red strawberry material with visible seed dimples on all skin. "
        "Wearing a HOT PINK STRAPPY CROP TOP with fabric clearly visible as cloth on her shoulders, collarbones, and upper chest "
        "(fabric texture distinct from the seed-textured skin). "
        "Kitchen background with harsh overhead fluorescent lighting. One red strawberry finger entering bottom of frame pointed accusingly. "
        "Prosecution energy."
    )),

    # ───────── EP05 #13 cerise (twin cherry attached, LEGACY) ─────────
    ("05", 13, "cerise", "v2", 1412, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on glossy fruit flesh. "
        "Medium shot. The villa living room, all lights shifted to emergency red. "
        "An anthropomorphic cherry character — NOT a human girl, NOT a girl with cherry accessories, "
        "NOT a person wearing cherry clothing. She IS literally a living cherry fruit: her head is a large dark red glossy cherry, "
        "and a twin cherry connected by a shared green stem rests against her shoulder (one eye cracked open menacingly on the twin cherry). "
        "Her face IS a cherry-shaped face (not a human face). Cold calculating dark eyes, small rosebud mouth twisted into vindictive smirk on her cherry face. "
        "Her entire body is sculpted from dark red glossy cherry material. "
        "Petite fruit-sculpted figure, small frame with modest curves. "
        "Dark red silk slip dress with thin spaghetti straps on her dark red cherry shoulders. "
        "One dark red glossy cherry hand on hip, the other extended in theatrical accusation. "
        "Dramatic red emergency lighting. Femme fatale nuclear option energy."
    )),

    # ───────── EP05 #24 banane+fraise (both legacy, fraise clothed back) ─────────
    ("05", 24, "banane", "v2", 1423, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium shot. Villa terrace at sunset, warm orange light. "
        # LEFT banane — full legacy
        "On the LEFT facing camera: An anthropomorphic banana with a smooth curved bright yellow banana-shaped head, "
        "slightly peeled at the top revealing creamy white inner skin like a styled quiff hairstyle. "
        "Heavy-lidded bedroom eyes, suggestive half-smile, one dimple. The fruit color and texture covers the ENTIRE body uniformly. "
        "Lean but defined muscles, visible bright yellow banana abs. His entire body from face to fingers to toes is uniformly "
        "smooth bright yellow banana material on all skin. Shirtless, open white linen shirt off one bright yellow banana shoulder "
        "(fabric visible), tight white swim trunks (fabric clearly visible on hips), gold anklet. "
        "Leaning toward the right with yellow banana arms spread along the marble railing. "
        # RIGHT fraise from 3/4 back — legacy + clothes
        "On the RIGHT from three-quarter back view: An anthropomorphic strawberry character — NOT a human girl, "
        "NOT a girl with strawberry accessories, NOT a person wearing strawberry clothing. She IS literally a living strawberry fruit: "
        "her head is a smooth red strawberry with small green leaf crown rigid with annoyance. "
        "Her entire body is sculpted from smooth red strawberry material with visible seed dimples on all skin. "
        "Wearing a RED STRAPPY HALTER MINIDRESS with fabric clearly visible as cloth on her back "
        "(halter straps and low-cut back fabric visible as distinct cloth, separate from the seed-textured red skin). "
        "Red strawberry arms crossed, head turned away. "
        "Warm sunset orange lighting. Attempted charm energy."
    )),

    # ───────── EP05 #25 fraise walking away (backless dress) ─────────
    ("05", 25, "fraise", "v2", 1424, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium shot. Villa terrace at sunset. "
        "An anthropomorphic strawberry character — NOT a human girl, NOT a girl with strawberry accessories, "
        "NOT a person wearing strawberry clothing. She IS literally a living strawberry fruit: her head is a smooth red strawberry "
        "with a small green leaf crown on top. Her entire body is sculpted from smooth red strawberry material with visible "
        "seed dimples on all skin. Wearing a BACKLESS HOT PINK SATIN MINIDRESS — fabric clearly visible on her hips, waist, "
        "skirt hemline, and the low-cut backless back (satin fabric distinct from seed-textured red skin). "
        "The pink satin catches sunset light. Walking away from camera toward the villa doors, one red strawberry hand raised "
        "dismissively over her shoulder. Pink stiletto heels clicking, red strawberry seed-textured legs visible below the hem. "
        "The banana man visible in blurred background looking dejected, bright yellow banana shoulders slumped. "
        "Sunset backlighting. Queen exit energy."
    )),

    # ───────── EP05 #27 ananas (shower + explicit wet swim trunks) ─────────
    ("05", 27, "ananas", "v2", 1426, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium shot. Villa outdoor shower area at night, string lights overhead, ocean in background. "
        "An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, "
        "a natural spiky green leaf crown on top. Dark brown eyes, strong jaw, expression conflicted. "
        "The fruit color and texture covers the ENTIRE body uniformly. "
        "Tall and muscular, broad golden-brown pineapple shoulders. His entire body from face to fingers to toes is uniformly "
        "smooth golden-brown pineapple material with diamond cross-hatch pattern on all skin. "
        "Standing under a shower head, water droplets cascading over his golden-brown pineapple skin and diamond cross-hatch texture. "
        "Wearing WET BLACK SWIM TRUNKS on his hips — fabric clearly visible as dark black cloth soaked and clinging but distinct "
        "from cross-hatch pineapple skin. Open black silk shirt soaked clinging to his muscular golden-brown pineapple torso, "
        "gold chain glistening wet. He stares into the distance. Cool blue moonlight mixing with warm water steam. Inner conflict energy."
    )),

    # ───────── EP06 #6 mangue (over-shoulder legacy) ─────────
    ("06", 6, "mangue", "v2", 1505, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Over-the-shoulder shot. Camera positioned behind the strawberry woman on the RIGHT foreground: her smooth red "
        "strawberry back-of-head and gold lamé dress fabric on one shoulder visible in soft focus bokeh "
        "(body fully blurred, no strawberry face visible since she is turned away). "
        "In the background CENTER sharp focus: An anthropomorphic mango with a smooth gradient orange-to-red mango-shaped head, "
        "golden highlights. Large almond-shaped brown eyes with long lashes, subtle eyebrows, small nose, confident smirking mouth on her mango face. "
        "Her entire body is sculpted from golden-orange mango material. "
        "Standing in courtroom spotlight, one golden-orange mango hand on hip, elegant dismissive shrug of golden-orange mango shoulders. "
        "Wearing a gold lamé dress with fabric clearly visible on torso. "
        "Cool golden spotlight. Unbothered queen energy. Shallow depth-of-field, sharp on mango."
    )),

    # ───────── EP06 #8 ananas (legacy, remove gold grill) ─────────
    ("06", 8, "ananas", "v2", 1507, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Extreme close-up. "
        "An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, "
        "natural spiky green leaf crown. Dark brown eyes now wide and sincere, soft eyebrows, mouth slightly open in vulnerable sigh "
        "with natural white teeth barely visible (no grill, no fangs, no sharp teeth). "
        "The fruit color and texture covers the ENTIRE body uniformly. "
        "His entire body from face to fingers to toes is uniformly smooth golden-brown pineapple material with diamond cross-hatch "
        "pattern on all skin. Open black silk shirt hanging off one golden-brown pineapple shoulder (fabric visible). "
        "Gold chain at bottom of frame. Warm amber single-source lighting. Intimate confessional angle. Vulnerable moment energy."
    )),

    # ───────── EP06 #9 melon (adult, tall, legacy) ─────────
    ("06", 9, "melon", "v2", 1508, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium shot. Makeshift courtroom. "
        "An anthropomorphic cantaloupe melon character — an ADULT MAN in his late 20s with adult male proportions, "
        "TALL (average adult height), lean athletic build (NOT a toddler, NOT a child, NOT chubby-cheeked, NOT short). "
        "His head is a smooth pale green-beige cantaloupe-shaped head with subtle net-pattern texture only on the back and top "
        "of the head (the front face surface is smooth pale green-beige without heavy netting). Small round glasses perched on a tiny nose, "
        "intense focused dark eyes, thin pursed lips. His entire body is sculpted from pale green-beige cantaloupe material. "
        "Average adult build, standing tall and stiff, holding his notebook like a rule book in one pale green-beige cantaloupe hand, "
        "the other raised requesting order. Glasses reflecting courtroom spotlight. "
        "Wearing a brown cardigan, white t-shirt, khaki chinos (fabric clearly visible). "
        "All other fruits visible as blurred annoyed silhouettes with fruit-shaped heads. "
        "Blue-white clinical lighting. Parliamentary procedure energy."
    )),

    # ───────── EP06 #21 ananas (legacy, keep cross-hatch INTACT) ─────────
    ("06", 21, "ananas", "v2", 1520, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium close-up. Confessional booth, dim amber glow. "
        "An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, "
        "natural spiky green leaf crown. Dark brown eyes conflicted, charming smirk replaced by exhaustion, mouth slightly open "
        "in exhausted sigh with natural white teeth barely visible. "
        "The fruit color and texture covers the ENTIRE body uniformly. "
        "His entire body from face to fingers to toes is uniformly smooth golden-brown pineapple material with diamond cross-hatch "
        "pattern on all skin. One golden-brown pineapple hand rubbing the back of his spiky leaf crown. "
        "Open black silk shirt, gold chain hanging loose. Dim flickering amber lighting. Torn between relief and guilt energy."
    )),

    # ───────── EP06 #30 melon (net only back of head, adult) ─────────
    ("06", 30, "melon", "v2", 1529, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Medium close-up. Confessional booth, blue-white clinical light. "
        "An anthropomorphic cantaloupe melon character — an ADULT MAN in his late 20s with adult male proportions. "
        "His head is a smooth pale green-beige cantaloupe-shaped head with subtle net-pattern texture ONLY on the back and top "
        "of the head (the front face surface is smooth pale green-beige without netting). "
        "Small round glasses catching light, intense focused dark eyes wide with enthusiastic precision, thin pursed lips pressed together. "
        "His entire body is sculpted from pale green-beige cantaloupe material. "
        "Brown cardigan and white t-shirt (fabric clearly visible). One pale green-beige cantaloupe finger raised in the air. "
        "Clinical lighting. Unsolicited factoid energy."
    )),

    # ───────── EP06 #32 grenadine (over-shoulder, distant silhouette background) ─────────
    ("06", 32, "grenadine", "v2", 1531, (
        "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
        "Over-the-shoulder shot. Camera positioned behind the pomegranate woman: her smooth garnet-red pomegranate back-of-head "
        "and a single gold earring glinting visible in soft focus foreground "
        "(body fully blurred, no face shown since she is turned away). "
        "In the background sharp focus: the luxury villa glowing warm golden at night, string lights overhead connecting across the terrace. "
        "A single distant fruit character silhouette on the terrace far away, lit dramatically as a backlit warm-rim silhouette "
        "(no detailed facial features needed because of distance and backlight — just a lit fruit-head outline). "
        "Night terrace lighting, string lights, villa as hero backdrop. Cliffhanger tease energy."
    )),
]


def regen(client, ep, shot_num, speaker, suffix, variant, base_seed, prompt, dry_run=False):
    seed = base_seed + SEED_OFFSETS[variant]
    filename = f"line_{shot_num:03d}_{speaker}_{variant}_{suffix}"
    seg_dir = PROJECT_DIR / "segments" / f"s01e{ep}_C"
    output_path = seg_dir / f"{filename}.png"

    if output_path.exists():
        return True, f"exists {output_path.name}"

    if dry_run:
        return True, f"DRY {filename} (seed={seed}, {len(prompt)} chars)"

    try:
        fw = Flux2PromptBuilder.image(
            text=prompt, width=720, height=1280, seed=seed,
            steps=20, cfg=3.5, filename_prefix=filename,
        )
        result = client.queue(fw, timeout=600)
        client.extract_image(result, "8", output_path)
        return True, f"{filename} ✓ (seed={seed})"
    except Exception as e:
        return False, f"{filename} FAIL: {str(e)[:100]}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--only", type=str, default=None,
                        help="Regen only one shot: EP:NUM e.g. '05:13'")
    args = parser.parse_args()

    shots = SHOTS
    if args.only:
        ep, num = args.only.split(":")
        num = int(num)
        shots = [s for s in SHOTS if s[0] == ep and s[1] == num]

    client = None
    if not args.dry_run:
        client = ComfyUIClient()
        if not client.is_running():
            print("ERROR: ComfyUI not running!")
            sys.exit(1)

    total = len(shots) * 3
    print(f"=== Legacy-pattern surgical regen — {len(shots)} shots × 3 variants = {total} images ===")
    print()

    ok = fail = 0
    start = time.time()
    for shot in shots:
        ep, shot_num, speaker, suffix, base_seed, prompt = shot
        for variant in "ABC":
            success, msg = regen(
                client, ep, shot_num, speaker, suffix, variant,
                base_seed, prompt, dry_run=args.dry_run
            )
            print(f"  EP{ep} #{shot_num} {variant}: {msg}", flush=True)
            if success:
                ok += 1
            else:
                fail += 1

    elapsed = (time.time() - start) / 60
    print()
    print(f"=== Done: {ok} OK / {fail} FAIL / {elapsed:.1f} min ===")


if __name__ == "__main__":
    main()

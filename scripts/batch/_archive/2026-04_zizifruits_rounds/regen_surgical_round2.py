#!/usr/bin/env python3
"""
Round-2 surgical regen — 12 shots EP02/05/06 with per-shot custom prompts.

Per-shot issues addressed:
- EP02 #14 banane v3 (v2 failed): radically reframe as banana fruit, not humanoid+yellow-skin
- EP05 #7 fraise: body texture only, no clothes → add explicit strappy pink top
- EP05 #13 cerise: twin cherry head detached from body → joined stem, attached to neck
- EP05 #24 banane+fraise: fraise backshot naked → add red crop top + skirt on back
- EP05 #25 fraise walking away: nude with seeds → backless pink satin minidress
- EP05 #27 ananas: doll-crotch → explicit wet black swim trunks
- EP06 #6 mangue: over-shoulder simplified → apply back-to-camera rule on foreground fraise
- EP06 #8 ananas: faceless, human body → restore pineapple features + fruit body
- EP06 #9 melon: small scale toddler-ish → emphasize adult height, standing tall
- EP06 #21 ananas: v2 worse (lost texture) → keep cross-hatch texture intact (different seed)
- EP06 #30 melon: net-texture on face → restrict net pattern to back of head only
- EP06 #32 grenadine: over-shoulder + distant figure faceless → background figure in shadow only

All outputs as _v2.png (or _v3 for EP02 #14 banane since v2 already exists).

Usage:
    python scripts/batch/regen_surgical_round2.py [--dry-run]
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


# Shot definitions: (ep, shot_num, speaker, suffix, base_seed, prompt)
# suffix = "_v2" or "_v3" depending on whether a v2 already exists
SHOTS = [
    # EP02 #14 banane — v3 (v2 exists but failed)
    ("02", 14, "banane", "_v3", 1113, (
        "Vertical 9:16, 3D Pixar-style render. Medium shot. "
        "Luxury villa bathroom: blurred gilded mirror, marble counter, warm sconce lighting. "
        # DIFFERENT ANGLE: emphasize fruit-first, not humanoid-first
        "A bright yellow banana fruit standing upright as the head of a character. "
        "The banana is elongated, vertical, gently curved like a real banana — the fruit IS the head. "
        "The top tip of the banana is partially peeled back, exposing a creamy-white inner fruit tuft styled like a quiff. "
        "Painted ON the yellow banana peel: two heavy-lidded bedroom eyes and a suggestive half-smile. "
        "The silhouette is unmistakably a banana fruit, not a human head shape. "
        "Below the banana head: a yellow cartoon torso with bare smooth yellow chest, abs, shoulders, arms. "
        "White swim trunks clearly visible on his hips (fabric seams). "
        "One yellow hand touching the quiff. Leaning against the marble counter with swagger. "
        "Warm amber sconce light. Vain fuckboy confessional energy. "
        "Pixar-style humanoid banana, emphasize that the HEAD is a recognizable banana fruit shape."
    )),

    # EP05 #7 fraise — add sexy clothes visible
    ("05", 7, "fraise", "_v2", 1406, (
        "Vertical 9:16, 3D Pixar-quality render. Tight medium close-up framing shoulders to chin (showing collarbones and upper chest). "
        "An anthropomorphic strawberry. Smooth red strawberry-shaped head with small green leaf crown, "
        "large expressive green cartoon eyes with long black eyelashes, jaw clenched in fury. "
        "Red strawberry skin with subtle seed dimples on the visible body. "
        # KEY FIX: explicit sexy clothing visible at collarbones
        "Wearing a HOT PINK STRAPPY CROP TOP with visible fabric straps on her shoulders and a low square neckline; "
        "fabric clearly visible at collarbones, chest, and one bare strawberry-red arm crossed. "
        "The pink crop top fabric is different texture from her red skin — clearly cloth, not painted skin. "
        "Kitchen background with harsh overhead fluorescent lighting. Red strawberry finger entering bottom of frame. "
        "Prosecution energy. Pixar style."
    )),

    # EP05 #13 cerise — twin cherry head attached
    ("05", 13, "cerise", "_v2", 1412, (
        "Vertical 9:16, 3D Pixar-quality render. Medium shot. Villa living room with emergency red lighting. "
        # KEY FIX: two cherries joined at the stem, forming one head resting on neck
        "An anthropomorphic character with TWO dark-red glossy cherries joined at the top by a single green stem, "
        "the paired cherries together forming her HEAD as one unified fruit shape resting directly on her neck and shoulders. "
        "The main (front) cherry has her face: smooth dark red, cold calculating dark eyes with long lashes, "
        "small rosebud mouth twisted into a vindictive smirk. "
        "The second cherry is behind/beside the main one, sharing the same stem, slightly tilted, one eye cracked open menacingly on its surface. "
        "Both cherries are CLEARLY ATTACHED to the top of her neck, not floating above her — her neck connects smoothly into the cherry fruits. "
        "Body: petite curvy doll-like figure in dark red silk slip dress with thin spaghetti straps, deep neckline. "
        "Smooth dark-red cherry-colored skin on shoulders and arms. "
        "One hand on hip, the other extended in theatrical accusation. "
        "Dramatic red emergency lighting. Femme fatale nuclear option energy."
    )),

    # EP05 #24 banane+fraise — add clothes on fraise backshot
    ("05", 24, "banane", "_v2", 1423, (
        "Vertical 9:16, 3D Pixar-quality render. Medium shot. Villa terrace at sunset, warm orange light. "
        # LEFT banane
        "On the LEFT facing camera: an anthropomorphic banana with a clearly elongated vertical yellow banana-shaped head, "
        "partially peeled at top revealing a cream-white quiff. Heavy-lidded bedroom eyes, suggestive half-smile. "
        "Lean smooth yellow body. Shirtless with open white linen shirt off one yellow shoulder, "
        "tight WHITE SWIM TRUNKS (fabric clearly visible on hips and waist), gold anklet. "
        "Arms spread along the marble railing. "
        # RIGHT fraise - KEY FIX: clothed
        "On the RIGHT from three-quarter back: an anthropomorphic strawberry with a smooth red strawberry-shaped head, "
        "small green leaf crown rigid with annoyance. "
        "Wearing a RED STRAPPY HALTER MINIDRESS — the fabric clearly visible on her back with visible fabric straps, "
        "showing seed-textured red strawberry shoulders and arms only (NOT nude). "
        "Red strawberry legs below the hem of the dress. Head turned away, arms crossed. "
        "Warm sunset orange lighting. Attempted charm energy."
    )),

    # EP05 #25 fraise walking away — add backless satin dress
    ("05", 25, "fraise", "_v2", 1424, (
        "Vertical 9:16, 3D Pixar-quality render. Medium shot. Villa terrace at sunset. "
        "An anthropomorphic strawberry with a smooth red strawberry-shaped head, small green leaf crown. "
        "Red strawberry skin with seed dimples on visible arms and legs. "
        # KEY FIX: explicit backless pink satin minidress
        "Wearing a BACKLESS HOT PINK SATIN MINIDRESS — fabric clearly visible on her hips, waist, and the low-cut back "
        "(the dress is backless but the side seams, fabric drape, and skirt hemline are all unmistakable as cloth). "
        "The pink satin catches the sunset light. Red strawberry back exposed above the low-cut dress line. "
        "Walking away from camera toward the villa doors, one hand raised dismissively over her shoulder. "
        "PINK STILETTO HEELS clicking, red strawberry legs. "
        "The yellow banana man visible in blurred background looking dejected. Sunset backlighting. Queen exit energy."
    )),

    # EP05 #27 ananas — add swim trunks
    ("05", 27, "ananas", "_v2", 1426, (
        "Vertical 9:16, 3D Pixar-quality render. Medium shot. Villa outdoor shower area at night, string lights overhead. "
        "An anthropomorphic pineapple with a smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, "
        "natural spiky green leaf crown. "
        "Tall muscular build. Golden-brown pineapple cross-hatch skin on chest, shoulders, arms. "
        "Standing under a shower head, water droplets cascading over his golden-brown pineapple skin. "
        # KEY FIX: explicit wet black swim trunks
        "Wearing WET BLACK SWIM TRUNKS on his hips — the trunks fabric is clearly visible as dark black cloth, "
        "soaked and clinging but clearly separate from his pineapple-textured skin. The swim trunks cover his hips completely. "
        "Open black silk shirt soaked clinging to muscular torso, gold chain glistening wet. "
        "He stares into the distance, expression conflicted. Cool blue moonlight. Inner conflict energy."
    )),

    # EP06 #6 mangue — over-shoulder fix
    ("06", 6, "mangue", "_v2", 1505, (
        "Vertical 9:16, 3D Pixar-quality render. Over-the-shoulder shot. "
        # KEY FIX: foreground character's back with clear fabric shoulder
        "In the FOREGROUND RIGHT in soft focus: a partial view from behind of the strawberry character — "
        "only her red strawberry back of the head and the gold lamé fabric of her dress on one shoulder visible, "
        "clearly in soft focus and blurred (Fresnel bokeh on her shoulder). No face visible because she is turned away. "
        # Background mangue is the focus
        "In BACKGROUND CENTER, sharp focus: an anthropomorphic mango character — a smooth gradient orange-to-red mango-shaped head "
        "with clear FACIAL FEATURES: large almond-shaped brown eyes with long lashes, subtle eyebrows, small nose, and a confident smirking mouth. "
        "Golden-orange smooth mango body, standing in courtroom spotlight. One hand on hip, elegant dismissive shrug of shoulders. "
        "Wearing a gold lamé dress (fabric clearly visible on torso). Cool golden spotlight. Unbothered queen energy. "
        "Shallow depth-of-field, sharp on mango, soft on strawberry foreground."
    )),

    # EP06 #8 ananas — full face + fruit body
    ("06", 8, "ananas", "_v2", 1507, (
        "Vertical 9:16, 3D Pixar-quality render. Extreme close-up. "
        "An anthropomorphic pineapple character. "
        "HEAD: smooth golden-brown pineapple-shaped head with diamond cross-hatch texture, "
        "natural spiky green leaf crown. "
        # KEY FIX: explicit facial features, remove gold grill reference
        "FACIAL FEATURES clearly visible: large sincere dark brown eyes with clear pupils (NOT black rectangles), "
        "soft eyebrows, strong pineapple jaw, mouth slightly open in a soft vulnerable sigh with natural white teeth barely visible. "
        "No grill, no fangs, no sharp teeth — just gentle human-like expression on the pineapple face. "
        # Body reinforcement
        "BODY: golden-brown pineapple shoulders and chest visible through open black silk shirt, "
        "clearly textured with pineapple diamond cross-hatch pattern (NOT human skin, NOT humanoid torso — fruit-skin texture). "
        "Gold chain at bottom of frame. Warm amber single-source lighting. Vulnerable confessional moment."
    )),

    # EP06 #9 melon — emphasize adult standing tall
    ("06", 9, "melon", "_v2", 1508, (
        "Vertical 9:16, 3D Pixar-quality render. Medium shot. Makeshift courtroom. "
        # KEY FIX: explicit adult proportions, standing tall
        "An anthropomorphic cantaloupe melon character — an ADULT MAN in his late 20s, TALL (average adult height), "
        "with adult male body proportions, lean athletic build (NOT a toddler, NOT a child, NOT chubby-cheeked, NOT short). "
        "Head: smooth pale green-beige cantaloupe-shaped head with subtle net-pattern texture only on the back/top of the head "
        "(face itself is smooth green-beige without heavy netting). Small round glasses on a nose, intense focused dark eyes, thin pursed lips. "
        "Body: average adult build, pale green-beige cantaloupe skin on hands. "
        "Standing tall and stiff (posture erect), holding his notebook like a rule book in one hand, "
        "the other raised requesting order. Glasses reflecting courtroom spotlight. "
        "Wearing a brown cardigan, white t-shirt, khaki chinos (fabric clearly visible). "
        "Other fruits in background as blurred silhouettes with their own fruit-head shapes visible (not human shapes). "
        "Blue-white clinical lighting. Parliamentary procedure energy."
    )),

    # EP06 #21 ananas — keep cross-hatch intact, NO PLAIN matte
    ("06", 21, "ananas", "_v2", 1520, (
        "Vertical 9:16, 3D Pixar-quality render. Medium close-up. Confessional booth, dim amber glow. "
        "An anthropomorphic pineapple character. "
        # KEY FIX: explicitly preserve cross-hatch texture, do NOT smooth
        "HEAD: golden-brown pineapple-shaped head with distinct diamond cross-hatch texture VISIBLE AND INTACT, "
        "natural spiky green leaf crown. The pineapple texture defines his identity — do NOT smooth it. "
        "FACE: large dark brown eyes conflicted, soft eyebrows, mouth slightly open in exhausted sigh. "
        "Natural white teeth barely visible, normal human-style expression on the pineapple face. "
        "BODY: broad golden-brown pineapple shoulders with cross-hatch diamond pattern VISIBLE on skin, "
        "chest visible through open black silk shirt shows pineapple cross-hatch texture. "
        "One pineapple hand rubbing back of spiky leaf crown. Gold chain hanging loose. "
        "Dim flickering amber lighting. Torn between relief and guilt energy. "
        "Pineapple texture preserved as character identity."
    )),

    # EP06 #30 melon — net texture only on back of head
    ("06", 30, "melon", "_v2", 1529, (
        "Vertical 9:16, 3D Pixar-quality render. Medium close-up. Confessional booth, blue-white clinical light. "
        "An anthropomorphic cantaloupe melon character — an ADULT MAN in his late 20s, adult male proportions. "
        # KEY FIX: restrict net pattern to specific zones
        "HEAD: smooth pale green-beige cantaloupe-shaped head. "
        "The net pattern (subtle fishnet melon skin texture) is ONLY visible on the back and sides of the head — "
        "the FRONT of his face is smooth green-beige without netting pattern, just a clean pale-green face surface. "
        "Small round glasses catching light, intense focused dark eyes wide with enthusiastic precision, "
        "thin pursed lips pressed together. "
        "BODY: pale green-beige skin on one raised hand. Brown cardigan and white t-shirt fabric clearly visible. "
        "One finger raised in the air. Clinical lighting. Unsolicited factoid energy."
    )),

    # EP06 #32 grenadine — over-shoulder with distant figure in shadow
    ("06", 32, "grenadine", "_v2", 1531, (
        "Vertical 9:16, 3D Pixar-quality render. Over-the-shoulder shot. "
        # KEY FIX: explicit foreground + distant background as lit silhouette
        "FOREGROUND (soft focus, bokeh): the back of the pomegranate woman's smooth garnet-red pomegranate-shaped head "
        "with a single gold earring glinting. Only the back of her head and one crown-jewel silhouette visible; her body is completely blurred. "
        "MIDDLE GROUND to BACKGROUND sharp focus: the luxury villa glowing warm golden at night, string lights overhead connecting across the terrace. "
        "A single distant pomegranate character figure just barely visible on the terrace, lit dramatically by the villa's golden light, "
        "shown as a SILHOUETTE IN WARM RIM LIGHT (face not detailed, only a lit outline of a fruit character — no need for facial features "
        "because they are far away and backlit). "
        "Night terrace lighting, string lights, villa in hero backdrop. Cliffhanger tease energy."
    )),
]


def regen(client, ep, shot_num, speaker, suffix, variant, base_seed, prompt, dry_run=False):
    seed = base_seed + SEED_OFFSETS[variant]
    filename = f"line_{shot_num:03d}_{speaker}_{variant}{suffix}"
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
    args = parser.parse_args()

    client = None
    if not args.dry_run:
        client = ComfyUIClient()
        if not client.is_running():
            print("ERROR: ComfyUI not running!")
            sys.exit(1)

    total = len(SHOTS) * 3
    print(f"=== Round-2 surgical regen — {len(SHOTS)} shots × 3 variants = {total} images ===")
    print()

    ok = fail = 0
    start = time.time()
    for shot in SHOTS:
        ep, shot_num, speaker, suffix, base_seed, prompt = shot
        for variant in "ABC":
            success, msg = regen(
                client, ep, shot_num, speaker, suffix, variant,
                base_seed, prompt, dry_run=args.dry_run
            )
            print(f"  EP{ep} #{shot_num} {variant}: {msg}")
            if success:
                ok += 1
            else:
                fail += 1

    elapsed = (time.time() - start) / 60
    print()
    print(f"=== Done: {ok} OK / {fail} FAIL / {elapsed:.1f} min ===")


if __name__ == "__main__":
    main()

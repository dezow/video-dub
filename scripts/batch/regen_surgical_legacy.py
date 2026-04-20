#!/usr/bin/env python3
"""
Surgical regen v4 — LEGACY pattern + user DA clarifications (20/04 soir).

Gold standards (approved in production):
- EP02 #23 cerise C (approved)
- EP01 #15 banane C (approved)

User DA clarifications (20/04 soir):
- BANANE: humanoid muscular character with smooth yellow banana skin — NO peel-lines on torso,
  NO literal-banana elongated head. Head humanoid shape with yellow banana material + quiff peel.
- ANANAS: cross-hatch texture on ENTIRE body INCLUDING FACE (uniform). Not a smooth face on textured body.
  Expression: charismatic, not demonic. Clear normal pupils, no gold grill, no fangs.
- CERISE: single main cherry head with face features painted on cherry. Twin cherry hangs behind shoulder
  (not as a hat). Cherry material covers all body.
- FRAISE: seed dimples visible on body (her identity). Fix rejections via explicit CLOTHES with visible fabric.
- MELON: net pattern only on BACK/TOP of head. Smooth green-beige face.

Archived 2 bad rounds:
- round1 (overnight, v5 "PLAIN matte"): stripped fruit identity
- round2 (v3/v2 "NOT a round human head"): induced human rendering

Usage:
    python scripts/batch/regen_surgical_legacy.py [--dry-run] [--only EP:NUM]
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


# ═══════════════════════════════════════════════════════════════════════════
# REUSABLE CHARACTER CLAUSES (follow the user-validated DA)
# ═══════════════════════════════════════════════════════════════════════════

BANANE_CLAUSE = (
    "An anthropomorphic banana — a tall sexy muscular HUMANOID character with smooth bright yellow "
    "banana-material skin covering his entire body uniformly. His head has a HUMANOID HEAD SHAPE "
    "with smooth bright yellow banana skin; the top of his head is partially peeled backward like "
    "a banana peel opening, revealing creamy-white inner fruit styled as a quiff hair-tuft pointing up. "
    "Heavy-lidded bedroom eyes with thick dark lashes painted on his yellow face, permanent suggestive "
    "half-smile, one dimple. Lean but defined muscular humanoid build — visible yellow abs, broad yellow "
    "shoulders, narrow waist. His entire body from face to fingers to toes is uniformly smooth bright "
    "yellow banana material on all skin (NO peel-lines on torso, NO vertical ridges, NO banana-shaped "
    "body — uniformly smooth yellow skin everywhere like a Pixar humanoid character in fruit form)."
)

ANANAS_CLAUSE = (
    "An anthropomorphic pineapple character. His entire body IS SCULPTED FROM golden-brown pineapple "
    "material with diamond cross-hatch pattern uniformly — including his face, chest, shoulders, arms, "
    "hands, all skin surfaces show the pineapple cross-hatch diamond texture (NO smooth face, NO smooth "
    "patches; the cross-hatch is his skin identity and covers the face just like the body). "
    "Head: pineapple-shaped with natural spiky green leaf crown on top like a mohawk bristling. "
    "His face has cross-hatch pineapple texture too. Large confident dark brown eyes with CLEAR PUPILS "
    "AND IRISES (normal friendly eyes, NOT black rectangles, NOT blacked-out eyes), soft eyebrows, strong "
    "jaw, mouth in a subtle charismatic confident smirk (NO gold grill, NO fangs, NO sharp teeth — just "
    "a handsome smirk, charismatic and approachable, NOT demonic or menacing)."
)

CERISE_CLAUSE = (
    "An anthropomorphic cherry character — NOT a human girl, NOT a girl with cherry accessories, "
    "NOT a person wearing cherry clothing. She IS literally a living cherry fruit: her head is a large "
    "dark red glossy cherry, and a twin cherry connected by a shared green stem rests against her "
    "shoulder (tiny eyes closed on the twin cherry). Her face IS a cherry-shaped face (not a human face). "
    "Her entire body is sculpted from dark red glossy cherry material. "
    "Petite fruit-sculpted figure, small frame with modest curves."
)

FRAISE_CLAUSE = (
    "An anthropomorphic strawberry character — NOT a human girl, NOT a girl with strawberry accessories, "
    "NOT a person wearing strawberry clothing. She IS literally a living strawberry fruit: her head is "
    "a smooth red strawberry with a small green leaf crown on top. Her face IS a strawberry-shaped face "
    "(not a human face). Her entire body is sculpted from smooth red strawberry material with visible "
    "seed dimples on all skin."
)

MELON_CLAUSE_ADULT = (
    "An anthropomorphic cantaloupe melon character — an ADULT MAN in his late 20s with adult male "
    "proportions, TALL (average adult height), lean athletic build (NOT a toddler, NOT a child, "
    "NOT chubby-cheeked, NOT short). His head is a smooth pale green-beige cantaloupe-shaped head "
    "with subtle net-pattern texture ONLY on the back and top of the head (the front face surface is "
    "smooth pale green-beige without netting). His entire body is sculpted from pale green-beige "
    "cantaloupe material."
)

MANGUE_CLAUSE = (
    "An anthropomorphic mango with a smooth gradient orange-to-red mango-shaped head with golden "
    "highlights. Her face IS a mango-shaped face. Large almond-shaped brown eyes with long lashes, "
    "subtle eyebrows, small nose, confident mouth with visible human-style lips. Her entire body is "
    "sculpted from golden-orange mango material."
)

GRENADINE_CLAUSE = (
    "An anthropomorphic pomegranate character with a smooth garnet-red pomegranate-shaped head and "
    "small gold crown of leaves. Her face IS a pomegranate-shaped face. Her entire body is sculpted "
    "from smooth garnet-red pomegranate material."
)

CITRON_CLAUSE = (
    "An anthropomorphic lemon character. His head is a smooth bright yellow lemon-shaped head with two small "
    "curled green leaves at the top like mischievous antennae. His face IS a lemon-shaped face (not a human "
    "face). Sharp narrow eyes with a perpetual sarcastic smirk, one eyebrow permanently raised. His entire "
    "body is sculpted from smooth bright yellow lemon material (no texture patterns on body — uniform yellow)."
)

HEADER = (
    "Vertical 9:16, 3D Pixar-quality render, hyper-detailed textures, subsurface scattering on fruit skin. "
)


# ═══════════════════════════════════════════════════════════════════════════
# SHOTS — (ep, shot_num_1idx, speaker, suffix, base_seed, prompt)
# Viewer # = shot_num_1idx = tracking line +1. Filename = line_{NNN}_{speaker}_{variant}_{suffix}.png
# ═══════════════════════════════════════════════════════════════════════════

SHOTS_EP03_PENDING = [
    # ─────────── EP03 priority: 4 shots pending (user-flagged 2026-04-20 23:42) ───────────
    # Base seeds 1200 + scene_id for EP03 (per VOICE_PLAN / config_C convention).

    ("03", 14, "banane", "v2", 1214,
     HEADER + "Medium close-up. Luxury villa bathroom with steam, large gilded mirror on the wall, warm amber "
     "sconce lighting, marble counter visible. "
     + BANANE_CLAUSE +
     " Shirtless with bare bright yellow chest and defined abs catching amber light, small white towel wrapped "
     "around waist (fabric clearly visible on yellow hips). He stands half-turned toward the mirror, flexing "
     "one bicep with a cocky suggestive half-smile, heavy-lidded bedroom eyes looking off-camera with arrogant "
     "confidence. The other yellow banana hand rests on his bare yellow hip. Steam swirling, warm amber glow. "
     "Territorial fuckboy flex energy — dismissive physique brag."
     ),

    ("03", 16, "fraise", "v2", 1216,
     HEADER + "Wide medium shot. Luxury villa kitchen at 2am: marble island center, copper pots hanging, "
     "stainless-steel appliances in soft focus. Three pillar candles on the marble casting warm amber pools "
     "of light, NO overhead lights — everything else dark. "
     + FRAISE_CLAUSE +
     " On the LEFT foreground facing camera, full face visible: she stands with one red strawberry arm raised, "
     "one red strawberry finger pointing accusingly forward, large expressive green cartoon eyes blazing with "
     "furious tears, mouth open mid-accusation. Wearing a silk pink slip dress with thin straps (fabric clearly "
     "visible as cloth — distinct from her seed-textured red skin). "
     "On the RIGHT background in soft focus: the back-of-head and one shoulder of an anthropomorphic pineapple "
     "character with golden-brown pineapple cross-hatch skin — he is TURNED AWAY (3/4 back view), we see only "
     "the back of his spiky green pineapple leaf crown and one shoulder silhouette (no face visible because of "
     "the back-turn, NOT faceless). Warm candlelight only, deep amber shadows. Raw 2am confrontation drama."
     ),

    ("03", 18, "ananas", "v2", 1218,
     HEADER + "Medium close-up. The confessional booth: harsh white overhead spotlight, dark walls in soft focus "
     "behind, single chair. "
     + ANANAS_CLAUSE +
     " Tall muscular fruit-sculpted build framed shoulders-up: broad golden-brown pineapple cross-hatch shoulders, "
     "chest visible through open white silk shirt shows the cross-hatch pineapple texture, forearms cross-hatch. "
     "Both pineapple hands raised defensively with palms toward camera, pupils dilated with nervous guilt, "
     "eyebrows raised pleading, mouth open explaining himself. Harsh clinical white spotlight from above. "
     "Caught-out defensive guilt energy (NOT menacing, vulnerable and exposed)."
     ),

    ("03", 23, "cerise", "v2", 1223,
     HEADER + "Medium shot. Villa terrace at night, warm string lights glowing overhead connecting across the "
     "terrace, the blue pool glowing in the far background, soft night sky. "
     "On the LEFT foreground facing camera: "
     + CERISE_CLAUSE +
     " Wearing a tight red satin slip dress with thin straps (fabric clearly visible as cloth on her dark red "
     "cherry skin). She tilts her cherry head with a sweet innocent sympathetic smile, one dark red cherry hand "
     "extended gently forward toward off-screen, long eyelashes fluttering softly. The twin cherry on her shared "
     "stem rests against her right shoulder (tiny eyes closed on the twin cherry). "
     "On the RIGHT background in soft focus: the back of an anthropomorphic pineapple character (3/4 turned away "
     "from camera) — we see only the back of his spiky green pineapple leaf crown and one cross-hatch shoulder "
     "in blurred soft focus (no face visible due to back-turn, NOT faceless). "
     "Warm string-light bokeh, magic-hour amber atmosphere. Sweet manipulative villain-arc energy — sympathetic "
     "surface hiding calculation."
     ),
]

SHOTS_EP04_08_PENDING = [
    # ─────────── EP04 (3 shots pending: #24 #26 #27) ───────────

    ("04", 24, "citron", "v2", 1324,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the cherry woman: her glossy dark red cherry "
     "back-of-head and one dark red cherry shoulder in soft focus on the RIGHT foreground, the twin cherry "
     "visible resting against her shoulder (tiny eyes closed on the twin cherry, NOT faceless — just back-turn). "
     "In the background CENTER sharp focus: "
     + CITRON_CLAUSE +
     " Lean toned bright yellow lemon torso visible, wearing neon green swim shorts (fabric clearly visible on "
     "his yellow hips) and one small white AirPod in his lemon ear. His razor-sharp suspicious narrow eyes lock "
     "onto camera direction, one eyebrow arched high, mouth twisted in a knowing sarcastic half-smirk. Both "
     "bright yellow lemon arms crossed tight over his chest, leaning back against a white villa pillar. "
     "Cool turquoise pool light mixing with amber villa glow. Detective accusation energy."
     ),

    ("04", 26, "mangue", "v2", 1326,
     HEADER + "Medium close-up. Poolside lounge at night: turquoise pool glow from below, tiki torches "
     "flickering warm amber, villa in soft focus background. "
     + MANGUE_CLAUSE +
     " Extremely generous hourglass figure with voluptuous curves, wide golden-orange mango hips, tiny waist, "
     "thick mango thighs. Wearing a gold string bikini (fabric clearly visible as cloth on her golden-orange "
     "mango skin), gold belly chain draped across her mango stomach, gold bangles on her mango wrists. "
     "She reclines on a white poolside lounge chair, one golden-orange mango arm behind her head, the other "
     "hand holding a champagne flute casually. Large sultry amber eyes with gold eyeshadow half-lidded, lazy "
     "satisfied smile on mango lips. Warm amber tiki-torch glow mixing with turquoise pool light. "
     "Supreme untouchable satisfaction energy."
     ),

    ("04", 27, "fraise", "v2", 1327,
     HEADER + "Extreme tight close-up filling the vertical frame — her strawberry face fills 80% of the frame. "
     + FRAISE_CLAUSE +
     " Small green leaf crown slightly askew on top of her strawberry head. Large expressive green cartoon "
     "eyes stretched impossibly wide with tiny pupils, whites showing all around — nuclear shock expression. "
     "Gold hoop earrings caught sideways dangling off her strawberry ears. Mouth dropped open in a silent "
     "gasp. Both red strawberry hands pressed flat to the sides of her strawberry face in Home Alone pose, "
     "seed-textured fingers splayed wide. Her seed-textured red strawberry skin gone two shades paler from "
     "shock. Sharp red gel light cutting in from RIGHT, cold white flash from LEFT. Nuclear-betrayal shock "
     "energy — the moment she saw it."
     ),

    # ─────────── EP05 (2 shots pending: #13 #25) ───────────

    ("05", 13, "cerise", "v2", 1413,
     HEADER + "Medium shot. The villa living room at night, all lights shifted to emergency red alarm glow — "
     "dramatic red saturation everywhere, harsh shadows. "
     + CERISE_CLAUSE +
     " Petite but curvy figure with generous proportions on a small frame. Wearing a dark red silk slip dress "
     "with thin spaghetti straps and a deep V neckline (fabric clearly visible as cloth on her dark red cherry "
     "skin), glossy dark red cherry shoulders bare. CRITICAL VILLAIN REVEAL: the twin cherry on her shared "
     "green stem now has ONE EYE CRACKED OPEN menacingly (not fully closed anymore). Cold calculating dark "
     "eyes on the main cherry face, small rosebud mouth twisted into a vindictive smirk. One dark red cherry "
     "hand on her cherry hip, the other extended forward in theatrical accusation. Dramatic red emergency "
     "lighting flooding everything. Femme-fatale nuclear-option energy."
     ),

    ("05", 25, "fraise", "v2", 1425,
     HEADER + "Medium wide shot. Villa terrace at golden sunset, warm amber backlighting, pool shimmering "
     "behind. She is walking away from camera toward the villa doors. "
     + FRAISE_CLAUSE +
     " Seen from 3/4 back angle — her back and profile visible, seed-textured red strawberry back and shoulders. "
     "One red strawberry arm raised dismissively over her seed-textured shoulder in a back-handed sarcastic wave. "
     "Wearing a hot pink silk slip dress with thin straps (fabric clearly visible), pink stiletto heels on her "
     "strawberry feet clicking on the terrace. Her small green leaf crown slightly tilted. "
     "In the far background on the RIGHT in soft focus: An anthropomorphic banana man with smooth bright yellow "
     "banana skin covering his entire body uniformly (humanoid muscular build, head humanoid-shape with yellow "
     "banana skin and peeled-quiff top). He stands static and dejected, bright yellow banana shoulders slumped "
     "low, both yellow arms hanging limp, bedroom eyes cast downward, mouth in a deflated small frown (NOT "
     "faceless — clearly visible but dejected). He is blurred in soft focus, background role only. "
     "Warm golden sunset backlighting everywhere. Queen-exit savage dismissal energy."
     ),

    # ─────────── EP06 (2 shots pending: #30 #32) ───────────

    ("06", 30, "melon", "v2", 1530,
     HEADER + "Medium close-up. The confessional booth: blue-white clinical lighting from above, dark walls "
     "in soft focus behind, single chair. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses catching light on his pale green-beige cantaloupe face, intense focused "
     "dark eyes wide with enthusiastic precision, thin pursed lips pressed together mid-sentence. Wearing a "
     "brown wool cardigan buttoned over a white t-shirt (fabric clearly visible as cloth on his pale "
     "green-beige skin). One pale green-beige cantaloupe finger raised assertively in the air, explaining a "
     "point. Clinical blue-white overhead spotlight only. Unsolicited botanical-factoid pedantic energy."
     ),

    ("06", 32, "grenadine", "v2", 1532,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the pomegranate presenter: her smooth "
     "garnet-red pomegranate back-of-head and one glinting gold earring visible in soft focus foreground "
     "(only the back of her head and one shoulder silhouette — she is turned 3/4 away from camera, NOT "
     "faceless, just back-turn). "
     "In the background sharp focus: the luxury villa glowing warm golden at night, string lights overhead "
     "connecting across the terrace, turquoise pool glow in the far distance. The villa itself is the hero "
     "of the frame as backdrop — no second character needed. "
     "Warm string-light bokeh, night atmosphere. Cliffhanger TV-host tease energy — she's looking off toward "
     "tomorrow's drama."
     ),

    # ─────────── EP08 (1 shot pending: #15) ───────────

    ("08", 15, "mangue", "v2", 1715,
     HEADER + "Tight close-up filling the vertical frame. The confessional booth: warm golden-amber neon "
     "spotlight from above, dark background. "
     + MANGUE_CLAUSE +
     " Gold eyeshadow catching light on her mango face, large sultry amber eyes half-lidded with lazy "
     "confidence, mango lips parted in a predatory satisfied smile. Wearing a gold satin slip top (fabric "
     "clearly visible as cloth on her golden-orange mango skin), gold bangles on her mango wrist. One "
     "golden-orange mango hand holds a tilted champagne flute casually near her jaw, the other rests off-screen. "
     "Warm amber golden spotlight isolating her against darkness. Final-warning predatory queen energy — "
     "untouchable exit."
     ),
]


# Historical SHOTS round-4 — kept for lineage / future regen extension
SHOTS_ROUND4_LEGACY = [
    # ─────────── EP02 ───────────
    ("02", 14, "banane", "v3", 1113,
     HEADER + "Medium shot. Luxury villa bathroom: blurred gilded mirror, marble counter, warm amber sconce lighting. "
     + BANANE_CLAUSE +
     " Shirtless with bare yellow chest and abs, tight white swim trunks (fabric clearly visible on yellow hips). "
     "One yellow banana hand running through his creamy white quiff while leaning against the marble counter. "
     "Warm amber sconce light, golden glow. Vain fuckboy energy."
     ),

    ("02", 15, "ananas", "v3", 1114,
     HEADER + "Medium close-up. The confessional booth: harsh gold-amber neon. "
     + ANANAS_CLAUSE +
     " Tall muscular fruit-sculpted build: broad golden-brown pineapple cross-hatch shoulders, chest visible "
     "through open black silk shirt shows golden-brown pineapple cross-hatch, forearms cross-hatch. "
     "Thick gold Cuban link chain over his pineapple neck. One pineapple fist clenched on the armrest, "
     "the other hand dismissively waving. Territorial frustration but charismatic handsome energy (NOT menacing). "
     "Harsh gold-amber neon."
     ),

    # ─────────── EP03 ───────────
    ("03", 10, "banane", "v2", 1209,
     HEADER + "Medium shot. Villa terrace doorway at night, warm interior light spilling out, string lights visible. "
     + BANANE_CLAUSE +
     " Open white linen shirt off shoulders (fabric clearly visible), tight white swim trunks (fabric visible), gold anklet. "
     "Bare bright yellow chest and abs catching warm amber light. He leans against the door frame, one arm raised, "
     "chin tilted with a suggestive half-smile aimed off-screen. Warm amber backlight, string light bokeh. "
     "Opportunistic flirtation energy."
     ),

    ("03", 14, "banane", "v2", 1213,
     HEADER + "Medium close-up. Luxury villa bathroom with steam. "
     + BANANE_CLAUSE +
     " Shirtless with small white towel around waist (fabric clearly visible), water droplets on his smooth yellow "
     "banana skin. Bare bright yellow chest and shoulders visible. He leans against steamy shower glass, one arm "
     "raised, the other hand dismissively flicking. Steam and warm golden lighting. Unbothered fuckboy energy."
     ),

    ("03", 25, "banane", "v2", 1224,
     HEADER + "Medium close-up. Villa terrace at night, string lights. "
     + BANANE_CLAUSE.replace("permanent suggestive half-smile, one dimple.", "heavy-lidded eyes now narrowed with suspicion, half-smile diminished.") +
     " Shirtless, open white linen shirt hanging completely off back revealing bare bright yellow banana skin (shirt fabric visible). "
     "Bare bright yellow back and shoulders visible. He stands leaning against a pillar, one yellow banana hand rubbing his chin, "
     "suspicious eyes looking off-screen. Cool blue neon mixing with warm string lights. Calculating jealousy energy."
     ),

    # ─────────── EP05 ───────────
    ("05", 7, "fraise", "v2", 1406,
     HEADER + "Tight medium close-up framing shoulders-to-chin. "
     + FRAISE_CLAUSE.replace("Her face IS a strawberry-shaped face (not a human face).",
                             "Her face IS a strawberry-shaped face (not a human face). Large expressive green cartoon eyes with long black eyelashes blazing with righteous fury, jaw clenched.") +
     " Wearing a HOT PINK STRAPPY CROP TOP with fabric clearly visible as cloth on her shoulders, collarbones, "
     "and upper chest (fabric texture distinct from the seed-textured skin). "
     "Kitchen background with harsh overhead fluorescent lighting. One red strawberry finger entering bottom of frame "
     "pointed accusingly. Prosecution energy."
     ),

    ("05", 13, "cerise", "v2", 1412,
     HEADER + "Medium shot. The villa living room, all lights shifted to emergency red. "
     + CERISE_CLAUSE.replace("(tiny eyes closed on the twin cherry).",
                             "(one eye cracked open menacingly on the twin cherry). Cold calculating dark eyes, "
                             "small rosebud mouth twisted into vindictive smirk on her cherry face.") +
     " Dark red silk slip dress with thin spaghetti straps on her dark red cherry shoulders (fabric visible). "
     "One dark red glossy cherry hand on hip, the other extended in theatrical accusation. "
     "Dramatic red emergency lighting. Femme fatale nuclear option energy."
     ),

    ("05", 24, "banane", "v2", 1423,
     HEADER + "Medium shot. Villa terrace at sunset, warm orange light. "
     "On the LEFT facing camera: " + BANANE_CLAUSE +
     " Shirtless, open white linen shirt off one yellow shoulder (fabric visible), tight white swim trunks "
     "(fabric clearly visible), gold anklet. Leaning toward the right with yellow arms spread along the marble railing. "
     "On the RIGHT from three-quarter back view: "
     + FRAISE_CLAUSE.replace("Her face IS a strawberry-shaped face (not a human face).",
                             "(her face not visible since turned away). Small green leaf crown rigid with annoyance on her strawberry head.") +
     " Wearing a RED STRAPPY HALTER MINIDRESS with fabric clearly visible as cloth on her back (halter straps "
     "and low-cut back visible as distinct cloth, separate from seed-textured red skin). Red strawberry arms "
     "crossed, head turned away. Warm sunset orange lighting. Attempted charm energy."
     ),

    ("05", 25, "fraise", "v2", 1424,
     HEADER + "Medium shot. Villa terrace at sunset. "
     + FRAISE_CLAUSE +
     " Wearing a BACKLESS HOT PINK SATIN MINIDRESS — fabric clearly visible on her hips, waist, skirt hemline, "
     "and low-cut backless back (satin fabric distinct from seed-textured red skin). The pink satin catches sunset light. "
     "Walking away from camera toward the villa doors, one red strawberry hand raised dismissively over her shoulder. "
     "Pink stiletto heels clicking, seed-textured red strawberry legs visible below the hem. "
     "The banana man visible in blurred background looking dejected, bright yellow shoulders slumped. "
     "Sunset backlighting. Queen exit energy."
     ),

    ("05", 27, "ananas", "v2", 1426,
     HEADER + "Medium shot. Villa outdoor shower area at night, string lights overhead, ocean in background. "
     + ANANAS_CLAUSE.replace("mouth in a subtle charismatic confident smirk (NO gold grill, NO fangs, NO sharp teeth — just a handsome smirk, charismatic and approachable, NOT demonic or menacing).",
                             "strong jaw, expression conflicted and thoughtful (not menacing).") +
     " Tall and muscular, broad golden-brown pineapple cross-hatch shoulders. "
     "Standing under a shower head, water droplets cascading over his pineapple cross-hatch skin. "
     "Wearing WET BLACK SWIM TRUNKS on his hips — fabric clearly visible as dark black cloth soaked and clinging, "
     "distinct from cross-hatch pineapple skin. Open black silk shirt soaked clinging to his muscular pineapple torso, "
     "gold chain glistening wet. Stares into the distance. Cool blue moonlight mixing with warm water steam. Inner conflict energy."
     ),

    # ─────────── EP06 ───────────
    ("06", 6, "mangue", "v2", 1505,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the strawberry woman on the RIGHT foreground: "
     "her smooth red strawberry back-of-head and gold lamé dress fabric on one shoulder visible in soft focus bokeh "
     "(body fully blurred, no strawberry face visible since she is turned away). "
     "In the background CENTER sharp focus: " + MANGUE_CLAUSE +
     " Standing in courtroom spotlight, one golden-orange mango hand on hip, elegant dismissive shrug. "
     "Wearing a gold lamé dress with fabric clearly visible on torso. "
     "Cool golden spotlight. Unbothered queen energy. Shallow depth-of-field, sharp on mango."
     ),

    ("06", 8, "ananas", "v2", 1507,
     HEADER + "Extreme close-up. "
     + ANANAS_CLAUSE.replace("mouth in a subtle charismatic confident smirk (NO gold grill, NO fangs, NO sharp teeth — just a handsome smirk, charismatic and approachable, NOT demonic or menacing).",
                             "eyes now wide and sincere for once, mouth slightly open in vulnerable sigh with natural white teeth barely visible (no smirk, no grill, just a vulnerable expression on the cross-hatch pineapple face).") +
     " Open black silk shirt hanging off one pineapple shoulder (fabric visible). "
     "Gold chain at bottom of frame. Warm amber single-source lighting. Intimate confessional angle. Vulnerable moment energy."
     ),

    ("06", 9, "melon", "v2", 1508,
     HEADER + "Medium shot. Makeshift courtroom. "
     + MELON_CLAUSE_ADULT +
     " Small round glasses perched on a tiny nose, intense focused dark eyes, thin pursed lips. "
     "Standing tall and stiff, holding his notebook like a rule book in one pale green-beige cantaloupe hand, "
     "the other raised requesting order. Glasses reflecting courtroom spotlight. "
     "Wearing a brown cardigan, white t-shirt, khaki chinos (fabric clearly visible). "
     "All other fruits visible as blurred annoyed silhouettes with fruit-shaped heads. "
     "Blue-white clinical lighting. Parliamentary procedure energy."
     ),

    ("06", 21, "ananas", "v2", 1520,
     HEADER + "Medium close-up. Confessional booth, dim amber glow. "
     + ANANAS_CLAUSE.replace("mouth in a subtle charismatic confident smirk (NO gold grill, NO fangs, NO sharp teeth — just a handsome smirk, charismatic and approachable, NOT demonic or menacing).",
                             "eyes conflicted, charming smirk replaced by exhaustion, mouth slightly open in exhausted sigh with natural white teeth barely visible.") +
     " One golden-brown pineapple hand rubbing the back of his spiky leaf crown. "
     "Open black silk shirt, gold chain hanging loose. Dim flickering amber lighting. "
     "Torn between relief and guilt energy."
     ),

    ("06", 30, "melon", "v2", 1529,
     HEADER + "Medium close-up. Confessional booth, blue-white clinical light. "
     + MELON_CLAUSE_ADULT +
     " Small round glasses catching light, intense focused dark eyes wide with enthusiastic precision, "
     "thin pursed lips pressed together. Brown cardigan and white t-shirt (fabric clearly visible). "
     "One pale green-beige cantaloupe finger raised in the air. Clinical lighting. Unsolicited factoid energy."
     ),

    ("06", 32, "grenadine", "v2", 1531,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the pomegranate woman: her smooth garnet-red "
     "pomegranate back-of-head and a single gold earring glinting visible in soft focus foreground "
     "(body fully blurred, no face shown since she is turned away). "
     "In the background sharp focus: the luxury villa glowing warm golden at night, string lights overhead "
     "connecting across the terrace. A single distant fruit character silhouette on the terrace far away, lit "
     "dramatically as a backlit warm-rim silhouette (no detailed facial features because of distance and backlight — "
     "just a lit fruit-head outline). Night terrace lighting, string lights, villa as hero backdrop. Cliffhanger tease energy."
     ),
]


# Active batch — switch here between pending scopes
SHOTS = SHOTS_EP04_08_PENDING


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
    parser.add_argument("--show-prompt", type=str, default=None,
                        help="Print full prompt for EP:NUM")
    args = parser.parse_args()

    shots = SHOTS
    if args.only:
        ep, num = args.only.split(":")
        num = int(num)
        shots = [s for s in SHOTS if s[0] == ep and s[1] == num]

    if args.show_prompt:
        ep, num = args.show_prompt.split(":")
        num = int(num)
        for s in SHOTS:
            if s[0] == ep and s[1] == num:
                print(f"=== EP{s[0]} #{s[1]} {s[2]} (base_seed={s[4]}) ===")
                print(s[5])
                return
        print(f"Not found: EP{ep} #{num}")
        return

    client = None
    if not args.dry_run:
        client = ComfyUIClient()
        if not client.is_running():
            print("ERROR: ComfyUI not running!")
            sys.exit(1)

    total = len(shots) * 3
    print(f"=== Surgical regen v4 — {len(shots)} shots × 3 variants = {total} images ===")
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

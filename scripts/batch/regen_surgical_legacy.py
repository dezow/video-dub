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

SHOTS_EP07_PENDING = [
    # ─────────── EP07 (14 shots pending) ───────────
    # Scene 8 is a duo scene — melon foreground speaking, ananas partial BG.

    ("07", 8, "melon", "v2", 1608,
     HEADER + "Medium shot. Villa terrace, warm afternoon light, ocean in soft focus behind. "
     "On the LEFT facing camera: "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses perched catching sunlight on his pale green-beige cantaloupe face, "
     "intense focused dark eyes locked forward in lecturing mode, thin pursed lips mid-word. Wearing a brown "
     "wool cardigan over white t-shirt (fabric clearly visible as cloth on his pale green-beige skin). "
     "One pale green-beige cantaloupe hand pointing assertively forward, the other holding a small notebook. "
     "On the RIGHT background partially off-frame (only one shoulder and side of his head visible in soft focus): "
     "an anthropomorphic pineapple character with golden-brown pineapple cross-hatch skin — 3/4 turned toward "
     "the camera from the right edge, we see one cross-hatch shoulder and the side of his spiky green leaf "
     "crown (blurred, not faceless, just partial-frame). Warm amber afternoon sunlight. Game-theory lecturing energy."
     ),

    ("07", 9, "ananas", "v2", 1609,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above, dark walls. "
     + ANANAS_CLAUSE +
     " Tall muscular fruit-sculpted build visible shoulders-up: broad golden-brown pineapple cross-hatch "
     "shoulders, chest visible through open black silk shirt shows cross-hatch, thick gold Cuban link chain "
     "over pineapple neck. Dark brown eyes wide with genuine surprise, eyebrows raised, mouth slightly open "
     "mid-exclamation. One golden-brown pineapple hand pointing vaguely toward off-screen, the other gesturing "
     "disbelief. Warm pink neon glow. Unexpected-clarity stunned energy."
     ),

    ("07", 10, "melon", "v2", 1610,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses slightly askew from excitement catching pink neon, intense dark eyes "
     "sparkling, a rare genuine delighted smile spreading across his thin lips. Wearing a brown wool cardigan "
     "over white t-shirt (fabric clearly visible). One pale green-beige cantaloupe hand holding a small open "
     "notebook, the other hand with a pen poised to write. Warm pink neon glow catching the glasses. "
     "First-time-recognized pride energy."
     ),

    ("07", 13, "banane", "v2", 1613,
     HEADER + "Tight close-up. The confessional booth: warm pink-amber neon spotlight from above, dark behind. "
     + BANANE_CLAUSE +
     " Shirtless — white silk bed sheet draped dramatically across his bright yellow banana chest and one "
     "shoulder (fabric clearly visible as cloth, distinct from his yellow banana skin), gold hoop earring "
     "glinting in his banana ear. Heavy-lidded bedroom eyes locked on camera with cocky arrogance, permanent "
     "suggestive half-smile, one dimple, peeled-quiff top slightly tousled. One yellow banana hand resting on "
     "his bare yellow chest possessively. Warm pink-amber neon glow. Vain fuckboy self-confidence energy — "
     "body as argument."
     ),

    ("07", 15, "ananas", "v2", 1615,
     HEADER + "Medium close-up. Villa terrace at sunset: sky gradient deep orange into coral pink into warm "
     "purple, ocean in background with golden reflections, the spiky green leaf crown silhouetted against sky. "
     + ANANAS_CLAUSE +
     " Tall and muscular fruit-sculpted build: broad golden-brown pineapple cross-hatch shoulders, bare "
     "golden-brown pineapple chest visible (shirtless, cross-hatch skin catching sunset glow), thick gold "
     "Cuban link chain over his pineapple neck, gold ring on cross-hatch finger. Dark brown eyes wide with "
     "raw honesty, eyebrows furrowed with intensity, mouth open mid-confession. Both golden-brown pineapple "
     "hands open at his sides, vulnerable. Warm golden sunset backlight. Raw honest-love confession energy "
     "(NOT demonic — vulnerable, truthful)."
     ),

    ("07", 17, "fraise", "v2", 1617,
     HEADER + "Medium shot. Villa terrace at night: warm string lights overhead creating golden bokeh canopy, "
     "white lounge cushions, starry sky visible. "
     "On the LEFT facing camera: "
     + FRAISE_CLAUSE +
     " Large expressive green cartoon eyes softened with genuine affection, long black eyelashes, warm tender "
     "half-smile on her strawberry lips. Generous curvy figure. Wearing a pastel pink silk slip dress with "
     "thin straps (fabric clearly visible as cloth on her seed-textured red skin). "
     "On the RIGHT background in soft focus partially off-frame: "
     + CITRON_CLAUSE +
     " (only one bright yellow lemon shoulder and side of his lemon head visible, 3/4 turned away, NOT "
     "faceless — just partial frame, blurred). "
     "Warm string-light bokeh canopy. Tender platonic-friendship energy."
     ),

    ("07", 19, "melon", "v2", 1619,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses slightly fogged catching pink neon glow, intense dark eyes blinking "
     "rapidly, thin lips pressed together emotionally. Wearing a brown wool cardigan over white t-shirt "
     "(fabric clearly visible). Both pale green-beige cantaloupe hands holding his small open notebook to his "
     "chest protectively. Warm pink neon glow. Poetic-science-tenderness energy."
     ),

    ("07", 20, "ananas", "v2", 1620,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the strawberry woman: her smooth red "
     "seed-textured strawberry back-of-head and one red strawberry shoulder in soft focus on the RIGHT "
     "foreground (gold hoop earring glinting), her small green leaf crown visible (back-turn only, NOT "
     "faceless). "
     "In the background CENTER sharp focus: "
     + ANANAS_CLAUSE +
     " Tall and muscular fruit-sculpted build, broad golden-brown cross-hatch shoulders, bare cross-hatch "
     "chest visible (shirtless, thick gold Cuban link chain). Dark brown eyes locked onto the strawberry "
     "woman with total focus, eyebrows raised with conviction, mouth open mid-declaration. Both golden-brown "
     "pineapple hands spread open at his sides publicly. Standing in the salon with other blurred fruit-shape "
     "silhouettes watching in far background. Warm golden salon light. Public-exclusive-declaration energy."
     ),

    ("07", 22, "citron", "v2", 1622,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above, dark walls. "
     + CITRON_CLAUSE +
     " Both eyebrows raised sky-high in genuine shock, sharp narrow eyes widened, mouth forming a perfect O "
     "of astonishment (not sarcastic this time — genuinely stunned). His phone slipping slightly from one "
     "bright yellow lemon hand, the other hand raised near his lemon face. Pink neon glow catching his "
     "yellow cheek from below (phone glow). Genuinely-stunned broken-fourth-wall energy."
     ),

    ("07", 26, "fraise", "v2", 1626,
     HEADER + "Extreme close-up filling the vertical frame — her strawberry face fills 80% of the frame. "
     + FRAISE_CLAUSE +
     " Large expressive green cartoon eyes luminous with raw emotion, a single tear escaping down her "
     "seed-textured red strawberry cheek. Mouth trembling caught between smile and sob. Her seed-textured "
     "red strawberry skin flushed crimson warm. Warm rosy-pink neon glow. Fighting-true-feelings energy — "
     "vulnerable, caught off-guard."
     ),

    ("07", 27, "melon", "v2", 1627,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses catching pink neon, intense dark eyes wobbling with unexpected emotion, "
     "thin lips wobbling into a small genuine smile. Wearing a brown wool cardigan over white t-shirt "
     "(fabric clearly visible). One pale green-beige cantaloupe hand clutching the small notebook to his "
     "chest, the other wiping the corner of his dark eye. Warm pink neon glow. Unexpected-emotional-factoid "
     "energy — science-tenderness."
     ),

    ("07", 28, "cerise", "v2", 1628,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above, dark walls. "
     + CERISE_CLAUSE +
     " Wearing a dark red silk slip dress with thin straps (fabric clearly visible on her dark red cherry "
     "skin). CRITICAL VILLAIN REVEAL: the twin cherry on her shared stem now has BOTH EYES CRACKED OPEN "
     "menacingly — villain arc full disclosure. Main cherry face: cold calculating dark eyes, innocent "
     "doe-eyed surface expression betrayed by a vindictive smirk at the corner of her cherry mouth. One "
     "dark red cherry hand resting on her cherry lap, the other twirling her green stem. Warm pink neon "
     "glow. Villain-arc full-reveal energy — innocent mask slipping."
     ),

    ("07", 33, "ananas", "v2", 1633,
     HEADER + "Medium shot. Villa terrace at night, starry sky above, moonlight silvery. "
     + ANANAS_CLAUSE +
     " Tall and muscular fruit-sculpted build leaning against the terrace railing, cross-hatch pineapple "
     "skin catching silver moonlight, the spiky green leaf crown silhouetted against stars. Wearing a simple "
     "dark green cotton t-shirt (fabric clearly visible on his cross-hatch skin), thick gold Cuban link chain "
     "catching starlight on pineapple neck. Dark brown eyes gazing off into the night with resolved determination, "
     "mouth in a quiet confident half-smile, jaw set. One golden-brown pineapple hand resting on the railing, "
     "the other in his pocket. Cool silvery moonlight, warm distant villa glow. Resolved-exclusive-commitment energy."
     ),

    ("07", 35, "melon", "v2", 1635,
     HEADER + "Medium close-up. The confessional booth: dim pink neon spotlight from above, dark walls. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses off and held in one pale green-beige cantaloupe hand, intense dark eyes "
     "tiredly half-closed, pale green-beige cantaloupe fingers of the other hand rubbing the bridge of his "
     "nose wearily. The small notebook clutched under his cantaloupe arm. Wearing a brown wool cardigan "
     "slightly rumpled over a wrinkled white t-shirt (fabric clearly visible). Dim pink neon glow, "
     "late-night atmosphere. Exhausted-end-of-day philosophical energy."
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

    # ═══════════════════ NEW PENDING (user audit 21/04/2026 00:39) ═══════════════════
    # EP05 (+2), EP06 (+3), EP07 (+1). EP08 mass-rejection (+14) à traiter séparément.

    ("05", 4, "citron", "v2", 1403,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the strawberry woman: her smooth red "
     "seed-textured strawberry back-of-head and one red strawberry shoulder in soft focus on the RIGHT "
     "foreground (small green leaf crown visible from behind, gold hoop earring glinting, NOT faceless — "
     "just back-turn), her pink silk dress strap visible. "
     "In the background CENTER sharp focus: "
     + CITRON_CLAUSE +
     " Lean toned bright yellow lemon torso visible, wearing a black t-shirt (fabric clearly visible on "
     "his yellow chest). His razor-sharp narrow eyes unusually grave and serious (not sarcastic this time), "
     "one eyebrow slightly raised in grave disclosure, thin lemon mouth set in a tight line. He holds his "
     "phone in one bright yellow lemon hand, screen turned toward her showing incriminating text. "
     "Villa interior, cool turquoise pool light through window. Grave truth-dropping energy, gossip bombshell."
     ),

    ("05", 7, "fraise", "v2", 1406,
     HEADER + "Extreme tight close-up from chin to forehead filling the vertical frame. "
     + FRAISE_CLAUSE +
     " Large expressive green cartoon eyes blazing with righteous fury, pupils dilated with rage, long black "
     "eyelashes, jaw clenched tight, mouth open mid-insult. Small green leaf crown on top slightly tilted "
     "from agitation. Wearing a hot pink strappy crop top with fabric clearly visible as cloth on her "
     "shoulders and collarbones (distinct from seed-textured red skin). Gold hoop earrings catching light. "
     "Harsh overhead kitchen fluorescent lighting. One red strawberry finger entering bottom-left of frame "
     "pointed accusingly. Queen-energy confrontation, nuclear fury."
     ),

    ("06", 13, "banane", "v2", 1513,
     HEADER + "Medium shot. Villa doorway at golden hour, warm amber backlight spilling in from outside, "
     "interior white walls, string lights bokeh beyond. "
     + BANANE_CLAUSE +
     " Shirtless with bare bright yellow chest and defined abs catching warm amber backlight, tight white "
     "swim trunks (fabric clearly visible on yellow hips), gold anklet. He leans against the doorframe, one "
     "yellow banana arm raised and resting on the frame above his head, cocky suggestive half-smile aimed "
     "directly at camera, heavy-lidded bedroom eyes conspiratorial. The other yellow hand points subtly "
     "off-screen. Warm golden backlight rim-lighting his yellow shoulders. Strategic fuckboy-calculation energy."
     ),

    ("06", 14, "melon", "v2", 1514,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above, dark walls. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses catching pink neon, intense dark eyes in an analytical focused pout, "
     "thin lips pursed mid-calculation. Wearing a brown wool cardigan over white t-shirt (fabric clearly "
     "visible as cloth on his pale green-beige cantaloupe skin). One pale green-beige cantaloupe hand holding "
     "a small open notebook, the other hand with a pen tip touching his cantaloupe chin in thought. Warm pink "
     "neon glow. Bureaucratic electoral-theory pedantry energy — trailing off when nobody listens."
     ),

    ("06", 23, "melon", "v2", 1523,
     HEADER + "Medium close-up. The confessional booth: warm pink neon spotlight from above, dark walls. "
     + MELON_CLAUSE_ADULT +
     " Small round wire-rim glasses reflecting pink neon, intense focused dark eyes mid-lecture about "
     "botanical reproduction, thin lips pursed with academic precision. Wearing a brown wool cardigan over "
     "white t-shirt (fabric clearly visible). One pale green-beige cantaloupe finger raised in the air "
     "assertively, the other hand holding a small open notebook. Warm pink neon glow. "
     "Unsolicited-cucurbitaceae-factoid energy — lectures even when nobody cares."
     ),

    # ═══════════════════ EP08 SEASON FINALE — 13 shots (audit 21/04 1-by-1) ═══════════════════
    # #15 mangue couvert plus haut dans SHOTS_EP04_08_PENDING avec MANGUE_CLAUSE
    # Failure mode global EP08: Flux drift vers "Pixar mascot" (fruit entier + chibi body) OU
    # "human + fruit skin tint". Fix = clauses LEGACY + négations spécifiques par shot.

    ("08", 12, "melon", "v2", 1712,
     HEADER + "Medium close-up. The confessional booth: cool blue-white clinical light from above. "
     + MELON_CLAUSE_ADULT +
     " EXPLICIT ADULT PROPORTIONS: TALL lean adult male torso (shoulders broader than head width), "
     "adult-male neck length, adult-male arms — NOT a chibi toddler, NOT a short rounded mascot, "
     "NOT a literal whole cantaloupe fruit with stick arms. Small round wire-rim glasses catching "
     "clinical light on his pale green-beige cantaloupe-shaped face, intense dark eyes in academic "
     "precision mode. Wearing a brown wool cardigan over white t-shirt (fabric clearly visible as cloth "
     "on his pale green-beige cantaloupe skin covering his adult torso). One pale green-beige cantaloupe "
     "hand raised with finger pointing up lecturing, the other holding a small open notebook. "
     "Cool blue-white clinical lighting. Taxonomy-lecture pedantry energy."
     ),

    ("08", 17, "citron", "v2", 1717,
     HEADER + "Medium close-up. The confessional booth with disco ball reflections and pink foil streamers "
     "hanging. "
     + CITRON_CLAUSE +
     " EXPLICIT HUMANOID PROPORTIONS: adult male torso with visible shoulders and arms — NOT a literal "
     "whole lemon fruit with attached hoodie, NOT a stacked-fruits chibi, NOT a wide cartoon emoji smile. "
     "Wearing a neon green zip-up hoodie (fabric clearly visible as cloth on his bright yellow lemon skin, "
     "hood down around his lemon neck), one small white AirPod visible in his lemon ear. Both bright "
     "yellow lemon hands relaxed behind his head, slouched comfortably. Signature narrow sarcastic smirk "
     "(not wide grin), razor-sharp narrow eyes satisfied with the season's drama. Disco ball reflections "
     "scatter light on his yellow cardigan-skin. Multicolor streamers soft focus behind. Satisfied "
     "narrator energy — eyes speaking volumes."
     ),

    ("08", 18, "citron", "v2", 1718,
     HEADER + "Extreme tight close-up from chin to forehead filling the vertical frame. "
     + CITRON_CLAUSE +
     " ONLY ONE head visible in frame — NOT a stack of two lemons, NOT a fruit mascot. His lemon-shaped "
     "face fills most of the frame at adult-male head proportions. Two small curled green lemon-leaves "
     "at the top of his head. Bright yellow lemon skin covering his face with the signature narrow "
     "sarcastic smirk at peak wattage, razor-sharp narrow eyes bright with satisfaction, one eyebrow "
     "arched knowingly. Multicolor disco neon reflections on his yellow cheeks from the confessional "
     "lights. A hint of green hoodie fabric visible at the bottom of frame on his lemon shoulders. "
     "Victorious narrator energy — season-winner satisfaction."
     ),

    ("08", 19, "banane", "v2", 1719,
     HEADER + "Medium close-up. The confessional booth: warm amber neon from above. "
     + BANANE_CLAUSE +
     " EXPLICIT HUMANOID FULL BODY: adult male muscular torso visible from waist-up — NOT a literal whole "
     "standing banana fruit, NOT a toga-wrapped body. Shirtless with a white silk bed sheet draped "
     "casually across ONE shoulder only (fabric clearly visible as cloth, leaves his other yellow "
     "shoulder and yellow chest visible with defined yellow abs — NOT a full toga covering the torso), "
     "gold hoop earring glinting. Heavy-lidded bedroom eyes at maximum seduction, permanent suggestive "
     "half-smile at peak smolder, one dimple. One yellow banana hand resting on his bare yellow chest "
     "possessively. Warm amber neon glow. Peacock-flex energy — 'mon corps a fait parler'."
     ),

    ("08", 20, "banane", "v2", 1720,
     HEADER + "Medium wide shot. Villa poolside at golden hour, turquoise pool reflections, warm amber "
     "sunset light raking across everything, villa blurred soft-focus behind. "
     + BANANE_CLAUSE +
     " EXPLICIT ADULT HUMANOID FULL BODY: visible from thigh-up, muscular adult male proportions — NOT a "
     "chibi stick-figure banana mascot. Shirtless, bare bright yellow chest with defined yellow abs "
     "catching golden-amber sunset, tight white swim trunks on his yellow hips (fabric clearly visible). "
     "Both yellow banana arms spread wide in a confident flex pose, biceps visible. Heavy-lidded bedroom "
     "eyes challenging the camera, permanent suggestive half-smile, one dimple. Warm amber sunset "
     "backlight rim-lighting his yellow shoulders. Peak fuckboy-confidence energy — 'season 2 inarrêtable'."
     ),

    ("08", 21, "melon", "v2", 1721,
     HEADER + "Medium close-up. The confessional booth: cool neutral light from above. "
     + MELON_CLAUSE_ADULT +
     " EXPLICIT ADULT PROPORTIONS: TALL lean adult male torso (shoulders broader than head width), "
     "adult-male shoulder-span — NOT a chubby-cheeked toddler, NOT a short rounded child-mascot, "
     "NOT a literal whole cantaloupe fruit perched on a stool. Small round wire-rim glasses catching "
     "cool light, intense dark eyes amused with his own observation, thin lips in a half-smirk of "
     "botanical superiority. Wearing a brown wool cardigan over white t-shirt (fabric clearly visible "
     "on his adult-male cantaloupe torso). One pale green-beige cantaloupe finger raised in the air "
     "dramatic-factoid gesture, the other hand holding a notebook. Cool neutral lighting. "
     "Faux-fruits-revelation smugness energy."
     ),

    ("08", 23, "fraise", "v2", 1723,
     HEADER + "Medium shot. Villa confessional-couch scene: warm pink rosé neon glow, rose petals on "
     "cushions, two champagne flutes on a side table, two characters visible. "
     "FRAISE on the LEFT foreground facing camera (FULL FACE VISIBLE, she is the speaker): "
     + FRAISE_CLAUSE +
     " Wearing a rose-gold silk slip dress (fabric clearly visible as cloth on her seed-textured red "
     "strawberry skin, one thin strap slipped off her red shoulder), gold hoop earrings. Large "
     "expressive green cartoon eyes softened with a reluctant tender warning-smile, mouth in mid-threat. "
     "One red strawberry hand rests on her knee, the other pointing warningly off-screen. "
     "On the RIGHT background in soft focus partially off-frame: an anthropomorphic pineapple character "
     "with golden-brown pineapple cross-hatch skin — 3/4 turned away from camera, we see ONLY his back "
     "and one cross-hatch shoulder silhouette (no face visible due to back-turn, NOT faceless — just "
     "partial frame, blurred). NOT a giant pineapple-fruit-head-mask, NOT a human body. "
     "Warm rose-pink neon atmosphere. Love-warning-with-bite energy."
     ),

    ("08", 24, "ananas", "v2", 1724,
     HEADER + "Over-the-shoulder shot. Camera positioned behind the strawberry woman: her smooth red "
     "seed-textured strawberry back-of-head and one red strawberry shoulder in soft focus on the RIGHT "
     "foreground (small green leaf crown visible from behind, gold hoop earring, gold gown strap visible "
     "on her red shoulder — NOT a giant fruit mascot head, just her stylized strawberry back-turn). "
     "In the background CENTER sharp focus: "
     + ANANAS_CLAUSE +
     " EXPLICIT HUMANOID: adult male muscular fruit-sculpted torso visible — NOT a literal whole "
     "pineapple fruit standing alone, NOT a giant pineapple-head mascot. Tall and muscular build, broad "
     "golden-brown cross-hatch shoulders, bare cross-hatch chest (shirtless, thick gold Cuban link chain "
     "over his pineapple neck). Dark brown eyes with CLEAR NORMAL PUPILS AND IRISES (NOT blank white "
     "eyes, NOT blacked-out eyes) locked onto the strawberry woman with sincere commitment, eyebrows "
     "raised with conviction, mouth open mid-declaration. Warm rose-pink neon backlight. "
     "Public-exclusive-commitment energy."
     ),

    ("08", 27, "ananas", "v2", 1727,
     HEADER + "Medium close-up. The confessional booth: warm amber rosy glow from above. "
     + ANANAS_CLAUSE +
     " EXPLICIT HUMANOID: adult male fruit-sculpted torso visible from shoulders-up — NOT a literal "
     "whole pineapple-fruit head mascot, NOT a giant pineapple perched on a hidden t-shirt. Pineapple-"
     "shaped head at adult proportions (not giant), with the natural spiky green leaf crown relaxed "
     "for the first time, diamond cross-hatch texture covering face and visible torso uniformly. "
     "Dark brown eyes with CLEAR NORMAL PUPILS AND IRISES — peaceful and content, mouth in a small "
     "genuine smile (NOT menacing, NOT blank). Wearing a simple dark green cotton t-shirt (fabric "
     "clearly visible as cloth on his cross-hatch golden-brown pineapple skin), thick gold Cuban link "
     "chain over his pineapple neck. Warm amber rosy glow. Bad-boy-turned-good peaceful energy."
     ),

    ("08", 28, "cerise", "v2", 1728,
     HEADER + "Medium close-up. The confessional booth: warm amber neon from above with dark purple "
     "undertones creeping into the shadows — ominous villain-reveal atmosphere. "
     + CERISE_CLAUSE +
     " CRITICAL: her head IS the cherry itself (NOT two cherries dangling like antennae above a human "
     "head, NOT a human woman with a cherry headband). The twin cherry on her shared green stem rests "
     "against her right shoulder (tiny eyes on the twin cherry now FULLY OPEN menacingly — full "
     "villain-arc reveal). Cold calculating dark eyes on the main cherry face, a vindictive smirk at "
     "the corner of her cherry mouth betraying the fake-innocent surface, one eyebrow arched darkly. "
     "Wearing a dark red silk slip dress with thin straps (fabric clearly visible as cloth on her dark "
     "red glossy cherry skin). One dark red cherry hand resting languidly on her cherry lap. "
     "Warm amber neon with creeping dark purple shadows. Season-2-villain-hungry energy."
     ),

    ("08", 29, "melon", "v2", 1729,
     HEADER + "Medium close-up. The confessional booth: warm pink neon from above. "
     + MELON_CLAUSE_ADULT +
     " EXPLICIT ADULT PROPORTIONS: TALL lean adult male torso and shoulders (NOT chibi, NOT toddler, "
     "NOT literal-cantaloupe-fruit perched on a cardigan body). Small round wire-rim glasses slightly "
     "askew from proud excitement, intense dark eyes sparkling with rare self-satisfaction, thin lips "
     "in a proud small smile. Wearing a brown wool cardigan over white t-shirt (fabric clearly visible "
     "on his adult-male cantaloupe torso). Both pale green-beige cantaloupe hands clutching a small "
     "open notebook to his chest proudly. Warm pink neon glow. Rare-moment-of-validation energy — "
     "scientific-usefulness confirmed."
     ),

    ("08", 30, "banane", "v2", 1730,
     HEADER + "Medium shot. Villa pool at night, turquoise underwater lights glowing, dark night sky, "
     "villa lights blurred soft focus in far background. "
     + BANANE_CLAUSE +
     " EXPLICIT ADULT HUMANOID FULL BODY: adult male muscular body sitting at the pool edge with feet "
     "in the turquoise water — NOT a literal whole banana fruit sitting in the water, NOT a chibi "
     "mascot. Shirtless, bare bright yellow chest with defined yellow abs, tight white swim trunks "
     "on his yellow hips (fabric clearly visible). Turquoise pool reflections dancing on his yellow "
     "banana skin. Heavy-lidded bedroom eyes in philosophical contemplation mode, half-smile thoughtful "
     "(not smirking now). Both yellow banana arms resting on the pool edge. Cool turquoise underwater "
     "lights + warm distant villa glow. Philosophical-season-finale energy — 'le corps ça reste'."
     ),

    ("08", 31, "citron", "v2", 1731,
     HEADER + "Medium close-up. The confessional booth with disco ball above + pink foil streamers. "
     + CITRON_CLAUSE +
     " EXPLICIT HUMANOID ADULT PROPORTIONS: adult male seated leaning forward, shoulders and arms "
     "visible — NOT a literal whole lemon fruit, NOT a stacked-fruits chibi, NOT a wide cartoon emoji "
     "mouth. Wearing a yellow tank-top (fabric clearly visible as cloth on his bright yellow lemon "
     "skin), one small white AirPod visible in his lemon ear. His phone held in one bright yellow "
     "lemon hand, screen glow underlighting his lemon chin. He leans slightly forward toward camera "
     "with his signature narrow sarcastic smirk at peak wattage, razor-sharp narrow eyes bright and "
     "knowing. Disco ball light scattering multicolor reflections. Narrator-signoff energy — "
     "'c'est votre Citron qui vous le dit'."
     ),

    ("08", 40, "grenadine", "v2", 1740,
     HEADER + "Extreme close-up. Pure black background, only the pomegranate woman visible centered. "
     + GRENADINE_CLAUSE +
     " CRITICAL: her face IS a pomegranate-shaped face (NOT a human woman's face with pomegranate-red "
     "skin-tint, NOT a bald human with gold crown). Adult stylized Pixar-anthropomorphic features "
     "painted ON the garnet-red pomegranate face — large warm confident brown eyes with subtle gold "
     "eyeliner making direct contact with camera, slow knowing slight smile on her pomegranate lips, "
     "small gold calyx-crown on top of her pomegranate-shaped head. Her entire visible body is "
     "uniformly smooth garnet-red pomegranate material from face to neck. Rim-lit against pure black. "
     "Season-finale-tease TV-host energy — mysterious, knowing, 'saison 2 on remet le blender'."
     ),

    ("07", 1, "grenadine", "v2", 1601,
     HEADER + "Medium close-up. The confessional booth: warm pink neon tube casting electric glow, dark "
     "walls in soft focus behind. "
     + GRENADINE_CLAUSE +
     " Small gold crown-like calyx on top of her pomegranate head, subtle gold eyeliner, large warm "
     "confident dark brown eyes widened with barely contained excitement, mouth open in a joyful disbelief "
     "gasp — about to announce chaos. Wearing a sparkling sequin top (fabric clearly visible as shimmering "
     "cloth on her garnet-red pomegranate skin), gold hoop earrings swaying. Both garnet-red pomegranate "
     "hands raised near her face in a classic presenter-bombshell gesture. Warm pink electric neon glow. "
     "TV-host explosive-announcement energy — scandal is about to drop."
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

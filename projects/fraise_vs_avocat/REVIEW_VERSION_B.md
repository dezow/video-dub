# REVIEW VERSION B -- Les Fruits de l'Amour S01

**Reviewer:** Independent audit (Claude)
**Date:** 2026-04-15
**Scope:** 8 episodes (s01e01_vB_v2 through s01e08_vB_v2), config.json character cards
**Verdict:** NEEDS FIXES -- several structural issues, multiple overlaps, vocabulary imbalances

---

## EXECUTIVE SUMMARY

| Criterion | Score | Notes |
|-----------|-------|-------|
| 1. Sexy Quota | FAIL (3/8) | EP01, EP02, EP03 have 0 sexy shots |
| 2. Shot Variety | PASS (7/8) | EP01 has only 4 scenes with 4 types (borderline) |
| 3. Overlap Elimination | FAIL | 12+ repeated patterns across episodes |
| 4. Vocabulary Check | PARTIAL | Missing B-exclusive vocab in most episodes; Citron under 70% |
| 5. Double-Sens Fruitiers | PASS (6/8) | EP01 and EP04 are thin |
| 6. Character Cards | PASS with notes | Minor truncations in image_prompts vs config |
| 7. LTX Compatibility | PASS | All 1-mouth rule respected, LTX suffix present |
| 8. No Text in Prompts | PASS | Zero text/labels found |
| 9. Dialogue Quality | PARTIAL | 5 lines exceed 160 chars, tone mostly good |

**Critical issues requiring fixes:** 3 episodes missing sexy shots, 12+ cross-episode overlaps, vocabulary distribution problems.

---

## PER-EPISODE FINDINGS

### EP01 -- "Bienvenue dans le Coulis" (4 scenes)

**1. Sexy Quota: FAIL -- 0 sexy shots**
- Shot types: SOLO_CONF, OVER_THE_SHOULDER, CAUGHT, CLOSE_UP
- No SEXY_* variant present
- FIX: Upgrade Scene 2 (arrivals montage) to SEXY_ENTRANCE or add a Scene 2b with Mangue arriving in a revealing outfit. The pool/villa entrance is a natural fit. Alternatively, Fraise's arrival could be SEXY_ENTRANCE given her character card emphasizes voluptuous curves and sparkly mini dress.

**2. Shot Variety: BORDERLINE PASS**
- 4 scenes, 4 different types = minimum 3 met
- But only 4 scenes total is thin for an opening episode

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "c'est TV" used by Grenadine (scene 3) -- GOOD
- "pressez vos noyaux" (scene 1) -- GOOD
- "dinguerie" by Citron (scene 4) -- GOOD
- Missing: "dorer", "graille", "partir en coulis" -- should appear somewhere in early episodes
- NOTE: Mangue says "Mangue graille ce que Mangue veut" -- "graille" present, GOOD

**5. Double-Sens: THIN -- only 2 clear ones**
- "Mon jus est exclusif" (Fraise) -- jus = sexual exclusivity
- "Le guacamole est arrive, fait maison, bio, et pret a tartiner" (Avocat) -- tartiner
- "je le presse jusqu'au noyau" (Fraise) -- presser/noyau
- Count: 3, barely meets minimum

**6. Character Cards:**
- Grenadine image_prompt in scene 1: describes her correctly but uses "mouth wide open in a breathless shout" instead of exact card text. This is acceptable artistic extension.
- Scene 2: Fraise card verbatim embedded. GOOD.
- Scene 2: Mangue and Citron only mentioned in scene description, not in image_prompt. OK since they don't appear in the frame.

**7. LTX: PASS**
- All scenes have 1 mouth visible
- Scene 2 OTS: Grenadine from back (no mouth), Fraise faces camera. Correct.
- LTX suffix present on all

**8. No Text: PASS**

**9. Dialogue Quality:**
- Line lengths all within range
- Cerise's "Oh mon dieu c'est trop beau. Ma jumelle a un peu faim mais on va etre sages. Promis." = 85 chars, GOOD
- Grenadine scene 1 line = 138 chars, GOOD

---

### EP02 -- "Jus de Verite" (5 scenes)

**1. Sexy Quota: PASS -- 1 sexy shot**
- Scene 4: SEXY_CONFESSION (Avocat in tank top)
- However, Avocat in a tank top is arguably weak "sexy". Consider whether this truly counts as SEXY_* content. The character card emphasizes thick muscular arms, which are exposed here. BORDERLINE PASS.

**2. Shot Variety: PASS**
- 5 types: SOLO_CONF, DUO, SOLO_CONF, SEXY_CONFESSION, EAVESDROP
- Note: SOLO_CONF used twice (scenes 1 and 3). Not consecutive. OK.
- 4 distinct types. PASS.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "dinguerie" by Citron (scene 5) -- GOOD
- "partir en coulis" by Citron (scene 5) -- GOOD, first occurrence of this B-exclusive term
- "c'est TV" by Grenadine (scene 1) -- GOOD
- Missing: "dorer"
- Citron has 70%+ of slang -- GOOD

**5. Double-Sens: GOOD -- 4+**
- "La bouteille tombe sur Mangue. C'est biologique." -- biologique as euphemism
- "Mangue cherche un fruit qui sait la presser sans l'ecraser" -- presser
- "jus de brique" -- jus metaphor
- "Mon jus c'est du frais presse, pas du concentre" -- jus/presse
- "la Mangue, c'est pas du jus de brique non plus" -- continued jus theme
- "la presser en prive" -- presser with sexual overtone
- Count: 5+, EXCELLENT

**6. Character Cards: PASS**
- Avocat in scene 4 removes jacket for tank top -- legitimate wardrobe change for plot

**7. LTX: PASS**
- Scene 2 DUO: Avocat faces camera, Mangue 3/4 back. Correct.
- Scene 5 EAVESDROP: Citron faces camera, Cerise blurred background. Correct.

**8. No Text: PASS**

**9. Dialogue Quality:**
- Mangue scene 2 line: "Mon nectar se merite. Mais puisque c'est le jeu, Mangue va dire sa verite. Mangue cherche un fruit qui sait la presser sans l'ecraser. Pour l'instant, y'a que du jus de brique dans cette villa." = 198 chars. **FAIL -- exceeds 160 chars by a wide margin. Must be split into 2 lines.**
- Fraise scene 3: "Du jus de brique ? Elle a dit jus de brique ? Je suis pas ta confiture de supermarche ma grande. Mon jus c'est du frais presse, pas du concentre." = 153 chars. OK.

---

### EP03 -- "Le Pacte Acide" (6 scenes)

**1. Sexy Quota: FAIL -- 0 sexy shots**
- Shot types: SOLO_CONF, DUO, PHONEGLOW, SOLO_CONF, CAUGHT, MIRROR
- No SEXY_* variant
- FIX: Scene 5 (Fraise discovers Avocat+Mangue in kitchen with candles) could naturally become SEXY_CAUGHT with Mangue in revealing nightwear. Or scene 3 (Cerise whispering in dark corridor) could become SEXY_PHONEGLOW with Cerise in lingerie/sleep clothes.

**2. Shot Variety: PASS**
- 6 scenes, 6 different types (SOLO_CONF x2 but also PHONEGLOW, DUO, CAUGHT, MIRROR) = 5 distinct types. GOOD.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "dorer le portrait" by Cerise (scene 3) -- GOOD, "dorer" B-exclusive used
- "limonade" running metaphor -- unique to EP03
- Missing: "graille"
- "wallah" by Citron (scene 2) -- GOOD

**5. Double-Sens: GOOD -- 4+**
- "Ensemble on fait de la limonade. Et la limonade, ca pique les yeux." -- limonade
- "On le presse jusqu'a ce qu'il craque" -- presser
- "Mon jus est exclusif" -- jus (DUPLICATE from EP01, see overlaps)
- "Mains dans la pate verte" -- suggestive
- "un atelier culinaire romantique" -- guacamole euphemism
- "ca va partir en coulis" -- coulis
- Count: 5, GOOD

**6. Character Cards: PASS**

**7. LTX: PASS**
- Scene 2 DUO: Citron faces camera, Fraise 3/4 back. Correct.
- Scene 6 MIRROR: reflection shot, 1 face. Correct.

**8. No Text: PASS**

**9. Dialogue Quality:**
- Grenadine scene 1: "Fraise a pas dormi. L'Avocat a passe la nuit a faire des allers-retours entre sa chambre et celle de Mangue. Et Cerise, elle, elle prend des notes dans le noir. La villa est en coulis. C'est TV !" = 192 chars. **FAIL -- exceeds 160. Must split.**
- Avocat scene 4 first line: "Un pacte contre moi ? Genre une alliance acide-sucre ? C'est biologique, ca devrait me faire peur. Mais un avocat, ca se coupe pas avec de la limonade. Ca se coupe avec un couteau. Et y'a pas de couteau dans cette villa." = 222 chars. **FAIL -- severely over limit. Must split into 2 lines.**
- Avocat scene 4 second line: "Par contre la Cerise qui m'appelle a minuit pour me balancer l'info, ca c'est du fruit en or. Elle se croit subtile mais moi je sais que tout le monde dans cette baraque a un plan. Le mien c'est simple, rester cremeux et laisser les autres s'acidifier." = 258 chars. **FAIL -- severely over limit. Must split into 2-3 lines.**
- Fraise scene 5: "Ils sont la. Dans la cuisine. Chandelles allumees. Mains dans la pate verte. Genre un atelier culinaire romantique a deux heures du mat. Je reve ou c'est un date secret en plein milieu de ma villa ?" = 199 chars. **FAIL -- exceeds 160. Must split.**
- Mangue scene 5: "Mangue cuisine avec qui Mangue veut. C'est pas Mangue qui allume les bougies, c'est l'ambiance qui s'allume toute seule quand Mangue entre dans une piece. C'est pas un crime, c'est de la presence." = 198 chars. **FAIL -- exceeds 160. Must split.**

---

### EP04 -- "Pool Party Nucleaire" (6 scenes)

**1. Sexy Quota: PASS -- 1 sexy shot**
- Scene 2: SEXY_BIKINI (Mangue in gold bikini). EXCELLENT.

**2. Shot Variety: PASS**
- 6 scenes: SOLO_CONF, SEXY_BIKINI, SOLO_CONF, REACTION, WALKAWAY, CLOSE_UP
- SOLO_CONF x2 but not consecutive. 5 distinct types. GOOD.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "dinguerie" by Citron (scenes 4) -- GOOD
- "BBL" by Mangue (scene 2) -- GOOD
- "nucl-fraise" by Grenadine -- creative portmanteau, GOOD
- Missing: "dorer", "partir en coulis"
- "C'est TV" by Grenadine (scene 1) -- GOOD

**5. Double-Sens: THIN -- 3**
- "Mon noyau vient de fondre" (Avocat) -- noyau
- "Mon B.B.L." (Mangue) -- body reference
- "croquer le mec de Fraise" (Citron about Cerise) -- croquer
- "je le presse" mentioned only briefly
- "smoothie vert avec une note de cuir" (Cerise) -- creative but mild
- Count: 3, MINIMUM MET but barely

**6. Character Cards: PASS**
- Mangue in bikini variant -- logical wardrobe change for pool party

**7. LTX: PASS**

**8. No Text: PASS**

**9. Dialogue Quality:**
- Fraise scene 3 first line: "Non mais le spectacle. Elle arrive au bord de l'eau en mode Beyonce tropicale et tous les mecs se retournent comme des tournesols. Et mon avocat, il a la machoire par terre. Litteralement au fond de la piscine." = 209 chars. **FAIL -- exceeds 160. Must split.**
- Fraise scene 6 second line: "Inoffensive. On m'a dit qu'elle etait inoffensive. La meuf vient de planter ses dents dans mon mec devant toute la piscine. C'est pas une cerise c'est un piranha en robe rouge. Et demain, le piranha va regretter d'avoir ouvert la bouche." = 240 chars. **FAIL -- severely over limit. Must split into 2 lines.**

---

### EP05 -- "Confiture de Preuves" (6 scenes)

**1. Sexy Quota: PASS -- 1 sexy shot**
- Scene 4: SEXY_CONFESSION (Cerise in low-cut crop top, crossed legs, dark seduction energy). GOOD.

**2. Shot Variety: PASS**
- 6 scenes: SOLO_CONF, PHONEGLOW, CLOSE_UP, SEXY_CONFESSION, SOLO_CONF, OVER_THE_SHOULDER
- SOLO_CONF x2 but not consecutive. 5 distinct types. GOOD.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "dinguerie" by Citron (scene 6) -- GOOD
- "wallah" by Citron (scene 6) -- GOOD
- Missing: "dorer", "graille", "partir en coulis", "c'est TV" -- NOTE: Grenadine says "C'est TV !" in scene 1. GOOD.
- "BBL" referenced in scene -- wait, checking... Mangue scene 4 mentions "c'est l'Avocat qui a sonne a la porte de Mangue" but no BBL. No BBL in EP05.

**5. Double-Sens: GOOD -- 5+**
- "kiwi poilu" (Cerise) -- suggestive fruit/body hair
- "la peau qui gratte et les grains partout" -- physical suggestiveness
- "elle va comprendre ce que ca fait d'etre pressee" (Fraise) -- presser
- "Mon jus-est-exclusif, elle fait sa salade exotique en cachette" (Avocat) -- salade
- "Madame purete a croque un kiwi poilu" (Cerise) -- croquer
- "pigeons fruitiers" (Citron) -- fruit metaphor
- Count: 5+, EXCELLENT

**6. Character Cards: PASS**
- Cerise twin cherry with one eye open = narrative evolution, consistent with character

**7. LTX: PASS**

**8. No Text: PASS**

**9. Dialogue Quality:**
- Cerise scene 4: "Ah ouais on veut jouer a ca ? Bah alors ouvrons le dossier kiwi. Ta copine Fraise, elle s'est tapee un kiwi poilu juste avant de debarquer ici. Genre trois jours avant. Avec la peau qui gratte et les grains partout. Ton integrite elle est ou la Fraise ?" = 259 chars. **FAIL -- severely over limit. Must split into 2 lines.**
- Mangue scene 4: "Mangue savait. Mangue sait toujours. Un kiwi poilu, vraiment ? Mangue trouve ca fascinant. Madame mon-jus-est-exclusif, elle fait sa salade exotique en cachette. Mangue respecte le culot, mais Mangue note l'hypocrisie." = 219 chars. **FAIL -- exceeds 160. Must split.**
- Citron scene 3: "la jumelle. Elle a pas de jumelle frere ! C'est une cerise decorative sur son epaule ! C'est comme si moi je disais c'est mon zeste qui l'a fait. on est le meme fruit." = 170 chars. **BORDERLINE FAIL -- 10 chars over. Trim.**

---

### EP06 -- "Le Tribunal du Coulis" (8 scenes)

**1. Sexy Quota: PASS -- 2 sexy shots**
- Scene 3: SEXY_CONFESSION (Mangue cross-legged, gold dress, queen energy)
- Scene 7: SEXY_DOORWAY (Mangue blocking exit in power stance)
- 2 sexy shots for 8 scenes. GOOD.

**2. Shot Variety: PASS**
- 8 scenes: DUO, CLOSE_UP, SEXY_CONFESSION, SOLO_CONF, EAVESDROP, PHONEGLOW, SEXY_DOORWAY, REACTION
- 7 distinct types across 8 scenes. EXCELLENT.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "c'est TV" by Grenadine (scene 1) -- GOOD
- "dinguerie" by Mangue (scene 8) -- GOOD
- "BBL" by Fraise (scene 2 -- "B.B.L. comme arme de destruction massive") -- GOOD
- "graille" by Mangue (scene 3 -- "Mangue graille ce que Mangue veut") -- GOOD
- Missing: "dorer", "partir en coulis"

**5. Double-Sens: EXCELLENT -- 6+**
- "detournement d'avocat en pleine nuit" -- legal/romantic double
- "B.B.L. comme arme de destruction massive" -- body/weapon
- "Arme de seduction massive" (Mangue) -- seduction
- "la chair de Mangue c'est de l'oeuvre d'art" -- chair
- "Mangue voulait du cremeux" -- cremeux
- "j'plaide le cremeux" (Avocat) -- legal/sexual
- "j'ai tartine a droite a gauche" -- tartiner
- "mon cremeux il est sincere" -- cremeux
- "j'ai un seul noyau et il bat pour Fraise" -- noyau
- Count: 8+, EXCELLENT

**6. Character Cards: PASS**
- Note: Fraise described wearing "gold sequin fitted dress" in scene 2 -- this is a wardrobe change for the tribunal, acceptable narrative progression.

**7. LTX: PASS**
- Scene 1 typed as DUO but only Grenadine speaks. The image shows empty chairs on the right side. This works visually but the shot_type is misleading -- could be SOLO_CONF instead. Minor issue.

**8. No Text: PASS**
- Note: "gold banner across the wall" in EP08 scene 1 image_prompt could potentially have text on it. However no words are specified. PASS.

**9. Dialogue Quality:**
- Avocat scene 4 second line: "Et la verite c'est que j'ai un seul noyau et il bat pour Fraise. Le reste c'etait du bruit. Du bruit de mixeur. Et je demande au tribunal du coulis de me laisser prouver que mon cremeux il est sincere." = 201 chars. **FAIL -- exceeds 160. Must split.**
- Mangue scene 3 second line: "Et le guacamole nocturne, c'est l'Avocat qui a sonne a la porte de Mangue. Mangue ouvre, Mangue refuse personne. C'est de l'hospitalite fruitiere. Mangue graille ce que Mangue veut, et ce soir-la Mangue voulait du cremeux." = 223 chars. **FAIL -- exceeds 160. Must split.**
- Mangue scene 7: "Pardon ? Mangue viree ? Vous rigolez. Personne vire un fruit premium. Mangue bouge quand Mangue le sent, et la Mangue sent rien du tout. Vos petits bulletins de vote, Mangue les utilise comme serviettes." = 205 chars. **FAIL -- exceeds 160. Must split.**

---

### EP07 -- "Le Noyau a Nu" (7 scenes)

**1. Sexy Quota: PASS -- 2 sexy shots**
- Scene 2: SEXY_DOORWAY (Mangue in flowing gold silk wrap dress)
- Scene 6: SEXY_CONFESSION (Fraise in confessional, emotional, tear)
- Note: Scene 6's SEXY_CONFESSION has emotional energy rather than visual sexiness. The image_prompt mentions rumpled mini dress and seed dimples catching neon light. BORDERLINE but acceptable given the 7-scene length.

**2. Shot Variety: PASS**
- 7 scenes: SOLO_CONF, SEXY_DOORWAY, CLOSE_UP, DUO, OVER_THE_SHOULDER, SEXY_CONFESSION, WALKAWAY
- 7 distinct types. EXCELLENT.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "wallah" by Fraise (scene 6) -- NOTE: Fraise using "wallah" is unusual for her character. The DA says Citron carries 70% of slang. Fraise using "wallah" is slightly out of character. Could change to "genre c'est grave" or similar.
- Missing: "dorer", "graille", "partir en coulis"
- "c'est TV" by Grenadine (scene 1) -- GOOD

**5. Double-Sens: GOOD -- 4+**
- "yaourt perime qu'on jette" (Mangue) -- food/person
- "meme saveur fatale" (Mangue) -- saveur
- "mon noyau" / "au-dela de la chair" / "vu le noyau" (Avocat) -- noyau/chair
- "tartine partout" (Avocat scene 5) -- tartiner
- "mon cremeux, ma chair" (Avocat) -- cremeux/chair
- "confiture a deux" (Fraise) -- confiture
- Count: 5+, GOOD

**6. Character Cards: PASS**
- Avocat removes jacket, wears green t-shirt -- narrative evolution, effective

**7. LTX: PASS**
- Scene 4 DUO: Fraise faces camera, Citron 3/4 back. Correct.
- Scene 5 OTS: Fraise foreground back, Avocat center. Correct.

**8. No Text: PASS**

**9. Dialogue Quality:**
- Avocat scene 5 second line: "J'ai jamais rien dit de vrai dans cette villa. Que du marketing de noyau. Mais la, ce soir, c'est biologique. Mon cremeux, ma chair, tout ce que j'ai. C'est pour toi. Et si tu veux pas, bah je redeviens du guacamole de base. Mais au moins j'aurai essaye." = 258 chars. **FAIL -- severely over limit. Must split into 2 lines.**
- Grenadine scene 7: "Il a enleve sa veste en cuir. Il a dit la verite. Et Fraise, pour la premiere fois, elle a pas explose. Elle a juste souri. Mes bebes, demain c'est la finale. Et je crois que ca va etre le plus beau coulis de la saison." = 220 chars. **FAIL -- exceeds 160. Must split.**

---

### EP08 -- "La Finale du Coulis" (9 scenes)

**1. Sexy Quota: PASS -- 1 sexy shot**
- Scene 5: SEXY_BACKLESS (Mangue in backless gold dress, champagne). EXCELLENT.
- For a 9-scene finale, 2 sexy shots would be better. Consider upgrading scene 7 (couple confessional) to SEXY_DUO or adding a SEXY_ element.

**2. Shot Variety: EXCELLENT**
- 9 scenes: SOLO_CONF, OVER_THE_SHOULDER, DUO, CLOSE_UP, SEXY_BACKLESS, PHONEGLOW, DUO, REACTION, MIRROR
- DUO used twice (scenes 3 and 7). Not consecutive.
- 8 distinct types across 9 scenes. EXCELLENT.

**3. Overlaps: see cross-episode section**

**4. Vocabulary:**
- "dinguerie" by Grenadine (scene 1) and Citron (scene 6 and 9) -- GOOD but 3 uses in one episode is heavy
- "wallah" by Citron (scene 6, 9) -- GOOD
- "c'est TV" by Grenadine (scene 1) -- GOOD
- "graille" by Avocat (scene -- wait, checking... no "graille" in EP08) -- MISSING
- Missing: "dorer", "partir en coulis" -- these B-exclusive terms barely appear across the season

**5. Double-Sens: GOOD -- 5+**
- "Fini les cremages en douce" (Fraise) -- cremage
- "ton noyau se balade n'importe ou" (Fraise) -- noyau
- "Mon jus c'est du nectar rare" (Fraise) -- jus/nectar
- "ma chair est reservee a une seule fraise" (Avocat) -- chair
- "T'es le seul fruit qui a le droit de me couper en deux" (Avocat) -- couper
- "le cremeux d'un avocat ca s'oxyde vite sans Mangue" -- cremeux
- "ca explose en bouche et ca laisse des traces partout" (Cerise) -- suggestive
- Count: 6+, GOOD

**6. Character Cards: PASS**
- EP08 scene 9: image_prompt mentions "Gold tooth -- wait, he does not have a gold tooth." This is a self-correction IN the prompt text. **MUST REMOVE** this meta-commentary from the image_prompt. Flux will not understand it. The sentence "Gold tooth -- wait, he does not have a gold tooth. Just the most satisfied expression any lemon has ever worn." must be cleaned up to remove the self-correction.

**7. LTX: PASS**
- Scene 7 DUO: Fraise faces camera, Avocat 3/4 angle slightly turned away. Correct.
- Scene 8 REACTION: Grenadine faces camera, Ananas silhouette in background. Correct.

**8. No Text: BORDERLINE**
- Scene 1 image_prompt: "a glittering gold banner across the wall" -- if the banner has no text specified, Flux may hallucinate text on it. **RECOMMEND** changing "banner" to "gold streamers" or "gold fabric drape" to avoid text hallucination risk.
- Scene 9: "gilded mirror" -- no text risk. OK.

**9. Dialogue Quality:**
- Grenadine scene 1 first line: "Bulletin fruitier final. Mes bebes, recapitulons la dinguerie. On a eu un tartinage general, une operation chirurgicale en prime time, une espionne a deux tetes, un fruit poilu clandestin, un proces en coulis, et une declaration d'amour vegetale." = 248 chars. **FAIL -- severely over limit. Must split into 2 lines.**
- Mangue scene 5 first line: "Mangue s'en va. Pas parce que Mangue a perdu, mais parce que Mangue a fait le plein de drama dans cette villa. Si l'Avocat veut sa Fraise, Mangue lui souhaite bon appetit. Mais Mangue previent, le cremeux d'un avocat ca s'oxyde vite sans Mangue pour relever le gout." = 268 chars. **FAIL -- severely over limit. Must split into 2 lines.**
- Mangue scene 5 second line: "Cette saison c'etait le buffet de Mangue. Et Mangue a tout goute. Saison deux, si Mangue revient, ce sera pas en tant qu'invitee. Ce sera en tant que plat principal. Le nectar premium ne disparait jamais." = 202 chars. **FAIL -- exceeds 160. Must split.**
- Cerise scene 4: "Oh vous croyez que c'est fini ? Ma jumelle a faim et moi aussi. On revient en saison deux avec zero filtre. Fini la cerise mignonne, fini les larmes. La prochaine fois c'est le mode griotte. Et la griotte, ca explose en bouche et ca laisse des traces partout." = 263 chars. **FAIL -- severely over limit. Must split into 2 lines.**

---

## CROSS-EPISODE ISSUES

### OVERLAP PATTERNS DETECTED (within Version B)

| # | Pattern | Episodes | Severity |
|---|---------|----------|----------|
| 1 | "C'est biologique" (Avocat's catchphrase) | EP01, EP02, EP03, EP04, EP05, EP07, EP08 | HIGH -- used in 7/8 episodes, 9+ times total. Should appear in max 3-4 episodes. |
| 2 | "Mon jus est exclusif" (Fraise) | EP01 scene 2, EP03 scene 2 | MEDIUM -- exact same phrase repeated verbatim |
| 3 | "C'est TV !" (Grenadine closer) | EP01-EP08 every single episode | HIGH -- used in EVERY Grenadine bulletin. Needs variation. "C'est TV" should appear in 4-5 episodes max, alternating with other closers |
| 4 | "Bulletin fruitier" (Grenadine opener) | EP02-EP08 (7 episodes) | MEDIUM -- becomes formulaic. Vary the opening format in 2-3 episodes |
| 5 | "X sur l'echelle de la dinguerie" (Citron rating) | EP01 ("9.5"), EP02 ("8.5"), EP04 ("10"), EP08 ("onze sur dix") | LOW-MEDIUM -- running gag but 4 occurrences feels repetitive. Keep in 2-3 episodes max |
| 6 | "j'ai tartine partout/a droite a gauche" (Avocat) | EP06 scene 4, EP07 scene 5 | MEDIUM -- same self-criticism in consecutive episodes |
| 7 | "mon cremeux" (Avocat) | EP03, EP06 x3, EP07 x2, EP08 | MEDIUM -- 6+ uses across episodes. Vary with "ma chair", "ma pulpe", "mon onctueux" |
| 8 | "Mangue graille ce que Mangue veut" | EP01 scene 2, EP06 scene 3 | LOW -- repeated but slightly different contexts |
| 9 | "du guacamole a la bougie/nocturne" | EP03, EP04, EP05, EP06, EP08 | MEDIUM -- referenced in 5 episodes. As a plot point it's OK, but the phrase itself is repeated too often |
| 10 | "la Cerise/jumelle qui..." expose pattern | EP02, EP04, EP05 | LOW -- progression of the running gag, acceptable |
| 11 | "presser" verb | EP01, EP02, EP03, EP05, EP07, EP08 | LOW -- core vocabulary, acceptable frequency |
| 12 | Grenadine's head-count recap structure | EP05, EP06 | LOW -- same "counting on fingers" physical action |

### VOCABULARY DISTRIBUTION ISSUES

**B-exclusive terms usage across season:**
| Term | Used in | Should be in |
|------|---------|--------------|
| "dorer" | EP03 only | 2-3 episodes |
| "graille" | EP01, EP06 | OK (2 episodes) |
| "partir en coulis" | EP02, EP03 only | 3-4 episodes |
| "c'est TV" | ALL 8 episodes | 4-5 episodes max |
| "pressez vos noyaux" | EP01 only | 1-2, OK |
| "mes bebes" | ALL Grenadine scenes | OK -- her signature |

**"dinguerie" overuse:**
Used in EP01, EP02, EP04, EP05, EP06, EP07, EP08 = 7/8 episodes, often 2-3 times per episode. The DA says "Max 1-2 occurrences of each trending expression across the whole season." This is massively violated. **CRITICAL FIX NEEDED.**

**"wallah" overuse:**
Used in EP02, EP03, EP05, EP07, EP08 = 5 episodes. Mostly by Citron (correct character) but too frequent.

**"biologique" (Avocat's catchphrase):**
While this is a character signature, 9+ uses across 7 episodes makes it tiresome. Cap at 4-5 uses across the season.

### CHARACTER VOICE CONSISTENCY ISSUES

1. **Fraise uses "wallah"** in EP07 scene 6. This is Citron's vocabulary. Fraise should use "genre" or "c'est grave" instead.
2. **Fraise uses "frere"** in EP07 scene 4 ("Respect frere"). This is Citron's signature word. Odd for Fraise. Change to "Respect gros" or just "Respect."
3. **Mangue uses "dinguerie"** in EP06 scene 8. Mangue's vocabulary is premium/giving/BBL -- "dinguerie" is more Citron/general. Should be "Rendez-vous demain pour le prochain chapitre du nectar" or similar.
4. **Citron uses "tout le monde A vu"** in EP04 scene 4 with a capital A -- likely a typo, should be lowercase.
5. **Mangue's 3rd person consistency:** Generally excellent. One potential slip in EP06 scene 8: "Le coulis est loin d'etre termine" -- this is technically correct (not speaking about herself) but could be more in-character as "Le coulis de Mangue est loin d'etre termine."

### IMAGE_PROMPT ISSUES

1. **EP08 scene 9:** Contains meta-commentary within the prompt: "Gold tooth -- wait, he does not have a gold tooth. Just the most satisfied expression any lemon has ever worn." This MUST be cleaned. Replace with: "thin sarcastic mouth twisted in maximum satisfaction."
2. **EP08 scene 1:** "a glittering gold banner across the wall" risks Flux hallucinating text. Change to "gold metallic streamers cascading from the wall."
3. **EP06 scene 1:** DUO shot type but only Grenadine is shown with empty chairs. Should be SOLO_CONF since only one character appears.

---

## SPECIFIC FIXES NEEDED

### CRITICAL (must fix before production)

1. **Add sexy shots to EP01 and EP03:**
   - EP01: Add SEXY_ENTRANCE for Fraise or Mangue in scene 2, or create new scene 2b
   - EP03: Upgrade scene 5 (kitchen discovery) to include SEXY_ element for Mangue in nightwear, or upgrade scene 3 (Cerise phone call) to SEXY_PHONEGLOW

2. **Split all lines exceeding 160 characters (19 lines total):**
   - EP02 scene 2: Mangue line (198 chars)
   - EP03 scene 1: Grenadine line (192 chars)
   - EP03 scene 4: Avocat line 1 (222 chars) and line 2 (258 chars)
   - EP03 scene 5: Fraise line (199 chars) and Mangue line (198 chars)
   - EP04 scene 3: Fraise line 1 (209 chars)
   - EP04 scene 6: Fraise line 2 (240 chars)
   - EP05 scene 4: Cerise line (259 chars) and Mangue line (219 chars)
   - EP05 scene 3: Citron line (170 chars -- borderline)
   - EP06 scene 3: Mangue line 2 (223 chars)
   - EP06 scene 4: Avocat line 2 (201 chars)
   - EP06 scene 7: Mangue line (205 chars)
   - EP07 scene 5: Avocat line 2 (258 chars)
   - EP07 scene 7: Grenadine line (220 chars)
   - EP08 scene 1: Grenadine line 1 (248 chars)
   - EP08 scene 4: Cerise line (263 chars)
   - EP08 scene 5: Mangue line 1 (268 chars) and line 2 (202 chars)

3. **Reduce "dinguerie" to max 2-3 uses across entire season** (currently 10+ uses). Replace most with alternatives: "c'est un pain", "c'est giving chaos", "insane", "no cap c'est du lourd", "c'est chaud patate".

4. **Reduce "c'est biologique" to max 4-5 uses across season** (currently 9+). In some instances replace with: "c'est naturel", "c'est chimique", "c'est organique", "c'est de la botanique".

5. **Clean EP08 scene 9 image_prompt** -- remove meta-commentary about gold tooth.

### HIGH PRIORITY

6. **Vary Grenadine's closers:** Replace "C'est TV !" in 3-4 episodes with alternatives: "La dinguerie continue", "Pressez vos noyaux", "Le coulis est servi", "Abonnez-vous au drama".

7. **Vary "Bulletin fruitier" openers:** In 2-3 episodes, use alternative formats: "Flash info de la villa", "Alerte coulis", "Derniere heure du verger".

8. **Fix Fraise using "wallah" and "frere"** in EP07 -- replace with her own vocabulary.

9. **Reduce "mon cremeux" repetitions** across EP06-EP08. Vary with synonyms.

10. **Change EP06 scene 1 shot_type** from DUO to SOLO_CONF (only Grenadine present).

11. **Fix EP08 scene 1 image_prompt** -- change "gold banner" to avoid text hallucination risk.

### MEDIUM PRIORITY

12. **Distribute "partir en coulis"** to 1-2 more episodes (currently only EP02, EP03).

13. **Add "dorer" usage** in 1-2 more episodes beyond EP03.

14. **Strengthen EP01 double-sens count** -- currently at minimum. Add 1-2 more fruit puns.

15. **Strengthen EP04 double-sens count** -- currently at minimum. The pool party setting offers natural opportunities for "plonger", "mouiller", "flotter" double-sens.

16. **Reduce "X sur l'echelle de la dinguerie"** Citron gag to 2 episodes (currently 4).

17. **Remove "Mon jus est exclusif" duplicate** -- EP03 scene 2 repeats EP01 scene 2 verbatim. Rephrase in EP03.

---

## LINE LENGTH VIOLATIONS SUMMARY

Total lines exceeding 160 chars: **19 lines across 6 episodes**

| Episode | Scene | Speaker | Current chars | Action |
|---------|-------|---------|--------------|--------|
| EP02 | 2 | Mangue | 198 | Split into 2 |
| EP03 | 1 | Grenadine | 192 | Split into 2 |
| EP03 | 4 | Avocat | 222 | Split into 2 |
| EP03 | 4 | Avocat | 258 | Split into 2-3 |
| EP03 | 5 | Fraise | 199 | Split into 2 |
| EP03 | 5 | Mangue | 198 | Split into 2 |
| EP04 | 3 | Fraise | 209 | Split into 2 |
| EP04 | 6 | Fraise | 240 | Split into 2 |
| EP05 | 3 | Citron | 170 | Trim 10 chars |
| EP05 | 4 | Cerise | 259 | Split into 2 |
| EP05 | 4 | Mangue | 219 | Split into 2 |
| EP06 | 3 | Mangue | 223 | Split into 2 |
| EP06 | 4 | Avocat | 201 | Split into 2 |
| EP06 | 7 | Mangue | 205 | Split into 2 |
| EP07 | 5 | Avocat | 258 | Split into 2 |
| EP07 | 7 | Grenadine | 220 | Split into 2 |
| EP08 | 1 | Grenadine | 248 | Split into 2 |
| EP08 | 4 | Cerise | 263 | Split into 2 |
| EP08 | 5 | Mangue | 268 | Split into 2 |
| EP08 | 5 | Mangue | 202 | Split into 2 |

---

## SEASON-WIDE STATISTICS

| Metric | Value |
|--------|-------|
| Total scenes | 52 |
| Total lines | 80 |
| Lines over 160 chars | 19 (24%) |
| Sexy shots | 8 (across 5 episodes) |
| Episodes with 0 sexy | 2 (EP01, EP03) -- EP02 borderline |
| Distinct shot types used | 11 |
| Most used shot type | SOLO_CONF (12 scenes, 23%) |
| "c'est biologique" uses | 9+ |
| "dinguerie" uses | 10+ |
| "c'est TV" uses | 8 (every episode) |
| Double-sens per episode avg | ~4.5 |

---

## FINAL VERDICT

The scripts have strong narrative arc, excellent character consistency (Mangue's 3rd person, Cerise's twin gag, Avocat's biologique), and good visual variety in shot types and image prompts. The running gags land well and the season builds satisfyingly toward the finale.

However, production cannot proceed without fixing:
1. The 19 oversized lines (TTS will struggle or produce bad timing)
2. The 2 missing sexy shots in EP01 and EP03
3. The vocabulary repetition violations (especially "dinguerie" and "c'est biologique")
4. The EP08 image_prompt meta-commentary bug

Estimated fix effort: 2-3 hours of script editing.

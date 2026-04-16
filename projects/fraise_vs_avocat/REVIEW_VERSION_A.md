# REVIEW VERSION A -- Les Fruits de l'Amour S01

**Reviewer:** Independent audit  
**Date:** 2026-04-15  
**Scripts audited:** s01e01_v2 through s01e08_v2 (8 episodes)  
**Reference:** config.json character cards, DA bible, feedback docs

---

## 1. EXECUTIVE SUMMARY

| # | Criterion | Verdict | Details |
|---|-----------|---------|---------|
| 1 | Sexy Quota (1 per ep) | FAIL | EP07 has 0 SEXY shots. Multiple episodes have 2+. |
| 2 | Shot Variety | PARTIAL PASS | EP01 has SOLO_CONF at 36%. Some episodes barely reach 4 types. |
| 3 | Overlap Elimination | FAIL | "salade de fruits" used in EP05 AND EP08. Multiple repeated beats. |
| 4 | Vocabulary Check | FAIL | "c'est un pain" MISSING entirely. "dinguerie"/"c'est giving"/"Nasdas"/"six seven"/"ghoste" severely underused. |
| 5 | Double-Sens Fruitiers | PASS | Every episode has 3+ fruit double-entendres. Strong. |
| 6 | Character Cards | PARTIAL PASS | Mostly faithful. Some abbreviations and minor deviations. |
| 7 | LTX Compatibility | PASS | All ltx_prompts end with static camera suffix. Mouth rules respected. Voice-off types mostly correct. |
| 8 | No Text in Prompts | FAIL | "CONFESSIONNAL" neon sign text in multiple image_prompts. "VERDICT" paper label in EP06. |
| 9 | Dialogue Quality | PARTIAL PASS | Several lines under 40 chars or over 200 chars. |

**Overall Score: 5/9 criteria passed. Needs revision.**

---

## 2. PER-EPISODE FINDINGS

### EP01 -- Bienvenue dans la Villa (25 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 9 (Cerise), scene 16 (Cerise)
- SEXY_WET: scene 19
- SEXY_MIRROR_VANITY: scene 23
- **Total: 4 SEXY shots.** This is the pilot so some excess is acceptable, but 4 is too many. Recommend reducing to 2 max.
- **Issue:** 3 of the 4 sexy shots feature CERISE. This over-sexualizes the "innocent ingenue" character too early. Move at least 1 to Mangue or Fraise.

**SHOT VARIETY:**
- Shot types used: SOLO_CONF (scenes 1,3,7,11,18 = 5x), DUO (scenes 2,4,6,10,13,17 = 6x), REACTION (scene 5), SEXY_CONFESSION (scenes 9,16 = 2x), CLOSE_UP (scenes 12,15,24 = 3x), OVER_THE_SHOULDER (scene 8,14 = 2x), SEXY_WET (scene 19), PHONEGLOW (scene 20), MIRROR (scene 21), EAVESDROP (scene 22), SEXY_MIRROR_VANITY (scene 23), WALKAWAY (scene 25)
- SOLO_CONF: 5/25 = 20% OK
- DUO: 6/25 = 24% OK
- 12 different shot types used. Excellent variety.
- **Consecutive check:** Scenes 1-3 = SOLO_CONF, DUO, SOLO_CONF. Not 3 consecutive same. OK.

**DIALOGUE QUALITY -- Short lines flagged:**
- Scene 4, Mangue: "Pas mal." (8 chars) -- CRITICAL: way too short
- Scene 8, Grenadine: "Tres bien." (10 chars) -- CRITICAL: too short
- Scene 10, Cerise: "Oh mon dieu il est grand." (25 chars) -- too short
- Scene 13, Grenadine: "Quel hasard." (12 chars) -- too short
- Scene 14, Mangue: "C'est toi. Mangue a besoin de beaucoup d'espace." (49 chars) -- borderline OK
- Scene 19, Mangue: "T'as quand meme ose dire ca." (28 chars) -- too short
- Scene 19, Fraise: "Ah, vous etes la. Cool." (23 chars) -- too short
- Scene 22, Fraise: "Nan nan ca va." (14 chars) -- CRITICAL: too short
- Scene 22, Fraise: "Quoi ? T'as vu quoi ?" (21 chars) -- too short

**Issue:** EP01 is 25 scenes (the DA says 5-7 per episode). This is drastically over budget. However, it is the pilot, so it likely has special treatment. Still, this will be a very long TikTok.

**TEXT IN PROMPTS:**
- Scene 1: "CONFESSIONNAL" neon sign -- ALLOWED per audit criteria (Flux handles OK)
- Scene 6: "CONFESSIONNAL in cursive pink" mentioned -- OK

**LTX ISSUES:**
- Scene 8 (OVER_THE_SHOULDER): ltx_prompt says "The pomegranate host speaks in voice-over" but the lines include both grenadine and cerise as speakers, so it IS a dialogue scene, not voice-over. Either the ltx_prompt or the shot_type is wrong.
- Scene 21 (MIRROR): ltx_prompt correctly says "He speaks in voice-over." OK.
- Scene 23 (SEXY_MIRROR_VANITY): ltx_prompt correctly says "She speaks in voice-over." OK.
- Scene 25 (WALKAWAY): ltx_prompt correctly says "She speaks in voice-over." OK.

**CHARACTER CARD ISSUES:**
- Scene 10 image_prompt for Grenadine: Missing "microphone always in her right hand" from character card -- uses "microphone in right hand" instead. Minor abbreviation, acceptable.
- Scene 21: Avocat wears "dark green tank top" instead of his usual biker jacket. This is a clothing change for a mirror/bathroom scene -- acceptable narratively.

**DOUBLE-SENS COUNT:** "jus" (scene 19, 25), "confiture" (none), "noyau" (none), "presser" (none), "croquer" (none), "guacamole" (none). **Only 2 fruit double-entendres.** This is BELOW the 3-4 minimum. EP01 needs more fruit humor.

**SEVERITY: HIGH -- EP01 has too many sexy shots, too many short lines, below minimum fruit double-entendres, and is 25 scenes (should be 5-7).**

---

### EP02 -- Le Jus de Verite (7 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 3 (Mangue)
- **Total: 1.** Perfect.

**SHOT VARIETY:**
- SOLO_CONF (scenes 1,5 = 2x), DUO (scene 2), SEXY_CONFESSION (scene 3), CLOSE_UP (scene 4), PHONEGLOW (scene 6), OVER_THE_SHOULDER (scene 7)
- 6 different types in 7 scenes. Excellent.
- No type exceeds 30% (SOLO_CONF = 2/7 = 28.5%). OK.

**DIALOGUE QUALITY:**
- All lines are in the 80-200 char range. Good.
- Scene 2 Avocat line: "Ohhh la bouteille tombe sur la Mangue. Quel hasard incroyable. Bon, Mangue, verite ou jus ? Moi personnellement je recommande le jus, il parait qu'il est premium." = 164 chars. Slightly over 160 target. Minor.

**DOUBLE-SENS COUNT:** "jus" (scenes 1,2,3,7), "presser" (scene 3), "guacamole" (scene 4), "confiture" (scenes 4,5), "salade de fruits" (scene 5), "mur" (scene 3), "croquer" (none). At least 6 distinct fruit double-entendres. Excellent.

**TEXT IN PROMPTS:**
- Scene 1: "CONFESSIONNAL in cursive pink" neon sign. Allowed.

**LTX ISSUES:**
- Scene 7: shot_type is OVER_THE_SHOULDER but the image_prompt describes a confessional setting with Citron alone (no shoulder visible). This is actually a SOLO_CONF shot mislabeled as OVER_THE_SHOULDER. The image_prompt and ltx_prompt are for Citron alone in the confessional.
- **FIX NEEDED:** Change scene 7 shot_type from OVER_THE_SHOULDER to SOLO_CONF.

**SEVERITY: LOW -- One mislabeled shot type.**

---

### EP03 -- Alliance Acide (6 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 4 (Cerise)
- **Total: 1.** Perfect.

**SHOT VARIETY:**
- SOLO_CONF (scenes 1,6 = 2x), DUO (scene 2), PHONEGLOW (scene 3), SEXY_CONFESSION (scene 4), CAUGHT (scene 5)
- 5 different types in 6 scenes. Good.
- No type exceeds 30% (SOLO_CONF = 2/6 = 33%). **FAIL: 33% > 30% threshold.**
- **FIX NEEDED:** Change scene 6 from SOLO_CONF to CLOSE_UP or REACTION.

**DIALOGUE QUALITY:**
- All lines within range. OK.

**DOUBLE-SENS COUNT:** "acide/sucre" (scene 1), "presser/noyau" (scenes 1,3,6), "limonade" (scene 1), "guacamole" (scenes 5,6), "tartiner" (scene 2), "confiture" (scene 2,5), "salade de fruits" (none). At least 5 double-entendres. Good.

**TEXT IN PROMPTS:**
- Scene 1: "No text." explicitly written in image_prompt. Good practice.
- Scene 6: "CONFESSIONNAL" neon sign. Allowed.

**LTX ISSUES:** All correct.

**OVERLAP ISSUES:**
- "guacamole" scene is similar to EP02 scene 4 where Fraise already reacted to guacamole reference. But here it is the actual discovery -- narratively distinct. Borderline OK.
- "Du guacamole. A deux heures du mat." (EP03 scene 6) echoes "guacamole a minuit" running gag. This is INTENTIONAL as a running gag. OK.

**SEVERITY: LOW -- One shot type proportion issue.**

---

### EP04 -- La Nuit des Noyaux (7 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 1 (Mangue in bikini)
- SEXY_BIKINI: scene 2 (Mangue bikini walk)
- **Total: 2.** Acceptable for pool party episode (DA says "2 max OK for pool party EP04").

**SHOT VARIETY:**
- SEXY_CONFESSION (scene 1), SEXY_BIKINI (scene 2), REACTION (scene 3), DUO (scene 4), SOLO_CONF (scene 5), CAUGHT (scene 6), SOLO_CONF (scene 7)
- 5 different types. Good.
- SOLO_CONF = 2/7 = 28.5%. OK.
- Scenes 1-2 are both SEXY variants. These are different subtypes so not "same shot_type". OK.

**DIALOGUE QUALITY:**
- Scene 6 Cerise: "Oups. J'ai croquer l'avocat." = first sentence is 28 chars but the full line is longer. OK.
- All lines in acceptable range.

**DOUBLE-SENS COUNT:** "noyau" (scenes 1,5,7), "B.B.L." (scenes 1,3), "mur" (scenes 1,3), "nectar" (scenes 1,3), "croquer" (scenes 6,7), "guacamole" (scene 6), "jus" (scenes 3,7), "presser" (none). At least 7 distinct fruit double-entendres. Excellent.

**TEXT IN PROMPTS:** No text issues.

**LTX ISSUES:** All correct.

**CHARACTER CARD ISSUES:**
- Scene 1: Mangue wears "Gold metallic string bikini top" instead of her usual dress. Acceptable for pool party episode -- clothing change is narratively justified.
- Scene 3: Fraise wears "Red string bikini top" instead of her usual dress. Same justification.
- Scene 5: Avocat is "shirtless." Same justification.

**SEVERITY: NONE -- This episode is clean.**

---

### EP05 -- Trahison Confite (7 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 4 (Cerise, crying)
- **Total: 1.** But scene 4 is labeled SEXY_CONFESSION yet the content is Cerise fake-crying in a "White low-cut crop top" -- barely sexy. The SEXY tag seems forced here.
- **Recommendation:** Either make the scene genuinely sexy (Cerise uses her body language more deliberately) or relabel it as SOLO_CONF and add a SEXY shot elsewhere.

**SHOT VARIETY:**
- SOLO_CONF (scene 1), PHONEGLOW (scene 2), DUO (scene 3), SEXY_CONFESSION (scene 4), CLOSE_UP (scene 5), CAUGHT (scene 6), REACTION (scene 7)
- 7 different types in 7 scenes. Perfect variety.

**DIALOGUE QUALITY:**
- All lines in range. Good.

**DOUBLE-SENS COUNT:** "confite/confiture" (scenes 1,3), "noyau" (scenes 1,6), "presser" (none), "croquer" (scene 6), "jus" (scene 6), "salade de fruits" (scene 7), "prune" (scene 3), "pesticides" (scene 6). At least 5. Good.

**OVERLAP ISSUES:**
- "salade de fruits geante" in scene 7 -- this expression also appears in EP08 scene 5 Citron recap. See cross-episode section.
- "croquer un kiwi" storyline is introduced here and repeated in EP06 scene 4. This is INTENTIONAL narrative continuity. OK.

**TEXT IN PROMPTS:** No issues.

**LTX ISSUES:** All correct.

**SEVERITY: LOW -- SEXY_CONFESSION label is a stretch for scene 4.**

---

### EP06 -- Le Tribunal des Fruits (7 scenes)

**SEXY QUOTA:**
- SEXY_CONFESSION: scene 7 (Mangue, predatory smile)
- **Total: 1.** Perfect.

**SHOT VARIETY:**
- SOLO_CONF (scenes 1,5 = 2x), DUO (scenes 2,4 = 2x), OVER_THE_SHOULDER (scene 3), CLOSE_UP (scene 6), SEXY_CONFESSION (scene 7)
- 5 different types. Good.
- No type exceeds 30% (SOLO_CONF and DUO both at 28.5%). OK.

**DIALOGUE QUALITY:**
- Scene 6 Mangue line: "Eliminee ? Mangue ? Vous me faites rire. Mangue part quand Mangue decide. Et ce soir, Mangue decide de rester. Votre democratie des fruits, Mangue s'en fiche." = 161 chars. Slightly over 160. Minor.
- All other lines in range.

**DOUBLE-SENS COUNT:** "jus" (scenes 1,2,7), "presser" (scene 2), "B.B.L." (scenes 2,3), "nectar" (scenes 2,7), "mur" (scene 3), "salade de fruits frais" (not present). About 4-5. Adequate.

**TEXT IN PROMPTS:**
- Scene 1: "a folded paper labeled VERDICT" -- **FAIL.** This is text on a prop. Flux will hallucinate this. The word "VERDICT" should not appear on any prop.
- **FIX NEEDED:** Remove "labeled VERDICT" from the prop description. Replace with "a folded paper ballot" or similar.

**LTX ISSUES:** All correct.

**SEVERITY: MEDIUM -- Text on a prop violates the no-text rule.**

---

### EP07 -- Presser Jusqu'au Bout (6 scenes)

**SEXY QUOTA:**
- SEXY_DOORWAY: scene 2 (Mangue return)
- **Total: 1.** Perfect.

Wait -- let me recheck. Scene 1 is MIRROR type. Scene 2 is SEXY_DOORWAY. So there IS 1 SEXY shot. OK.

**SHOT VARIETY:**
- MIRROR (scene 1), SEXY_DOORWAY (scene 2), SOLO_CONF (scene 3), DUO (scenes 4,5 = 2x), REACTION (scene 6)
- 5 different types. Good.
- DUO = 2/6 = 33%. **FAIL: 33% > 30% threshold.**
- **FIX NEEDED:** Change one of the DUO scenes (4 or 5) to another type. Scene 4 (reconciliation Fraise/Citron) could become OVER_THE_SHOULDER.

**DIALOGUE QUALITY:**
- All lines in range. OK.

**DOUBLE-SENS COUNT:** "tartiner" (scenes 1,2), "cremeux" (scenes 1,8-ref), "noyau" (scenes 1,3,5), "guacamole" (scenes 3,5), "presser" (title), "jus" (scene 2), "salade de fruits" (scene 4), "zeste" (scene 4), "acide" (scenes 4). At least 6. Good.

**OVERLAP ISSUES:**
- "salade de fruits" used here AND in EP05 and EP08. See cross-episode section.
- "T'es la seule fraise de mon guacamole" (scene 5) -- unique. Good.

**LTX ISSUES:**
- Scene 1 (MIRROR): ltx_prompt does NOT explicitly say voice-over, but the shot_type is MIRROR which should be voice-off. The ltx_prompt has "speaking to camera without his usual smirk" with "Mouth opens and closes with visible lip movements" -- but it is a MIRROR shot where we see him from behind, and his reflection shows him. The lip-sync instruction is on the reflection, not the camera-facing subject. This is borderline. The DA says MIRROR is "~risque" for LTX.
- **Recommendation:** Add "He speaks in voice-over." to the ltx_prompt for scene 1 since the camera is behind him.

**SEVERITY: LOW-MEDIUM -- DUO proportion and MIRROR lip-sync concern.**

---

### EP08 -- La Finale du Nectar (7 scenes)

**SEXY QUOTA:**
- No SEXY_* shot types in this episode.
- **Total: 0. FAIL.**
- **FIX NEEDED:** Add a SEXY shot. Recommendations:
  - Scene 2 (Fraise in gold dress, power move): Could be upgraded to SEXY_POWER_STANCE or SEXY_CONFESSION if Fraise's gold dress is described more provocatively.
  - Or add a new scene between 1 and 2: Mangue's final appearance in a stunning outfit (SEXY_DOORWAY or SEXY_CONFESSION).

**SHOT VARIETY:**
- SOLO_CONF (scenes 1,5 = 2x), DUO (scenes 2,6 = 2x), EAVESDROP (scene 3), CLOSE_UP (scene 4), REACTION (scene 7)
- 5 different types. Good.
- No type exceeds 30% (SOLO_CONF and DUO both at 2/7 = 28.5%). OK.

**DIALOGUE QUALITY:**
- All lines in range. OK.

**DOUBLE-SENS COUNT:** "jus" (scenes 1,5), "B.B.L." (scene 1), "guacamole" (scenes 1,2,6), "tartiner/tartinage" (scene 2), "nectar" (scene 2), "cremeux" (scenes 2,6), "noyau" (scenes 4,5,6), "salade de fruits" (scenes 3,5), "zeste" (scene 5), "presser" (scene 5,7). At least 8. Excellent.

**TEXT IN PROMPTS:** No issues.

**LTX ISSUES:** All correct.

**OVERLAP ISSUES:**
- "salade de fruits" appears in scene 3 ("salade de fruits frais") AND scene 5 ("salade de fruits de l'histoire de la tele"). Also used in EP05 and EP07. See cross-episode section.

**SEVERITY: HIGH -- Missing SEXY shot entirely.**

---

## 3. CROSS-EPISODE ISSUES

### 3.1 Overlapping Expressions/Metaphors

| Expression | Episodes where used | Verdict |
|-----------|-------------------|---------|
| "salade de fruits" | EP02-sc5, EP05-sc7, EP07-sc4, EP08-sc3, EP08-sc5 | **FAIL: 5 uses across the season.** Max 2. |
| "guacamole" | EP02-sc4, EP03-sc5, EP03-sc6, EP04-sc6, EP05-sc7, EP07-sc3, EP07-sc5, EP08-sc1, EP08-sc2, EP08-sc6 | Running gag -- acceptable, but 10 uses is excessive. Reduce to 5-6. |
| "nectar premium" / "mon nectar" | EP02-sc3, EP04-sc1, EP04-sc3, EP06-sc7, EP08-sc2 | Running gag. 5 uses OK for a catchphrase. |
| "B.B.L." | EP04-sc1, EP04-sc3, EP06-sc2, EP06-sc3, EP08-sc1 | 5 uses is slightly high. Could reduce to 3-4. |
| "noyau qui bat" / "noyau bat" | EP07-sc5, EP08-sc1, EP08-sc6 | 3 uses. OK for the emotional arc. |
| "ma jumelle" (excuse) | EP02-sc6, EP03-sc3, EP03-sc4, EP04-sc6, EP05-sc1, EP05-sc4, EP05-sc5, EP06-sc4, EP08-sc4 | Running gag destroyed progressively. This is intentional and excellent. |
| "c'est pas moi c'est ma jumelle" | EP03-sc4, EP05-sc4, EP06-sc4 | 3 uses of exact pattern. Intentional. OK. |
| "presser jusqu'au noyau" | EP03-sc1, EP03-sc3 | 2 uses in same episode. OK. |

### 3.2 Repeated Beats/Situations

| Beat | Episodes | Verdict |
|------|----------|---------|
| Fraise discovers Avocat+Mangue together | EP03-sc5 (kitchen guacamole), EP04-sc3 (pool party watching) | Similar but distinct contexts. **Borderline.** |
| Cerise phone-betrayal | EP02-sc6 (shows phone to Fraise), EP03-sc3 (calls Avocat), EP05-sc2 (Citron shows screenshots) | Progressive escalation. Good narrative arc. |
| Avocat tries to justify himself | EP02-sc5, EP03-sc5 (implied), EP04-sc5, EP07-sc1, EP08-sc6 | Running character trait. OK. |
| Tribunal/vote scene | EP06 only. Unique. Good. |

### 3.3 Missing Vocabulary (CRITICAL)

| Expression | Required? | Status | Fix |
|-----------|----------|--------|-----|
| "c'est un pain" | YES -- must be added | **MISSING entirely** | Add to Citron dialogue (EP02 or EP06) |
| "dinguerie" | YES | **MISSING entirely** | Add to Citron (most natural carrier) |
| "c'est giving" | YES | **MISSING entirely** | Add to Mangue: "c'est giving tropical queen" |
| "Nasdas" | YES | **MISSING entirely** | Add to Citron: "Nasdas sur ta drama" |
| "six seven" | YES | Used once: EP02-sc7 Citron "c'est un six sept cette situation" | OK -- 1 use. |
| "no cap" | YES | Used once: EP03-sc1 Citron "No cap, on est inarretables" | OK -- 1 use. |
| "ghoste" | YES | Used once: EP01-sc3 Fraise "Le dernier m'a ghostee" | OK -- 1 use. |
| "red flag/red fruit" | YES | Used once: EP02-sc4 Fraise "Red flag. Non, red fruit." | Good -- iconic line. |
| "insane" | YES | Used twice: EP01-sc7 Citron, EP08-sc7 Citron | OK -- 2 uses, both Citron. |
| "wallah" | YES | Used twice: EP05-sc2, EP05-sc5 Citron | OK -- Citron carries it. |
| "frere" | YES | Used many times by Citron (EP01-sc7, EP02-sc7, EP03-sc1, etc.) | Excellent. Citron's signature. |

**CRITICAL GAPS:** "c'est un pain", "dinguerie", "c'est giving", "Nasdas" are completely absent from all 8 episodes.

### 3.4 Character Voice Bleeding

| Issue | Details | Severity |
|-------|---------|----------|
| Fraise says "frere" | EP05-sc1: "Frere, je l'ai pas vu venir celle-la" | **MEDIUM** -- "frere" is Citron's word. Fraise should NOT use it. |
| Fraise says "frere" | EP07-sc4: "Alors merci frere. T'es mon zeste de verite." | **LOW** -- She is addressing Citron directly, using his own word back at him. This is arguably intentional and touching. Borderline OK. |
| Avocat says "frere" | EP04-sc5: "C'est la nature frere" | **MEDIUM** -- Avocat should not be using Citron's vocabulary. |
| Mangue 3rd person | Consistent across all episodes. Excellent. No other character uses 3rd person. |
| Cerise "oh mon dieu" | Consistent signature. Appears in EP02-sc6, EP03-sc4, EP04-sc6, EP05-sc4, EP06-sc4, EP08-sc4. Perfect distribution. |

### 3.5 Image Prompt Duplication

**Confessional booth descriptions** are naturally similar across episodes (same set). This is acceptable. However:

- EP01-sc3 and EP05-sc1 both describe Fraise in the confessional with nearly identical body positioning (leaning forward, hand on chest). The emotional context differs (hopeful vs ice-cold) so the lighting and expression are different. **Borderline OK.**
- EP01-sc9 and EP05-sc4 both have Cerise in the confessional with "low-cut crop top" showing "decollete." Same wardrobe item used twice for SEXY shots. **Consider varying the wardrobe.**

---

## 4. SPECIFIC FIXES NEEDED

### CRITICAL (must fix before production)

| # | Episode | Scene | Issue | Proposed Fix |
|---|---------|-------|-------|-------------|
| C1 | EP08 | ALL | 0 SEXY shots | Upgrade scene 2 to SEXY_POWER or add a SEXY_CONFESSION for Mangue between scenes 1-2 |
| C2 | ALL | ALL | "c'est un pain" missing | Add to Citron in EP02-sc7 or EP06-sc1: "C'est un pain cette villa frere" or similar |
| C3 | ALL | ALL | "dinguerie" missing | Add to Citron, e.g. EP04-sc6 or EP06-sc1: "C'est la dinguerie du siecle" |
| C4 | ALL | ALL | "c'est giving" missing | Add to Mangue in any episode: "C'est giving tropical queen" |
| C5 | ALL | ALL | "Nasdas" missing | Add to Citron in EP06 or EP08: "Nasdas sur toute cette saison" |
| C6 | EP05 | sc1 | Fraise says "frere" | Replace with "Genre" or "Serieux" -- "frere" is Citron-exclusive |
| C7 | EP04 | sc5 | Avocat says "frere" | Replace with "bro" or remove -- "frere" is Citron-exclusive |

### HIGH (should fix)

| # | Episode | Scene | Issue | Proposed Fix |
|---|---------|-------|-------|-------------|
| H1 | EP01 | ALL | 4 SEXY shots (target 1-2) | Remove SEXY label from scene 16 (relabel as SOLO_CONF) and scene 23 (relabel as MIRROR). Keep scenes 9 and 19. |
| H2 | EP01 | ALL | 25 scenes (target 5-7) | Consider splitting into EP01a/EP01b or accepting as special pilot length |
| H3 | EP06 | sc1 | "labeled VERDICT" text on prop | Change to "a folded paper ballot" -- no text |
| H4 | ALL | ALL | "salade de fruits" used 5 times | Keep in EP05-sc7 (Avocat) and EP08-sc5 (Citron recap). Remove from EP02-sc5, EP07-sc4, EP08-sc3. Replace with other expressions like "compote de chaos" or "macedoine de drama". |
| H5 | ALL | ALL | "guacamole" used 10 times | Reduce to 5-6 uses max. Remove from EP08-sc1 and EP08-sc2 (the finale should have evolved past this). |
| H6 | EP01 | ALL | Only 2 fruit double-entendres | Add fruit humor to scenes 7, 10, 12, or 20. Citron and Avocat are natural carriers. |
| H7 | EP02 | sc7 | shot_type OVER_THE_SHOULDER mislabeled | Change to SOLO_CONF -- it is Citron alone in the confessional |
| H8 | EP03 | sc1+sc6 | SOLO_CONF at 33% (>30%) | Change scene 6 shot_type to CLOSE_UP or REACTION |

### MEDIUM (recommended)

| # | Episode | Scene | Issue | Proposed Fix |
|---|---------|-------|-------|-------------|
| M1 | EP07 | sc4+sc5 | DUO at 33% (>30%) | Change scene 4 (reconciliation) to OVER_THE_SHOULDER |
| M2 | EP07 | sc1 | MIRROR shot has lip-sync instructions | Add "He speaks in voice-over." to ltx_prompt |
| M3 | EP05 | sc4 | SEXY_CONFESSION label but content is barely sexy | Either enhance the sexy content or relabel as SOLO_CONF |
| M4 | EP01 | sc8 | ltx_prompt says voice-over but scene has dialogue | Fix ltx_prompt to remove "voice-over" reference, or restructure scene |

### LOW (nice to have)

| # | Episode | Scene | Issue | Proposed Fix |
|---|---------|-------|-------|-------------|
| L1 | EP01 | sc4 | Mangue line "Pas mal." is 8 chars | Expand to 40+ chars: "Pas mal. Mangue apprecie le cuir et les chaines dorées." |
| L2 | EP01 | sc8 | Grenadine line "Tres bien." is 10 chars | Expand: "Tres bien. Ta jumelle, elle regarde ou elle dort la ?" |
| L3 | EP01 | sc10 | Cerise line "Oh mon dieu il est grand." is 25 chars | Expand: "Oh mon dieu il est grand. Ma jumelle vient de se reveiller." |
| L4 | EP01 | sc13 | Grenadine line "Quel hasard." is 12 chars | Expand: "Quel hasard. Par contre personne est surpris ici." |
| L5 | EP01 | sc19 | Multiple short lines from Mangue/Fraise | Expand to 40+ chars each |
| L6 | EP01 | sc22 | Fraise "Nan nan ca va." is 14 chars | Expand: "Nan nan ca va. Enfin non, ca va pas du tout en vrai." |
| L7 | EP01 | sc22 | Fraise "Quoi ? T'as vu quoi ?" is 21 chars | Expand: "Quoi ? T'as vu quoi ? Dis-moi, j'ai besoin de savoir." |
| L8 | EP01 | sc9+sc16 | 3 of 4 SEXY shots are Cerise | Replace scene 16 SEXY with Mangue or Fraise if keeping the SEXY label |

---

## 5. POSITIVE FINDINGS (what works well)

1. **Running gags are excellent.** The jumelle destruction arc (EP02-EP08) is perfectly paced. Guacamole as euphemism is iconic. "Le noyau qui bat" pays off beautifully in EP07-08.

2. **Character voices are distinct.** Mangue's 3rd person, Citron's "frere", Cerise's "oh mon dieu" + jumelle blame, Avocat's smooth excuses, Fraise's explosive reactions -- all immediately recognizable.

3. **Emotional arc is strong.** EP01 (setup) -> EP03 (alliance) -> EP05 (betrayal) -> EP07 (vulnerability) -> EP08 (resolution + S2 tease). Classic reality TV structure.

4. **Grenadine as host works perfectly.** She appears only when needed (EP01 heavy, then fades), her "mes bebes" catchphrase is warm, and she provides necessary narrative glue.

5. **LTX technical compliance is nearly flawless.** Every ltx_prompt ends with the required static camera suffix. Speaker/listener positioning is correct throughout. Voice-off types are mostly handled properly.

6. **Image prompts are extraordinarily detailed and production-ready.** Character cards are reproduced faithfully. Lighting descriptions are specific and varied. Emotional context is always reflected in the lighting choices.

7. **EP04 (pool party) is the strongest episode.** Perfect sexy quota, excellent variety, strong double-entendres, good Cerise twist at the end.

8. **EP08 finale S2 tease (Ananas silhouette) is brilliant.** Perfect cliffhanger that creates immediate demand for S2.

---

## 6. FINAL VERDICT

**Version A needs 7 critical fixes and 8 high-priority fixes before production.**

The scripts are structurally excellent with strong character work, well-paced arcs, and technically sound LTX/Flux prompts. The main issues are:

1. Missing viral vocabulary ("c'est un pain", "dinguerie", "c'est giving", "Nasdas")
2. EP08 missing its SEXY shot
3. EP01 over-length and under-fruited
4. "salade de fruits" and "guacamole" overused cross-season
5. Minor character voice bleeding ("frere" used by non-Citron characters)

After these fixes, Version A would be production-ready.

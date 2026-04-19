# Audit images EP04-EP08 — v1 vs expectations
# Démarré 2026-04-18 ~15:00
# Critères DA (per feedback_fruit_body_smooth_v4.md + feedback_fruit_body.md):
# - Body skin = SMOOTH, couleur fruit (pas disease-like texture)
# - Head = shape fruit (ananas spiky, fraise seeded, banane curved)
# - Pas de peau humaine tan
# - Proportions adultes (Melon/Cerise non toddler)
# - Pas de mirror reflection humaine
# - Sexy suggestif si tag, covered by fabric

EP04_C: 90 PNG
EP05_C: 90 PNG
EP06_C: 99 PNG
EP07_C: 3 PNG
EP08_C: 0 PNG

## EP04 audit — v1 images

### Verdicts provisoires (variant A)

| Shot | Speaker | Verdict | Raison |
|---|---|---|---|
| 001 | grenadine | ✓ OK | Head pomegranate OK, body long dress rouge — texture peu visible |
| 002 | mangue | ~ passable | Gold bikini, body mango avec abs subtiles (borderline) |
| 003 | ananas | ✗ REJECT | Cross-hatch pattern sur torse/abs visible via shirt — disease texture |
| 005 | ananas | ✗ REJECT | Body cross-hatch complet sur torse+abs+bras shirtless |
| 007 | fraise | ✗ REJECT | Seed dimples sur bras+chest visibles, close-up pool |
| 009 | fraise | ✗ REJECT | Full body seed dimples sur abs+chest+arms |
| 010 | melon | ✓ OK | Cardigan couvre le body, head net-pattern OK |
| 013 | banane | ✗ REJECT | Peel-lines sur chest+abs via chemise ouverte |

### Pattern identifié
- **Body skin covered** (cardigan, long dress, closed shirt) → OK
- **Body skin exposed** (bikini, shirtless, crop top) → texture disease REJECT
- Speakers les plus impactés : Ananas (cross-hatch), Fraise (seeds), Banane (peel lines), Mangue (mottling)
- Safe : Melon (toujours cardigan), Grenadine (robe longue), Citron (selon pose)


### EP04 audit batch 2

| Shot | Speaker | Verdict | Raison |
|---|---|---|---|
| 004 | banane+ananas | ✗ REJECT | Banane: peel lines chest. Ananas shirtless cross-hatch full body |
| 006 | mangue | ✗ REJECT | Golden bikini body avec mottling texture visible sur abs |
| 008 | mangue+fraise | ~ mixed | Mangue acceptable, Fraise REJECT seeds |
| 011 | citron | ✓ OK | Hoodie couvre body |
| 014 | cerise | ✓ OK | Body SMOOTH dark red, twin cherry on head — rendu parfait |
| 017 | cerise | ✓ OK | Bikini, body smooth cherry-red, twin cherry — parfait |
| 019 | ananas | ✗ REJECT | Shirtless full body cross-hatch disease |
| 021 | banane | ~ borderline | Towel over chest, reste yellow mostly smooth mais abs slight outline |

### Insight clé
**Cerise rend BIEN** avec "smooth dark red glossy cherry material" — Flux interprète comme couleur uniforme sans motif.
**Ananas, Fraise, Banane, Mangue** : Flux interprète les textures-fruit comme motifs de peau (disease).
**Melon, Citron** : couverts par vêtements → protégés.

**Stratégie v2 prompts** :
- Fraise/Banane/Ananas/Mangue shirtless/bikini shots → refactor encore plus strict : "skin smooth, SOLID color, NO fruit pattern on the body, character covered by clothing where possible"
- Alternative : changer framing pour cacher le body (long dress, jacket fermée, etc.) dans les prompts.


## Prompt-based risk analysis (EP04-EP08)

**31 shots flagged** (keyword "shirtless|bikini|crop top|bare chest|..." dans prompt) :
- **23 HIGH risk** (disease-prone speaker + exposed body) → candidats prio v2 regen
- **8 MID risk** (Cerise expected OK car smooth rendering, Citron 1 cas)

### HIGH risk liste (23 shots)
EP04: s02 mangue, s03 ananas, s04 banane, s05 ananas, s06 mangue, s08 mangue, s13 banane, s19 ananas, s21 banane, s22 banane, s26 mangue, s28 fraise (12 shots)
EP05: s06 fraise, s19 banane, s24 banane (3 shots)
EP06: s04 fraise, s13 banane (2 shots)
EP07: s05 banane, s23 banane, s32 banane (3 shots)
EP08: s20 banane, s23 fraise, s30 banane (3 shots)

### Plan v2 regen
1. Finir d'abord Flux EP07+EP08 avec v4 prompts actuels (smooth body) — en cours
2. Après : regen des 23 HIGH risk EP04-06 avec prompts v4 ultra-smooth + "covered by clothing where visible"
3. Archiver v1 originals dans `_archive/pre_v4_regen_20260418/`
4. Générer v2 qui écrase v1 (mais archive conservée pour compare)
5. User valide demain ou on itère

### Viewer v1/v2 compare
Actuellement viewer ne supporte pas `_v2` suffix — stratégie minimale : archive v1, v2 écrase. User peut aller dans archive pour compare. Si besoin d'améliorer : extend `asset_discovery.get_images()` pour matcher `line_{NNN}_{speaker}_{A|B|C}_v2.png`.


## EP05 audit — v1 images (variant A)

### Verdicts

| Shot | Speaker | Verdict | Raison |
|---|---|---|---|
| 001 | grenadine | ✓ OK | Red long dress, pomegranate head — smooth body |
| 002 | citron | ✓ OK | Green hoodie covered |
| 003 | fraise | ✗ REJECT | Pink jumpsuit mais seed dimples visibles sur bras+chest |
| 004 | citron | ✓ OK | Green hoodie |
| 005 | fraise | ✗ REJECT | Pink dress, seed dimples visibles cuisses+bras |
| 006 | fraise | ✗ REJECT | Fraise + Cerise scene, Fraise belly visible with seed dimples abs+arms |
| 007 | fraise | ✗ REJECT | Pool close-up, seed dimples full chest+arms |
| 008 | cerise | ✓ OK | Red silk dress smooth, twin cherry head |
| 009 | citron | ✓ OK | Green hoodie |
| 010 | citron | ✓ OK | Green hoodie with phone |
| 011 | melon | ~ borderline | Cardigan body covered, mais scale toddler vs Fraise adulte |
| 012 | melon | ~ borderline | Cardigan OK mais face toddler-ish |
| 013 | cerise | ✓ OK | Red silk dress, twin cherry head, smooth |
| 014 | cerise | ✓ OK | Triple cherries head (artistic), red smooth silk |
| 015 | fraise | ✗ REJECT | Pink dress seat, seed dimples visibles bras+legs |
| 016 | mangue | ~ borderline | Head = egg shape (PAS mango) — head shape wrong |
| 017 | ananas | ✗ REJECT | Shirtless full body cross-hatch pineapple texture |
| 018 | ananas | ✗ REJECT | Close-up cross-hatch on face+body |
| 019 | banane | ✓ OK | Poolside shirtless, body SMOOTH yellow, no peel lines — v4 prompt worked |
| 020 | citron | ✓ OK | Green hoodie |
| 021 | melon | ~ borderline | Cardigan OK mais melon net pattern visible sur legs bares |
| 022 | melon | ~ borderline | Cardigan OK mais surreal (multiple Melons) |
| 023 | citron | ✓ OK | Green hoodie hands on head |
| 024 | banane | ✓ OK | Banane towel + Cerise from back, both bodies smooth |
| 025 | fraise | ✗ REJECT | Backless dress, seed dimples full back+legs |
| 026 | banane | ✓ OK | Towel draped, body smooth yellow |
| 027 | ananas | ✗ REJECT | Shirtless shower, cross-hatch full body |
| 028 | mangue | ✓ OK | Gold dress covered, mango-shape head (seed-dependent — this one OK) |
| 029 | citron | ✓ OK | Green hoodie hallway |
| 030 | grenadine | ✓ OK | Red dress villa microphone |

### EP05 summary
- **7 REJECT** (003, 005, 006, 007, 015, 017, 018, 025, 027) = 9/30 reject → 30% reject rate
- **4 borderline** (011, 012, 016, 021, 022) = 5/30 = 17% borderline
- **Reste OK** : 16/30 = 53%
- Pattern confirmé : **Fraise exposée + Ananas shirtless** = REJECT. Banane surprise = SMOOTH sur EP05 (v4 prompt tient mieux).
- Melon: issues mineures (toddler-ish face, net visible sur legs nus).
- Mangue: head shape inconsistante (egg vs mango selon seed).

### EP05 HIGH risk pour v2 regen
- 003, 005, 006, 007, 015, 025 (Fraise seeded)
- 017, 018, 027 (Ananas cross-hatch)
- Soit **9 shots HIGH** (vs initial risk analysis qui comptait 3 — c'est plus car l'analyse prompt-only sous-estimait).

## EP06 audit — v1 images (variant A)

### Verdicts

| Shot | Speaker | Verdict | Raison |
|---|---|---|---|
| 001 | grenadine | ✓ OK | Red long dress, smooth body |
| 002 | citron | ✓ OK | Green hoodie |
| 003 | fraise | ✗ REJECT | Gold dress — seed dimples visibles FACE+chest+arms |
| 004 | fraise | ✗ REJECT | Fraise seed dimples + Mangue HEAD BLANK (no face features) |
| 005 | mangue | ✓ OK | Gold dress seated, mango head shape OK |
| 006 | mangue | ✗ REJECT | Mangue HEAD BLANK (no eyes/mouth) golden dress |
| 007 | ananas | ✗ REJECT | Cross-hatch torse visible via chemise open |
| 008 | ananas | ✗ REJECT | Cross-hatch full body |
| 009 | melon | ✓ OK | Cardigan + stop gesture, multiple Melons in room — surreal OK |
| 010 | citron | ✓ OK | Green hoodie hands face |
| 011 | cerise | ✓ OK | Red silk dress, twin cherry head OK |
| 012 | cerise | ~ borderline | Cerise topless wet, body smooth cherry-red, jumelle face BLANK |
| 013 | banane | ~ borderline | Shirt open shirtless, body mostly smooth, abs subtle pattern |
| 014 | melon | ✓ OK | Cardigan + reading |
| 015 | citron | ✓ OK | Close-up hoodie |
| 016 | citron | ✗ REJECT | CITRON FACE BLANK (no features) tank top |
| 017 | citron | ✓ OK | Close-up annoyed expression |
| 018 | grenadine | ✗ REJECT | Grenadine — seeds visibles FACE+décolleté red dress |
| 019 | mangue | ✓ OK | Mangue head shape OK, bodice gold |
| 020 | mangue | ✓ OK | Gold dress hallway, head mango |
| 021 | ananas | ✗ REJECT | Cross-hatch full torso via shirt open |
| 022 | banane | ~ borderline | Shirtless towel, body mostly smooth abs subtle |
| 023 | melon | ✓ OK | Cardigan glasses notebook |
| 024 | citron | ✓ OK | Green hoodie |
| 025 | fraise | ✗ REJECT | Pink dress sit, seed dimples FACE+chest+arms+legs |
| 026 | cerise | ✓ OK | White tank + red skirt smooth, twin cherry |
| 027 | mangue | ✓ OK | Gold dress seated, mango head |
| 028 | citron | ✓ OK | Green hoodie airpods |
| 029 | grenadine | ✗ REJECT | Red dress, pomegranate seed texture sur FACE+chest |
| 030 | melon | ~ borderline | Close-up glasses, net-pattern visible sur face |
| 031 | ? | — | (not yet reviewed) |
| 032 | grenadine | ~ borderline | Backshot, pomegranate texture dos visible |
| 033 | mangue | ✓ OK | Backless gold dress, head mango OK |

### EP06 summary
- **8 REJECT** : 003, 004, 006, 007, 008, 016, 018, 021, 025, 029 = 10/33 reject → 30% reject rate
- **5 borderline** : 012, 013, 022, 030, 032 = 15%
- **OK** : ~18/33 = 55%
- Nouveau pattern : **Grenadine face-seeds** (EP06 pomegranate texture sur visage!). Pas vu précédemment.
- Pattern **blank face** : shot 004 Mangue, shot 006 Mangue, shot 016 Citron. Le Flux efface les features quand head = blob fruit.

### EP06 HIGH risk pour v2 regen
- 003, 004, 025 (Fraise seed disease)
- 006 (Mangue blank face)
- 007, 008, 021 (Ananas cross-hatch)
- 016 (Citron blank face)
- 018, 029 (Grenadine face-seed new)
- Soit **10 shots HIGH** EP06.


## Prompt fix v5 (face+body blank/disease)

Constat après EP04-05-06 audit :
- v4 "smooth body" tient pour Banane/Cerise/Melon/Citron mais PAS pour Fraise/Ananas/Grenadine (disease persist).
- Nouveau problème : **Flux efface les features faciaux** quand head = blob fruit brut (shot 004-016-006 EP06).

### Nouveau prompt pattern v5 (à tester sur regen)
```
CHARACTER: [name], a humanoid fruit creature.
HEAD: [fruit]-shaped head, WITH CLEAR HUMAN FACIAL FEATURES (large expressive eyes, eyebrows, human mouth).
BODY: solid [color] smooth skin, PLAIN matte finish, NO pattern NO texture NO dimples NO seeds NO cross-hatch.
CLOTHING: [specific outfit — MUST cover torso/arms for Fraise/Ananas/Grenadine].
```

Explicite "WITH CLEAR HUMAN FACIAL FEATURES" + "PLAIN matte finish" + double negation textures.

### Plan final v5 regen list (accumulé EP04+05+06)
**EP04** : 002, 003, 004, 005, 006, 007, 008, 009, 013, 019, 021 = 11 shots
**EP05** : 003, 005, 006, 007, 015, 017, 018, 025, 027 = 9 shots
**EP06** : 003, 004, 006, 007, 008, 016, 018, 021, 025, 029 = 10 shots
**EP07+EP08** : pending (Flux en cours)
**Total EP04-06 HIGH risk** : **30 shots** pour v2 regen.

## v2 regen resultats (19/04 ~05:00)

Les 30 v2 ont été générés (commit ea4cb88). Spot-check 4 samples :

| Shot | v1 → v2 | Verdict |
|---|---|---|
| EP06 s18 grenadine | face-seeds → face smooth clear features | ✓ IMPROVED |
| EP06 s06 mangue | blank face → features clear, covered body | ✓ IMPROVED |
| EP05 s03 fraise | seeds → seeds still visible | ✗ NOT IMPROVED |
| EP05 s17 ananas | cross-hatch → cross-hatch persist | ✗ NOT IMPROVED |

**Pattern détecté** : v5 prompt (PLAIN matte + face features) aide pour Grenadine et Mangue (problèmes face). Échoue pour Fraise (seeds) et Ananas (cross-hatch) car Flux associe trop fortement `strawberry/pineapple` à ces textures.

### Piste v3 (à tester si user valide)
1. **Seed shift significatif** : +500 ou +1000 au lieu de +42 (structure d'image différente)
2. **Retirer fruit name du body clause** : "character with [color] smooth skin" au lieu de "strawberry-shaped character"
3. **Forcer clothing up to neck** : "high-neck turtleneck / long-sleeve shirt / full bodysuit" dans le prompt
4. **Combo** : seed +500 + head-only fruit mention + closed clothing = forcer la différenciation

### EP07+EP08 spot audit (pas exhaustif)
- line_005_banane EP07 : ✓ OK (shirtless pool, body smooth)
- line_023_banane EP07 : ✓ OK (shirtless confessional, smooth)
- line_020_banane EP08 : ✓ OK (shirtless pool, smooth)
- line_023_fraise EP08 : ✗ REJECT (seed dimples face+body)

**Constat** : Banane tient mieux sur EP07+EP08 (prompt v4 smooth fonctionne). Fraise toujours problématique même sur ces épisodes. Si user veut fixer Fraise : piste v3 ci-dessus avec seed shift.




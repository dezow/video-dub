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

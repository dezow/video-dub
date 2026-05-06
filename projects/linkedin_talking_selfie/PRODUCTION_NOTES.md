# LinkedIn Talking Selfie — Notes de production

## Concept
Prendre un post LinkedIn (image selfie + texte) et créer une vidéo où la personne "dit" son propre texte. Viral car les gens reconnaissent le format LinkedIn et le côté "cette personne parle pour de vrai" est bluffant.

## Pipeline technique

```
Input: selfie.jpg + texte LinkedIn
  → [Optionnel] Ollama vision: analyser l'image pour enrichir le prompt LTX
  → Qwen3 TTS: générer la voix lisant le texte (ton professionnel)
  → LTX-2.3: animer le selfie avec audio conditioning
  → Output: vidéo de la personne "parlant"
```

## Règles pour l'image d'entrée (selfie)

- **Format** : portrait idéal (9:16 ou carré), recadrer en portrait si paysage
- **Visage** : face caméra ou 3/4, bouche visible et non obstruée
- **Cadrage** : le visage doit remplir le tiers supérieur de l'image minimum
- **Éclairage** : bien éclairé, pas de contre-jour fort
- **Résolution** : minimum 512px de large, idéal 720px+
- Si le selfie est en paysage : crop automatique centré sur le visage (utiliser détection faciale OpenCV)

## Règles pour le prompt LTX

- **TOUJOURS** : "Static camera, very slow subtle zoom in. No lateral movement."
- **TOUJOURS** : insister sur le lip-sync — "He SPEAKS CONTINUOUSLY — every syllable, jaw visibly moving, lips clearly articulating each word"
- **JAMAIS** : "preserve / stay unchanged / keep stable" sur les objets en scène — bouffe l'énergie du modèle, lip-sync mort, détails textuels gibberish (validé sur Anis v2 → v3, 17/04)
- **Initial action ~0-1s** : ancre la scène ("close the laptop", "turn head from profile to camera"). Sans ça, LTX peut dériver dès la 1ère seconde.
- **Détails textuels (écrans, livres, dashboards)** : TOUJOURS hallucinés en gibberish. Stratégie = motion qui les fait disparaître (close, lower, change angle), pas tentative de préservation.
- **Cut-mode dark-fade (rev 01/05/2026)** : LTX fade-out le 0.3s silence d'end-pad. Sur segments INTERNES, depad cette queue + n'extraire la lastframe qu'AVANT le fade (`t = duration - pad_end - 0.05`). Sinon : flicker noir + relay-frame contaminée.

## Règles pour le TTS

- **Ton professionnel** mais chaleureux — pas de robot, pas de journaliste TV
- **Le texte LinkedIn est souvent en "je"** — adapter l'instruct pour une voix à la première personne
- **Vitesse** : normale ou légèrement plus lente (0.95x) pour le sérieux
- **Pauses** : naturelles entre les phrases, pas de rush

## Règles de durée

- LinkedIn posts sont souvent longs (500+ mots) — couper en segments de 15-20s max
- Chaque segment = 1 vidéo LTX
- Concat les segments avec relay-frame technique
- Target TikTok : < 60s total, donc sélectionner les meilleurs passages du post

## Ce qui fonctionne (testé)

- Les selfies bien éclairés avec fond simple → excellent lip-sync LTX
- Les textes courts et percutants → meilleur engagement
- Le format "confession" (je + émotion) → viral

## Ce qui ne fonctionne PAS

- Selfies de groupe (LTX anime toutes les bouches)
- Selfies avec lunettes de soleil (bouche cachée)
- Textes trop longs en un seul segment (>20s → LTX dégrade)
- Mouvement de caméra latéral (hallucinations LTX en format vertical)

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
- **TOUJOURS** : "Person speaks directly to camera with natural facial expressions"
- **JAMAIS** : de mouvement de caméra latéral, de description de mouvement du corps
- **Le prompt LTX doit être SIMPLE** — c'est l'image qui porte tout le contexte visuel
- **Prompt par défaut** : "Person speaks directly to camera with natural facial expressions and subtle head movement. Professional setting. Static camera, very slow subtle zoom in. No lateral movement. Natural lighting."
- **Prompt enrichi** (si analyse vision) : ajouter le décor détecté, ex: "Person in a modern office with glass walls speaks to camera..."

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

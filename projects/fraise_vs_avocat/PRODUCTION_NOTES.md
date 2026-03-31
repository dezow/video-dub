# Fraise vs Avocat — Notes de production

## Concept
Télé-réalité dramatique entre fruits anthropomorphes 3D style Pixar. Format vertical TikTok. Dialogues courts et punchlines. Inspiré par @meowmeowaiart.

## Style visuel
- **3D Pixar-quality** : subsurface scattering sur la peau des fruits, textures hyper-détaillées
- **Éclairage** : mood lighting rose/violet style plateau TV de luxe
- **Expressions** : exagérées, cartoon, yeux énormes
- **Décor** : plateau de télé-réalité luxueux (canapés blancs, néon, champagne)

## Personnages

### Fraise
- **Apparence** : fraise géante, yeux cartoon énormes et en colère, longs cils, robe rose à paillettes, boucles d'oreilles or
- **Voix** : jeune femme 20 ans, aiguë, dramatique, au bord des larmes mais furieuse, accent exagéré
- **Seed image** : 555
- **Seed voix** : 200
- **Position** : toujours seule dans le cadre quand elle parle (close-up face caméra)

### Avocat
- **Apparence** : avocat en blouson de cuir et chaîne en or, lunettes aviateur sur la tête, sourire en coin
- **Voix** : homme fin 20aine, voix grave charmeuse et manipulatrice, calme, lent, condescendant
- **Seed image** : 556
- **Seed voix** : 300
- **Position** : toujours seul dans le cadre quand il parle

## Règles LTX

- **1 personnage par segment vidéo** (JAMAIS les deux ensemble pour LTX)
- **Prompt LTX fixe** : "Character speaks directly to camera with animated facial expressions and mouth movement. Static camera, very slow subtle zoom in. No lateral movement. Expressive 3D animation. Soft studio lighting."
- **JAMAIS de mouvement latéral** (hallucinations en vertical)
- **Image = close-up face caméra** du personnage qui parle
- Quand le speaker change → nouvelle image Flux 2 du nouveau speaker
- Quand même speaker continue → relay-frame (dernière frame précédente)

## Résolution

- **Format** : 720×1280 (9:16 vertical TikTok)
- **Pour le split-screen futur** : chaque zone fait 720×640 (moitié verticale), générer uniquement la zone du speaker actif

## Leçons apprises (overnight tests)

1. ❌ 2 personnages sur la même image = LTX anime les deux bouches → confusion
2. ❌ 1 image pour 12 segments = monotone
3. ❌ Mouvement caméra latéral = hallucinations latérales
4. ✅ 1 personnage seul en close-up = LTX anime correctement
5. ✅ Relay-frame pour continuité visuelle quand même speaker continue
6. ✅ Répliques courtes (2-4s) = meilleur résultat que monologues (>8s)

## Épisodes

| Épisode | Lignes | Durée | Status |
|---------|--------|-------|--------|
| s01e01 "La Trahison de la Banane" | 12 | ~31s | Généré (old format, à refaire) |
| s01e02 "Le Retour de la Mangue" | 23 | ~56s | Généré (old format, à refaire) |

## Saisons futures

- Introduire la Mangue (personnage tier, voix charmeuse/exotique)
- Introduire le Citron (le meilleur ami de la Fraise, sarcastique)
- Arc narratif : réconciliation → nouvelle trahison → tribunal des fruits

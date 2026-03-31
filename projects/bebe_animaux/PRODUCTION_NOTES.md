# Bébés Animaux (Pawfect Drama) — Notes de production

## Concept
Bébés animaux ultra-mignons en 3D kawaii qui vivent des dramas amoureux façon télé-réalité enfantine. 4 personnages, triangle amoureux + jalousie. Format vertical TikTok.

## Style visuel
- **3D kawaii** : clay-like matte texture, formes arrondies, pas d'arêtes vives
- **Yeux** : énormes, sparkly, anime-style
- **Couleurs** : pastels doux (rose, bleu, vert menthe, lavande)
- **Décor** : playground coloré, toboggan, balançoire, arbres pastels
- **Éclairage** : doux et chaud, golden hour, shallow depth of field

## Personnages

### Kiwi le koala (centre)
- **Apparence** : bébé koala minuscule, grands yeux timides, feuille en forme de cœur
- **Personnalité** : timide, romantique, bégaie légèrement, murmure
- **Voix** : garçon ~8 ans, très doux, voix tremblante, chuchotement amoureux
- **Seed voix** : 400, temp=0.95
- **Arc** : amoureux secret de Luna, toujours ignoré

### Pepper le panda roux (bas gauche, posture grincheuse)
- **Apparence** : panda roux pelucheux, air bougon, petite écharpe
- **Personnalité** : jaloux, possessif, colérique mais attachant
- **Voix** : garçon ~10 ans, voix grave pour son âge, bursts de colère
- **Seed voix** : 401, temp=1.1
- **Arc** : ex de Luna, refuse de tourner la page

### Luna la lapine (haut, pose glamour)
- **Apparence** : lapine glamour, yeux sparkly, petite tiare, fourrure blanche
- **Personnalité** : manipulatrice, mignonne, fausse innocence, centre d'attention
- **Voix** : fille ~9 ans, voix mielleuse et chantante, rires
- **Seed voix** : 402, temp=1.0
- **Arc** : la star que tout le monde aime, joue avec les sentiments

### Mango le renard (droite, cool)
- **Apparence** : renard bébé mystérieux, yeux mi-clos, blouson cuir miniature
- **Personnalité** : cool, nonchalant, charme sans effort
- **Voix** : garçon ~10 ans, laid-back, pauses, légèrement ennuyé
- **Seed voix** : 403, temp=0.95
- **Arc** : le nouveau, tout le monde veut être son ami

## Règles LTX

- **MAX 2 personnages visibles** sur l'image LTX (les autres en arrière-plan flou ou absents)
- **Le speaker est DOMINANT** : plus grand, centré, bouche visible
- **Prompt LTX fixe** : "Character speaks directly to camera with animated facial expressions and mouth movement. Static camera, very slow subtle zoom in. No lateral movement. Cute kawaii 3D animation. Soft pastel lighting."
- **1 image par changement de speaker** (close-up du speaker actif)
- **Relay-frame** quand même speaker continue

## Résolution

- **Format** : 720×1280 (9:16 vertical)
- Chaque image speaker : 720×1280, personnage en close-up face caméra

## Leçons apprises

1. ❌ 4 personnages visibles = toutes les bouches bougent
2. ❌ Image partagée pour tous les segments = LTX ne sait pas qui parle
3. ✅ Close-up d'un seul personnage = lip-sync correct
4. ✅ Voix d'enfants avec Qwen3 = résultat convaincant et distinct par personnage

## Épisodes

| Épisode | Lignes | Durée | Status |
|---------|--------|-------|--------|
| s01e01 "Le Nouveau" | 14 | ~40s | Généré (old format, à refaire) |
| s01e02 "Le Triangle Amoureux" | 26 | ~70s | Généré (old format, à refaire) |

## Saisons futures

- Épisode plage (tous au bord de l'eau, nouveau décor)
- Pepper et Kiwi deviennent amis (alliance anti-Mango)
- Luna réalise qu'elle préfère Kiwi (mais trop tard ?)
- Mango s'en va → cliffhanger → Luna le poursuit

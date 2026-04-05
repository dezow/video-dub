# Guide de Production — Chaîne Micro-Learning YouTube

## PRINCIPE FONDAMENTAL

> **L'objectif #1 est la RÉTENTION du public et sa FIDÉLISATION.**
> La thématique (santé mentale, brain hacks) est secondaire — c'est le véhicule, pas la destination.
> Chaque décision (titre, hook, structure, durée, CTA) doit être évaluée à travers ce prisme :
> "Est-ce que ça donne envie de revenir ?"

### Ce que ça implique concrètement :
- **Le hook des 5 premières secondes est sacré** — si le viewer part là, rien d'autre ne compte
- **Chaque vidéo doit créer un "cliffhanger émotionnel"** qui donne envie de voir la suivante
- **La fin de vidéo = le début de la prochaine** — toujours teaser le contenu à venir
- **Régularité > qualité** — mieux vaut 2 vidéos "bonnes" par semaine que 1 "parfaite" tous les 15 jours
- **Construire une relation** — le ton est celui d'un ami qui partage des découvertes, pas d'un prof qui fait cours
- **Patterns récurrents** — le viewer doit reconnaître le format en < 2 secondes (identité visuelle constante)
- **Boucle de validation** — surveiller les métriques de rétention (pas juste les vues) et itérer rapidement

### Métriques de rétention (par ordre de priorité)
1. **Taux de complétion** (% qui regarde jusqu'au bout) — LA métrique reine
2. **Returning viewers** (% qui reviennent sur une autre vidéo) — fidélisation
3. **Watch time moyen** — ce que l'algorithme YouTube optimise
4. **CTR thumbnail** — la porte d'entrée
5. Vues totales et abonnés viennent EN CONSÉQUENCE, pas comme objectif direct

---

## Inspiration : "Chaque jour compte"

**URL** : https://www.youtube.com/@Chaquejourcompte-t7q7s
**Stats** : ~5 000 abonnés, 19 vidéos, 200K+ vues totales (créée nov 2025)
**Hits** : 75K vues ("3 choses chaque matin"), 59K ("bonheur instantanément"), 39K ("habitudes matinales")

---

## 1. IDENTITÉ VISUELLE

### Positionnement
**Micro-learning santé mentale / bien-être / "life-hacks cérébraux"**
On n'est PAS sur du dev perso générique ("deviens riche", "grind"). On est sur :
- Comment ton cerveau fonctionne (et comment le hacker)
- Santé mentale au quotidien (anxiété, rumination, sommeil, émotions)
- Psychologie vulgarisée avec des conseils actionnables
- Bien-être mental présenté de manière légère et accessible

### Style d'illustration
- **Bonhommes bâtons en situation** — style "dessin à main levée" / "tablette graphique"
- **Infographies type banque d'image** — schémas simples, cerveau, flèches, icônes
- L'ensemble fait "dessiné sur iPad" — pas parfait, pas clinique, authentique
- Minimaliste : on ne voit JAMAIS le créateur (chaîne faceless)

### Palette de couleurs (strictement 3-4 couleurs)
| Couleur | Usage | Hex approx |
|---------|-------|------------|
| Noir | Traits, texte principal | #1a1a1a |
| Rouge | Négatif (erreurs, "AVANT", problèmes) | #ef4444 |
| Vert | Positif (solutions, "APRÈS", réussite) | #22c55e |
| Jaune | Highlight (mot-clé, titre important) | #f59e0b |
| Fond | Beige papier / blanc cassé | #f5f0e8 |

### Typographie
- Sans-serif bold pour les textes dans les illustrations
- Mots-clés surlignés en jaune
- Texte FAIT PARTIE de l'illustration (pas un overlay séparé)

---

## 2. FORMAT DES VIDÉOS

| Paramètre | Valeur |
|-----------|--------|
| Durée cible | **3-6 minutes** (sweet spot) |
| Résolution | 1920x1080 (horizontal) |
| FPS | 30 |
| Format | Long-form (PAS de Shorts) |
| Sous-titres | Hardcoded en français |
| Musique | Lo-fi ambient très subtile (5-10% volume) |
| Voix | TTS naturelle, homme ~25 ans, tutoiement |

### Structure type d'une vidéo
```
[0:00-0:20]  HOOK — question/constat émotionnel qui parle au viewer
[0:20-0:40]  PROBLÈME — "et pourtant, tu fais cette erreur..."
[0:40-4:30]  CONTENU — 3 à 10 points avec illustrations
[4:30-5:00]  RÉCAP — résumé en 1 phrase
[5:00-5:30]  CTA — "dis-moi en commentaire" + "abonne-toi"
```

---

## 3. FORMULES DE TITRES (éprouvées, à réutiliser)

### Formule 1 : Liste numérotée + promesse
```
N [habitudes/astuces/pratiques] qui [vont/font] [transformer/changer/améliorer] [ta vie/ton quotidien]
```
Exemples :
- "10 habitudes simples qui vont changer ta vie en 2026"
- "3 pratiques qui activent le bonheur instantanément"
- "5 habitudes matinales pour être plus productif"
- "7 astuces que les gens disciplinés utilisent chaque jour"

### Formule 2 : Condition relatable → promesse
```
Si tu [es/veux/fais X]... [impératif/solution]
```
Exemples :
- "Si tu veux réussir en 2026, fais ces 3 choses chaque matin"
- "Si tu es ambitieux mais paresseux, regarde cette vidéo"
- "Si tu procrastines tout le temps, voici pourquoi"

### Formule 3 : Méthode exotique/secrète
```
La méthode [japonaise/chinoise/scientifique] qui [transforme X en Y]
```
Exemples :
- "La méthode chinoise qui transforme la paresse en productivité"
- "La technique japonaise pour ne plus jamais procrastiner"
- "La règle des 2 minutes qui a changé ma vie"

### Formule 4 : Révélation/secret
```
Ce que [tu ne savais pas / personne ne te dit] sur [sujet]
```
Exemples :
- "Ce qu'aucun prof ne t'a jamais dit pour réussir plus vite"
- "Ce que 99% des gens ignorent sur la motivation"
- "Le secret que les gens heureux ne partagent jamais"

### Formule 5 : Erreur que tu fais
```
Tu [fais probablement cette erreur / as ce problème] [tous les jours]
```
Exemples :
- "Tu fais probablement cette erreur tous les jours"
- "Arrête de faire ça le matin (ça ruine ta journée)"
- "Pourquoi tu es toujours fatigué (la vraie raison)"

### Règles des titres
- **Tutoiement SYSTÉMATIQUE** (jamais "vous" sauf exception)
- **Listes numérotées** = meilleure performance (3, 5, 7, 10)
- **Ancrage temporel** ("en 2026") pour la fraîcheur
- **Parenthèses intrigantes** : "(la science le prouve)", "(petit à petit)", "(ça marche vraiment)"
- **PAS d'emoji** dans les titres
- **< 60 caractères** idéalement pour le mobile

---

## 4. THUMBNAILS

### Layout principal : AVANT / APRÈS (le plus performant)
```
┌────────────────────────────────────┐
│  AVANT          │    APRÈS         │
│  (rouge)        │    (vert)        │
│                 │                  │
│  😫 stick-fig   │  😊 stick-fig    │
│  stressé        │  productif       │
│                 │                  │
│  "CHAOS"        │  "CONTRÔLE"      │
└────────────────────────────────────┘
```

### Layout alternatif : Contraste binaire
```
┌────────────────────────────────────┐
│   ✗ 2 HEURES    │  ✓ 30 MIN       │
│   (rouge)        │  (vert)         │
│                  │                 │
│  stick-fig       │  stick-fig      │
│  épuisé          │  efficace       │
└────────────────────────────────────┘
```

### Layout alternatif : Personnage central + texte
```
┌────────────────────────────────────┐
│                                    │
│   [MOT-CLÉ surligné jaune]        │
│                                    │
│        😊 stick-figure             │
│        avec élément visuel         │
│                                    │
└────────────────────────────────────┘
```

### Éléments visuels récurrents
- Cerveau (sur panneaux, au-dessus des têtes)
- Checkmarks verts ✓ / Croix rouges ✗
- Nuages d'orage (négatif) vs soleil (positif)
- Téléphone barré (pas de scrolling)
- Réveil, bureau, lit, livres (props productivité)

### Règles thumbnails
- **3 couleurs max** par thumbnail
- **Fond beige/papier** toujours
- **AUCUNE photo**, 100% illustré
- **Texte lisible en petit** (mobile-first)
- **VÉRIFIER L'ORTHOGRAPHE** (l'inspiration fait des fautes : "AMERLOIER", "CONCENRATION")

---

## 5. DESCRIPTIONS (template copier-coller)

```
[HOOK ÉMOTIONNEL — 3-4 lignes courtes, poétiques]

Tu veux changer.
Tu sais que tu peux faire mieux.
Mais quelque chose te bloque.

Dans cette vidéo, on va voir ensemble [SUJET] :

✅ [Point 1]
✅ [Point 2]
✅ [Point 3]
...

🧠 [Explication scientifique / psychologique courte]

💬 Dis-moi en commentaire : quel [point/habitude/conseil] tu vas appliquer dès aujourd'hui ?

🔔 Abonne-toi pour plus de contenus sur le développement personnel et la productivité !

---

[MOTS-CLÉS en texte brut, séparés par des virgules]
développement personnel, productivité, habitudes, motivation, ...

#developpementpersonnel #productivite #motivation #discipline #mindset #bonheur #habitudes #croissancepersonnelle #reussite #microlearning
```

---

## 6. THÉMATIQUES À COUVRIR (par priorité)

### Notre angle : SANTÉ MENTALE + BRAIN HACKS
Contrairement à "Chaque jour compte" qui fait du dev perso générique (productivité, routine), notre chaîne se positionne sur **la psychologie vulgarisée et le "life-hack cérébral"**. On explique COMMENT le cerveau fonctionne et on donne des outils concrets pour le hacker.

### Tier 1 — Viralité prouvée + notre angle santé mentale
1. **Brain hacks quotidiens** — "3 façons de hacker ton cerveau pour être moins stressé"
2. **Anxiété / rumination** — "pourquoi tu penses trop (et comment arrêter)"
3. **Bonheur / bien-être mental** — "pratiques qui activent le bonheur instantanément"
4. **Routines matinales (angle mental)** — "ce qui se passe dans ton cerveau quand tu te lèves à 6h"

### Tier 2 — Fort potentiel
5. **Sommeil et cerveau** — "ce qui arrive à ton cerveau quand tu dors mal"
6. **Confiance en soi / syndrome imposteur** — "pourquoi ton cerveau te dit que tu es nul"
7. **Gestion des émotions** — "la technique pour calmer une crise d'anxiété en 2 minutes"
8. **Force mentale / résilience** — "devenir mentalement plus fort (petit à petit)"
9. **Dopamine / motivation** — "pourquoi t'as plus envie de rien (et comment relancer ta dopamine)"

### Tier 3 — Différenciation (sujets de niche à fort engagement)
10. **Neurosciences vulgarisées** — "pourquoi ton cerveau te sabote (et comment l'en empêcher)"
11. **Psychologie sociale** — "pourquoi les gens gentils finissent seuls"
12. **Relations / attachement** — "les 4 styles d'attachement (lequel es-tu ?)"
13. **Habitudes toxiques invisibles** — "5 choses que tu fais tous les jours qui détruisent ta santé mentale"
14. **Introversion / hypersensibilité** — "si tu te sens différent des autres, regarde cette vidéo"

### Thématiques inspirées de "Chaque jour compte" (à garder aussi)
15. **Productivité / anti-procrastination** — toujours performant
16. **Méthodes d'étude** — audience étudiante large
17. **Habitudes quotidiennes** — format liste numérotée = viralité

---

## 7. CALENDRIER DE LANCEMENT (4 premières semaines)

### Semaine 1 — Les fondations
| Jour | Vidéo | Titre | Durée |
|------|-------|-------|-------|
| Lun | V01 | "5 habitudes matinales qui vont changer ta vie en 2026" | 4-5 min |
| Jeu | V02 | "Si tu procrastines tout le temps, voici la vraie raison" | 3-4 min |

### Semaine 2 — Momentum
| Jour | Vidéo | Titre | Durée |
|------|-------|-------|-------|
| Lun | V03 | "La règle des 2 minutes qui a changé ma productivité" | 3-4 min |
| Jeu | V04 | "7 choses que les gens disciplinés font différemment" | 5-6 min |

### Semaine 3 — Diversification
| Jour | Vidéo | Titre | Durée |
|------|-------|-------|-------|
| Lun | V05 | "Comment devenir mentalement plus fort (petit à petit)" | 4-5 min |
| Jeu | V06 | "Ce que 99% des étudiants font mal en révisant" | 3-4 min |

### Semaine 4 — Optimisation
| Jour | Vidéo | Titre | Durée |
|------|-------|-------|-------|
| Lun | V07 | "3 pratiques qui activent le bonheur (la science le prouve)" | 4-5 min |
| Jeu | V08 | "Arrête de faire ça le matin (ça ruine ta journée)" | 3-4 min |

---

## 8. PIPELINE TECHNIQUE

### Étape 1 : Script
- Rédiger le script complet avec timecodes
- Format JSON structuré (scenes + lines comme bebe_animaux)
- Hook → Problème → Points numérotés → Récap → CTA

### Étape 2 : Storyboard
- 1 illustration stick-figure par point clé
- Générer via Flux 2 avec prompt style "hand-drawn stick figure on beige paper"
- OU dessiner manuellement (iPad / tablette)

### Étape 3 : Voix
- TTS Qwen3 (voix française naturelle, tutoiement)
- Alternative : voix humaine enregistrée pour plus d'authenticité
- Durée TTS = durée vidéo cible

### Étape 4 : Animation
- Assembler images + audio avec transitions (fade, slide-in)
- Effet "dessin qui apparaît" (whiteboard reveal) si possible
- Musique lo-fi subtile en fond

### Étape 5 : Thumbnail
- Générer avec le template AVANT/APRÈS
- 1280x720, 3 couleurs max
- Texte bold lisible en mobile

### Étape 6 : Export + Upload
- 1080p 30fps MP4
- Sous-titres FR hardcoded
- Description template + tags + hashtags
- Programmer publication (lundi et jeudi, 18h)

---

## 9. MÉTRIQUES DE SUCCÈS

| Métrique | Cible M1 | Cible M3 | Cible M6 |
|----------|----------|----------|----------|
| Vidéos publiées | 8 | 24 | 48 |
| Abonnés | 200 | 2 000 | 10 000 |
| Vues/vidéo (médiane) | 500 | 2 000 | 10 000 |
| Taux de complétion | > 40% | > 50% | > 55% |
| CTR thumbnail | > 4% | > 6% | > 8% |

### KPIs à surveiller
- **CTR thumbnail** (YouTube Studio) — si < 4%, changer le style
- **Rétention moyenne** — si < 40%, raccourcir les vidéos ou améliorer le hook
- **Ratio likes/vues** — cible > 4% (signe d'engagement fort)
- **Commentaires** — chaque vidéo devrait générer 5+ commentaires

---

## 10. CE QUI DIFFÉRENCIE NOTRE CHAÎNE (avantage compétitif)

### Points de différenciation vs "Chaque jour compte"
1. **Qualité visuelle supérieure** — utiliser Flux 2 pour des stick-figures plus propres et cohérents
2. **Zéro faute d'orthographe** — rigueur sur les thumbnails et textes
3. **Voix TTS de haute qualité** — Qwen3 clone pour une voix naturelle et engageante
4. **Fréquence 2x/semaine** dès le départ (vs 1x pour l'inspiration)
5. **Sous-titres intégrés** — accessibilité + rétention pour le mobile sans son
6. **Pipeline automatisé** — production rapide grâce à notre infrastructure existante (ComfyUI + TTS + FFmpeg)

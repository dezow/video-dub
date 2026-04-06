# Audit visuel V02 Dopamine — 06/04/2026

Analyse par Claude Opus 4.6 (vision multimodale) de toutes les images Flux A/B/C.
Chaque image lue visuellement et comparée au texte narrateur + prompt Flux.

## Tableau synthétique

| Shot | Section | A narr | A prompt | B narr | B prompt | C narr | C prompt | Selected | Issues clés |
|------|---------|--------|----------|--------|----------|--------|----------|----------|-------------|
| 01 | hook | 8 | 8 | 7 | 8 | 7 | 8 | D→A? | Tous corrects, B/C bonne qualité |
| 02 | hook | 7 | 8 | 8 | 8 | 7 | 7 | A | A le plus clair |
| 03 | hook | 7 | 7 | 7 | 7 | 8 | 7 | D→C? | Hobbies grisés bien rendus |
| 04 | hook | 8 | 8 | 7 | 7 | 7 | 7 | C | Brain OFF bien compris |
| 05 | explication | 7 | 7 | 7 | 7 | 7 | 7 | C | Concept abstrait, difficile |
| 06 | explication | 8 | 8 | 7 | 7 | 7 | 7 | D→A? | 2 chemins bien rendus |
| 07 | explication | 8 | 8 | 7 | 7 | 7 | 7 | A | Comparaison phone vs montagne OK |
| 08 | explication | 7 | 7 | 7 | 7 | 6 | 6 | C | Jauge/gauge concept flou, couleur rouge dans A |
| 09 | explication | 6 | 5 | 7 | 6 | 7 | 5 | C | "Collé au sol" jamais rendu — figure toujours mobile |
| 10 | technique1 | 7 | 7 | 9 | 9 | 8 | 8 | A(z1.55) | B objectivement meilleur, A choisi avec zoom |
| 11 | technique1 | 8 | 8 | 7 | 6 | 7 | 6 | B(z1.1) | A=meilleur (box+cadenas), B simplifié |
| 12 | technique1 | 8 | 7 | 8 | 8 | 7 | 7 | B(z1.1) | Transition ennui→idée bien rendue |
| 13 | technique2 | 9 | 9 | 8 | 8 | 7 | 7 | A(z1.6) | Excellent : chiffre 2 + trophée, net |
| 14 | technique2 | 8 | 8 | 8 | 8 | 5 | 5 | A(z?) | C a du texte halluciné EN |
| 15 | technique2 | 9 | 9 | 7 | 7 | 7 | 7 | D→A? | Boule de neige = meilleur concept du batch |
| 16 | technique3 | 8 | 8 | 7 | 7 | 8 | 8 | D→A/C? | Chiffre 3 + timer, tous corrects |
| 17 | technique3 | 5 | 5 | 7 | 7 | 8 | 7 | C(z1.7) | C a "2 min" (texte utile ici) |
| 18 | technique3 | 8 | 7 | 6 | 6 | - | - | A(z1.95) | A seul forte, B manque le bureau |
| 19 | technique4 | 7 | 9 | 5 | 5 | - | - | A rej | Chiffre "4" = texte indésirable pour user |
| 20 | technique4 | 5 | 5 | 7 | 6 | 7 | 7 | B pass | B_v2 excellent mais cadrage C, tonal inconsistent |
| 21 | technique4 | 7 | 7 | 9 | 9 | 8 | 5 | ALL rej | B latest = gem cachée (no text, pro quality) |
| 22 | recap | 5 | 5 | 3-6 | 3-6 | 5 | 5 | ALL rej | 3 items au lieu de 4, texte halluciné |
| 23 | cta | 8 | 9 | 8 | 7 | - | - | A(z1.8) | Propre, confiant, pas de texte |
| 24 | cta | 8 | 8 | 7 | 6 | - | - | A | CTA simple, bell icon OK |

## Shots problématiques (nécessitent action)

### Shot 9 — "Collé au sol" jamais rendu
Le concept "pieds collés au sol, frustré" n'est rendu par aucune variante. Les figures sont toujours en mouvement.
**Recommandation** : Remplacer par une métaphore plus visuelle — "une personne debout sur un bloc de béton avec des chaînes aux pieds, expression frustrée, regardant un horizon qu'elle ne peut pas atteindre"

### Shot 19 — Qualité de dessin insuffisante
Les variantes B/C ont une composition confuse (chiffre 4 fusionné avec le yin-yang). Le chiffre "4" est ACCEPTABLE (les nombres sont autorisés), seuls les MOTS/LABELS sont interdits.
**Recommandation** : Garder le chiffre 4 dans un cercle, mais séparer clairement du yin-yang. Améliorer la qualité du dessin (cross-hatching, figures détaillées dans le yin-yang)

### Shot 20 — Style inconsistant entre panneaux
Les 4 blocs alternés sont bien compris, mais le premier panneau est souvent trop sombre/photographique.
**Recommandation** : Ajouter "consistent ink weight across all four panels, same line thickness" au prompt

### Shot 21 — Gem cachée en B latest
`shot_21_flux_B.png` (latest) est possiblement la meilleure image du batch : cerveau détaillé, figure poussant un rocher → sommet, pathway lumineux, PAS de texte. Mais rejetée car les versions précédentes avaient du texte ("PHYSICAL EFFORT", "SATISFACTION").
**Recommandation** : Demander à l'utilisateur de revoir `shot_21_flux_B.png` — potentiellement production-ready.

### Shot 22 — Checklist impossible sans texte
Le concept "4 items cochés" produit systématiquement soit du texte, soit seulement 3 items.
**Recommandation** : Abandonner le concept checklist. Remplacer par "4 icônes en quadrants (sablier, trophée, chrono, balance) séparés par des lignes en croix, chacun avec une coche"

## Leçons tirées

### Ce qui fonctionne bien dans les prompts
1. **Concepts simples et concrets** — "chiffre dans un cercle + icône" (shots 10, 13, 16) = 8-9/10 systématiquement
2. **Métaphores visuelles fortes** — boule de neige (shot 15), deux chemins divergents (shot 6) = 9/10
3. **Une seule figure avec une émotion claire** — personne confiante (shot 23), personne fatiguée (shot 1) = 8/10
4. **Le cadrage A** produit les images les plus cohérentes car le prompt est le plus mature
5. **Le zoom viewer** compense efficacement les éléments parasites dans le cadrage large

### Ce qui échoue systématiquement
1. **Texte/labels dans les prompts** → hallucinations anglaises même avec "no text or labels" (9+ images)
2. **Concepts abstraits** ("stuck/glued", "alternance effort-récompense") → Flux invente ou simplifie
3. **Scènes à plusieurs panneaux** → incohérence de style entre panneaux (shot 20)
4. **Checklists/listes** → toujours 3 items au lieu de 4, ou texte halluciné
5. **"Stick figure"** dans le prompt → résultat imprévisible (parfois bâton, parfois réaliste)
6. **Couleurs parasites** — rouge (shot 8A), or/jaune (shot 21C_v2) alors que le style est encre noire

### Recommandations pour les prochains prompts
1. **Bannir tout MOT/LABEL dans la description du dessin** — "REWARD", "WORK", "SATISFACTION" = interdit. Mais les CHIFFRES (1, 2, 3, 4) sont ACCEPTÉS et même encouragés pour marquer les techniques
2. **Dire "detailed professional ink illustration of a person" au lieu de "stick figure"** — contrôle mieux le niveau de détail
3. **Pour les scènes multi-éléments** : "consistent ink weight and line thickness across all elements" 
4. **Toujours inclure "pure black ink only, no color, no words, no labels, no letters"** — les chiffres sont OK, mais pas les mots
5. **Préférer les métaphores physiques** aux concepts abstraits (rocher → sommet plutôt que effort → récompense)
6. **Limiter à 2-3 éléments visuels par image** — au-delà, Flux perd en cohérence
7. **Pour B (close-up)** : le style enrichi "architect's sketch, cross-hatching" fonctionne bien sur les shots récents (21 latest)
8. **Pour les récaps** : 4 quadrants avec icônes plutôt que checklist

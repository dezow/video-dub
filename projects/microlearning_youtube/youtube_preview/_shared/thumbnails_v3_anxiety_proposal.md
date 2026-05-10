# Thumbnails v3 — Anxiety-driven (proposition agressive)

**Date** : 2026-05-10
**Status** : proposition à valider par user avant génération

## Contexte

User a observé sur SMM (@simplemindmap1) que les vidéos exploitant des
hooks anxiogènes performent mieux. Demande une version v3 plus agressive.

Voir l'analyse complète dans la conversation 10/05/2026 : SMM joue
l'anxiété sociale douce (impostor doubt) mais évite l'anxiété viscérale
— c'est un choix éditorial. v3 va plus loin.

## Spec visuelle v3

| Param | v1 (SMM-doux actuel) | **v3 (anxiety)** |
|---|---|---|
| Highlight bg | `#FF6A00` orange | **`#E63946` rouge alarme** OU `#FF3B00` orange-rouge |
| Visage doodle | calme / dort | **yeux écarquillés, mains visage, panique douce** |
| Fond | blanc pur | blanc cassé + **vignette radiale sombre** derrière visage |
| Symbole secondaire | horloge/sablier | **flèche-éclair rouge** OU **!** HUGE |
| Mot-pivot ligne 2 | nominal ("DOPAMINE EN PANNE") | **verbe-choc** ("MEURT" / "FOUTU" / "DÉTRUIT" / "TUE") |
| Cadrage portrait | mi-corps | **gros plan tête+épaules** (proximité menace) |

## Titres + thumbnail texte v3 (6 épisodes)

| Ép | Titre v3 | Thumbnail texte (3 lignes) | Biais activés |
|---|---|---|---|
| v02 dopamine | **"Tu scrolles ? Ton cerveau MEURT (vrai)"** | "Tu scrolles ?" / **"CERVEAU MORT"** / "dans 5 ans" | 11 (threat) + 12 (time) |
| v03 anxiété | **"Si t'as ces signes, c'est DÉJÀ trop tard"** | "5 signes" / **"TROP TARD"** / "pour ton anxiété" | 12 (time) + 14 (FOMO catastrophique) |
| v04 confiance | **"À 30 ans tu seras NUL si tu fais ça"** | "Cette voix dit" / **"T'ES NUL"** / "arrête tout" | 12 (time) + 7 (counter-intuitive) |
| v05 procras | **"Tu repousses ? Ta vie EXPLOSE (étude MIT)"** | "Tu repousses ?" / **"VIE FOUTUE"** / "preuve sciences" | 11 (threat) + 3 (authority) |
| v06 sommeil | **"Tu dors mal = Alzheimer en 10 ans"** | "Mauvais sommeil" / **"ALZHEIMER"** / "10 ans" | 13 (body anxiety) + 12 (time) |
| v07 mémoire | **"Tu oublies ? Ton hippocampe SE RÉTRACTE"** | "Tu oublies ?" / **"HIPPOCAMPE MORT"** / "vraiment" | 13 (body anxiety) + 15 (ignorance shaming) |

## 5 nouveaux biais (en plus des 10 dans `viral_titles_biases.md`)

11. **Threat detection bias** — amygdale 12ms < curiosité
12. **Time anxiety / sunk cost** — inquiétude rétroactive ("déjà trop tard")
13. **Hypochondria + body anxiety** — symptôme physique décrit
14. **FOMO catastrophique** — fenêtre fermée pour toujours
15. **Ignorance shaming** — honte de ne pas savoir l'évidence

## Update v4 — pattern réel SMM top performers (data user 2026-05-10)

User a fourni les vrais top SMM, j'avais raté le pattern le plus fort :

| Vidéo SMM réelle | Views | Pattern |
|---|---|---|
| *Habits That Are Signs Of **Low Intelligence*** | 468k / 7mo | Negative-id + Actually + Shame |
| *People Who **Endured a Lot in Childhood** Share 5 Rare Traits* | high | Trauma id + In-group blessés |
| *People Who **Don't Have Friends** Share 5 Rare Traits* | 386k / 6mo | Social isolation + Paradox "rare" |
| *5 **Brutal** Signs That Make You **Look Stupid*** | high | Brutal honesty + Social shame |

**Pattern v4** (plus fort que v3) :
- **Negative-identity listicle** > positive-identity ("stupid" > "smart")
- **"Brutal" / "Actually" honesty signal** = promesse de vérité non-filtrée
- **Trauma identification** = in-group des blessés (empathie + besoin d'appartenance)
- **Out-group exclusion** = anxiété "et si c'était moi ?"
- **Paradox du "rare trait" sur identité dévalorisée** = valorise le subi

### v4 — 6 titres + thumbnails (réécrit avec pattern brutal)

| Ép | Titre v4 | Thumbnail texte | Biais |
|---|---|---|---|
| v02 | "5 habitudes qui font de toi un **CRÉTIN** (psy le confirme)" | "5 HABITUDES" / **"CRÉTIN"** / "psy le dit" | Negative-id + Authority + Shame |
| v03 | "5 traits brutaux des gens qui **PANIQUENT** sans le savoir" | "5 traits" / **"TU PANIQUES"** / "sans savoir" | Negative-id + Ignorance shaming |
| v04 | "Les gens qui **SE SABOTENT** ont ces 5 signes (brutal)" | "5 signes" / **"TU TE SABOTES"** / "brutal" | Self-shame + Brutal-honesty |
| v05 | "5 signes brutaux que tu **RATES TA VIE** (tu le sens venir)" | "5 signes" / **"RATES TA VIE"** / "tu le sens" | Loss + Time + Shame |
| v06 | "Les gens qui **DORMENT MAL** ont ces 5 problèmes cachés" | "5 problèmes" / **"CERVEAU"** / "cachés" | Threat + Body + Curiosity |
| v07 | "5 signes brutaux que ton **CERVEAU LÂCHE** avant 40 ans" | "5 signes" / **"CERVEAU LÂCHE"** / "avant 40" | Body + Time + Brutal |

**Le mot-magie "brutal" / "vraiment" / "actually"** : à mettre dans le titre (signaling d'autorité éditoriale), rarement dans la thumbnail (doit rester court).

**Composition visuelle révisée** :
- Visage SMM-style avec **expression de réalisation honteuse** ("oh non, c'est moi")
- Yeux baissés, mains à la tempe, mâchoire crispée (vs SMM "pensif distant")
- Highlight rouge alarme `#E63946` (vs orange Petit Malin trop doux pour ce ton)
- Symbole : sablier renversé OU flèche descendante (chute)

## Caveats prod

1. **Algo YouTube Polaris (depuis 2024)** : penalise les titres qu'il classe
   clickbait. Surveiller les recommandations Studio "réécrire titre".
2. **Brand drift** : trop d'anxiety = positionnement "Dr Berg pop sciences".
   Doser : recommandation max **30% des épisodes en mode v3**, le reste en v1.
3. **A/B test obligatoire** avant standardisation : v02 v1 vs v02 v3,
   1000 abonnés baseline, comparer CTR + AVD à 24h / 7j.
4. **Veracité des claims** : seules les études réelles citables (Walker,
   Huberman, Brewer). PAS d'invention.

## Pipeline génération (next steps si user valide)

```bash
# 1. Update klein_prompt pour les 6 thumbnails v3
edit projects/microlearning_youtube/youtube_preview/_shared/thumbnail_specs.json

# 2. Générer les variantes via le batch existant
python scripts/generators/generate_thumbnails.py --variant v3_anxiety

# 3. Comparer dans /thumbnails/compare?project=microlearning_youtube
```

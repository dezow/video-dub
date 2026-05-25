# Dure Réalité — RECETTE (reproductible)

> **Cible audience** : 🇫🇷 **francophone**. Toutes les figures utilisées
> doivent être instantanément reconnues par un Français moyen (philosophes
> canon lycée, littéraires classiques, héros nationaux : Napoléon,
> De Gaulle, Pasteur…). Pas de personnalités politiques actuelles, pas
> d'icônes religieuses non-humaines.
>
> **Objectif** : permettre la reproduction EXACTE et SYSTÉMATIQUE des
> visuels canon approuvés (Marc Aurèle, Nietzsche, Freud, Greek philosopher,
> African sage blue, v0_s100 monk, Platon) ET la production de nouveaux
> visuels respectant les 4 méthodes verrouillées.
>
> **Si tu n'as qu'à faire 1 chose** : lance
> `python scripts/dure_realite_reproduce_canon.py` — ça re-génère les 7
> images approuvées depuis zéro en utilisant les prompts + seeds exacts
> stockés dans `_image_manifest.json`.

## Sommaire

1. [Pré-requis hardware/software](#prérequis)
2. [Les 4 méthodes — fiches techniques](#les-4-méthodes)
3. [Comment décrire un nouveau personnage](#nouveau-personnage)
4. [Composite (texte sur image)](#composite)
5. [MP4 final (image + musique)](#mp4-final)
6. [Reproduire les 6 références canon](#reproduire-le-canon)
7. [Lineage — gérer les verdicts](#lineage)

---

## Pré-requis

- **Hardware** : 2× RTX 3090 24 GB. Dual-GPU recommandé (1 prompt par GPU
  en parallèle).
- **ComfyUI** : lancé via `bash launch_comfyui_dual.sh` →
  - GPU 0 sur port 8188
  - GPU 1 sur port 8189
- **Modèle** : `workspace/.cache/comfyui/diffusion_models/flux2_dev_fp8mixed.safetensors`
  (déjà installé, ~5 GB)
- **CLIP** : `workspace/.cache/comfyui/clip/qwen_3_4b.safetensors`
- **VAE** : `workspace/.cache/comfyui/vae/flux2-vae.safetensors`
- **Fonts** déjà dans `projects/dure_realite/fonts/` :
  - Poppins-Bold.ttf (titre)
  - CormorantGaramond-VF.ttf (body serif)
  - GreatVibes-Regular.ttf (signature script)
- **Musique** : `projects/dure_realite/music_library/chopin_nocturne_op9_no2_frank_levy.mp3`
  (CC0 public domain — archive.org Frank Levy 2010)
- **Python venv** : `.venv` (cwd `/media/adam/ssd1to/ClaudeCode_video-dub`)

---

## ⚠ Principe prompt-stability (2026-05-23 soir)

**Quand un prompt produit une image validée → le SCAFFOLD est SACRÉ.**

User directive verbatim :
> "Lorsque je te dis que j'aime bien une image, plutôt que de renforcer le
> prompt sur les traits dont je parle, essaye simplement de reproduire ce
> type d'image avec le même genre de prompt et des variations simples de
> personnages / fond. Etre trop précis est mauvais parfois."

### Règle d'or

Pour produire une nouvelle figure validable, **NE TOUCHE JAMAIS à la
structure compositionnelle**. Varie UNIQUEMENT :
- `{subject}` — description du personnage iconique
- `{bg_detail}` — décor léger gauche (1 phrase courte)
- `{palette}` — couleurs harmoniques

### Anti-patterns prouvés

Ces ajouts DÉGRADENT Flux 2 (testés v1 refactor) :
- ❌ Négations multiples (`NOT vertical line, NOT torn edge, NOT full body`)
  → l'effet "white bear" : le modèle renforce ce qu'on lui dit de NE PAS faire
- ❌ Intensifs accumulés (`EXTREMELY SOFT`, `wide painterly gradient`,
  `IRREGULAR CLOUDLIKE`)
  → l'attention budget se disperse, l'effet visé devient diffus partout
- ❌ Sur-spécification de bord parchemin (`5% light torn border at edges`)
  → crée des bords rectangulaires artificiels au lieu d'une vignette
  organique
- ❌ Spécifications redondantes (3 mentions du même concept en mots
  différents)
  → conflict resolution interne du modèle, perte de cohérence

### Exemples (v1 refactor → v2 simple revert)

| Image v1 (verbose) | Verdict | Image v2 (simple) | Status |
|---|---|---|---|
| v28_voltaire_v2 | rejected (nuages partout) | v34_voltaire_v3 | en gen |
| v29_descartes_v2 | rejected (composition perdue) | v35_descartes_v3 | en gen |
| v26_seneque_v2 | rejected (bordure rectangulaire) | v32_seneque_v3 | en gen |
| v27_spinoza_v2 | rejected (perso centré) | v33_spinoza_v3 | en gen |

**Verdict architectural** : reverted to Platon-simple template
(template_B = ~430 chars, identique à seed 2600 qui a produit Platon).

---

## Framework 3 channels (verrouillé 2026-05-23)

L'user a clarifié sa nomenclature en 3 channels distincts (terme qui prime
sur "méthode" pour les futures discussions) :

### Channel 1 — Seamless atmospheric (= méthode A)
Réfs validées : **Marc Aurèle (v5), Nietzsche (v6), Freud (v7)** + Sun Tzu /
Lao Tseu (refine — moyennement connus FR).
Caractère : fondu doux du bg sur fond atmosphérique sombre, perso droite
chest-up 3/4, négatif gauche en dégradé. **Toujours sur figures FR-canon**.

### Channel 2 — Split fondu (= méthode B)
Réfs validées : **Greek philosopher (v3), Platon (v13), Aristote v2 (v24),
Carl Jung v2 (v25)**.
**Deux sous-variantes coexistent et sont toutes deux OK** :
- **Channel 2A — Vide** : partie gauche = parchemin atmosphérique nu
  (greek_philosopher style)
- **Channel 2B — Décor rempli** : partie gauche = scène thématique fondue
  dans la couleur du parchemin, cohérente avec le personnage (Platon →
  temple grec, Aristote → Lycée Athènes, Jung → Bollingen vitrail mandala)

**Critère absolu** : la JOINTURE doit être bien fondue, en **nuage
irrégulier** (pas une ligne verticale brute comme v14 Aristote v1 ou v15
Jung v1, ces v1 sont rejetés).

### Channel 3 — Torn parchment edges (= méthode C, potentiel)
Réf validée : **African sage blue (v2)**.
Caractère : bord parchemin déchiré LÉGER + DISCRET (~5% canvas aux bords),
peinture occupe 90% intérieur, perso droite 25-30% strictement, palette
saturée derrière.
**ATTENTION** : tentatives v16 Sénèque + v17 Spinoza échouées (bord
parchemin énorme, perso centré au lieu de droite). Le canon n'est pas
encore reproductible — sera retesté avec v26-v27 (template C refactoré
2026-05-23).

### Channel D (parchment-dominant, = méthode D)
Réf validée v0_s100 (canon initial). **Pas priorisé v0** par l'user — focus
v1 sur Channel 2.

---

## Les 4 méthodes

Toutes les 4 sont implémentées dans `shared/shorts/flux2_dure_realite.py` :
- `prompt_method_a` → seamless atmospheric
- `prompt_method_b` → split franc + blend
- `prompt_method_c` → torn parchment edges
- `prompt_method_d` → parchment-dominant

Paramètres Flux 2 par défaut (tous identiques sauf si noté) :
- `width=1024`, `height=1792` (multiples de 16 proche du 9:16, output redimensionné en 1080×1920 par le composite)
- `steps=18`, `cfg=4.5`
- Sampler : `euler`, scheduler : `simple` (défaut dans `Flux2PromptBuilder`)
- Texte encoder : Qwen 3 4B (via flux2 CLIPLoader)

### Méthode A — Seamless atmospheric

**Quand l'utiliser** : portraits de figures où on veut un fondu doux,
ambiance baroque rembrandtienne, pas de rupture visuelle.

**Caractéristiques** :
- Fondu doux du bg, pas de cutout parchemin
- Personnage à l'extrême droite, occupant ~25-30% du canvas
- Plan poitrine 3/4 face (PAS profil pur, PAS plan en pied)
- Atmospheric darkness à gauche pour le texte

**Réfs approuvées** :
- `v5_marc_aurele` (seed 1100, ~35% width — limite haute)
- `v6_nietzsche` (seed 1200)
- `v7_freud` (seed 1300)

**Template prompt** (verbatim, copy-paste-able) :

```
Vintage cinematic oil painting in the style of a classical 17th century
masterpiece. Painted brushwork visible, museum quality fine art.
On the FAR RIGHT EDGE of the frame: {SUBJECT}.
The figure is SMALL, occupying only the right 25% of the canvas (tight
chest-up framing, not full body).
Three-quarter view, face turned 30 degrees toward camera with light
catching the cheek.
The LEFT 75% of the frame is intentionally empty negative space: soft
atmospheric darkness with subtle gradient, deep warm shadows, no other
subjects.
SEAMLESS atmospheric background, NO torn paper edge, NO parchment cutout
boundary. The subject blends naturally into the dark atmospheric space.
Deep dramatic chiaroscuro shadows in the style of Rembrandt and Caravaggio.
{PALETTE} Tall vertical 9:16 portrait composition.
The figure is far right, small, dignified, recognizable, charismatic.
```

**Palettes recommandées** :
- Warm sepia / amber / golden hour (Marc Aurèle, Bouddha)
- Cool grey / charcoal (Schopenhauer, Nietzsche)
- Warm brown / deep umber (Lao Tseu, Sun Tzu)

### Méthode B — Split franc + blend

**Quand l'utiliser** : pour magnifier une figure d'autorité (effet
"imposing"). La rupture nette parchemin/couleur crée un contraste fort
qui met le personnage en avant.

**Caractéristiques** :
- Rupture nette VERTICALE entre parchemin (gauche) et couleur saturée (droite)
- Personnage **magnifié** (plus grand vertical, occupant la moitié droite)
- Blend SOFT sur la jointure (pas un edge hard cutout)
- Plan poitrine, 3/4 face

**Réf approuvée** :
- `v3_greek_philosopher_turq` (seed 700) — turquoise + sépia parchemin

**Template prompt** :

```
Vintage cinematic oil painting masterpiece.
On the RIGHT half of the frame: {SUBJECT}.
The figure is MAGNIFIED, TALL, IMPOSING — a magnified figure of authority
filling the right portion vertically, chest-up framing in three-quarter view.
The LEFT half of the frame is a contrasting void: an aged parchment-coloured
background with {BG_DETAIL}.
A SOFT VERTICAL BLEND zone between the two halves — sharp visual division
but smoothly painted, no harsh cutout, no torn edge.
{PALETTE} Tall vertical 9:16 portrait.
Dignified figure of authority on the right, atmospheric parchment void on
the left.
```

**Palettes recommandées (côté coloré)** :
- Turquoise + sépia parchemin (greek_philosopher canon)
- Cerulean blue + cream (Platon)
- Burnt sienna / burgundy red (Aristote)
- Forest green + gold (Carl Jung)

**BG_DETAIL** : éléments d'arrière-plan textés dans la moitié couleur :
- "ancient Greek faded fresco hints, columns silhouette"
- "ancient Athenian academy hints, marble texture"
- "ancient scroll texture, geometrical schematics faint"
- "subtle mandala patterns, alchemy symbols faded"

### Méthode C — Torn parchment edges

**Quand l'utiliser** : pour un effet "manuscrit ancien encadré". Le
parchemin ragged crée une vignette organique autour de la peinture.

**Caractéristiques** :
- Bords parchemin déchirés (vignette organique)
- Personnage à droite, chest-up 3/4 face
- Palette saturée derrière (indigo, bordeaux, vert sapin, etc.)
- Intégration des bords parchemin = aesthetic INTENTIONAL (pas un crash visuel)

**Réf approuvée** :
- `v2_african_sage_blue` (seed 600) — indigo + violet + african sage

**Template prompt** :

```
Vintage cinematic oil painting framed by a torn aged parchment vignette.
Torn parchment edges form an irregular ragged organic border around the
painting.
RIGHT side of the painting: {SUBJECT}, chest-up framing, three-quarter view.
LEFT side of the painting: deep atmospheric void with {BG_DETAIL}.
The torn parchment integration is intentional and aesthetic, integrated
softly.
{PALETTE} Tall vertical 9:16 portrait composition.
Painted brushwork, baroque chiaroscuro, museum quality.
```

**Palettes recommandées** :
- Indigo + violet + gold (african_sage_blue canon, Sénèque)
- Burgundy red + parchment (Spinoza)
- Forest green + sepia (Kant)
- Wine red + antique gold (Voltaire)

### Méthode D — Parchment-dominant

**Quand l'utiliser** : pour évoquer un manuscrit illuminé / page d'enluminure.
Le parchemin EST le canvas, pas une vignette autour.

**Caractéristiques** :
- Parchemin LARGE remplit la majorité du canvas
- Bords ragged irréguliers visibles
- Figure peinte SUR le parchemin (façon manuscrit illuminé)
- Glow doux côté gauche (texte zone)

**Réf approuvée** :
- `v0_s100` (seed 100, mais NOTE : prompt initial différent — voir
  manifest pour reproduction exacte)

**Template prompt** :

```
Vintage manuscript-style oil painting on a large aged torn parchment field.
The parchment is large and dominant, filling most of the canvas, irregular
ragged edges visible.
On the RIGHT portion of the parchment, painted in baroque oil style:
{SUBJECT}, chest-up framing, three-quarter view, recognizable figure.
The LEFT half of the parchment has soft atmospheric glow and gentle texture
(negative space).
{PALETTE} Aged paper texture visible.
Tall vertical 9:16 portrait composition.
The figure feels like a portrait emerging from an ancient illuminated
manuscript.
```

**Palettes recommandées** :
- Aged parchment beige + red Chinese-ink (Confucius)
- Sepia + dark umber + faint blue (Pascal)
- Aged yellow parchment + amber (Diogène)
- Aged parchment + teal + gold (Épictète)

---

## Nouveau personnage — critère PUBLIC FRANÇAIS

**Cible** : public francophone, sensibilité française. L'argument d'autorité
ne fonctionne QUE si la figure est **connue par un Français** sans
explication.

### ✓ Figures éligibles (mort > 70 ans = domaine public)

**Philosophes** (grands noms enseignés au lycée FR) :
Marc Aurèle, Sénèque, Épictète, Socrate, Platon, Aristote, Diogène,
Cicéron, Lao Tseu, Confucius, Sun Tzu, Schopenhauer, Spinoza, Kant,
Nietzsche, Pascal, Descartes, Rousseau, Voltaire, Montaigne, Sartre
(†1980 — limite), Camus (†1960), Bergson, Foucault (†1984 — limite).

**Littéraires** (auteurs canon FR) :
Victor Hugo, Molière, Racine, Corneille, Baudelaire, Rimbaud, Verlaine,
Balzac, Zola, Maupassant, Flaubert, Proust, Dumas, Beaumarchais, Stendhal,
La Fontaine, Saint-Exupéry, La Bruyère, La Rochefoucauld.

**Scientifiques / penseurs** (héros nationaux) :
Pasteur, Marie Curie, Lavoisier, Buffon, Cuvier.

**Historiques / politiques (anciens, neutres)** :
Napoléon Bonaparte, Charles de Gaulle, Louis XIV, Henri IV, Charlemagne,
Jeanne d'Arc, Jaurès, Clemenceau.

**Psychologues/sociologues** (audience cultivée) :
Freud, Carl Jung, Lacan, Durkheim.

### ✗ Figures EXCLUES

- **Personnalités vivantes** ou récentes (politique actuelle, célébrités
  contemporaines)
- **Figures non-humaines** (Bouddha = représentations idéalisées non-
  individuelles → moins de poids "réel" pour public FR)
- **Figures controversées politiquement actuelles** (Mitterrand, Chirac,
  Macron, Sarkozy, Le Pen…)
- **Figures inconnues du grand public FR** même si historiquement majeures
  ailleurs (Sun Yat-sen, Gandhi reste OK car connu)

### Pattern de description SUBJECT

```
{NOM COMPLET}, {RÔLE HISTORIQUE} ({ANNÉES OPTIONNELLES}),
{ATTRIBUTS PHYSIQUES ICONIQUES — 2-4 items},
{VÊTEMENT ICONIQUE},
{EXPRESSION OU POSE TYPIQUE},
recognizable {iconic likeness / classical likeness from portraits / etc.}
```

**Règle d'or** : la **première chose** que le viewer FR doit reconnaître est
l'attribut iconique qui PROUVE la figure. Pour Napoléon = bicorne + main
dans gilet. Pour De Gaulle = képi + képi croix Lorraine. Pour Pasteur =
barbe + blouse blanche + microscope.

**Exemples d'attributs canoniques** pour figures FR à tester :

| Figure | Attributs iconiques |
|---|---|
| **Napoléon Bonaparte** | Bicorne noir, uniforme militaire vert/blanc avec étoile Légion d'honneur, main droite glissée dans gilet, figure courte mais imposante |
| **Charles de Gaulle** | Uniforme militaire avec képi 2-étoiles, croix de Lorraine, grande taille, regard sévère, moustache fine |
| **Victor Hugo** | Crinière blanche épaisse barbe blanche fournie, costume noir formel 19e, regard intense visionnaire |
| **Molière** | Perruque longue bouclée noire/châtain, costume 17e dentelle blanche, expression espiègle, plume à main |
| **René Descartes** | Costume noir 17e avec col blanc, cheveux mi-longs bruns, expression analytique calme |
| **Voltaire** | Perruque blanche poudrée volumineuse, sourire ironique fin, costume 18e ornementé |
| **Jean-Jacques Rousseau** | Cheveux longs mi-blancs, expression mélancolique, costume 18e simple, tenue d'un fasciné de Genève |
| **Blaise Pascal** | Jeune homme pâle, cheveux longs châtains, mélancolique, costume noir simple 17e |
| **Louis Pasteur** | Barbe poivre-et-sel taillée, blouse blanche de labo, regard scientifique, microscope au fond |
| **Marie Curie** | Robe sombre 1900, expression sérieuse, cheveux remontés en chignon, tubes de verre/cornues au fond |
| **Sigmund Freud** | Barbe blanche taillée + lunettes rondes + cigare, costume sombre 1900-1930 |
| **Carl Jung** | Lunettes rondes, calvitie partielle, costume 3-pièces + nœud papillon, expression bienveillante |
| **Friedrich Nietzsche** | Moustache walrus iconique, costume sombre 19e, regard intense perçant |
| **Marc Aurèle** | Toga romaine blanche/pourpre, couronne de laurier, barbe courte bouclée, profil classique |
| **Sénèque** | Toga, calvitie, courte barbe sage, expression résignée |
| **Platon** | Toge grecque blanche + mantle bleu profond, longue barbe grise bouclée, expression dignifiée |
| **Socrate** | Calvitie, nez camus, regard pénétrant, toge grise grecque drapée |
| **Confucius** | Longue barbe blanche + longues moustaches, robe traditionnelle chinoise avec coiffe d'érudit |
| **Sun Tzu** | Armure chinoise antique ornée, casque, regard stratège, petite barbe |
| **Lao Tseu** | Longue barbe blanche fine, calvitie partielle, robe traditionnelle chinoise grise-crème |
| **Schopenhauer** | Wild white sideburns, disheveled white hair, scowling expression, cravat 19e |
| **Spinoza** | Cheveux longs noirs ondulés, fine moustache et barbe, costume noir 17e avec col blanc |
| **Kant** | Petit homme svelte, perruque blanche poudrée fine, costume 18e formel, regard précis |
| **Épictète** | Vieillard chauve, courte barbe grise bouclée, simple toge grise grecque, appuyé sur un bâton |
| **Diogène** | Vieillard aux cheveux gris longs et barbe broussailleuse, simple robe en lambeaux, lampe à huile |

---

## Tableau analytique des prompts approuvés

Chaque prompt approuvé décomposé en **7 sections fonctionnelles** pour
permettre l'analyse comparative et la reproduction systématique.

Légende :
- **🎨 STYLE** = style général de l'œuvre (oil painting, chiaroscuro, etc.)
- **🖼️ CADRE** = composition / cadrage / framing (right edge 25%, chest-up…)
- **👤 PERSO** = description SUBJECT (figure + attributs iconiques)
- **🧭 ANGLE** = vue / pose / direction du regard
- **🌫️ FOND** = description du fond (côté texte, atmosphère)
- **🪶 CONTOUR** = bord/contour de l'image (parchemin torn / seamless / split blendé)
- **🎨 PALETTE** = palette de couleurs

### v5_marc_aurele — Méthode A (seamless atmospheric) — seed 1100

| Section | Contenu |
|---|---|
| 🎨 STYLE | `Vintage cinematic oil painting in the style of a classical 17th century masterpiece. Painted brushwork visible, museum quality fine art.` |
| 🖼️ CADRE | `On the FAR RIGHT EDGE of the frame ... The figure is SMALL, occupying only the right 25% of the canvas (tight chest-up framing, not full body).` |
| 👤 PERSO | `Marcus Aurelius, the Roman Emperor philosopher, wearing a draped toga, classical Roman features, calm stoic expression, short curly hair and beard, ancient Roman painted portrait style` |
| 🧭 ANGLE | `Three-quarter view, face turned 30 degrees toward camera with light catching the cheek.` |
| 🌫️ FOND | `The LEFT 75% of the frame is intentionally empty negative space: soft atmospheric darkness with subtle gradient, deep warm shadows, no other subjects.` |
| 🪶 CONTOUR | `SEAMLESS atmospheric background, NO torn paper edge, NO parchment cutout boundary. The subject blends naturally into the dark atmospheric space.` |
| 🎨 PALETTE | (implicite — chiaroscuro warm sépia/amber, voir STYLE) |
| **Trailer** | `Deep dramatic chiaroscuro shadows in the style of Rembrandt and Caravaggio. Tall vertical 9:16 portrait composition. The figure is far right, small, dignified, recognizable, charismatic.` |

### v6_nietzsche — Méthode A — seed 1200

Identique à v5 sauf 👤 PERSO :
`Friedrich Nietzsche the German philosopher, his iconic thick walrus moustache, dark formal 19th century jacket, intense piercing eyes, recognizable likeness, academic painted portrait style`

### v7_freud — Méthode A — seed 1300

Identique à v5 sauf 👤 PERSO :
`Sigmund Freud the Austrian neurologist, his iconic white beard and round spectacles, dark formal suit, holding a cigar in his hand, recognizable likeness, classical European painted portrait style`

### v13_platon — Méthode B (split franc + blend) — seed 2600

| Section | Contenu |
|---|---|
| 🎨 STYLE | `Vintage cinematic oil painting masterpiece.` |
| 🖼️ CADRE | `On the RIGHT half of the frame ... The figure is MAGNIFIED, TALL, IMPOSING — a magnified figure of authority filling the right portion vertically, chest-up framing in three-quarter view.` |
| 👤 PERSO | `Plato, the ancient Greek philosopher, mature man with full grey beard and wavy long hair, dignified noble expression, wearing white Greek tunic with deep blue mantle, recognizable classical likeness` |
| 🧭 ANGLE | `chest-up framing in three-quarter view` (inclus dans CADRE) |
| 🌫️ FOND | `The LEFT half of the frame is a contrasting void: an aged parchment-coloured background with ancient Athenian academy hints, marble texture.` |
| 🪶 CONTOUR | `A SOFT VERTICAL BLEND zone between the two halves — sharp visual division but smoothly painted, no harsh cutout, no torn edge.` |
| 🎨 PALETTE | `Deep cerulean blue and parchment cream with stone highlights.` |
| **Trailer** | `Tall vertical 9:16 portrait. Dignified figure of authority on the right, atmospheric parchment void on the left.` |

### v3_greek_philosopher_turq — Méthode B — seed 700

Identique à v13 sauf :
- 👤 PERSO : `A bearded Greek philosopher in his fifties wearing a draped tunic, looking thoughtful`
- 🌫️ FOND BG_DETAIL : `Sepia parchment background on the left, faded mythological mural hints.`
- 🎨 PALETTE : `Mixed turquoise and aged sepia, warm cream highlights.`

### v2_african_sage_blue — Méthode C (torn parchment edges) — seed 600

| Section | Contenu |
|---|---|
| 🎨 STYLE | (implicite) Vintage cinematic painting |
| 🖼️ CADRE | (figure intégrée — pas de cadrage strict 25%) |
| 👤 PERSO | `An elderly African wise man with grey beard, simple dark tunic, calm pensive expression` |
| 🧭 ANGLE | (implicite — 3/4 face) |
| 🌫️ FOND | `Indigo and midnight blue mystical atmosphere on the left, soft purple haze.` |
| 🪶 CONTOUR | (torn parchment edges — implicite via base_compo) |
| 🎨 PALETTE | `Cool indigo, deep blue and violet with gold accents.` |

> Note : prompt v0 utilisait un template (`BASE_COMPO`) plus simple que les
> méthodes A/B/C/D formalisées ensuite. Le nouveau template C (dans
> `flux2_dure_realite.py`) est plus explicite sur les torn edges. **Pour
> reproduire v2 exactement** : utiliser le prompt verbatim stocké dans
> `_image_manifest.json`.

### v0_s100 — Méthode D (parchment-dominant) — seed 100

| Section | Contenu |
|---|---|
| 🎨 STYLE | `Vintage cinematic oil painting in baroque chiaroscuro style.` |
| 🖼️ CADRE | `ON THE FAR RIGHT SIDE OF THE FRAME ... He occupies ONLY the right 25-30% of the canvas, positioned at the right margin. His head and torso visible in profile, looking down to the LEFT.` |
| 👤 PERSO | `an elderly bearded wise man in a dark hooded robe` (anonyme — à remplacer par figure FR si refait) |
| 🧭 ANGLE | `profile, looking down to the LEFT` ⚠ user préfère 3/4 face, à corriger v2 |
| 🌫️ FOND | `The LEFT 70% of the frame is intentionally empty and dark, with soft golden glow, atmospheric mist, parchment texture (negative space for text overlay).` |
| 🪶 CONTOUR | (implicite via "parchment texture" — pas de torn edges explicites) |
| 🎨 PALETTE | `Warm sepia and amber tones.` |
| **Trailer** | `Deep dramatic shadows like Rembrandt and Caravaggio. Painted brushwork visible. Vertical 9:16 portrait composition. Wide negative space on the left, subject confined to the right edge.` |

### 🌟 Tableau cross-méthodes — vue synthétique des 7 réfs approuvées

| ID | Méthode | 🎨 STYLE | 🖼️ CADRE | 👤 PERSO (clé) | 🧭 ANGLE | 🌫️ FOND | 🪶 CONTOUR | 🎨 PALETTE | seed |
|---|---|---|---|---|---|---|---|---|---|
| `v5_marc_aurele` | A seamless | 17th c. masterpiece, brushwork | right 25%, chest-up, small | Marc Aurèle, toga + couronne laurier + barbe courte | 3/4 view, light on cheek | LEFT 75% atmospheric darkness + gradient | SEAMLESS, NO torn edge, NO cutout | warm sepia/amber implicite | 1100 |
| `v6_nietzsche` | A seamless | idem | idem | Nietzsche, moustache walrus + costume 19e | idem | idem | idem | implicite | 1200 |
| `v7_freud` | A seamless | idem | idem | Freud, lunettes + barbe + cigare | idem | idem | idem | implicite | 1300 |
| `v3_greek_philo` | B split franc | cinematic oil masterpiece | right half, MAGNIFIED, IMPOSING | bearded philosopher Greek + tunic | 3/4 view | LEFT half parchment + faded mural | SOFT VERTICAL BLEND, no harsh cutout | turquoise + sépia | 700 |
| `v13_platon` | B split franc | idem | idem | Platon, longue barbe + cheveux ondulés + toge bleue | 3/4 dignifié | LEFT parchment + Athenian academy hints | SOFT BLEND | cerulean blue + cream | 2600 |
| `v2_african_sage` | C torn parchemin | (template ancien BASE_COMPO) | (sans 25%) | African sage barbe grise + tunic sombre | 3/4 implicite | indigo + midnight blue mystical haze | torn parchment vignette (template) | indigo + violet + gold | 600 |
| `v0_s100` | D parchemin-dominant | baroque chiaroscuro | right 25-30%, head and torso | hooded monk barbu (anonyme) | profile ⚠ | LEFT 70% golden glow + parchemin texture | parchemin uniform (no explicit torn) | warm sepia + amber | 100 |

### Pattern dominant (extrait des 7 approuvés)

| Élément | Constante observée |
|---|---|
| **STYLE** | Toujours `Vintage cinematic oil painting` + référence (`17th century masterpiece`, `chiaroscuro baroque`) + `painted brushwork` + `museum quality` |
| **CADRE** | Toujours mention `right 25-30%` ou `right half`, `chest-up` ou `head and torso`, jamais `full body` |
| **ANGLE** | `three-quarter view` (préféré), `looking down` ou `cheek catching light` |
| **FOND** | `LEFT XX% ... negative space ... atmospheric darkness/gradient/haze` |
| **CONTOUR** | Méthode A `SEAMLESS, NO torn edge`. Méthode B `SOFT VERTICAL BLEND, no harsh cutout`. Méthode C `torn parchment vignette ... integrated softly`. Méthode D `parchment texture, irregular ragged edges` |
| **PALETTE** | Choisie pour matcher la figure (Marc Aurèle = sépia/amber, Platon = cerulean/cream, African sage = indigo/violet) |
| **Trailer** | `Tall vertical 9:16 portrait` toujours + adjectifs autorité (`dignified, recognizable, charismatic, imposing`) |

### Recettes corrigeables (problèmes connus)

| Problème observé | Cause | Solution |
|---|---|---|
| **Jointure trop brute** (v12_socrate) | Méthode B pas assez explicite sur le BLEND | Renforcer prompt : `EXTREMELY SOFT VERTICAL BLEND, gradient zone 100-200 pixels wide, no hard edge, painterly transition` |
| **Personnage 70% width** (v1_elder_woman) | Prompt formule `right 25-30%` ignoré quand pas de figure connue célèbre | Combiner avec adjectifs `TINY, SMALL, far right corner, dominant left negative space` |
| **Figure non-réelle/idéalisée** (v11_bouddha) | Sujet trop abstrait — Flux 2 produit représentation idéalisée pas historique | **Restreindre roster aux humains historiques réels** (mort > 70 ans) |
| **Profile pur ÉVITÉ** (v0_s100 a profil) | Prompt méthode D ne précise pas l'angle | Ajouter `three-quarter view, NOT profile` dans tous les prompts |

---

## Composite

**Renderer** : `shared/shorts/composite_card_renderer.py::render_composite()`.

**Input** :
- `bg_path` : PNG de fond (sortie Flux 2, 1024×1792 ou 1088×1920)
- `script` : dict JSON avec `title`, `items`, `conclusion`, `watermark`,
  `focus`, `mirror_bg`, et optionnellement `text_zone_right_fraction_override`
- `da` : config DA (palette, fonts, layout) lue depuis
  `projects/dure_realite/config.json::da`
- `out_path` : chemin PNG output

**Étapes** :
1. Crop+scale au 1080×1920 avec focus side preserved (right par défaut)
2. Optional `mirror_bg` flip horizontal (si peinture PD a perso à gauche)
3. Vignette appliquée (~0.55 strength)
4. Zone gauche (text_zone) darkened pour lisibilité (~0.50 alpha)
5. Title rendu en haut left-aligned avec accent words highlighted
6. Items numérotés avec marker carré coloré (✓ vert / ✗ rouge / ■ neutre)
7. Conclusion centrée bordeaux bold
8. Watermark "Abonne-toi à Dure Réalité" en script doré au bas

**Override key** : si une image AI a le perso plus large que prévu, ajouter
dans le script JSON :
```json
"text_zone_right_fraction_override": 0.55
```

(défaut 0.62 = texte zone = 0–62% du canvas).

---

## Content DA (2026-05-24)

**Approche** : boomer-séduction — tap-in conservateur malin. Des vérités
avec lesquelles on est "forcément d'accord", portées par l'argument
d'autorité d'une figure historique reconnaissable.

**Fil rouge** : TON CONSERVATEUR, VALEURS DES ANCIENS, TRADITIONNEL,
PASSÉ FANTASMÉ. Chaque bullet point = un contraste "AVANT nos anciens
savaient / AUJOURD'HUI on a perdu ça". Le viewer se sent du bon côté
(celui qui sait), les AUTRES sont pointés (la foule, les gens, etc.).
JAMAIS de "TU" accusateur envers le viewer.

### Roster figures — ordre de priorité

**Priorité 1 : Figures FRANÇAISES** (connues, respectées, vieilles) :
De Gaulle, Napoléon, Victor Hugo, Pasteur, Molière, Jeanne d'Arc,
Marie Curie, Clemenceau, Voltaire, Pascal, Descartes.

**Priorité 2 : Figures non-FR très connues des français** (lycée, culture) :
Marc Aurèle, Platon, Aristote, Sénèque, Socrate, Nietzsche, Freud, Spinoza.

Quand le roster P1 est épuisé, on passe à P2.

**Le content doit matcher la figure** mais le TON reste le même :
- De Gaulle → honneur, parole, travail, patriotisme
- Platon → sagesse, penser par soi-même, vérité vs apparence
- Nietzsche → force, adversité, discipline
- Marc Aurèle → silence, stoïcisme, ne pas se plaindre
- Freud → honnêteté envers soi-même, affronter la réalité
- Voltaire → penser avant de parler, doute, lecture
- Sénèque → valeur du temps, simplicité, patience
- Aristote → habitudes, excellence, éducation
- Pascal → silence, intériorité, réflexion
- Pasteur → préparation, travail, science

**Authenticité des citations** : valeur ajoutée mais SECONDAIRE. Tant que
la DA et les idées globales de la figure sont respectées, on peut
adapter/paraphraser.

### Catalogue de titres (30+, varier !)

Règle : 2-3 lignes, 3-4 mots par ligne, GÉNÉRIQUES (marchent sans
connaître la figure), DIRECTS, CASH. Max 1 sur 5 commence par "Avant".

**Structures validées** :
- "CE QUE NOS GRANDS-PARENTS SAVAIENT DÉJÀ"
- "LES ANCIENS AVAIENT TOUT COMPRIS"
- "NOS ANCÊTRES NE SE PLAIGNAIENT PAS"
- "LES HABITUDES FAISAIENT LES GRANDS HOMMES"
- "LA CHANCE NE SOURIT QU'AUX PRÉPARÉS"

**Catalogue (piocher + adapter)** :

Nostalgie directe :
- "ON A PERDU L'ESSENTIEL"
- "CE QU'ON NE DIT PLUS AUX JEUNES"
- "NOS GRANDS-PÈRES AVAIENT RAISON"
- "ON SAVAIT VIVRE AVEC PEU"
- "ILS AVAIENT COMPRIS CE QU'ON A OUBLIÉ"

Constat cash :
- "PERSONNE NE VEUT L'ENTENDRE"
- "LA VÉRITÉ QU'ON CACHE"
- "CE QUE TOUT LE MONDE SAIT MAIS PERSONNE NE DIT"
- "5 VÉRITÉS QUI DÉRANGENT"
- "LE PROBLÈME, C'EST SIMPLE"

Valeurs perdues :
- "L'HONNEUR A DISPARU"
- "LA PAROLE NE VAUT PLUS RIEN"
- "LE SILENCE ÉTAIT UNE FORCE"
- "LE TRAVAIL AVAIT UN SENS"
- "LE RESPECT SE MÉRITAIT"

Opposition ancien/moderne :
- "ON A ÉLEVÉ UNE GÉNÉRATION DE FAIBLES"
- "ON PARLAIT MOINS, ON FAISAIT PLUS"
- "LE BRUIT A REMPLACÉ LA SAGESSE"
- "ON A CONFONDU CONFORT ET BONHEUR"
- "LE MONDE TOURNE À L'ENVERS"

Autorité / sagesse :
- "LES SAGES PARLAIENT PEU"
- "LES ANCIENS NE SE TROMPAIENT PAS"
- "LA SAGESSE A UN PRIX"
- "LES FORTS NE DEMANDAIENT RIEN"
- "L'EXPÉRIENCE VAUT PLUS QUE L'OPINION"

Questions rhétoriques :
- "ET SI NOS ANCÊTRES AVAIENT RAISON ?"
- "POURQUOI ON N'ÉCOUTE PLUS LES ANCIENS ?"
- "QU'EST-CE QU'ON A PERDU EN ROUTE ?"

**Script JSON format** : voir `scripts/demo_de_gaulle.json` ou
`scripts/demo_platon.json` pour le format canon.

---

## Effet film vintage (2026-05-24)

**Module** : `shared/shorts/film_effects.py`
- Presets : `light` / `medium` / `heavy`
- Composants : grain (noise), curves vintage, vignette, scratches verticales
- 100% FFmpeg natif, zéro dépendance externe
- Bitrate cap 6 Mbps (le grain détruit la compression)

**A/B test montage** (pending review dans `demos/`) :
- **Approche A** : composite texte → film effect (grain SUR texte = plus
  immersif/authentique, 2.1 MB)
- **Approche B** : film effect → composite texte (texte net SUR grain =
  plus lisible/pro, 0.5 MB)

---

## MP4 final

**Assembler** : `scripts/dure_realite_demo_assembly.py` (nouveau, A/B
test) ou `shared/shorts/assemble_shorts.py` (basique).

**Params canon** :
- Durée : **8.0 s** (configurable par script `duration_s`)
- Music : `chopin_nocturne_op9_no2_frank_levy.mp3`, offset 57.5s (extrait
  central, évite intro/outro fades)
- Fade audio : 0.4s in, 0.8s out
- Loudnorm : I=-16 LUFS, TP=-1.5 dBTP, LRA=11 (target YouTube Shorts)
- Codec : libx264 CRF 20 preset medium, yuv420p, faststart
- Audio : AAC 192 kbps 48 kHz stéréo

---

## Reproduire le canon

Un seul script :

```bash
.venv/bin/python scripts/dure_realite_reproduce_canon.py
```

Ce script :
1. Lit `_image_manifest.json`
2. Filtre `verdict=approved`
3. Re-soumet chaque entry à ComfyUI avec le PROMPT EXACT + SEED EXACT
4. Compare l'output avec le file existant (hash deviation = warning)
5. Sortie dans `projects/dure_realite/_strategies/B_flux2/reproduced/`

Permet de :
- Valider que la pipeline est reproductible (régression hardware/modèle)
- Re-générer un canon perdu/écrasé
- Valider qu'une mise à jour ComfyUI ou un nouveau modèle ne casse pas le canon

---

## Lineage

`projects/dure_realite/_strategies/B_flux2/_image_manifest.json` (JSON
append-only).

**Schéma d'une entry** :
```json
{
  "id": "v5_marc_aurele",
  "file": "bg_v5_marc_aurele.png",
  "method": "A_seamless",
  "subject": "Marc Aurèle, the Roman Emperor philosopher, ...",
  "model": "flux2_dev_fp8mixed",
  "prompt": "Vintage cinematic oil painting in the style of...",
  "seed": 1100,
  "steps": 18,
  "cfg": 4.5,
  "width": 1024,
  "height": 1792,
  "endpoint": "http://127.0.0.1:8188",
  "generated_at": "2026-05-23T16:27:00",
  "verdict": "approved",
  "user_note": "REF canon méthode A — ..."
}
```

**Helpers** (`shared.shorts._image_manifest`) :
- `register_image(strategy_dir, entry)` — append nouvelle
- `find_by_id(strategy_dir, image_id)` — lookup
- `set_verdict(strategy_dir, image_id, "approved")` — update verdict
- `list_approved(strategy_dir, method=None)` — filter approved

**Verdicts** :
- `pending` (défaut) — pas encore reviewée par user
- `approved` — validée pour usage en prod (référence canon)
- `refine` — direction OK mais ajustement nécessaire (mémoriser pour
  itération)
- `rejected` — abandonner cette image

**Reproductibilité** : les params (model + prompt + seed + steps + cfg +
width + height + sampler/scheduler par défaut) suffisent à re-générer
PIXEL-EQUIVALENT (modulo CUDA non-determinism mineur).

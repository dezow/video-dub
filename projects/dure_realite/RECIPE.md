# Dure Réalité — RECETTE (reproductible)

> **Objectif** : permettre la reproduction EXACTE et SYSTÉMATIQUE des
> visuels canon approuvés (Marc Aurèle, Nietzsche, Freud, Greek philosopher,
> African sage blue, v0_s100 monk) ET la production de nouveaux visuels
> respectant les 4 méthodes verrouillées.
>
> **Si tu n'as qu'à faire 1 chose** : lance
> `python scripts/dure_realite_reproduce_canon.py` — ça re-génère les 6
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

## Nouveau personnage

Pour ajouter une figure historique (mort > 70 ans = domaine public),
suivre le pattern de description SUBJECT :

```
{NOM COMPLET}, {RÔLE HISTORIQUE} ({ANNÉES OPTIONNELLES}),
{ATTRIBUTS PHYSIQUES ICONIQUES — 2-4 items},
{VÊTEMENT ICONIQUE},
{EXPRESSION OU POSE TYPIQUE},
recognizable {ICONIQUE LIKENESS / classical likeness / etc.}
```

**Exemples du roster v0** :

| Figure | Attributs iconiques |
|---|---|
| Marc Aurèle | toga, couronne laurier, profil classique, court curly hair and beard |
| Nietzsche | moustache walrus iconique, costume 19e, intense piercing eyes |
| Freud | barbe blanche + lunettes rondes + cigare, costume sombre |
| Lao Tseu | longue barbe blanche fine, calvitie partielle, robes Chinese grey-cream |
| Sun Tzu | armure ornée Chinese, petite barbe, regard stratège |
| Schopenhauer | wild white sideburns, disheveled white hair, scowling, cravat |
| Socrate | balding, snub nose, intense penetrating eyes, draped grey-white Greek tunic |
| Carl Jung | older white hair receding, round glasses, three-piece suit + bow tie |
| Sénèque | elderly bald, weathered features, short beard, white Roman toga |
| Spinoza | dark wavy long hair, fine moustache, 17th century black coat + white collar |
| Voltaire | powdered white wig, ironic smile, holding quill pen |
| Confucius | long thin white beard + long mustaches, scholar robes with hat |

**Règle d'or** : la **première chose** que le viewer doit voir est l'attribut
iconique qui PROUVE la figure. Pour Nietzsche c'est la moustache walrus.
Pour Freud c'est lunettes rondes + cigare. Pour Marc Aurèle c'est la toga +
couronne de laurier.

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

## MP4 final

**Assembler** : `scripts/dure_realite_v0_assemble_mp4.py::assemble_one()`
ou `shared/shorts/assemble_shorts.py`.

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

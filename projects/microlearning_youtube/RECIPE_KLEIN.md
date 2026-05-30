# RECIPE_KLEIN — Petit Malin doodle prompts canon

**Source of truth** for Klein 4B / Flux 2 Dev FP8 doodle image prompts.
Python implementation lives at `shared/klein_prompt_recipe.py` — this
document is the human-readable spec it implements.

> **v3 final — 2026-05-29.** Canon production = **Channel Z, auto-versioned
> _v2** (`shot_NN_flux_Z_v2.png`). User-validated as "le meilleur de loin"
> sur les 116 v09 shots. Tout nouvel épisode auto doit reproduire ce format
> exact via les 6 anchors ci-dessous.
>
> Décisions critiques figées dans cette version :
>
> 1. **Mode B est le DEFAULT** (~55% des shots), pas Mode A.
> 2. **MAX 2 objets / image** (préférer 1) — Klein hallucine à partir de 3.
> 3. **Couleurs naturelles permises** — orange `#FF6A00` reste signature DA
>    dominante (~60-70%) mais bleu eau / jaune lumière / vert nature sont
>    bienvenus quand le concept les appelle.
> 4. **Suffix négatif renforcé** : "no text, no arrow, no clock".
> 5. **LLM = Claude inline** dans la conversation. PAS d'Ollama, pas d'API
>    auto. Le user reviewe par batch.
> 6. **White-bg normalize OBLIGATOIRE après save ComfyUI** —
>    `shared/image_bg_normalize.normalize_to_pure_white(out_path,
>    threshold=235)` (Klein 4B sort RGB ~254, doit être pur 255 pour
>    composite seam-free). Intégré dans `scripts/batch/generate_images_fe.py`
>    ligne 165-166. Cf CLAUDE.md § IMAGE BG NORMALIZE.
>
> **Les 6 anchors de reproducibilité du format Z v2** :
>
> | Anchor | Fichier | Rôle |
> |---|---|---|
> | 1. Module canon | `shared/klein_prompt_recipe.py` | Builders A/B/C + validator + dual MODEL_PARAMS |
> | 2. System prompt LLM | `agents/klein_prompt_writer_system_v3.md` | Brief Claude inline (Mode B priority, MAX 2 obj, colours, no arrow/clock) |
> | 3. Apply CLI | `scripts/apply_klein_recipe.py --channel Z --gen` | JSON kwargs → klein_prompt + lance gen |
> | 4. Gen + normalize | `scripts/batch/generate_images_fe.py` | ComfyUI Klein 4B sur Channel Z + `normalize_to_pure_white` post-save |
> | 5. Tracking lockdown | `tracking.json.episodes.<ep>.lines[N-1].verdict_Z_image_file` | Pointe sur `_v2.png` pour locker la version v2 comme canon |
> | 6. Auto wiring | `petitmalin_auto/pipeline/klein_prompt_builder.py` | Shim qui consomme la recipe v3 via sys.path |
>
> Si TOUS ces 6 fichiers sont en place + recette suivie → reproduction
> exacte du format final v09 sur n'importe quel nouvel épisode.

## Pourquoi

On veut sortir de la boucle "regen → review → regen". Objectif :
**bon prompt → bonne image du premier coup**, à l'échelle (100+ images
par épisode).

Recipe extrait de corpus user-validés :

1. **8 images thumb_right** (`output/v04_confiance/thumb_right_proposals/
   klein/*.png`) — phrases longues, orange tissé central. Mode A.
2. **v09 shots 34 + 111** — noun phrases courtes, pas d'orange, Klein
   peint les couleurs naturelles. Mode B.
3. **v09 itération 2026-05-29** — 116 shots refondus avec Mode B
   priority + couleurs naturelles. Distribution finale 28A/70B/3C
   validée par le user.

User feedback canonique (2026-05-29) :

> "Je veux plus de mode B. Soit un personnage est clairement nécessaire
> pour afficher une émotion, ou lorsqu'on s'addresse 'tu...' et que
> c'est PERTINENT. Sinon, mode B. Le mode C plus rare que B. ENVIRON
> 30% A / 55% B / 15% C. Aussi : avoir UNIQUEMENT orange n'est pas
> ce que je veux. Très présent oui, mais aussi laisser les autres
> couleurs lorsqu'elles sont pertinentes (eau bleue, lumière jaune…)."

## Scaffold (LOCKED)

Tous les prompts utilisent ce squelette (Python `SCAFFOLD_PREFIX` +
mode body + `SCAFFOLD_SUFFIX`) :

```
Simple flat illustration, white background.
<MODE-SPECIFIC CONCEPT>
Minimalist clean doodle style, thick outlines, no text, no arrow, no clock.
```

## Distribution cible (rough)

| Mode | Part visée | Quand l'utiliser |
|---|---|---|
| **B — ICON** | **~55%** (DEFAULT) | Symbole / objet / scène autonome suffit. Numbered intros. La plupart des concepts. |
| **A — HERO** | ~30% | Personnage + émotion VRAIMENT nécessaires, OU adresse "tu..." physique. Vraiment pertinent. |
| **C — METAPHOR** | ~15% | Rare. Aucun personnage ne colle ET aucune icône simple ne fit — métaphore physique élaborée. |

Ces % sont des cibles approximatives ; ne pas s'y enchaîner. Mais le
point clé : **Mode A n'est plus le défaut**. La plupart des shots
peuvent être un icône propre.

## Règle des couleurs

Orange `#FF6A00` = signature DA Petit Malin → présente dans
~60-70% des images. Mais elle N'EST PAS la seule couleur. Quand le
concept porte naturellement une autre teinte, utiliser cette teinte —
ne pas forcer du orange où il jure.

Encoder le principe (pas la liste) :

- eau / ciel nuit / glace → bleu
- soleil / lumière / miel → jaune
- nature / feuille / croissance → vert
- feu / chaleur → orange-rouge
- nuit / espace → bleu sombre

En cas d'ambiguïté → orange gagne. Mais si la concept call clairement
une couleur autre (un iceberg, un lever de soleil, une feuille), let
that color speak.

**Builder support** :

- Mode A : `orange_element=...` (par défaut) OU `color_element=
  "Yellow sunrise glowing behind them"` (alternative).
- Mode B : `orange_accent="with subtle orange accent"` (par défaut)
  OU `color_accent="with cool blue glow"` OU `orange_accent=None`
  (Klein peint au naturel).
- Mode C : `orange_accent=...` (optionnel) OU `None`.

## MAX 2 objets / image

Klein 4B rend fiablement 1-2 objets distincts. À partir de 3 → muddle
/ hallucination. **Préférer 1 objet** quand l'idée est conveyable
ainsi.

Compteur de connecteurs (le validateur enforce) : `with` / `and` /
`alongside` / `plus` / `around`. MAX 2 occurrences dans le concept
slot. (Note : `in front of` / `beside` / `behind` / `next to` sont des
PRÉPOSITIONS POSITIONNELLES — elles ne comptent pas pour le compteur,
elles décrivent OÙ un objet est, pas un nouvel objet.)

## Mode B — ICON (DEFAULT)

**Quand** : la plupart des shots. Le concept est convoyé par 1 icône /
symbole / objet / scène. Numbered intros ("Signe numéro N"). Concepts
qui sont déjà des objets (un iceberg, un labyrinthe, une clé, une
loupe, une balance, un soleil, une lune).

**Structure** :

```
Simple flat illustration, white background.
A <specific_noun_phrase_5-15_words>, <orange|color accent>.
Minimalist clean doodle style, thick outlines, no text, no arrow, no clock.
```

**Builder** :

```python
from shared.klein_prompt_recipe import build_mode_b

# Default : with subtle orange accent
p = build_mode_b(noun_phrase="A large hourglass with sand flowing through")

# Concept porte sa couleur naturelle → no orange
p = build_mode_b(noun_phrase="Deep ocean iceberg below surface", orange_accent=None)

# Couleur explicite alternative
p = build_mode_b(
    noun_phrase="A blooming sunflower",
    orange_accent=None,
    color_accent="with warm yellow petals glowing",
)
```

**Exemples canon** :

| Concept (extrait v09) | noun_phrase | accent |
|---|---|---|
| Iceberg (s34) | "Deep ocean iceberg below surface" | None → bleu naturel |
| Éponge émotionnelle (s111) | "Sponge icon emotional" | None → bleu naturel |
| Sablier | "A large hourglass with sand flowing through" | orange subtle |
| Numbered intro | "A large bold number N inside a circle badge" | orange subtle |
| Bandeau spectrum | "A wide rainbow bandwidth band" | None → spectre naturel |

## Mode A — HERO (~30%)

**Quand** : UNIQUEMENT si (a) un personnage est CLAIREMENT nécessaire
pour porter une émotion, OU (b) le texte adresse "tu..." avec une
réaction physique dessinable, ET en cas (a)+(b) le choix est
PERTINENT (gut-check : "est-ce qu'un icône suffirait ? si oui → B").

**Structure** :

```
Simple flat illustration, white background.
A <subject> <action> with <emotion>.
Orange (#FF6A00) <orange_element>.
Minimalist clean doodle style, thick outlines, no text, no arrow, no clock.
```

Orange = élément central tissé (glow / halo / crown / shield / aura /
sparks / spotlight / sunrise / cape). Doit décrire un émetteur /
accessoire attaché au sujet.

**Alternative couleur naturelle** :

```python
build_mode_a(
    subject="A meditating person",
    action="sitting cross-legged at dawn",
    emotion="a serene expression",
    color_element="Yellow sunrise glowing behind them",
)
```

**Exemples canon** (les 8 thumb_right) :

| Slug | Concept |
|---|---|
| 01_power_pose | A confident person standing tall + hands-on-hips + glow radiating |
| 02_crown_head | A smiling person + arms crossed + crown floating above |
| 04_shield_chest | A person + holding a shield + energy radiating |
| 06_fist_pump | A person + fist pump + energy sparks from fist |
| 07_mountain_top | A person + on mountain peak + sunrise behind |
| 08_lion_shadow | A person + standing tall + casting lion shadow |

## Mode C — METAPHOR (~15%, rare)

**Quand** : seulement si NI personnage NI icône simple ne fit. Concept
abstrait illustré par une scène concrète élaborée.

**Structure** :

```
Simple flat illustration, white background.
A <concrete_drawable_metaphor>, <narrative_hint>.
<orange|color accent or None>.
Minimalist clean doodle style, thick outlines, no text, no arrow, no clock.
```

**Builder** :

```python
build_mode_c(
    metaphor_scene="A balance scale with thoughts piled on both pans",
    orange_accent="glow on the heavier pan",
)
```

**Anti-pattern Mode C** : ne JAMAIS forcer du orange tout-plat sur un
concept qui appelle d'autres couleurs (verre d'eau → bleu, feuille →
vert). Plutôt skip l'orange ou ajouter un mini-accent (étincelle en
coin).

## Anti-patterns (raise dans le validateur)

1. **Vocabulaire vague** : "stick figure", "person scratching",
   "brain illustration", "thought / concept / feeling" tout seul.
2. **Éléments mécaniques** : aiguilles d'horloge, jauges, boutons-
   avec-texte, écrans-affichant-chiffres → toujours hallucinent.
   Remplacer par sablier / calendrier / barre de progression.
3. **Texte dans l'image** : interdit en prompt ET en image — Klein
   hallucine systématiquement du texte.
4. **Couleurs hex multiples** : SAUF `#FF6A00`. Autres couleurs en
   mots ("blue", "warm orange"), JAMAIS en hex.
5. **Sur-spécification "réaliste"** : pas de "8K hyperdetailed",
   "photoreal", "cinematic lighting" — c'est un doodle.
6. **MAX 2 connecteurs** d'objets (with/and/alongside/plus/around)
   dans le concept slot. Klein hallucine à partir de 3.

Le validateur dans `shared.klein_prompt_recipe.validate()` détecte
tous ces patterns par regex et retourne la liste des violations.

## Modèle & params (LOCKED)

**Production (Klein 4B FP8 — DEFAULT)** :

```python
MODEL_PARAMS_PRODUCTION = {
    "model":     "flux-2-klein-4b-fp8.safetensors",
    "model_alias": "Klein 4B",
    "seed":      900,
    "steps":     4,
    "cfg":       1.0,
    "sampler":   "euler",
    "scheduler": "simple",
    "width":     1024,
    "height":    576,   # 16:9 production
    "expected_time_s_per_img": 6,
}
```

**Hero (Flux 2 Dev FP8 — opt-in pour thumbnails statiques)** :

```python
MODEL_PARAMS_HERO = {
    "model":     "flux2_dev_fp8mixed.safetensors",
    "model_alias": "Flux Dev",
    "seed":      900,
    "steps":     18,
    "cfg":       4.5,
    "sampler":   "euler",
    "scheduler": "simple",
    "width":     1024,
    "height":    1024,   # square hero crop
    "expected_time_s_per_img": 30,
}
```

Aucun de ces params ne se touche sans test A/B documenté + OK
explicite user.

## Workflow recommandé

### Pour une image one-off (developer flow)

1. Choisir le mode (B par défaut, sinon A ou C).
2. Importer le builder du module.
3. Renseigner les kwargs (subject/action/emotion/orange_element ou
   noun_phrase/orange_accent/color_accent).
4. Appeler `validate()` avant de gen.
5. Envoyer à ComfyUI via `Klein4BPromptBuilder.image()` +
   `MODEL_PARAMS_PRODUCTION`.

### Pour un batch (LLM agent flow)

**Aujourd'hui : Claude inline**, pas d'Ollama. Le user fournit la liste
de shots à Claude dans la conversation ; Claude rédige les concepts
(mode + kwargs) en JSON. L'agent légal `agents/klein_prompt_writer.py`
existe pour les cas Ollama mais est désactivé par directive user :
"N'utilise pas ollama et gemma — c'est toi qui remplace les LLMs
locaux, dernière fois que je te le dis."

Workflow concret :

1. User : "rédige les klein concepts pour v09 shots 1-116".
2. Claude lit script_<ep>.json + system prompt v3
   (`agents/klein_prompt_writer_system_v3.md`) → JSON 116 entries.
3. Claude écrit `/tmp/v09_concepts.json` puis :
   ```bash
   python scripts/apply_klein_recipe.py \
       --episode v09_intelligence \
       --concepts /tmp/v09_concepts.json \
       --channel Z --gen
   ```
4. Channel Z = canon recipe-driven output. PNGs auto-versionnés
   (_v2/_v3) si canonical existe.
5. Build page de review :
   ```bash
   python scripts/build_v09_selection_page.py --episode v09_intelligence \
       --recipe-only --auto-refresh --watch-pid <gen_pid> \
       --out projects/microlearning_youtube/output/<ep>/_selection.html
   ```
6. User reviewe dans viewer → ajustements ciblés.

### Validation gates (avant scaling 100+ images)

**Step C — reproduction du canon** (5 min)
- `python -m shared.klein_prompt_recipe --selftest` — reproduit 8 Mode A
  + 2 Mode B canon, valide les 10.
- `python scripts/generate_petitmalin_doodles.py --demo` — gen visuelle.
- User confirme reproduction OK.

**Step A — sample variés** (10 min)
- 10-15 shots couvrant hook/explication/technique/recap/cta.
- Claude inline rewrite + apply + gen Channel Z.
- Page de comparaison côte à côte (Z v2 + Z legacy + F historique).
- Critère pass : ≥ 80% des images valides au 1er coup.

**Step B — full episode regen** (opt-in user après Step A)
- Tous les shots → klein_prompt v3.
- Gen Channel Z _v2.
- Viewer review final.

## FAQ

**Q : Mode B vs Mode A — comment trancher ?**
A : "Est-ce qu'un icône / scène-objet suffirait ?" → si oui → B. Mode A
SEULEMENT quand une personne + émotion sont vraiment essentiels (gut
feel : sans personne ça communique mal).

**Q : Mode C — quand ?**
A : Très rare. Mode C quand NI personne NI icône simple ne marche, et
qu'une métaphore concrète élaborée (labyrinthe, balance, théière qui
déborde) traduit mieux l'idée.

**Q : J'ai un shot qui hésite entre orange et autre couleur — quoi faire ?**
A : Demande-toi si la couleur "appartient" au concept (eau bleue
appartient à l'eau ; pour un crown de victoire, l'orange est libre →
appartient à la DA). Si la couleur appartient au concept → utiliser
cette couleur via `color_element` / `color_accent`. Sinon → orange.

**Q : Combien de shots maximum sans orange dans un épisode ?**
A : Roughly 30-40% peuvent skipper l'orange. Mais ≥ 60% des images
DOIVENT garder orange visible (signature DA). Si tu te retrouves avec
75% sans orange → trop loin, rebascule.

**Q : Le validator raise sur un prompt humain, quoi faire ?**
A : Lire la regex + raison. Souvent : (a) "stick figure" → préciser
le sujet, (b) "with X with Y with Z" → enlever un connecteur, (c)
hex non-canon → utiliser mot de couleur. Ne jamais désactiver le
validateur.

**Q : Pourquoi pas Ollama / Gemma pour le batch ?**
A : Directive durable du user (2026-05-29) : "N'utilise pas ollama et
gemma — c'est toi qui remplace les LLMs locaux, dernière fois que je
te le dis !". Claude inline conserve le contrôle qualité shot par
shot et évite les dérives silencieuses des LLMs locaux.

## Références code

- `shared/klein_prompt_recipe.py` — module canon (3 builders +
  validator + selftest + dual MODEL_PARAMS).
- `agents/klein_prompt_writer_system_v3.md` — system prompt LLM v3
  (Mode B priority + couleurs naturelles).
- `agents/klein_prompt_writer.py` — agent (Ollama legacy, DEPRECATED,
  Claude inline preferred).
- `scripts/apply_klein_recipe.py` — applique kwargs JSON → script +
  `--gen` optionnel.
- `scripts/build_v09_selection_page.py` — page de review multi-version
  / multi-channel (badges mode couleur A=orange B=bleu C=vert,
  auto-refresh + watch-pid).
- `scripts/batch/generate_images_fe.py` — runner ComfyUI (Channel Z =
  canon recipe-driven, auto-version `_v2` _v3...).
- `scripts/generate_petitmalin_doodles.py` — CLI batch (`--demo`
  reproduit les 8 canon).

## Historique

- **2026-05-29 (v3)** : refondu après itération massive v09 (116 shots).
  - Mode B = default (~55%) au lieu de Mode A.
  - MAX 2 objets / image (était implicite, maintenant enforced).
  - Couleurs naturelles permises (bleu eau / jaune lumière / vert
    nature) via `color_element` / `color_accent`.
  - Suffix "no arrow, no clock" ajouté.
  - LLM = Claude inline. Ollama deprecated.
  - Connector regex refined — `in front of` / `beside` / `behind` /
    `next to` exclus (positional, pas object-introducing).
  - Channel Z = canon recipe-driven output.
- **2026-05-28** : extraction canon depuis 8 thumb_right user-validés
  + shots 34/111. Création module `shared/klein_prompt_recipe.py`.
  Première version (orange always-present + mode-adaptive).

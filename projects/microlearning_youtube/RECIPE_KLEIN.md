# RECIPE_KLEIN — Petit Malin doodle prompts canon

**Source of truth** for Klein 4B / Flux 2 Dev FP8 doodle image prompts.
The Python implementation lives at `shared/klein_prompt_recipe.py` —
this document is the human-readable spec it implements.

## Pourquoi

On veut sortir de la boucle "regen → review → regen". Objectif :
**bon prompt → bonne image du premier coup**, à l'échelle (100+ images
par épisode).

Le recipe est extrait de 2 corpus user-validés :

1. **8 images thumb_right** (`output/v04_confiance/thumb_right_proposals/
   klein/*.png`) — phrases longues, orange tissé central. Mode A.
2. **2 v09 shots** (`segments/v09_intelligence/shot_034_flux_F_v2.png`,
   `shot_111_flux_F_v2.png`) — noun phrases courtes, pas de orange,
   Klein peint les couleurs naturelles. Mode B.

User feedback canonique (2026-05-28) :

> "J'aime le fait que de la couleur soit introduite, pas nécessairement
> celle de la DA (même si notre orange doit être très présent, il a un
> rôle particulier pour nous). Bon prompt, bonne image."

## Scaffold (LOCKED)

Tous les prompts utilisent ce squelette :

```
Simple flat illustration, white background.
<MODE-SPECIFIC CONCEPT>
Minimalist clean doodle style, thick outlines, no text.
```

Tous incluent `Orange (#FF6A00)` avec un dosage qui dépend du mode
(always-present rule).

## Mode A — HERO (identité / personnage / émotion)

**Quand** : ~26% des shots. Personnage actif avec arc émotionnel — hooks,
sections-transitions, CTAs, moments de victoire/affirmation. Phrases
clés script : "tu te lèves", "t'es debout", "fier", "victoire",
"reprends".

**Structure** :

```
Simple flat illustration, white background.
A {subject} {action} with {emotion}.
Orange (#FF6A00) {orange_element} {tied_to_subject}.
Minimalist clean doodle style, thick outlines, no text.
```

**Orange = élément central tissé** : crown, glow, aura, shield, spotlight,
sunrise, energy sparks, lion shadow, cape. Doit décrire un émetteur /
accessoire / aura attaché au sujet — pas un fond plat orange.

**Exemples canon** (les 8 thumb_right) :

| Slug | Concept |
|------|---------|
| 01_power_pose | A confident person standing tall + hands-on-hips + chest out + smile + glow radiating |
| 02_crown_head | A smiling person with crown floating above + warm aura |
| 03_mirror_thumbsup | A person + reflection in a mirror + thumbs up + glow on reflection |
| 04_shield_chest | A person holding a shield + energy radiating |
| 05_stage_spotlight | A confident person on stage + arms wide + spotlight from above |
| 06_fist_pump | A person doing a fist pump + energy sparks from raised fist |
| 07_mountain_top | A person on mountain peak + arms raised + sunrise behind |
| 08_lion_shadow | A person standing tall + casting a large lion shadow |

**Builder** :

```python
from shared.klein_prompt_recipe import build_mode_a

p = build_mode_a(
    subject="A confident person standing tall",
    action="with hands on hips in a power pose",
    emotion="chest out, big smile",
    orange_element="glow radiating from their body",
)
```

## Mode B — ICON (symbole autonome)

**Quand** : ~14% des shots. Symbole pur, peu de narratif (numérotation,
list-card intros, hashtags, signe-numéro-N).

**Structure** :

```
Simple flat illustration, white background.
A {specific_noun_phrase_8-15_words} with subtle orange (#ff6a00) accent.
Minimalist clean doodle style, thick outlines, no text.
```

**Orange = discret** : "with subtle orange (#FF6A00) accent" — petit signal
DA sans dominer la composition. Klein peint le reste selon le contexte
(bleu pour eau, vert pour nature, etc.).

**Exception** : si le concept est purement bleu/blanc/naturel (iceberg
pur océan, ciel pur), passer `orange_accent=None` pour laisser Klein
respecter la palette naturelle. Justifie au cas par cas — par défaut
on garde l'accent.

**Exemples canon** (validés par user) :

| Slug | Concept | orange_accent |
|------|---------|---------------|
| v09_s34_iceberg | Deep ocean iceberg below surface | None (Klein peint bleu eau + bleu clair) |
| v09_s111_sponge | Sponge icon emotional | None (Klein peint bleu) |

**Builder** :

```python
from shared.klein_prompt_recipe import build_mode_b

# Avec accent orange (par défaut)
p = build_mode_b(noun_phrase="A large hourglass with sand flowing through")

# Sans accent (pour les concepts pure-context-color)
p = build_mode_b(
    noun_phrase="Deep ocean iceberg below surface",
    orange_accent=None,
)
```

## Mode C — METAPHOR (analogie physique pour concept abstrait)

**Quand** : ~60% des shots — le mode dominant. Concept abstrait
illustré par un objet/scène concret(e).

**Structure** :

```
Simple flat illustration, white background.
A {concrete_drawable_metaphor}, {narrative_hint}.
Small Orange (#FF6A00) {accent_element}.
Minimalist clean doodle style, thick outlines, no text.
```

**Orange = accent optionnel** : un élément secondaire en orange (flèche,
point d'idée, contour d'un objet, étincelle, halo léger). Si la
métaphore porte mal le orange (iceberg pur, océan), `orange_accent=None`
et laisser Klein peindre naturellement.

**Anti-pattern Mode C** : ne JAMAIS forcer du orange tout-plat sur un
concept qui appelle d'autres couleurs (verre d'eau → bleu, salade →
vert). Plutôt skip l'orange ou ajouter un mini-accent (étoile en coin).

**Exemples canon** (mix v09 working + reformulations) :

| Concept | Métaphore | Orange accent |
|---------|-----------|---------------|
| Procrastination | "A complex maze puzzle viewed from above" | "arrow pointing toward the centre" |
| Confiance vs doute | "A balance scale with thoughts on each side" | "glow on the heavier side" |
| Mémoire qui efface | "An old eraser rubbing out chalk marks on a blackboard" | None (laisser noir/blanc naturel) |
| Surcharge mentale | "An overflowing teacup with steam rising" | "small flame under the cup" |

**Builder** :

```python
from shared.klein_prompt_recipe import build_mode_c

p = build_mode_c(
    metaphor_scene="A complex maze puzzle viewed from above",
    narrative_hint="(searching for the exit)",
    orange_accent="arrow pointing toward the centre",
)
```

## Anti-patterns (raise dans le validateur)

1. **Vocabulaire vague** : "stick figure", "person scratching",
   "brain illustration", "thought / concept / feeling" tout seul.
   → Toujours préciser la scène ou nommer un élément concret.

2. **Éléments mécaniques** : aiguilles d'horloge, jauges, boutons-avec-
   texte, écrans-affichant-chiffres → toujours hallucinent.
   → Remplacer par sablier, calendrier, barre de progression simple.

3. **Texte dans l'image** : interdit dans le prompt ET interdit comme
   contenu d'image (Flux/Klein hallucinent toujours du texte).

4. **Couleurs hex multiples** : SAUF `#FF6A00`. Autres couleurs en
   mots ("blue", "warm orange"), JAMAIS en hex.

5. **Sur-spécification "réaliste"** : pas de "8K hyperdetailed
   photoreal", "cinematic lighting", "realistic person" — c'est un
   doodle, pas une photo.

6. **Trop d'éléments** : 1 sujet + 1 orange element (Mode A), 1
   métaphore + 1 accent (Mode C). Pas de scène avec 5 personnages.

Le validateur dans `shared.klein_prompt_recipe.validate()` détecte tous
ces patterns par regex et retourne la liste des violations.

## Modèle & params (LOCKED)

```python
MODEL_PARAMS = {
    "model":     "flux2_dev_fp8mixed.safetensors",
    "seed":      900,
    "steps":     18,
    "cfg":       4.5,
    "sampler":   "euler",
    "scheduler": "simple",
    "width":     1024,
    "height":    1024,
}
```

Aucun de ces params ne se touche sans OK explicite user. Le seed=900
est le canon production channel F.

## Workflow recommandé

### Pour une image one-off (developer flow)
1. Choisir le mode (A/B/C) selon le concept.
2. Importer le builder du module.
3. Renseigner les kwargs (subject/action/emotion/orange_element).
4. Appeler `validate()` avant de lancer la gen.
5. Envoyer à ComfyUI via `Flux2PromptBuilder.image()` + `MODEL_PARAMS`.

### Pour un batch (>10 images) — LLM agent flow
1. Préparer la liste `[(shot_id, shot_text, section, emotion?), ...]`.
2. Appeler `agents.klein_prompt_writer.write_for_shots(shots)`.
3. Pour chaque shot l'agent :
   - choisit le mode (heuristique + LLM)
   - écrit le concept + l'orange element
   - assemble via le builder
   - valide via `assert_valid()`
4. Récupérer la liste des `klein_prompt` finalisés.
5. Persister dans `script_<ep>.json` (champ `klein_prompt` +
   `klein_prompt_version` + backup en `klein_prompt_prev_<n>`).
6. Lancer `scripts/batch/generate_images_fe.py` qui lit le champ.

### Validation gates (avant scaling 100+ images)

**Step C — reproduction du canon** (5 min)
- `python scripts/generate_petitmalin_doodles.py --demo`
- Compare visuellement avec les 8 thumb_right originaux
- User confirme reproduction OK

**Step A — sample 15 v09** (10 min)
- 5 Mode A + 5 Mode B + 5 Mode C couvrant hook/explication/technique/recap/cta
- Agent rewrite + regen
- User review dans viewer dédié
- Critère pass : ≥12/15 valides au 1ᵉʳ coup

**Step B — full v09 regen** (opt-in user après Step A)
- Agent rewrite 116 shots → `klein_prompt_v3`
- generate_images_fe regen → `_v3.png`
- Storyboard review

## FAQ

**Q : Mode B vs Mode C — comment trancher ?**
A : Mode B si le shot est un SYMBOLE pur (signe numéro 3, hashtag, icône
de catégorie). Mode C si c'est une MÉTAPHORE physique pour un concept
abstrait. En cas de doute → Mode C (mode dominant ~60%).

**Q : L'orange-accent en Mode B/C ne crée-t-il pas un orange parasite ?**
A : "subtle" et "small" dans les prompts limitent. Si le rendu Klein
laisse trop d'orange sur un concept inadapté, passer `orange_accent=None`
et laisser Klein peindre naturellement.

**Q : Faut-il préciser des couleurs (blue, green) ?**
A : Seulement en Mode C/B comme indication contextuelle ("blue ocean
water", "green forest leaves"). Klein interprète mieux les couleurs en
mots qu'en hex. Le hex est réservé à `#FF6A00`.

**Q : Quoi faire si le validateur raise sur un prompt humain ?**
A : Lire la regex qui a matché + lire la "raison" associée. Corriger le
vocabulaire (souvent vague). Ne jamais désactiver le validateur.

**Q : Le seed/cfg peuvent-ils être modifiés ?**
A : NON sans test A/B documenté + OK user. Le canon seed=900 vient d'un
batch de production canalisé sur tous les épisodes channel F.

## Références code

- `shared/klein_prompt_recipe.py` — module canon (builders + validator + selftest)
- `shared/workflow_builder.py::Flux2PromptBuilder.image()` — workflow ComfyUI
- `shared/comfyui_pool.py` — dispatch dual-GPU
- `scripts/batch/generate_images_fe.py` — runner (lit `klein_prompt` dans le script)
- `scripts/generate_petitmalin_doodles.py` — CLI batch (`--demo` reproduit les 8 canon)
- `agents/klein_prompt_writer.py` — LLM auto-writer (TODO Task #383)

## Historique

- **2026-05-28** : extraction canon depuis les 8 thumb_right user-validés
  + shots 34/111. Création module `shared/klein_prompt_recipe.py`.
  Décision : orange always-present + mode-adaptive (Mode A central,
  Modes B/C accent). RÈGLE ABSOLUE ajoutée dans CLAUDE.md.

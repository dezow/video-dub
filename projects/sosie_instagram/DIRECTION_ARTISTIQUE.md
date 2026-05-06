# Direction Artistique — Sosie Instagram

> ⚠ **PIVOT MAJEUR 2026-05-06** — on n'utilise PLUS Flux pour générer des images de sosie.
> L'utilisateur fournit ses **vraies photos** (lui ou un sosie amateur consentant), Claude génère
> uniquement la couche **meta** (bio, nom, handle, email, captions). Plus de char_block, plus de
> Flux, plus de prompts scène. Voir section "APPROCHE 2026-05-06" ci-dessous.
>
> Les anciens travaux (V7 Brigitte / V4 JUL Flux research-grounded) sont **archivés** dans
> `personalities/_archive_ai_generated_2026-05/` pour traçabilité historique.

## APPROCHE 2026-05-06 — User-provided photos + AI-generated meta

### Principe

L'utilisateur fait **l'identité visuelle** (vraies photos d'une vraie personne, lui ou un sosie
amateur consentant). Claude fait **l'identité narrative** (compte qui ressemble à un vrai compte
Insta de fan-sosie français : bio crédible, captions first-person Insta-style, hashtags
marqueurs, ton vernaculaire de la région du célèbre ciblé).

### Workflow

1. **User crée le persona** : "fais-moi une persona sosie de [CELEB], pseudo style [Joules/Jules/...]"
   → Claude écrit `personalities/<persona_id>.json` avec `lookalike_target`, `account` (display_name,
   handle, bio, contact_email, principle), `tone_guidelines` (vocab, hashtags, géo, emoji caps).

2. **User dépose photos** dans `segments/<persona_id>/photos/` (noms libres).

3. **User demande caption** : "ajoute la photo X, c'est moi qui [contexte]" → Claude lit l'image
   (Read tool), interprète la composition/expression/lieu, écrit caption first-person + hashtags.
   CLI helper : `scripts/generators/sosie_persona_add_photo.py`.

4. **User valide** chaque entrée. Marquer `"validated": true` une fois OK pour publication.

### Schema

Voir `personalities/_TEMPLATE.json` + `personalities/_TEMPLATE.md`.

### Tone par target (à enrichir au fil des personas)

| Target | Vocab | Hashtags |
|---|---|---|
| **JUL** | wesh, frérot, ouais ouais, 13013, OM, planète mars, claquettes-chaussettes, OVNI | #DOREDEPLATINE #OM #Marseille #13 |
| **Booba** | OKLM, sale, Boulbi, le DUC, on a mis K.O. | #Booba #OKLM #Boulbi #92 |
| **Aya Nakamura** | djadja, pookie, gangsta, chéri, paris-bamako | #Aya #Djadja #Pookie |
| **Brigitte M.** (cas senior) | absolument, à la française, Tuileries | #SosieParodie (pas de polit.) |

### Caption guidelines (first-person classic Insta FR)

- Ton ultra casual, comme si on postait sur SON propre compte
- Longueur : 25-200 chars (médiane 70-120)
- 1-3 emojis (max 5 sur posts vibes)
- 3-8 hashtags à la fin, dont 2-3 marqueurs persona (ex: `#DOREDEPLATINE` toujours sur JUL-fan)
- Première personne ("moi", "j'ai", "on a")
- **Pas de méta-réflexion sosie** dans la caption — la bio le dit déjà, on reste in-persona
- Géo-tag implicite quand pertinent ("13013", "Vélodrome", "Calanques")
- Varier longueur/ton/structure entre captions consécutives → pas de uniformité robot
- ❌ Captions ChatGPT-style ("Magnifique journée pleine de soleil et de bonheur")
- ❌ Hashtags >8 = tag-spam visible
- ❌ Mentionner que c'est un compte sosie/parodie dans la caption

### Premier persona créé : `joules` (sosie JUL)

`personalities/joules.json`. Photos à déposer dans `segments/joules/photos/`. Bio + handle +
email + principle déjà rédigés. `photos: []` vide, à remplir au fur et à mesure.

---

## ARCHIVE — APPROCHE 2026-04-30 (Flux research-grounded, abandonnée 06/05)

> Document précédent : V7 = canon Brigitte / V4 = canon JUL — tous deux research-grounded,
> prompt-only, anti-glossy. Algos PuLID / RefLatent / face-swap abandonnés (dégradent).
> Personalities archivées dans `personalities/_archive_ai_generated_2026-05/`.

## Règles transverses (cross-personas, à respecter pour tous les sosies futurs)

### Anatomie & feedback discipline (post user-feedback 2026-04-30 JUL)
- **Ne pas inventer de marques sur le visage** (grain de beauté, dot under eye, freckles, moles) — risque hallucination Flux 2 amplifié si char_block les mentionne. Préférer "clean smooth skin, no marks of any kind".
- **Tatouages locked OU aucun** — soit on définit explicitement N tatouages spécifiques toujours-les-mêmes (et on les répète à l'identique), soit on dit "NO tattoos visible" partout. JAMAIS de descripteurs génériques type "subtle forearm tattoos" qui font halluciner Flux à chaque gen.
- **Calibration corpulence précise** — utiliser unités explicites ("+10 kg above ideal"), pas adjectifs vagues ("chubby", "embonpoint"). Plus une formule "NOT slim NOT athletic NOT overweight NOT obese" que des adjectifs positifs seuls.
- **Char_block court > char_block bloated** — viser 2000-3000 chars max, pas 5000+. Empiler les négations à chaque feedback user fait gonfler le prompt sans améliorer le résultat. **Re-écrire from scratch** plutôt qu'ajouter des `NO X NO Y` à la fin.

### ⚠ CRITIQUE — Purger les prompts SCÈNES des descripteurs anatomiques (2026-04-30 JUL V4)
**Problème observé** : char_block V4 disait `NO tattoos NO gold chain`, MAIS les prompts de scène (écrits sous V2 quand on avait des tats explicit) contenaient encore "dark forearm tattoos visible", "thin gold chain at neck", "stud earring". Flux 2 lit l'union `char_block + scene_prompt` et obéit aux mentions de scène — donc tats/chains revenaient.

**Règle** : tous les **traits anatomiques** (build, tatouages, bijoux, marques visage, coiffure) DOIVENT être pilotés UNIQUEMENT par le `character_block` au top du prompt. Les prompts SCÈNES ne décrivent QUE :
- Le décor / lieu / éclairage
- L'action (geste, posture, expression)
- Les vêtements/accessoires spécifiques à cette scène (cap, sneakers, drink in hand, etc.)
- La composition cadrage

**Jamais** dans les prompts scène : "dark forearm tattoos visible", "thin gold chain", "stud earring", "scruff visible", "tan visible". Ces traits sont GÉRÉS par le char_block et répéter les renforce les hallucinations.

**Helper script** : `projects/sosie_instagram/scripts/purge_scene_anatomy.py` (à écrire) — find/replace patterns sur tous les `posts[].prompt` d'un personality.json. Pattern utilisé pour JUL 30/04 :
```
patterns = [
  r",?\s*dark\s+forearm\s+tattoos[^,.]*",
  r",?\s*(?:a\s+)?thin\s+gold\s+chain[^,.]*",
  r",?\s*(?:small\s+)?(?:silver\s+)?stud\s+earring[^,.]*",
  ...
]
```

Validé sur JUL test_18 BBQ + test_31 basketball + test_05 pizzeria post-purge V4 v2 — **0 tats 0 chains 0 marks délivrés correctement**.

### Viewer (cross-personas)
- **Sort posts par mtime desc** (newest first) — implémenté dans `generate_sosie_page_html()`.
- **Section archive collapsible en bas** — les variantes/itérations rejected vont dans `<details>` fermé par défaut. Convention :
  - Champ `viewer_keepers` à la racine du `personality.json` : liste de `{post_id, variant_id}` (variant_id null = default).
  - Tout ce qui N'EST PAS dans keepers → archive section. Si pas de `viewer_keepers` → tout en main (back-compat).
  - Implémenté `storyboard_viewer.py` 2026-04-30.

## Concept

Comptes Instagram parodiques de **sosies** de personnalités publiques.
Le ressort comique = contraste entre le statut (président, CEO, milliardaire) et
les situations mises en scène façon compte d'influenceur (selfies curated,
brunch, OOTD, GRWM, etc.).

Les images doivent ressembler à de **vraies photos d'influenceur** (pas amateur
snapshot mais lifestyle aspirationnel), et le visage doit ressembler très
fortement au modèle réel (sosie, pas générique).

## Principes de prompt

### 1. Physique nominatif assumé (v4) — sosie pas générique

⚠ **Renversé depuis la v1** : on nomme **explicitement** la personne dans
le prompt (`"Brigitte Macron, the wife of French President Emmanuel Macron..."`)
+ on martèle ses traits iconiques signature. La v1 disait "jamais nominatif"
mais la ressemblance était insuffisante.

Le `character_block` au top du `personality.json` est inséré verbatim au début
de chaque prompt. Il combine :
- nom + rôle ("Brigitte Macron, the wife of...")
- traits physiques iconiques exacts (bob platinum, eyes blue, etc.)
- formule "photo-accurate to her real-life public appearances"

✅ Pousse fort sur la ressemblance au prompt-level.
✅ Le caractère parodique est porté au **niveau projet/compte** (bio Insta
   "🎭 compte parodique", watermark, captions fictionnelles), pas au prompt.
✅ Voir `CHARTE_ETHIQUE.md` pour le cadre légal de cet override.

### 2. Esthétique "vraie photo Insta de gonzesse" (depuis 2026-04-28)

⚠ **Pivot v3 → final** : on n'est plus sur "candid amateur snapshot mundane",
on vise **lifestyle aspirational curated** (cf. les vrais comptes
d'influenceurs).

Tous les prompts incluent :
- `shot on iPhone 15 Pro Max` (toujours)
- `ultra-realistic 8K photograph` + précision lumière (`golden afternoon light`,
  `soft morning window light`, `warm cafe candlelight`, etc.)
- `shallow depth of field with X in sharp focus and Y in creamy bokeh`
- `lifestyle aesthetic, curated but candid, slight diagonal angle`
- `photorealistic skin texture with natural fine lines and subtle warmth`

Le négatif explicite : `glamorous magazine editorial, studio lighting, plastic
skin, smooth filter, runway, official press portrait`.

### 2bis. Pas de texte/marques visibles dans l'image (no_text_rule)

⚠ Flux 2 hallucine du texte garbled sur tout panneau / étiquette / journal /
badge. **Tous les prompts purgent les éléments texte-bait** :

❌ Ne JAMAIS mentionner dans un prompt :
- titres de journaux/magazines visibles
- logos de marques avec texte
- panneaux de prix, ardoises, panneaux de gare
- titres de livres visibles
- écrans avec texte ("JOURNAL 20H" sur TV)
- enseignes de boutiques

✅ Utiliser des descriptions **sans texte** :
- "a folded newspaper" (pas "Le Figaro")
- "a vintage hardcover novel" (pas un titre)
- "a luxury Parisian boutique" (pas "Hermès flagship")
- "a paper shopping bag in orange with brown ribbon" (pas "Hermès bag")

À la fin de chaque prompt : ajouter explicitement **`NO visible text or signage
anywhere in the frame.`** (les modèles de diffusion lisent mal la négation
mais ça AIDE quand même un peu).

### 3. Décors banals français

Marques et lieux qui crèvent l'illusion glamour :
- **Supermarché** : Carrefour, Auchan, Monoprix, Lidl, Action
- **Salle de bain** : Mixa, Garnier, IKEA, Castorama
- **Sport** : Decathlon Domyos, Gare du Nord, RN nationale
- **Bouffe** : McDo, Burger King, KFC, kebab, Maxi Best Of, sushi Carrefour
- **Voyage** : Gare de Lyon, Relay, suitcase générique, plage galets PACA
- **Maison** : canapé IKEA, vieux radiateur fonte, parquet rayé, TF1 en fond

### 4. Tenues anti-glamour ou chic-mais-banal

- Pyjama, robe de chambre, vieux survêtement, claquettes-chaussettes
- Tailleur classique mais dans contexte mundane (laverie en blazer = comique)
- Blazer + slim + baskets sales

### 5. Émotions justes

- Influenceur typique : **half-smile self-conscious**, lips slightly pursed,
  chin tilted, eyes-to-camera-but-not-quite
- Jamais sourire de campagne ou pose officielle
- Émotion variée : ennui léger, fatigue authentique, agacement, indifférence,
  satisfaction discrète

### 6. Composition Instagram standard

- **Format** : 1080×1352 (4:5 portrait), feed Insta natif
- **Selfies à la main** : phone visible dans miroir ou bras tendu
- **Flat-lay** : top-down, mains manucurées dans le cadre
- **POV** : main + objet (volant, chopsticks, café), pas de visage
- **Couple/duo** : visage du sosie + partenaire cropé/profil
- **GRWM** : visage zoomé, miroir vanity, makeup éparpillé

## Anatomie type d'un prompt

```
[Format spec : "Vertical 4:5 Instagram-style ... iPhone ... 8K candid"]
[Personne : bloc physique identique pour cette personnalité]
[Action / pose : verbe d'action + détails de positionnement]
[Tenue : description vestimentaire complète]
[Décor : lieu détaillé + objets visibles dans le cadre]
[Lumière : type + qualité + couleur]
[Métadonnées photo : "off-center", "motion blur", "back-of-phone reflection",
                     "harsh flash hotspot", etc.]
[Texture peau : "visible pores", "fine lines", "no smoothing filter"]
```

Longueur cible : 400-700 caractères pour la richesse, mais pas plus de ~1000
(au-delà Flux 2 commence à perdre des éléments).

## Negative prompt standard

```
glamorous, professional photo, magazine editorial, studio lighting, perfect skin,
flawless, model pose, runway, fashion photography, beauty shot, smooth skin,
perfect makeup, posed for camera, presidential portrait, formal stage, podium,
suit and tie, official photograph
```

## Paramètres modèle

- **Modèle** : `flux2_dev_fp8mixed` (le seul photoréaliste de qualité dispo)
- **Resolution** : 1080×1352 (4:5 Insta natif)
- **Seed** : `9090` par défaut (changé depuis 4242 le 27/04 — ancien seed verrouillait
  une composition avec frange systématique sur post_01)
- **Steps** : 28
- **CFG** : 3.5
- **Sampler** : euler / scheduler simple (defaults Flux 2)

## Identity-preservation tooling — état + contraintes hardware

Pour la cohérence du visage **inter-scènes** (~30 posts du même persona),
plusieurs techniques sont possibles. Hardware = **RTX 3090 24 GB** /
Linux Ubuntu 22.04 :

| # | Technique | Hardware fit (3090 24 GB) | Identity quality | État |
|---|-----------|---------------------------|------------------|------|
| 1 | **PuLID-Flux2** single-ref (face embedding + cross-attention injection) | ✅ ~16 GB VRAM | ~85-90% | **Installé** + testé v1 27/04 + v2 30/04 |
| 1b | **PuLID-Flux2 multi-ref** (chaining `ApplyPuLIDFlux2` séquentiel, identity averaging) | ✅ idem (CPU-side, no extra VRAM) | ~90-93% (stabilise contre lighting bias) | **Implémenté** 30/04 dans `Flux2PuLIDPromptBuilder.image(ref_image_filenames=[...])` |
| 2 | **Flux 2 ReferenceLatent** (multi-image latent fusion, natif BFL) | ✅ ~14 GB VRAM | ~70-80% (style+face mixés, bleed lighting) | Installé, jugé inférieur à PuLID 30/04 |
| 3 | **Face-swap post-gen** (InsightFace `inswapper_128.onnx`) | ✅ ~2 GB VRAM (CPU-friendly) | ~98% identity, mais qualité du blend dépend angle/expression | **TODO** — Test C en cours 30/04 |
| 4 | **ControlNet face landmarks** (mediapipe/dlib → ControlNet pour Flux 2) | ✅ si CN Flux 2 dispo | Stabilise géométrie visage (proportions yeux/nez/bouche) | **À explorer** quand un CN Flux 2 stable sortira (experimental fin 2025) |
| 5 | **LoRA fine-tuning Flux 2 Dev** (train un adapter perso) | ❌ **OOM hard** — 2× 48 GB GPUs requis (FSDP2/DeepSpeed) | ~95% (best) | **Pas faisable localement** — voir options cloud ci-dessous |
| 5b | **LoRA fine-tuning Flux 2 Klein 4B** (alternative légère) | ✅ ~12 GB bf16 / 8 GB int8 | ~90% mais moins photoreal que Dev (Klein = stylisé/illustration-leaning, no guidance embeddings) | **Faisable** sur 3090, mais ROI discutable pour photoreal Insta |

### ⚠ LoRA training Flux 2 Dev — vérifié infaisable sur 3090 (audit 2026-04-30)

Source : [SimpleTuner FLUX2.md](https://github.com/bghira/SimpleTuner/blob/main/documentation/quickstart/FLUX2.md)

**Component breakdown Flux 2 Dev pendant training :**
- Mistral-3 text encoder 24B : 48 GB (bf16) / 24 GB (int8) / 12 GB (int4)
- Flux 2 Transformer 32B : 24 GB (bf16) / 12 GB (int8) / 6 GB (int4)
- VAE + overhead : 4 GB
- **Total minimum** : 22 GB en INT4-très-agressif, jusqu'à 76 GB+ en bf16

**Ce que dit SimpleTuner officiellement :**
- Minimum recommandé : **2× 48 GB GPUs avec FSDP2 ou DeepSpeed**
- Best : 4× H100 80 GB avec fp8-torchao
- "Multi-GPU distributed training is essentially required for FLUX.2-dev"

→ Conclusion : **NE PAS tenter LoRA Flux 2 Dev sur 3090 24 GB**. Même
en int4 le plus agressif (qualité dégradée), 22 GB c'est **borderline OOM**
au 1er batch et la qualité finale serait sous PuLID.

### Options réalistes pour LoRA quand on aura plus de GPU

1. **Cloud one-shot** (immédiatement possible) — louer 1× A100 80 GB ou H100 80 GB
   sur RunPod / Vast.ai (~$1-3/h × 4-6h training = **$5-20 par LoRA**), download
   le `.safetensors` final (~300-600 MB), use locally with our 3090 inference.
   C'est l'approche pragmatique : **un seul LoRA par persona** suffit pour un
   compte Insta complet.
2. **Upgrade GPU** (plus tard, hardware) :
   - **A6000 48 GB** (~3-4 K€ used) → enables Flux 2 Dev LoRA solo
   - **2× RTX 4090 24 GB** (~3 K€) → FSDP2 multi-GPU, fit minimum SimpleTuner
   - **RTX 5090 32 GB** (~2 K€ MSRP 2025) → solo-card LoRA Flux 2 Dev possible si int8
3. **Klein 4B LoRA** (fallback maintenant, pas reco) — fit sur 3090 mais
   Klein est plus stylisé que Dev, moins adapté à du photoréalisme Instagram.
   Réservé aux usages illustratifs (microlearning).

### Hierarchy d'attaque pour identity-preservation (à appliquer dans cet ordre)

1. ✅ **Test A — short-prompt + low PuLID strength** (en cours 30/04) — strip
   le `character_block` à un anchor minimal (`character_block_MIN`) +
   `--pulid-strength 0.5/0.7/0.9` × ref Wikipedia 2.25 MP.
   Hypothèse : descripteurs textuels du visage diluent l'embedding via cross-attention.
2. ✅ **Test B — multi-ref PuLID averaging** (en cours 30/04) — chain 2-3 refs
   dans `Flux2PuLIDPromptBuilder` pour stabiliser contre le bias d'éclairage
   d'une seule photo. Implémenté via `ref_image_filenames=list`.
3. ✅ **Test C — face-swap post-gen** (en cours 30/04) — InsightFace
   `inswapper_128` sur scène générique. **Approche production de référence**
   pour 99% des comptes Insta sosies fonctionnels.
4. ⏳ **Test D — LoRA cloud** (futur, quand on a budget cloud ou nouveau GPU) —
   train Brigitte LoRA sur 15-30 refs en cloud, use locally. Gold standard.
5. ⏳ **Test E — ControlNet face landmarks** (futur, quand CN Flux 2 mature) —
   force la géométrie du visage tout en laissant le style libre.

### TODO LoRA quand budget GPU/cloud arrive

- [ ] Constituer dataset Brigitte 15-30 photos (Wikimedia + Getty + Insta réel),
      cropper centré visage 1024×1024, captioner au format SimpleTuner
- [ ] Choisir cloud provider : RunPod (interface CLI simple, $1.5/h A100) ou
      Vast.ai (moins cher, plus brut)
- [ ] SimpleTuner config : Flux 2 Dev FP8, rank 16-32, LR 1e-4, 2000-3000 steps
- [ ] Output : `workspace/.cache/comfyui/loras/brigitte_macron_v1.safetensors`
- [ ] Workflow builder : ajouter `Flux2WithLoraPromptBuilder` (LoraLoader avant KSampler)

### Outils installés

```
workspace/.cache/comfyui/pulid/pulid_flux2_klein_v2.safetensors        (1.36 GB)
workspace/.cache/comfyui/insightface/models/antelopev2/*.onnx          (5 fichiers, 428 MB)
workspace/.cache/comfyui/.cache/huggingface/                            (EVA-CLIP auto-DL ~800 MB)
comfyui/custom_nodes/ComfyUI-PuLID-Flux2/                               (clone iFayens)
.venv_comfyui : insightface 0.7.3, open_clip 3.3.0, onnxruntime-gpu 1.23.2 + provider CUDA
```

Les nodes PuLID enregistrés dans ComfyUI :
`PuLIDInsightFaceLoader`, `PuLIDEVACLIPLoader`, `PuLIDModelLoader`,
`ApplyPuLIDFlux2`, `PuLIDFacePreview`.

### Workflow builder Python

`shared/workflow_builder.py` :
- `Flux2PromptBuilder` — workflow standard sans identity-preservation
- `Flux2PuLIDPromptBuilder` — variante avec PuLID (chaîne `LoadImage →
  PuLIDInsightFaceLoader + PuLIDEVACLIPLoader + PuLIDModelLoader → ApplyPuLIDFlux2`
  inséré entre UNETLoader et KSampler)
- `Flux2RefLatentPromptBuilder` — **TODO Phase C** — multi-ref via
  `LoadImage → ImageScaleToTotalPixels → VAEEncode → ReferenceLatent → KSampler`

`projects/sosie_instagram/scripts/generate_sosie_post.py` accepte :
- `--pulid-ref FILENAME` (depuis `_pulid_refs/` ou `_pulid_refs/v*/`) → route vers Flux2PuLIDPromptBuilder single-ref
- `--pulid-refs CSV` (e.g. `ref2_wikipedia_*.png,ref1_jdf_*.jpg`) → route vers Flux2PuLIDPromptBuilder multi-ref (chained ApplyPuLIDFlux2)
- `--pulid-strength FLOAT` (default 1.0). Recommandé **0.5-0.8 pour réduire le bleed** style/lumière (audit 30/04)
- `--reflatent-ref FILENAME` → route vers Flux2RefLatentPromptBuilder (jugé inférieur à PuLID 30/04)
- `--reflatent-megapixels FLOAT` (default 1.0)
- `--variant ID` / `--all-variants` — sélectionne un `character_block` parmi les variants[] (V1-V8 historiques + **MIN** + **MED** depuis 30/04)

## Itération

Chaque prompt est versionné dans `personality.json` :
- v1 = prompt initial
- v2, v3, ... = ajustements après review user
- Garder TOUTES les versions ; le verdict final pointe sur la meilleure.

## Lineage

Pour chaque image générée, écrire dans `segments/{personality}/_manifest.json` :
- `prompt_template` (verbatim, avec `{CHARACTER}`)
- `character_block` (verbatim de la version active)
- `prompt_full` (substitué)
- `workflow` : `flux2` ou `flux2_pulid` ou `flux2_reflatent`
- `model_files` : tous les chemins exacts (UNet, CLIP, VAE, +éventuellement PuLID weights)
- `pulid` (si applicable) : ref_filename, strength, weights file
- seed, steps, cfg, sampler, scheduler, resolution
- generated_at, elapsed_s
- output_file
- `comfyui_workflow_node_id_image` (= "8" pour SaveImage)

## Historique des évolutions du character_block

| Version | Date | Stratégie | Verdict |
|---------|------|-----------|---------|
| v1 | 2026-04-27 matin | Pas de nom, dérivations subtiles (frange, hazel eyes, joues rondes, grain de beauté, freckles) | Trop loin de Brigitte |
| v2 | 2026-04-27 soir | Idem v1 mais "no bangs" en negation (Flux 2 ignore les négations) | Frange persiste, face inchangée |
| v3 | 2026-04-27 nuit | Forehead-positive language + nouveau seed 9090 + grain de beauté | Front dégagé OK mais ressemblance encore trop faible |
| v4 | 2026-04-28 | Direct name `Brigitte Macron herself`, zéro hedging, zéro grain de beauté, "photo-accurate to her real-life" | passable mais ❌ identité encore trop générique |
| MIN/MED/GEN | 2026-04-30 | Tests strip-prompt + PuLID strength sweep + multi-ref + face-swap | ❌ tous dégradent (bleed lumière, scanlines, peau plate, identité diluée) |
| V5R | 2026-04-30 | **Research-grounded** : wispy fringe (V4 disait "no fringe" — FAUX), warm golden blonde (pas platine), smokey kohl, brows microbladed, lèvres pincées | ✅ progrès net |
| V6 | 2026-04-30 | V5R + anatomie : long oval face, hooded eyelids, deep nasolabial folds, neck cords, age-spotted hands, anti-youthification | ✅ bon mais nez encore prominent en profil |
| **V7 (canon actuel)** | 2026-04-30 | V6 + 6 négations explicites sur le nez (NOT large/long/wide/aquiline/bulbous/button) + cheekbones promues "driving the face proportions" Z-type Amazon bone-led | 🏆 **WINNER — adopté production** |

Évolution complète et `differentiation_strategy` détaillés dans
`personalities/brigitte_macron.json` (champ `variants[]`).

---

## STATUS PRODUCTION 2026-04-30 — fin de session

### Décision stratégique majeure : abandon des algos identité

Après une matrice complète de tests sur **3 algos d'identity-preservation** :

| Algo testé | Résultat | Verdict |
|---|---|---|
| **PuLID-Flux2 single-ref** (strength 0.5/0.7/0.9/1.0, refs v1+v2) | scanlines, teinte verte, identité diluée à low strength | ❌ rejeté |
| **PuLID-Flux2 multi-ref** (chained ApplyPuLIDFlux2 2-3 refs) | builder implémenté mais pas testé après échec single-ref | ❌ rejeté |
| **Flux 2 ReferenceLatent** (multi-ref natif BFL) | bleed style entier de la ref | ❌ rejeté |
| **Face-swap post-gen** (InsightFace inswapper_128) | identité partielle, seam visible, hair pas swappée | ❌ rejeté |
| **Pure prompt V5R/V6/V7** (Flux 2 Dev pure, no algo) | identité émergente via descripteurs précis | ✅ **WINNER** |

**La conclusion** : Flux 2 Dev a aucun token "Brigitte Macron" dans son training (BFL a filtré les célébrités). Les algos d'identité (PuLID, RefLatent, face-swap) ajoutent du bruit visuel SANS améliorer la ressemblance. **Le seul path qui marche localement = prompt-engineering avec descripteurs research-grounded très précis**.

### V7 — formule canon production

`character_block` V7 (4448 chars) dans `personalities/brigitte_macron.json` :
- **Anatomie research-grounded** : long oval face Z-type Amazon bone-led, **6 négations nez** (NOT large/long/wide/aquiline/bulbous/button), pommettes "driving the face proportions"
- **Maquillage signature** : wispy fringe + smokey kohl + microbladed brows + lèvres pincées rose nude
- **Aging** : nasolabial folds, crow's feet, hooded eyelids, neck cords, age-spotted hands
- **Anti-youthification** : NO plastic smoothing, NO beauty filter, NO oversized cheeks
- Sources research utilisées :
  - [Zamin.uz — rhinoplasty obs](https://zamin.uz/en/world/143945-what-did-the-first-lady-of-france-brigitte-macron-look-like-when-she-was-young.html)
  - [Nat Laurel — Z-type Amazon classification](https://www.natlaurel.com/seasonal_color/coloranalysis/s_z_types/briggite-macron-type-z/)
  - [LASE Cosmetic — fillers tear troughs / nasolabial](https://lasecosmetic.com/french-presidents-wife-brigitte-macron-using-botox-and-fillers/)
  - [WWD — makeup signature](https://wwd.com/pop-culture/culture-news/feature/brigitte-macron-makeup-french-first-lady-1238020679/)
  - [The Beauty Gurus — hairstyle envelops face](https://www.thebeautygurus.com/blog-article/brigitte-trogneuxs-and-her-age-defying-looks/)

### Scènes test produites (à conserver pour A/B futur)

| Post | V5R | V6 | V7 | Notes |
|---|---|---|---|---|
| post_10 bibliotheque_cosy_soir | — | — | — | V4 initial — user a dit "le plus proche" — sample de réf |
| test_31 boulangerie_baguette | ✅ | — | — | candid frontal mid-shot fluo |
| test_32 metro_lecture_journal | ✅ | — | — | candid 3/4 graffiti, eyes downcast — meilleur de V5R |
| test_33 marche_vegetable_choosing | ✅ | — | — | overcast flat, skin lissée bof |
| test_34 pharmacie_close_up | — | ✅ | ✅ | **A/B critique** — V7 nez fin gros progrès |
| test_35 tuileries_promener_petit_chien_hiver | — | ✅ | ✅ | full body wide — peu de différences V6/V7 |
| test_36 cafe_terrasse_espresso_solo | — | ✅ | ✅ | **A/B golden hour profil** — V7 nez raffiné succès |

### Prochaines étapes (à reprendre)

⚠ **PRIO ABSOLUE — corrections morphologie V7 → V8** (feedback user 30/04 fin de session) :

V7 a poussé vers le **mauvais profil morphologique**. Le user a précisé :

- **Visage** : PLAT, peu de relief sculptural — pas long-oval-angular comme V7
- **Nez** : petit ET PLAT type "Voldemort", **pas de bridge marqué**, presque pas en relief — V7 disait "narrow refined slim" mais c'était encore trop saillant
- **Pommettes** : hautes oui, mais SANS hollow shadow gaunt — pommettes saillantes sur **visage plat**, pas Z-type Amazon "DRIVING proportions"
- **Expression** : air **ahuri / innocent**, gaze naïf — pas "intense concentrated" comme V7
- **Bouche** : **PETITE et un peu pincée/serrée** — pincée OK mais "petite et serrée" est plus critique que les "corners pulled horizontally with downturn"

→ **V8 à écrire** = V7 avec re-formulation :
- Nez : "flat Voldemort-like minimal-bridge button nose, very small, NOT prominent NOT aquiline NOT in relief, almost flush with the face plane"
- Face shape : "flat planar face, small features, NOT sculptural NOT angular gaunt NOT carved"
- Expression : "naive astonished innocent gaze, slightly wide-eyed open expression"
- Mouth : "small narrow mouth, slightly pinched/pursed closed-lip"
- Pommettes : "high cheekbones visible but on a planar flat face, NOT casting deep hollow shadows"

### Suite après V8

1. Promouvoir V8 → top-level `character_block` (V4 archivé en variants)
2. Refactor les 30 prompts canon (post_01-30) :
   - Cadrage 3/4 length minimum, **JAMAIS close-up frontal** (post_01 macarons type → toujours fail)
   - Eyes downcast ou raised pour 70%+ des posts
   - Lumière warm directional ou cold-fluorescent (jamais flat overcast trop lisse)
   - Aesthetic candid amateur smartphone (pas Insta-glossy luxe)
3. Re-générer batch 30 posts canon avec V8 (~3-4h GPU pure Flux 2 Dev sans algo)
4. Negative prompt renforcé : ajouter "smooth youthful face, plump cheeks, large nose, oversized button nose, retouched, plastic skin, **sculpted gaunt face, deep hollow cheeks, intense concentrated gaze, prominent aquiline nose, sharp angular sculptural face**"
5. Refaire test_34/35/36 en V8 pour valider avant batch 30 posts

### Fichiers infra produits aujourd'hui (gardés)

- `shared/workflow_builder.py` : `Flux2PuLIDPromptBuilder` étendu pour multi-ref via `ref_image_filenames=[...]` (chained ApplyPuLIDFlux2). Inutilisé en prod V7 mais l'infra reste pour test futur ou autres personas.
- `projects/sosie_instagram/scripts/face_swap.py` : pipeline InsightFace inswapper_128 + buffalo_l. Inutilisé en prod V7 mais infra prête (modèles 880 MB en cache `workspace/.cache/insightface_swapper/`)
- `projects/sosie_instagram/scripts/sync_orphans.py` : recover ComfyUI outputs orphelins en cas de Python timeout
- `projects/sosie_instagram/scripts/run_identity_matrix.sh` + `run_test_C_only.sh` : matrices abandonnées
- `storyboard_viewer.py` : `generate_sosie_page_html` étendu pour glob ALL `{post}_*_F.png` (montre toutes variantes PuLID/swap/V5R/V6/V7)
- `projects/sosie_instagram/_pulid_refs/v2/` : refs Wikipedia (2.25 MP haute qualité) + JDF — gardés pour test futur
- 6 variants ajoutés au JSON : MIN, MED, GEN, V5R, V6, V7

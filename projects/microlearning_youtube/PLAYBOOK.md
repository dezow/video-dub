# Petit Malin — PLAYBOOK production

**Le guide unique pour créer une vidéo "Petit Malin" de A à Z**, en
appliquant tout ce qui a été décidé en DA (couleurs, layouts, transitions,
biais viraux, anonymat, timing, etc.).

Ce doc est l'**index actionnable**. Chaque phase pointe vers les docs
détaillés sous `youtube_preview/_shared/` quand il faut creuser.

---

## Vue d'ensemble — pipeline en 5 phases

```
[Phase 0] Chaîne + identité visuelle    (1 fois, déjà fait)
[Phase 1] Script JSON                    (1-2 h par épisode)
[Phase 2] Génération assets              (10-30 min par épisode)
[Phase 3] Composition vidéo              (5 min par épisode)
[Phase 4] Assemblage final               (2 min par épisode)
[Phase 5] Anonymisation + upload         (10 min par épisode)
```

---

## Identité Petit Malin — référence rapide

| Élément | Valeur fixée | Doc détaillé |
|---|---|---|
| Nom chaîne | **Petit Malin** (P + M majuscules) | `_shared/da_references.md` |
| Handle | `@petitmalin` | idem |
| Couleur fond | Banner / list cards : **`#131312`** noir profond | idem |
| Couleur accent | **`#FF6A00`** orange brûlé (pairé avec **blanc**) | idem |
| Police titres + thumbs | **Poppins Bold** (banner, thumbnails, scenes) | idem |
| Police list-cards | **Poppins Medium** (sans gras, sans point final) | `_shared/list_cards_system.md` |
| Tagline | "Comprendre ton cerveau en 5 minutes." | `_shared/bio_proposals.md` (angle A) |
| Description | "🧠 Salut ! Ici Petit Malin — ta dose de neurosciences appliquées..." | idem |
| Cadence | 1 vidéo / mardi | idem |

---

## PHASE 0 — Setup chaîne (déjà fait, à compléter manuellement)

### 0.1 — Créer la chaîne YouTube

1. Compte Google **dédié** (PC séparé pour étanchéité identité)
2. Première création de chaîne :
   - Nom : `Petit Malin` (écraser le nom Google pré-rempli)
   - Identifiant : `@petitmalin` (vérifier ✓ vert)
   - Si `@petitmalin` est pris : `@petit_malin`, `@petitmalin_fr`,
     `@ptit_malin` (pas de noms à rallonge)
3. Pays de résidence : **France** (impact algo)

### 0.2 — Upload identité visuelle

- **Banner** : `youtube_preview/variants/v1_doodle_minimal/assets/banner.png`
  (2560×1440, orange + "Petit Malin" Poppins Bold + tête/cerveau low-poly à droite)
- **Profile pic** : `assets/profile_pic.png` (800×800, "Petit / Malin"
  blanc sur cercle orange)
- **À propos** : copier-coller le `description_full` du `channel.json` (angle A)
- **Liens** : Instagram + TikTok + Newsletter Substack
- **Email pro** : `contact@petitmalin.fr`

### 0.3 — Vérifier le preview viewer

```bash
python storyboard_viewer.py --port 8765
# Ouvrir http://localhost:8765/youtube?project=microlearning_youtube
```

→ valider que la chaîne preview ressemble à ce qu'on veut publier.

---

## PHASE 1 — Écriture du script

### 1.1 — Format script JSON

Fichier : `projects/microlearning_youtube/scripts/script_<ep>.json`

Structure :

```json
{
  "title": "Si t'as plus envie de rien, c'est PAS toi : c'est ta dopamine en panne",
  "description_template": "...",
  "hashtags": ["#dopamine", "#neurosciences", ...],
  "thumbnail_concept": "Description du visuel principal de la thumbnail",
  "shots": [
    {"id": 1, "section": "hook", "text": "Tu te réveilles. T'as pas envie.",
     "klein_prompt": "Simple black & white line drawing on white background. ...",
     "flux_prompt_E": "..."},
    ...
  ]
}
```

### 1.2 — Structure narrative obligatoire (≈ 5 minutes, 100-146 shots)

| Section | Shots | Rôle |
|---|---|---|
| `hook` | 12 | Situation relatable → stat choc → promesse |
| `explication` | 20-28 | Mécanisme cerveau, études, exemples |
| `technique_1` | 15-22 | intro → anecdote → science → application → résultat |
| `technique_2` | 15-22 | idem |
| `technique_3` | 15-22 | idem |
| `technique_4` | 15-22 | idem (optionnel `technique_5`) |
| `recap` | 8-12 | Résumé numéroté |
| `cta` | 3-5 | Question commentaire + abo + teaser épisode suivant |

### 1.3 — Règles d'écriture (BLOQUANTES)

- **Tutoiement systématique** (`tu`, jamais `vous` ou `on`)
- Phrases courtes, rythme conversationnel intime
- Min **4 biais cognitifs** par script (négativité, autorité, ancrage, complétude, rareté, réciprocité)
- Min **stats chiffrées** dans le hook (% / durée concrète)
- **Zéro répétition inter-shots** — chaque phrase = info nouvelle
- **Zéro métaphore réutilisée** entre épisodes (cf `feedback_no_overlap_episodes`)
- Section `technique_*` : la **1ère shot** doit commencer par
  `"Technique numéro un : <titre>."` — c'est ce qui devient la
  list-card "1. <titre>" automatiquement
- **PAS de em-dashes / en-dashes (`—` / `–`) dans le champ `text`** : le scene_renderer strippe ces caractères au render-time (`_strip_em_dashes_for_subtitle` → remplace par `, `) car ils lisent computer-style LLM à l'écran. **Mais le TTS lit `text` directement** — si tu mets un em-dash dedans, Qwen3 risque de le vocaliser ou de mal phraser. Préfère `,` ou `:` dans `text`. En revanche les `...` (pauses) sont OK pour la diction TTS.

### 1.3 bis — Éléments orange combinés (OBLIGATOIRE — règle rythme)

**Cible globale (2026-05-12 v4)** : règles de rythme, pas de quota.

⚠ **HARD CONSTRAINT** : jamais 2 slides consécutives "classiques" (non
list-card, non word-image) avec texte tout noir. Au moins UN shot sur deux
doit avoir orange (HL, W, ou LC).

⚠ **SOFT CONSTRAINT** : pas plus de 3 HL d'affilée. Au-delà, l'orange
dilue au lieu de "ressortir du lot".

Trois sources contribuent au total :
1. **Text highlights** : champ `text_display` avec `**mot**` markdown
2. **Word-images (channel W)** : `selected_image=W` dans tracking
3. **List-cards** : intros `Technique numéro N` (auto, 4-6 par épisode)

**Résultat type** : ~55-65% des shots classiques en HL (l'alternance
nécessite minimum 50%). C'est plus que l'ancienne cible 30-40% car cette
dernière laissait des séries de 5+ plain noires d'affilée → sous-rythmé.

**Avant** de générer les scenes (Phase 3), passer le script en revue
avec l'éditeur Highlights dans `/studio?...&shot=N&filter=all` (sidebar
"🎨 Highlights orange"). Live preview + bouton Sauver = persistance
directe dans `script_<ep>.json`.

```json
{
  "id": 1, "section": "hook",
  "text": "Il est 3 heures du matin.",          // <- INTACT pour le TTS
  "text_display": "Il est **3 heures** du matin." // <- NOUVEAU pour le scene
}
```

**Règles** (révisées 2026-05-12 — règle rythme, plus de quota) :
- Suivre la HARD CONSTRAINT ci-dessus (jamais 2 plain consécutifs)
- Suivre la SOFT CONSTRAINT (max 3 HL consécutifs — sinon dilution)
- Max **1 cluster orange par shot** (`**4 erreurs invisibles**` OK,
  pas 2 spans `**A** ... **B**` séparés dans le même shot)
- Privilégier dans cet ordre :
  1. **Stats chiffrées** : "23%", "5 fois plus", "3 secondes", "1885",
     "Princeton 2006", "70% des gens"
  2. **Verdicts brutaux** : "**zéro chance**", "**inévitable**",
     "**personne ne survit**"
  3. **Promesses payoff** : "**multiplié par 4**", "**en 7 jours**",
     "**impact massif**"
  4. **Cliffhanger / curiosity** : "**Le pire ?**", "**Et là, tout
     change**"
  5. **Identité flatterie** : "**les gens intelligents**", "**les 5%**"
- **NE PAS** mettre le markdown dans `text` direct — TTS lit `text` et
  les `**` perturbent la diction. Toujours créer un champ
  `text_display` parallèle.
- Le champ `text` du script reste **inchangé** → TTS / voice_manifest
  / lineage tous valides
- Distribution : étaler les highlights tout au long de l'épisode
  (hook 2-3, explication 3-4, chaque technique 2-3, recap 2, cta 1)
- Si tu modifies `text_display` après avoir déjà généré les scenes :
  relance `python scripts/generators/generate_scenes.py --episode <ep>
  --shots <ids>` (force regen sur les shots modifiés) puis re-assemble

**Cause d'oubli historique (2026-05-10/11)** : sans cette step
explicite, on régénère les scenes sans highlights et la feature ne
s'active pas dans le MP4 final. v04/v05/v06/v07 ont eu 0 highlights
malgré la directive — user a dû le signaler 4 fois avant correction
définitive. C'est pour ça que c'est en 1.3 bis **avant** Phase 3.

**Audit auto** : `workspace/.cache/v02_highlight_thin.py` (ou un script
similaire par épisode) — pass anti-3+ qui retire automatiquement les HL
"du milieu" tout en respectant la HARD constraint et les highlights
SACRED (user-validated avant la passe).

### 1.4 — Titre + thumbnail

Voir `_shared/viral_titles_biases.md` (10 biais recensés) puis
`_shared/viral_proposals_per_episode.md` (3 candidats par épisode A/B/C).

**Formule éprouvée (option A — recommandée par défaut)** :

> `Si <comportement>, c'est PAS <interprétation naïve> : c'est <vraie raison>`

Exemples validés v02-v07 :
- v02 : *"Si t'as plus envie de rien, c'est PAS toi : c'est ta dopamine en panne"*
- v03 : *"Si tu penses trop, c'est PAS un défaut : c'est ton cerveau qui te piège"*
- v04 : *"T'es PAS nul : t'es plus malin que tu crois (les neurosciences le prouvent)"*

**Caveats éthiques** :
- Ne **jamais mentir** dans le titre (algo + désabonnements)
- Le titre **provoque**, le contenu **délivre**
- A/B test après 100 vues si CTR < 4%

### 1.5 — Thumbnail texte (3-liner)

Pattern SMM : 3 lignes, **ligne 2 surlignée orange**, mots-clés en CAPS.

Format : `<contexte> / <PUNCH SURLIGNÉ> / <chute>`

≤ 10 mots total, jamais d'anglicisme dans la ligne 2.

Exemples v02 : `Plus envie ? / DOPAMINE EN PANNE / c'est pas toi`

---

## PHASE 2 — Génération des assets

### 2.1 — Images F (Klein 4B)

```bash
# Dual-GPU (depuis 2026-05-07, 2× RTX 3090) :
bash launch_comfyui_dual.sh
python scripts/batch/generate_images_fe.py --episode v02_dopamine --channel F
```

- Tous les shots → 1 image `shot_NN_flux_F.png`
- Modèle : `flux-2-klein-4b-fp8`, 4 steps, CFG 1.0, seed 900, 1024×576
- Si Klein hallucine : régen channel E (Flux Dev) sur le shot

### 2.2 — Voix TTS

```bash
# Single-GPU : kill ComfyUI d'abord
# Dual-GPU : Qwen3 auto-pin GPU 1
python scripts/batch/clone_icl_all.py --episode v02_dopamine
```

- 3 voix : `deep600`, `deep800`, `youtube500` (validées 2026-05-09)
- Adaptive trim depuis 2026-05-09 (`shared.audio_utils.trim_to_speech_onset`)
  → **JAMAIS** de trim aveugle constant
- Manifest auto avec `trim_method=adaptive` + per-chunk timings
- Choisir la voix finale dans `output/output_manifest.json`

### 2.3 — Voice timings (Whisper segmentation)

```bash
python scripts/batch/generate_timings_all.py --episode v02_dopamine --voice youtube500
```

- Whisper `large-v3`, segmentation chunked (period-counting matcher)
- Output : `voice_timings_<voice>.json` avec start/end par shot
- **Cohérence** : doit utiliser le même `trim_method` que clone_icl_all

### 2.4 — Thumbnail (1 par épisode)

```bash
python scripts/generators/generate_youtube_thumbnails.py --episode v02_dopamine
```

- Pattern SMM : texte gauche 52% + image droite 48%
- 3 lignes Poppins Bold sur fond blanc, ligne 2 surlignée orange
- Image source : un shot existant (auto-sélection ou manuel via `--shot N`)

### 2.5 — List cards (intros de section)

```bash
python scripts/generators/generate_list_cards.py --episode v02_dopamine
```

- Pattern par défaut : **`grid`** (validé 2026-05-10)
- Police : **Poppins Medium** (NON-bold, NON-gras)
- Texte normalisé "Technique numéro un : le jeûne…" → **"1. Le jeûne dopaminergique réaliste"** (sans point)
- Slide animation 8 s loop seamless
- 6 patterns dispo si test : `grid` (default), `drift_dots`, `concentric_rings`,
  `constellation`, `topo_contours`, `soft_grid_dots`
- Doc : `_shared/list_cards_system.md`

---

## PHASE 3 — Composition scenes

### 3.0 — ⚠ AVANT scene gen : audit éléments orange (Phase 1.3 bis)

**Checklist OBLIGATOIRE** avant `generate_scenes.py` :
- [ ] **30-40% des shots** ont un élément orange combiné (highlights
      texte + word-images W + list-cards techniques), conforme à la
      règle révisée v3 (cf. `feedback_scenes_highlight_word_image.md`)
- [ ] **Curation manuelle highlights via `scripts/_curate_highlights.py`** (révisé v4 2026-05-11) — auto-picker tier-scoring qui imite l'attention transformer. Action verbs 2ème personne (tu termines, tu scrolles) battent les connecteurs temporels. Topic word de l'épisode bloqué pour éviter overlap (ex: "dopamine" dans v02). Max 2 occurrences par mot par épisode (penalty 5pt par usage prior). Voir `feedback_scenes_highlight_word_image.md` § "How to apply (révisé v4 — attention mechanism)".
- [ ] **Word-image "Récap" canonique** sur le premier shot de la section recap (texte "On récap." / "Récap rapide."). Source à cloner : `segments/v02_dopamine/shot_97_word_RECAP.png`. Tracking : verdict_W_image=approved, selected_image=shot_{NN}_word_RECAP.png. Cohérence visuelle inter-épisodes pour signaler "transition synthèse".
- [ ] Audit auto multi-source :
      ```python
      python -c '
      import json
      script = json.load(open("scripts/script_<ep>.json"))
      tracking = json.load(open("tracking.json"))
      shots = script["shots"]; n = len(shots)
      ep_lines = tracking.get("episodes", {}).get("<ep>", {}).get("lines", {})
      w_set = {int(k)+1 for k, ln in ep_lines.items() if ln.get("selected_image")=="W"}
      lc_set, prev = set(), None
      for s in shots:
          sec = s.get("section", "")
          if sec.startswith("technique_") and sec != prev:
              lc_set.add(s["id"]); prev = sec
          elif not sec.startswith("technique_"):
              prev = None
      hl_set = {s["id"] for s in shots if "**" in (s.get("text_display") or "")}
      total = w_set | lc_set | hl_set
      print(f"{len(total)}/{n} = {100*len(total)/n:.1f}%  W={len(w_set)} LC={len(lc_set)} HL={len(hl_set)}")
      '
      ```
      → résultat doit afficher ≥ 30%
- [ ] Mots highlight = stats chiffrées (priorité 1), verdicts brutaux,
      promesses payoff, cliffhanger, identité-flatterie
- [ ] Max 1 highlight par shot (clarté visuelle)
- [ ] Distribution équilibrée : hook 2-3, explication 3-4, chaque
      technique 2-3, recap 2, cta 1
- [ ] Field `text` reste **intact** (TTS-safe — pas de `**` dedans)

Sans cette step, les scenes seront générées en noir-uniquement et la
feature highlight orange ne s'activera pas dans le MP4 final.
v04/v05/v06/v07 ont oublié cette step jusqu'au 2026-05-11 (résultat :
0 highlight → vidéos plates → user reprise 4 fois). Ne pas répéter.

### 3.1 — Génération frames image+texte

```bash
python scripts/generators/generate_scenes.py --episode v02_dopamine
```

Pour chaque shot :
- 1 layout pioché dans `DEFAULT_LAYOUT_CYCLE` (8 patterns, dominante `text_below`)
- 1 transition pioché dans `DEFAULT_TRANSITION_CYCLE` (8 pairs, dominante `fade_slide_up`)
- Durée = audio shot via `voice_timings_<voice>.json`
- Fond blanc fixe, image + texte sur calques **clippés à leur slot** (zéro overlap possible)
- Timing piloté par `shared.scene_timing.SceneTimingPlan` (auto-fit si trop court)
- **Si `text_display` existe** (cf 1.3 bis) → mots `**markdown**` rendus en orange `#FF6A00`
- Trailing `.` final strippé automatiquement (`?`, `!`, `...` préservés)

### 3.2 — Layouts disponibles (7)

| Key | Image | Texte | Usage |
|---|---|---|---|
| `text_below` (default) | top 56% | bottom 28% | image héro + caption |
| `image_below` | bottom 56% | top 28% | intro texte → illustration |
| `text_left` | right 45% | left 40% | concept + texte guide |
| `text_right` | left 45% | right 40% | concept + image guide |
| `full_image` | plein cadre | — | shot où l'image parle seule |
| `text_overlay_top` | plein cadre | bandeau haut | sous-titre style |
| `text_overlay_bottom` | plein cadre | bandeau bas | idem |

### 3.3 — Transitions disponibles (7)

| Key | Effet |
|---|---|
| `fade_slide_up` (default) | opacité 0→1 + monte de +80px → 0 (signature SMM) |
| `fade_slide_down` | descend de -80px → 0 |
| `fade` | opacité seule |
| `scale` | zoom 0.92 → 1.0 + opacité |
| `slide_left` | glisse de la droite |
| `slide_right` | glisse de la gauche |
| `none` | apparition instantanée |

Easing par défaut : **enter ease-out** (atterrissage doux), **exit ease-in**
(accélération de sortie). Doc : `_shared/scenes_system.md`.

### 3.4 — Règles inviolables

- **Zones image / texte** doivent rester découplées (clipping garantit l'étanchéité)
- **Alterner les transitions** entre shots successifs (50% fade_slide_up,
  50% variations) — anti-monotonie
- **Texte arrive 100 ms après l'image** (`text_enter_offset_s = 0.10`) —
  l'image est l'ancre visuelle, le texte la précise

---

## PHASE 4 — Assemblage final

### 4.1 — Concat scènes + voix + list cards

```bash
python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube --episode v02_dopamine --voice youtube500
```

Sortie : `projects/microlearning_youtube/output/v02_dopamine_<voice>.mp4`
(1920×1080, H.264, ~12-17 MB)

### 4.2 — Sélection finale

Dans `output/output_manifest.json` : marquer la voix retenue dans
`episodes.<ep>.selected`. Les autres voix MP4 restent versionnées
(`do_not_delete: true`).

---

## PHASE 5 — Anonymisation + upload

### 5.1 — Strip metadata avant upload

Sur le Mac dédié (jamais le PC dev) :

```bash
cp scripts/clean_metadata.sh ~/Downloads/petitmalin_upload/
cd ~/Downloads/petitmalin_upload/
chmod +x clean_metadata.sh
./clean_metadata.sh
```

Couches nettoyées :
1. EXIF / IPTC / XMP / ICC (exiftool)
2. Container metadata MP4 / MOV (ffmpeg `-map_metadata -1` zero re-encode)
3. macOS xattrs (Quarantine, kMDItemWhereFroms, Spotlight)

Le script demande confirmation, backup auto dans `_originals_backup_<TS>/`.

### 5.2 — Upload YouTube

- **Titre** : copier `overrides.json[<ep>].title` (formule virale option A)
- **Description** : `description_template` du script, augmenté de hashtags
- **Tags** : 10-15 tags pertinents (psychologie, neurosciences, productivité,
  + sujet spécifique)
- **Thumbnail** : `youtube_preview/variants/v1_doodle_minimal/assets/thumbnails/<ep>.png`
- **Visibilité** : Privé puis Public quand validé
- **Programmation** : tous les **mardis** à heure régulière (algo récompense la régularité)
- **Cards / End screens** : ajouter end screen avec teaser épisode suivant
- **Pinned comment** : question d'engagement liée au sujet

---

## Best practices CROSS-PIPELINE

### Lineage (CRITIQUE)
- Tout asset généré = manifest JSON avec model + seed + prompt + params
- `output_manifest.json` au niveau projet liste tous les MP4 finaux
  avec voix sélectionnée et raison de rejet pour les autres

### Versionning
- **JAMAIS** écraser un asset validé : `_v2`, `_v3`, `_pretrim_v1`
- Backup avant retraitement (cf `retrim_episode_voice.py`)
- `INTERDICTION ABSOLUE de supprimer des assets` (cf `CLAUDE.md`)

### Reproductibilité
- Tout générateur écrit son manifest avec **tous** les params
- Tout module timing passe par `shared.scene_timing.SceneTimingPlan`
- Renderers ne refont jamais d'arithmétique de timing inline

### Anti-pattern à éviter (post-mortem v02 deep800)
- **Jamais** de trim aveugle constant sur chunks TTS
  → toujours `trim_to_speech_onset` adaptive
- **Jamais** de pad/depad asymétrique sur LTX
  → toujours `pad_audio` + `depad_video` matched

### Configuration GPU (depuis 2026-05-07)
- **Dual 3090** : `pick_gpu_for("comfyui")` → GPU 0, `pick_gpu_for("tts")` → GPU 1
- Coexistence Qwen3 + ComfyUI possible (vs single-GPU mutex avant)
- Power cap 260 W, monitor thermal via `gpu_thermal_log.py`

---

## Workflow type — création v08 from scratch

```bash
# 1. Écrire le script
# Éditer projects/microlearning_youtube/scripts/script_v08_xxx.json

# 2. Générer images F (5-15 min GPU)
python scripts/batch/generate_images_fe.py --episode v08_xxx --channel F

# 3. Générer voix (3 voix × 4 min = 12 min GPU)
python scripts/batch/clone_icl_all.py --episode v08_xxx

# 4. Voice timings Whisper (1 min GPU)
python scripts/batch/generate_timings_all.py --episode v08_xxx --voice youtube500

# 5. Thumbnail (instant)
python scripts/generators/generate_youtube_thumbnails.py --episode v08_xxx

# 6. List cards (intros techniques) (~30 sec)
python scripts/generators/generate_list_cards.py --episode v08_xxx

# 7. Scenes (10-15 min CPU pour 100+ shots)
python scripts/generators/generate_scenes.py --episode v08_xxx

# 8. Assembler la vidéo finale (2 min)
python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube --episode v08_xxx --voice youtube500

# 9. Marquer dans output_manifest
# Éditer output/output_manifest.json : episodes.v08_xxx.selected = "v08_xxx_youtube500.mp4"

# 10. Anonymiser sur Mac + upload
# scp output/v08_xxx_youtube500.mp4 + thumbnails/v08_xxx.png mac:~/Downloads/petitmalin_upload/
# Run clean_metadata.sh sur le Mac, puis upload Studio YouTube
```

Total temps homme : ~2 h (écriture) + ~30 min (validation visuelle viewer)
Total temps machine : ~30 min GPU + ~15 min CPU.

---

## Index des docs détaillés

- **DA visuelle** : `_shared/da_references.md` (banner + PP + couleurs)
- **Bio + identité** : `_shared/bio_proposals.md` (3 angles)
- **Titres viraux + biais** : `_shared/viral_titles_biases.md`
- **Titres par épisode v02-v08** : `_shared/viral_proposals_per_episode.md`
- **List cards (transitions section)** : `_shared/list_cards_system.md`
- **Scenes (image + texte composé)** : `_shared/scenes_system.md`
- **Anonymat upload** : `scripts/clean_metadata.sh`
- **DA legacy (channels A-F)** : `DIRECTION_ARTISTIQUE.md` (pré-DA refonte mai 2026)

## Fixes critiques 2026-05-11 (à NE PAS oublier en cas de reprise neuve)

Ces fixes sont déjà intégrés au code mais documentés ici pour un agent
qui prendrait le projet en main sans contexte :

1. **Ink-to-alpha transparency** (`shared/scene_renderer.py::_ink_to_alpha`) :
   chaque PNG Klein/Flux line-art passe par cette helper avant compositing.
   Convertit le fond 253-254 blanc imparfait → transparent + RGB noir pur.
   Élimine le halo rectangulaire visible sur n'importe quel canvas color.

2. **W channel priority** (`scripts/generators/generate_scenes.py::_selected_word_image_for_shot`) :
   quand un shot a `selected_image=W` dans `tracking.json` (utilisateur a
   généré un word-image via le viewer), le generator lit le mot depuis le
   `*.manifest.json` du PNG W et passe `word_image_text=<mot>` à SceneSpec
   au lieu de l'image flux. La scene est rendue en mode orange BG + mot
   blanc dynamique. **Sans ce fix**, l'assembly utilise l'ancienne image
   flux malgré la sélection W.

3. **Stale detection per-episode verdict timestamps**
   (`storyboard_viewer.py` lignes 248 & 836) : la fraîcheur d'un MP4
   compare contre les `verdict_*_image_timestamp` de l'épisode SPÉCIFIQUE
   dans `tracking.json`, NOT le mtime du fichier tracking.json (qui change
   pour any verdict any episode → false-positive stale). Le viewer dit
   "ready" quand le MP4 est plus récent que tous les inputs *vraiment*
   pertinents.

4. **Highlights orange — 30-40% combiné** (révision v3 2026-05-11) :
   compter les 3 sources (text_display + W + list-cards) ensemble, pas
   les highlights texte seuls. Voir Phase 1.3 bis ci-dessus.

5. **Voice timings v04 fix** : si shot 1 > 5s pour un texte court,
   c'est l'ancien matcher LCS qui a échoué — régénérer avec
   `generate_timings_all.py --episode <ep> --voice <v> --force`. Le
   period-counting matcher actuel devrait corriger.

6. **Thumbnails compare grid padding** (`viewer/pages/thumbnails_compare.py`) :
   `n_variants` = max thumbs across eps, chaque row paddée avec
   `tc-thumb empty` jusqu'à n_variants. Sans ça, un épisode avec plus de
   thumbnails que les autres décale toutes les rows suivantes.

7. **`update_verdict` exige `line` en int** (`shared/tracking.py`) : passer
   un str cause TypeError silencieux sur `line + 1` au sein de la
   fonction. Tous les sites d'appel doivent convertir explicitement.

---

## À itérer (idées non encore livrées)

- [ ] Auto-pick layout selon `shot.section` (hook = full_image, technique = text_left, etc.)
- [ ] Auto-detect mots-clés dans le texte → highlight orange dans les scenes
- [ ] Mode vertical 1080×1920 pour Shorts
- [ ] Génération automatique de la description YouTube depuis script + hashtags
- [ ] Newsletter Substack auto-générée par épisode
- [ ] A/B test thumbnail (2 variants par épisode → choisir après 100 vues)
- [ ] PsyMinute-style channel (calme, public + âgé) — Projet 2 séparé

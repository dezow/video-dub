# Petit Malin — PLAYBOOK production E2E

**Pipeline complet pour créer une vidéo "Petit Malin" from-scratch, sujet original, intervention utilisateur minimale.**

> Version `v6.1 · 2026-05-13` — refonte E2E post-v02 publication, **passée par critique agent indépendant** (audit 2026-05-13 20:00). Capitalise : DA finale (orange #FF6A00 + Poppins), stock-library 37k assets/28 sources + CLIP semantic, Klein 4B + Flux 2 fallback, adaptive trim TTS, highlights rythme, UPLOAD_<ep>.md auto-pack viraux ultra-positifs.
>
> **Sources de vérité** :
> 1. Ce playbook (premier read obligatoire)
> 2. `DIRECTION_ARTISTIQUE.md` (DA finale, 490 lignes)
> 3. `youtube_preview/_shared/viral_titles_biases.md` (10 biais + pattern identity-flatter)
> 4. Memory `mlearn_guide.md` (état actuel projet)
> 5. `CLAUDE.md` (règles méta non-négociables)

---

## 🚨 HONEST GAPS — état réel de l'automation (à lire AVANT exécution)

Le pipeline cible est E2E mais 4 scripts d'orchestration ne sont **pas encore écrits**. Tant qu'ils manquent, l'exécution suit le pattern manuel v02 (template). Liste, par ordre d'impact :

| # | Script à écrire | Phase | Workaround actuel |
|---|---|---|---|
| 1 | `scripts/generators/generate_upload_pack.py` | E7 auto-pack | Copier `output/v02_dopamine/UPLOAD_v02_dopamine.md` comme template, adapter manuellement (10 min) |
| 2 | `scripts/preflight_episode.py` | E6 pré-scenes | Lancer manuellement l'audit one-liner §5.5 + checker `voice_timings_*.json` complet (2 min) |
| 3 | `scripts/generators/_brief_prompts.py` | E1 brief auto | LLM-prompt manuel (ChatGPT/Claude) avec template §4.3 |
| 4 | Wrapper `auto_match.py` | E4 stock | Lancer `07_match_episode_clip.py` directement (voir §7.2 corrigé) |

**Scripts EXISTANTS qui marchent** (testés v02–v08) :
- `scripts/batch/clone_icl_all.py` — TTS (⚠ EPISODES dict hardcoded, §6.0)
- `scripts/batch/generate_timings_all.py` — Whisper timings (⚠ idem)
- `scripts/batch/generate_images_fe.py` — Klein/Flux (⚠ idem)
- `scripts/stock/07_match_episode_clip.py` — matcher CLIP (channels **I/S** réels, pas G/H/I dans le viewer historique)
- `scripts/generators/generate_scenes.py` — scenes
- `scripts/generators/generate_list_cards.py` — list-cards
- `scripts/generators/assemble_microlearning.py` — assembly (`--voice` obligatoire, ne lit pas selected_voice manifest)
- `scripts/_curate_highlights.py` — highlights (signature positionnelle : `python scripts/_curate_highlights.py v09_<topic>`)

### ⚠ REGISTER l'épisode AVANT toute commande batch

Chaque script batch (`clone_icl_all.py`, `generate_timings_all.py`, `generate_images_fe.py`) contient un dict `EPISODES = {...}` hardcoded. **Pour un v09 neuf, éditer chacun et ajouter une ligne** avant de lancer :

```python
"v09_<topic>": PROJECTS / "scripts/script_v09_<topic>.json",
```

Sinon `KeyError` immédiat.

---

## 0. TL;DR — flow E2E en 7 étapes

```
[E1] Subject ideation         5 min user — pick parmi 3 propositions originales
[E2] Script auto + review    20 min user — LLM-draft puis edit highlights
[E3] TTS + timings           10 min GPU — Qwen3 Clone + Whisper (auto)
[E4] Images stock-first      10 min user — accept top-K stock, flag rejects
[E5] Klein fallback bg       20 min GPU — auto re-gen sur rejects (background)
[E6] Scenes + assembly       15 min CPU — auto si highlights propres
[E7] UPLOAD pack auto         5 min user — pick 1 titre + 1 thumb parmi 10
```

**Total temps user actif** : ~45 min (vs ~2h v01-v08 avant auto-pack).
**Total temps machine** : ~45 min wall-clock (parallélisable plus loin).

---

## 1. ⚠ User-gate table — où tu interviens, où ça tourne seul

| Phase | User MUST | User MAY (skip OK) | Auto |
|---|---|---|---|
| E1 Subject | **Pick 1** parmi 3 propositions | Custom angle | Originality check vs v01-v08 |
| E2 Script | **Approve overall structure** | Edit highlights via /studio | LLM-draft + audit overlap + highlight auto-picker |
| E3 TTS | — | Re-trigger si voix rejetée | clone_icl_all + adaptive trim + timings Whisper |
| E4 Images | **Reject batch** (list shot IDs) | Wheel cycle in /studio for top 50 | Stock matcher G/H/I (CLIP cosine + semantic keywords) |
| E5 Klein fallback | — | Validate Klein outputs | ComfyUI dual-GPU regen sur rejects |
| E6 Scenes | — | — | generate_scenes + assemble_microlearning |
| E7 UPLOAD pack | **Pick title + thumb** | Edit description | 10 viral titres + 10 thumb composites + description + tags + settings |

**Décision : skip une gate "MAY" = OK, le default est éprouvé.**
**Skip une gate "MUST" = produit cassé.**

---

## 2. Identité Petit Malin — référence

| Élément | Valeur | Note |
|---|---|---|
| Couleur accent | `#FF6A00` orange brûlé | **JAMAIS #FF3B00 / red** |
| Couleur fond scenes | `#FFFFFF` pur (R=G=B=255) | normalize images via `normalize_to_pure_white(thr=235)` |
| Couleur fond banner / list-cards | `#131312` | seuls 2 endroits où c'est sombre |
| Police titres / thumbs | Poppins Bold | thumb caption + banner |
| Police list-cards | Poppins Medium (NON gras) | sans point final |
| Voice canon | `youtube500` | deep600 backup, deep800 rejected stylistic |
| Format vidéo | 1920×1080 @ 30fps H.264 + AAC 192k stereo | |
| Cadence pub | mardi 19h00 FR | régularité = signal algo |
| Cible durée | 4:00–5:30 (270–330 s) | <4 min = sous-développé, >6 min = retention drop |
| Cible shots | 100–140 | ~2.5 s par shot moyen |

---

## 3. Phase 0 — Setup chaîne (1× déjà fait)

Voir ancien playbook §0. État courant : chaîne créée, banner v2 uploadée, PP v2 orange uploadée, bio « 🧠 Salut ! Ici Petit Malin… » en place. Vérifier via `/youtube?project=microlearning_youtube` que tout match.

---

## 4. E1 — Subject ideation (5 min user)

### 4.1 Originality check vs v01–v08

Sujets déjà produits (auto-extracted from `scripts/script_v0?_*.json titles`) :

| Ep | Sujet | Angle |
|---|---|---|
| v02 | Dopamine / motivation panne | "T'as plus envie de rien" |
| v03 | Anxiété / overthinking | "Tu penses trop" |
| v04 | Confiance en soi | "T'es plus malin que tu crois" |
| v05 | Procrastination / scroll | "Préfère scroller que bosser" |
| v06 | Sommeil | "Tu dors mal et ça détruit tout" |
| v07 | Mémoire | "Retenir n'importe quoi" |
| v08 | Charisme | "3 secondes et c'est jugé" |

### 4.2 Topic candidates (refresh à chaque épisode)

Sujets neuro/psy non-couverts à fort potentiel viral :

| Candidat | Originality | CTR potential | Stock coverage |
|---|---|---|---|
| **Habitudes** (boucle automatique cerveau) | ✓ neuf | très haut (universel + actionable) | ✓ excellent |
| Décision fatigue (paradox of choice) | ✓ neuf | moyen-haut (abstrait) | ✓ bon |
| Empathie / lire les gens | ✓ neuf | haut (social) | ✓ bon |
| Burn-out (détection précoce) | overlap v02/v03 partiel | haut | moyen |
| Effet placebo / nocebo | ✓ neuf | moyen (curieux) | faible |
| Émotions / régulation | overlap v03 partiel | haut | bon |
| Créativité (débloquer) | ✓ neuf | moyen | bon |

**User reco par défaut** : *Habitudes*. Universel, actionable, stock coverage maxi, zéro overlap.

### 4.3 LLM-prompted subject brief (auto, à valider)

Une fois sujet choisi → générer brief : promesse, public, 4 techniques cibles, 1 metaphore cerveau, 1 stat choc, 1 cliffhanger. Output `scripts/_brief_v0X_<topic>.md`. Voir prompt template `scripts/generators/_brief_prompts.py` (TODO si pas existant).

---

## 5. E2 — Script (~20 min user, foreground)

### 5.1 Format JSON canonique

```json
{
  "title_concepts": ["10 signes que t'as un cerveau de motivé"],
  "shots": [
    {
      "id": 1,
      "section": "hook",
      "text": "Tu te lèves et y'a rien qui te motive.",
      "text_display": "Tu te lèves et y'a **rien** qui te motive.",
      "klein_prompt": "...",
      "image_query_en": "tired person on bed morning"
    }
  ]
}
```

`text` = TTS-fed (no `**`, no em-dash). `text_display` = scene_renderer-fed (markdown `**word**` → orange).

### 5.2 Structure narrative obligatoire

| Section | Shots | Rôle |
|---|---|---|
| `hook` | 10–12 | situation relatable → stat choc → promesse |
| `explication` | 20–28 | mécanisme cerveau + études + exemples |
| `technique_1` | 15–22 | intro `"Technique numéro un : <titre>."` → anecdote → science → application → résultat |
| `technique_2` | 15–22 | idem |
| `technique_3` | 15–22 | idem |
| `technique_4` | 15–22 | idem (optionnel `technique_5`) |
| `recap` | 8–12 | numéroté, premier shot dit "On récap." → word-image "RÉCAP" auto |
| `cta` | 3–5 | question commentaire + abo (🚫 PAS de teaser next-video avec titre — règle 2026-05-30) |

### 5.3 Règles d'écriture BLOQUANTES

- **Tutoiement systématique** (`tu`, jamais `vous`)
- Phrases courtes, rythme intime conversationnel
- ≥ 4 biais cognitifs (autorité, ancrage, complétude, rareté, réciprocité, négativité)
- Stat chiffrée précoce (hook ≤ shot 4)
- ZÉRO répétition inter-shots, ZÉRO métaphore cross-épisode
- Premier shot section `technique_N` doit commencer par `"Technique numéro N : <titre>."` (auto-list-card)
- PAS de `—` / `–` dans `text` (TTS lit "tiret"), `,` ou `:` à la place. Les `...` (pause) sont OK.
- **PAS de symboles ASCII/math** dans `text` : `=` `&` `@` `#` `*` `<` `>` `→` `←` `^` `+`. Qwen3 TTS les lit en anglais (`=` → "eq", `&` → "ampersand", etc.). Écrire le mot français : "égal", "et", "arobase", "fois", "inférieur/supérieur à", "plus", "vers", "puissance". Acceptable : `%` collé au digit ("23%"). Filet auto : `shared.tts_text_normalizer.normalize_for_tts` appliqué dans `clone_icl_all.py` avant Qwen3. **Incident historique** : v09 shot 27 "ok = ok" → "ok eq ok" (2026-05-19).
- 🚫 **PAS de promesse de prochaine vidéo avec titre spécifique dans le CTA** (règle 2026-05-30). "Prochaine vidéo : pourquoi X" est INTERDIT — cela nous oblige à produire ce sujet précis. Acceptable : "Abonne-toi pour la suite", "À mardi prochain", "Dis-moi en commentaire X". **Incident historique** : v09 shot 116 "Prochaine vidéo : pourquoi les gens intelligents dorment moins bien" retiré rétroactivement.
- 🌐 **MAX 2 occurrences même objet/concept dans les image_concept** (règle 2026-05-30). 1 répétition OK, mais varier. Si tu utilises "brain silhouette" sur 4 shots → échec. Maintenir une vue globale pendant l'écriture (cf `shared/klein_prompt_recipe.py` validateur + `petitmalin_auto/pipeline/image_concepts.py` instruction Claude).
- 🎬 **Padding final.mp4 obligatoire** (règle 2026-05-30). Tout `final.mp4` Petit Malin DOIT commencer par 1.0s + finir par 1.0s de blanc pur + silence stereo. Appliqué auto par `assemble_microlearning.py` via `shared/video_padding.py`. Override `--pad-start 0 --pad-end 0` debug uniquement, JAMAIS publication. Voir [`feedback_padding_canon`](memory) + `CLAUDE.md` §PADDING.

> 📘 **Bible script canon** : voir `petitmalin_auto/SCRIPT_RECIPE.md` — recette
> consolidée de v02/v03 publiés + v04-v09 refactorés (structure 5-act, ton,
> 10 biais cognitifs, 16 sources scientifiques pool, checklist quality_gate,
> anti-patterns identifiés). Source canonique pour rédiger automatiquement
> à la même qualité.

### 5.4 Highlights orange — règle rythme (CRITIQUE)

⚠ **HARD** : jamais 2 shots classiques consécutifs sans aucun élément orange (HL, W, ou LC). Au moins 1/2.
⚠ **SOFT** : max 3 HL consécutifs (au-delà, l'orange dilue).

3 sources contributives :
1. Text highlights : `text_display` avec `**mot**`
2. Word-images channel W (orange BG + mot blanc) : `tracking.selected_image=W`
3. List-cards (intros techniques) : auto-détectées via "Technique numéro N"

Cible empirique : ~55–65% shots classiques avec HL (v02 validé 62%).

**Auto-picker** : `scripts/_curate_highlights.py v4` (attention-mechanism tier-scoring). Action verbs 2e personne > connecteurs temporels. Topic word de l'épisode bloqué (ex: "habitude" dans v09). Max 2 occurrences par mot par épisode.

**Workflow** : open `/studio?episode=v09_<topic>&shot=1&filter=all` → sidebar "🎨 Highlights orange" → live preview + Sauver = persiste dans `script_<ep>.json`.

### 5.5 Audit auto avant scene-gen

```bash
.venv/bin/python -c '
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
print(f"orange={len(w_set|lc_set|hl_set)}/{n} = {100*len(w_set|lc_set|hl_set)/n:.1f}%")
'
```

Cible ≥ 50%. Sinon refaire passe highlights avant Phase 3.

---

## 6. E3 — TTS + voice timings (~10 min GPU, auto)

### 6.1 Qwen3 Clone ICL (dual-GPU)

```bash
.venv_qwen_tts/bin/python scripts/batch/clone_icl_all.py --episode v09_<topic>
```

- 3 voix générées par défaut : `deep600`, `deep800`, `youtube500` (cf `voice_refs/`)
- Adaptive trim (since 2026-05-09) — `trim_to_speech_onset` sur chaque chunk, plus de trim aveugle constant
- Manifest auto : `voice_manifest_<voice>.json` (temperature, repetition_penalty, trim_method=adaptive, full_text_chars)
- Avec dual-GPU : Qwen3 auto-pin GPU 1, pas besoin de kill ComfyUI

### 6.2 Whisper voice timings

```bash
.venv/bin/python scripts/batch/generate_timings_all.py --episode v09_<topic> --voice youtube500
```

- Whisper `large-v3` + period-counting matcher
- Output : `voice_timings_<voice>.json` (start/end per shot)
- **Last-shot clamp obligatoire** : `last.end = audio_dur - 0.05` (évite `-shortest` qui coupe le tail)

### 6.3 TTS pitfalls connus (lire avant)

| Cas | Fix dans `text` | `text_display` reste |
|---|---|---|
| "1 minute" → lu "un minute" (gender FR) | `une minute` | `**1 minute**` |
| "plus plus" → 2e "plus" → "plu" (sandhi) | `plus +` ou virgule | `**plus**` |
| Acronyme TRI / ADN | `T.R.I.` / `A.D.N.` | `**TRI**` |
| Em-dash dans hook | `,` ou `:` | em-dash possible mais déconseillé |

### 6.4 Sélection voix

`output_manifest.json` :
```json
{"episodes": {"v09_<topic>": {"selected_voice": "youtube500"}}}
```

---

## 7. E4 — Images stock-first (~10 min user)

### 7.1 Workflow stock-first (canonical depuis 2026-05-12)

**Avant** : Klein 4B en premier (~ 30 min GPU), puis verdict, puis re-gen sur rejets.
**Maintenant** : stock matcher en premier (instantané), Klein en fallback background sur rejets.

### 7.2 Stock matcher (instantané, channels I/S)

Le catalog réel a 2 channels stock :
- **I** = Icônes / pictogrammes (Lucide, FontAwesome, Heroicons, emojis) — SVG/PNG transparent
- **S** = Storyset / drawings / illustrations (Undraw, Storyset, Manypixels) — line-art line/color

(Le viewer historique parle de G/H/I pour des raisons UI — sous le capot c'est I + S.)

Score = α=0.7 · CLIP cosine(image_embedding, shot_text_EN_embedding) + 0.3 · keyword overlap.

```bash
.venv_comfyui/bin/python scripts/stock/07_match_episode_clip.py --episode v09_<topic> --top-k 200
```

Output : `projects/microlearning_youtube/segments/v09_<topic>/stock_matches.json` avec top-K candidats par shot par channel.

Pré-requis : embeddings CLIP de l'asset déjà encodés (37k done, vérifier avec `sqlite3 workspace/.cache/stock/_index.sqlite "SELECT COUNT(*) FROM assets WHERE clip_embedding IS NOT NULL"`).

### 7.3 User review in /studio

```
http://localhost:8765/studio?project=microlearning_youtube&episode=v09_<topic>&tab=select
```

Pour chaque shot : preview top-1 (S+I cyclables) → user keystroke Z/S/Q/D pour cycler dans le top-50, **Confirm** pour valider. Sélection écrite via `POST /api/stock_select` → tracking : `selected_image=<channel I or S>`, `verdict_<channel>_image=approved`.

**Shots non-validés** : pas de marqueur formalisé pour l'instant — user note les shot IDs à régénérer Klein. (Future : automatiser via marqueur `selected_image=null` queryable.)

### 7.4 Klein fallback en BACKGROUND (parallèle)

Pendant que user review G/H/I, on lance Klein 4B sur TOUS les shots (insurance). Si user rejette stock → on a déjà l'alternative Klein.

```bash
bash launch_comfyui_dual.sh
nohup .venv/bin/python scripts/batch/generate_images_fe.py --episode v09_<topic> --channel F > workspace/logs/klein_v09.log 2>&1 &
```

- Klein 4B FP8, 4 steps, CFG 1.0, seed=900, 1024×576
- Dual-GPU pool (port 8188 GPU 0, 8189 GPU 1), round-robin
- ~ 25 s/shot × 110 shots × 0.5 (parallèle) = ~ 23 min total

Après user feedback : si rejected_stock shots > 0, propose les Klein F pour ces shots dans /studio. User pick.

### 7.5 Klein F prompt template

```
DA Petit Malin (PROMPT_PREFIX) :
"cute pictogram doodle illustration, thick black ink outlines on PURE WHITE background,
minimalist hand-drawn flat style, isolated subject centered, plenty of white space,
{scene_description}, no text, no labels, no clock, no shading, no gradient,
bold outline only"
```

- **JAMAIS** de texte dans le prompt (Flux/Klein hallucinent)
- **JAMAIS** d'horloges (mains toujours hallucinées) — préférer hourglass ou calendrier
- Digits OK (1, 2, 3)

Post-process : `normalize_to_pure_white(threshold=235)` pour forcer pixels near-white → 255,255,255 pur (match fond gauche thumb).

### 7.6 Word-images (channel W)

Pour shots `recap` premier ou keyword fort isolé → user clique "Generate Word-Image" dans /studio. Backend : `_render_word_image_frame(word="RÉCAP", bg=#FF6A00, fg=#FFFFFF, font=Poppins Bold)`. Écrit `shot_NN_word_<slug>.png` + tracking `selected_image=W`.

---

## 8. E6 — Scenes + Assembly (~15 min CPU, auto)

### 8.1 Pre-flight check (auto)

```bash
.venv/bin/python scripts/preflight_episode.py --episode v09_<topic>
```

Vérifie :
- Tous shots ont `selected_image` (G/H/I/F/W) dans tracking
- Tous shots ont `voice_timings_<voice>` entry
- Highlights audit ≥ 50% orange
- TTS manifest `full_text_chars == script chars`

(TODO si pas existant — script de quelques lignes à écrire).

### 8.2 Generate scenes

```bash
.venv/bin/python scripts/generators/generate_scenes.py --episode v09_<topic>
```

Pour chaque shot :
- Layout pioché dans `DEFAULT_LAYOUT_CYCLE` (dominante `text_below`)
- Transition dans `DEFAULT_TRANSITION_CYCLE` (dominante `fade_slide_up`)
- Durée = audio shot via voice_timings
- `text_display` markdown `**` → orange `#FF6A00`
- Trailing `.` strippé, `?` `!` `...` préservés
- Ink-to-alpha auto sur Klein/Flux (halo blanc → transparent)

### 8.3 List-cards

```bash
.venv/bin/python scripts/generators/generate_list_cards.py --episode v09_<topic>
```

Auto-détect "Technique numéro N : <titre>" via `list_card_intro_detect`. Pattern `grid` default, Poppins Medium, slide 8s loop.

### 8.4 Final assembly

```bash
.venv/bin/python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube --episode v09_<topic> --voice youtube500
```

Sortie : `output/v09_<topic>_youtube500.mp4` (~12–17 MB, 1920×1080@30).

Sélection finale → `output_manifest.json` :
```json
{"episodes": {"v09_<topic>": {"selected": "v09_<topic>_youtube500.mp4", "selected_voice": "youtube500"}}}
```

---

## 9. E7 — Auto-pack publication (UPLOAD_<ep>.md)

### 9.1 Génération auto-pack

```bash
.venv/bin/python scripts/generators/generate_upload_pack.py --episode v09_<topic>
```

Produit `output/v09_<topic>/UPLOAD_v09_<topic>.md` avec :

1. **10 titres viraux ULTRA-POSITIFS** (pattern identity-flatter canon "10 signes que tu es un génie sans le savoir") :
   - Listicle + identity flatter + reveal caché
   - Tous postulent le viewer est **déjà** capable → la vidéo lui montre la preuve
   - Biais : listicle, identity-flatter, conditional, social-proof, transformation, surprise-reframe, destiny, autorité, curiosity-gap
   - **ÉVITER** : counter-intuitive accusatoire ("T'es pas X"), "On t'a menti", "personne te dira", "foutu", "détruit"

2. **10 thumbnails composites** :
   - 1280×720, DA `#FF6A00` (JAMAIS #FF3B00)
   - Texte gauche 52% (3 lignes Poppins Bold, ligne 2 surlignée orange)
   - Image droite 48% (cover-crop d'un visuel doodle Klein/stock — ratio 614:720 ~ 0.853)
   - Naming : `v09_<topic>_<suffix>.png` dans `youtube_preview/variants/v4_aggressive/assets/thumbnails/`
   - Browser : `/thumbnails/compare?project=microlearning_youtube`
   - Pick winner via UI → écrit `episodes.<ep>.thumbnail_winner` dans output_manifest

3. **Description YouTube** (copy-paste pure, séparée des notes internes) :
   - Hook 3 lignes percutantes
   - Promesse claire (sans spoiler)
   - Chapitres timecodes (auto-extraits des sections script)
   - Sources scientifiques 3-4 (livres + papers)
   - Question d'engagement
   - CTA abo + cadence
   - 6 hashtags topic-spécifiques

4. **Tags** : 25–30 tags FR (auto-extraits des keywords script + topic-générique + chaîne)

5. **Settings YouTube Studio table** (toutes valeurs) :
   - Visibilité : Programmé mardi 19h00 FR
   - Catégorie : Éducation
   - Audience : Pas pour enfants
   - Playlist : Petit Malin — Saison 1
   - **Premiere mode : NON** (chaîne <500 subs → "live to 0" pollue heure algo)
   - Commentaires : Activés, tri "Top"

6. **Comment à épingler** (copy-paste)

7. **NOTES INTERNES** (clairement séparées avec `# 📝 NOTES INTERNES — ne PAS uploader`) :
   - Take éditorial (pourquoi positif vs négatif)
   - Stratégie publication J-1 / J0 / J+1-7
   - Métriques cibles
   - A/B test plan
   - Métadonnées techniques + lineage

### 9.2 Pattern titres viraux ultra-positifs (canon)

```
[NUMBER] [SIGNES/HABITUDES/PREUVES] [POSITIVE IDENTITY] [HIDDEN/SECRET]

Exemples :
- "10 signes que t'es plus motivé que t'imagines"
- "8 trucs que font les hyper-productifs (tu en fais déjà 3)"
- "Si tu fais ça, t'es plus discipliné que 95% des gens"
- "4 preuves que ton cerveau a un potentiel énorme"
- "Tu fais déjà 80% du chemin — voilà les 20% restants"
```

Anti-pattern (sur chaîne neuve < 1k subs) :
```
"5 erreurs qui détruisent ta motivation" → high CTR, low retention, low LTV subs
```

### 9.3 Workflow user

1. Lance auto-pack
2. Ouvre `output/v09_<topic>/UPLOAD_v09_<topic>.md` (rendu dans panel description /storyboard)
3. Pick titre dans `📋 TITRES`
4. Pick thumb dans `/thumbnails/compare` → marque winner via UI (POST `/api/thumbnail_pick_winner`)
5. Copy-paste sections `⚙ COPY-PASTE` vers YouTube Studio
6. Run `scripts/clean_metadata.sh` sur Mac dédié AVANT upload

---

## 10. E8 — Upload YouTube (Mac dédié)

```bash
# Sur Mac (PC dev jamais)
scp output/v09_<topic>/final_*.mp4 mac:~/Downloads/petitmalin_upload/
scp youtube_preview/variants/v4_aggressive/assets/thumbnails/v09_<topic>_<winner>.png mac:~/Downloads/petitmalin_upload/
ssh mac '
  cd ~/Downloads/petitmalin_upload/
  ./clean_metadata.sh    # exiftool + ffmpeg -map_metadata -1 + xattr strip
'
```

Puis YouTube Studio :
- Upload MP4 → Programmé mardi 19h00 FR
- Champs : copy-paste depuis UPLOAD_<ep>.md sections `⚙`
- Thumb upload : winner file
- End screen : 1× vidéo suggérée + 1× abo (15 dernières sec)
- Pin commentaire dans les 5 min après publication
- Post Community tab veille (J-1) — teaser

---

## 11. Best practices cross-pipeline

### 11.1 Lineage (intransigeant)

- Tout asset = manifest JSON (model + seed + prompt + params + date)
- `output_manifest.json` au niveau projet liste tous MP4 finaux avec voice retenue + raison rejet des autres
- `verdict_<channel>_image` dans tracking → audit-trail des sélections
- `do_not_delete: true` sur tout asset rejeté (versionner, jamais supprimer)

### 11.2 Versioning

- `_v2`, `_v3`, `_pretrim_v1` plutôt qu'écraser
- Backup avant retraitement (cf `retrim_episode_voice.py`)
- `INTERDICTION ABSOLUE` de `rm`/`unlink` sur assets validés (cf CLAUDE.md)

### 11.3 GPU dispatch

- **Dual 3090 depuis 2026-05-07** : `shared.gpu_config.pick_gpu_for(job)` → GPU 0 ComfyUI, GPU 1 TTS/Whisper/Ollama
- Power cap 260 W chacun, thermal abort 83 °C
- Coexistence Qwen3 + ComfyUI = OK (vs single-GPU mutex avant)
- ThermalLogger CSV + watchdog inline `_wait_if_hot()` dans workers

### 11.4 Anti-patterns à NE PAS reproduire (incluant les règles CLAUDE.md)

| Anti-pattern | Correctif | Origine |
|---|---|---|
| **`rm`/`unlink` sur assets validés** | versionner v2/v3, JAMAIS supprimer (CLAUDE.md règle absolue) | INTERDICTION ABSOLUE projet |
| **Écrire hors `/media/adam/ssd1to/`** | tout reste sur SSD (logs, temp, outputs) | CLAUDE.md critical |
| **Lancer GPU sans dry-run** | toujours valider prompts + shot mapping AVANT batch (coût zéro vs heures de gâchis) | CLAUDE.md règle |
| **Générer hors pipeline** (direct ComfyUI / TTS subprocess) | TOUT par `generate_images_fe.py` / `clone_icl_all.py` (sinon casse lineage) | CLAUDE.md règle |
| **Manifest pas re-sync après gen** | `n_shots` = file count on disk (glob), pas batch counter | lineage break v02-v06 |
| Trim TTS aveugle 0.4s | `trim_to_speech_onset` adaptive | v02 deep800 décapité 2026-05-09 |
| Pad/depad LTX asymétrique | `pad_audio` + `depad_video` matched | v02 final coupé tail |
| Em-dash dans `text` TTS | `,` ou `:` à la place | Qwen3 mal-phrase |
| ThermalLogger sans gate | `_wait_if_hot()` inline dans workers | observer-only ne throttle pas |
| `pgrep -f` self-match | check exact PID via `kill -0 $PID` | infinite loop monitor |
| Highlights regen sans curated v4 | passe `_curate_highlights.py` AVANT scene gen | v04-v07 0 highlights 4× signaler |
| Title clickbait négatif sur chaîne neuve | identity-flatter ultra-positif (post-v02 pivot 2026-05-13) | v02 avait clickbait négatif → user demande positif après publication |
| Thumb non-conforme #FF3B00 | toujours `#FF6A00` DA | rouge ≠ orange brûlé |
| Annoncer "auto" pour scripts inexistants | dire honnêtement ce qui marche + ce qu'il reste à écrire | critique agent 2026-05-13 |

---

## 12. Fixes critiques toujours actifs (ne pas casser)

1. **Ink-to-alpha transparency** (`shared/scene_renderer.py::_ink_to_alpha`) — Klein/Flux PNG line-art → fond imparfait 253-254 transparenté, halo rectangulaire éliminé.

2. **W channel priority** (`generate_scenes.py::_selected_word_image_for_shot`) — `selected_image=W` → lit le mot depuis manifest et render orange BG + mot blanc dynamique.

3. **Stale per-episode timestamps** (`storyboard_viewer.py`) — fraîcheur MP4 compare contre `verdict_*_image_timestamp` de l'épisode SPÉCIFIQUE, pas mtime tracking.json global.

4. **Highlights règle rythme** (`scripts/_curate_highlights.py v4`) — attention-mechanism tier-scoring, topic word bloqué, max 2 occurrences/mot.

5. **Voice timings v04 fix** — period-counting matcher (vs LCS legacy), `--force` si shot 1 > 5s pour texte court.

6. **Thumbs compare grid padding** — `n_variants` = max thumbs across eps, paddé `tc-thumb empty`.

7. **`update_verdict` line en int** (`shared/tracking.py`) — TypeError silencieux sur `line + 1` si str.

8. **SVG raster cairosvg + mtime-keyed cache** (channels G/H/I).

9. **Scene auto-archive prior** (`_archive_prior_scene_variants` on re-render).

10. **TextSplitter v2 OR-merge** (`_tokenize_highlights`) — apostrophes `t'**word**` matchent correctement.

11. **Description panel /storyboard** lit `output/<ep>/UPLOAD_<ep>.md` markdown rendu live.

12. **Thumbs regex acceptante** (`r"(v\d+_[a-z]+)(?:_(.+))?$"`) — accepte tout suffix sans casser le grid.

---

## 13. Workflow type — v09 from scratch (single-session)

```bash
EP=v09_habitudes  # à choisir en E1

# === E0 — Register l'épisode dans les 3 dicts EPISODES (5 min) ===
# Éditer scripts/batch/clone_icl_all.py + generate_timings_all.py + generate_images_fe.py
# Ajouter : "v09_habitudes": PROJECTS / "scripts/script_v09_habitudes.json"

# === E1 — Subject (5 min user) ===
# Pick topic + draft brief manuel (LLM Claude/ChatGPT avec template §4.3)

# === E2 — Script (20 min user) ===
# Édite scripts/script_$EP.json (modèle : scripts/script_v02_dopamine.json)
# Open /studio?episode=$EP&shot=1 pour highlights edit live
.venv/bin/python scripts/_curate_highlights.py $EP    # signature positionnelle

# === E3 — TTS + timings (auto, 10 min GPU) ===
.venv_qwen_tts/bin/python scripts/batch/clone_icl_all.py --episode $EP
.venv/bin/python scripts/batch/generate_timings_all.py --episode $EP --voice youtube500

# === E4 — Images stock-first (10 min user) ===
.venv_comfyui/bin/python scripts/stock/07_match_episode_clip.py --episode $EP --top-k 200
# Lit script → écrit segments/$EP/stock_matches.json (channels I + S)
# User review /studio → POST /api/stock_select → tracking.json

# === E5 — Klein fallback EN PARALLÈLE de E4 ===
bash launch_comfyui_dual.sh
mkdir -p workspace/logs
nohup .venv/bin/python scripts/batch/generate_images_fe.py --episode $EP --channel F \
  > workspace/logs/klein_$EP.log 2>&1 &
# ⚠ Régénère TOUS les shots Klein F — du gâchis si stock-pick suffit pour 90%.
#    Future optim : lancer Klein seulement sur shots où stock top-1 score < seuil.

# === E6 — Scenes + assembly (auto, 15 min CPU) ===
.venv/bin/python scripts/generators/generate_scenes.py --episode $EP
.venv/bin/python scripts/generators/generate_list_cards.py --episode $EP
.venv/bin/python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube --episode $EP --voice youtube500
# ⚠ --voice est obligatoire CLI — assemble ne lit PAS output_manifest.selected_voice

# === E7 — UPLOAD pack (5 min user) ===
# Pas de script générique encore — copier output/v02_dopamine/UPLOAD_v02_dopamine.md
# comme template et adapter (titres viraux ultra-positifs + thumbs 10 variants)
cp output/v02_dopamine/UPLOAD_v02_dopamine.md output/$EP/UPLOAD_$EP.md
# Éditer manuellement § TITRES, § THUMBNAILS, § DESCRIPTION

# === E8 — Upload (Mac dédié, scripts/clean_metadata.sh doit déjà être sur Mac) ===
scp output/$EP/final_*.mp4 mac:~/Downloads/petitmalin_upload/
scp youtube_preview/variants/v4_aggressive/assets/thumbnails/${EP}_<winner>.png mac:~/Downloads/petitmalin_upload/
ssh mac 'cd ~/Downloads/petitmalin_upload/ && ./clean_metadata.sh'
# → Upload via YouTube Studio web UI (copy-paste depuis UPLOAD_$EP.md)
```

**Total temps user actif (E1+E2+E4+E7) : ~45 min.**
**Total temps machine wall-clock : ~45 min (parallélisé E4+E5).**

---

## 14. Scripts à écrire (gaps actuels)

État honnête : certains automatismes décrits ci-dessus ne sont pas encore packagés. Liste à combler :

- [ ] `scripts/generators/_brief_prompts.py` — LLM-prompted brief generation depuis subject
- [ ] `scripts/preflight_episode.py` — single-command audit avant scenes
- [ ] `scripts/generators/generate_upload_pack.py` — auto UPLOAD_<ep>.md (titres + thumbs + description)
- [ ] `scripts/stock/05_match_episode.py` — confirmer signature (déjà `_episode` matcher quelque part ?)

Tant que ces 4 scripts ne sont pas écrits, exécuter manuellement (cf v02 manual cycle 2026-05-12 → 13). Les générateurs viraux pour `UPLOAD_<ep>.md` peuvent partir du modèle `v02_dopamine/UPLOAD_v02_dopamine.md` qui est canonique.

---

## 15. À itérer (future)

- [ ] Auto-pick layout selon `shot.section` (hook=full_image, technique=text_left)
- [ ] Auto-detect mots-clés → highlight orange (proposition LLM pré-curation)
- [ ] Mode vertical 1080×1920 pour Shorts (variants/v5_shorts/)
- [ ] Newsletter Substack auto par épisode
- [ ] A/B title YouTube après 100 vues si CTR < 4%
- [ ] PsyMinute-style channel (calme, public + âgé) — Projet 2 séparé

---

## Index docs détaillés

- DA visuelle : `_shared/da_references.md` (banner + PP + couleurs)
- Bio + angles : `_shared/bio_proposals.md`
- Titres viraux + biais : `_shared/viral_titles_biases.md`
- List cards : `_shared/list_cards_system.md`
- Scenes : `_shared/scenes_system.md`
- Anonymat upload : `scripts/clean_metadata.sh`
- DA legacy (channels A-F historique) : `DIRECTION_ARTISTIQUE.md`
- Modèle UPLOAD : `output/v02_dopamine/UPLOAD_v02_dopamine.md`

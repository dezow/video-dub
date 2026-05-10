# Direction Artistique — Chaîne Micro-Learning YouTube

## PROCESSUS DE PRODUCTION D'UN ÉPISODE

Le pipeline est toujours le même, dans cet ordre :

### Étape 1 : Script viral

**Format :**
- Durée cible : **5 minutes minimum**
- Shots : **~120-146**, chacun = 1 phrase de narration (2-5s) + 1 image
- Rythme : 2-3s par image en moyenne, jamais plus de 5s sur un seul plan
- Chaque shot = `text` + `image_prompt` + `klein_prompt` (F) + `flux_prompt_E` (E)

**Structure narrative (format prof-qui-explique) :**
1. **Hook** (~12 shots) : situation relatable vécue par le viewer → stat choc → promesse "dans cette vidéo"
2. **Explication neuro** (~20-28 shots) : mécanisme du cerveau spécifique au sujet, études, exemples
3. **4-5 techniques** (~15-22 shots chacune) : intro → mini-histoire/anecdote → science → application concrète → résultat
4. **Récap** (~8-12 shots) : résumé numéroté des techniques
5. **CTA** (~3-5 shots) : question commentaire liée au sujet + abonnement + teaser épisode suivant

**Écriture :**
- Tutoiement systématique, jamais "on" ou "vous"
- Ton d'expert confiant, proche, bienveillant — jamais condescendant
- Phrases courtes et percutantes, style conversationnel intime
- Min 4 biais cognitifs par script (négativité, autorité, ancrage, complétude, rareté, réciprocité)
- Accroches chiffrées : stats, %, durées concrètes
- Viralité / rétention : chaque section doit donner envie de voir la suivante
- Zéro répétition entre shots — chaque phrase apporte une info NOUVELLE

**Unicité entre épisodes (CRITIQUE) :**
- Le hook doit accrocher sur une situation UNIQUE au sujet
- Pas de copié-collé de formulations entre épisodes
- Pas de métaphore/anecdote réutilisée d'un épisode à l'autre
- Les études citées doivent être différentes entre épisodes
- L'angle d'explication neuro doit être spécifique au sujet
- ep03 est la référence — les autres ne doivent PAS dupliquer ses motifs narratifs

**Prompts images :**
- `image_prompt` : description conceptuelle courte
- `klein_prompt` (F) : description géométrique ultra-précise pour Klein 4B (chaque forme nommée, positions, expressions)
- `flux_prompt_E` (E) : 1 ligne courte et directe pour Flux Dev 10 steps (style ep02_simple)
- Règles anti-hallucination : pas de concepts abstraits, que des formes physiques, max 2-3 éléments par image
- **INTERDIT dans les prompts E/F** : tout texte/mot/label (chiffres seuls OK), toute horloge (aiguilles hallucinées → utiliser sablier/calendrier)

### Étape 2 : Voix complète
1. Pipeline ICL Chunked — voir section VOIX ci-dessous
2. Split le texte en N chunks de ~700-800 chars à frontière de shot
3. Clone ICL chaque chunk (max_tokens=2048, `--ref-text`)
4. **Adaptive trim** (depuis 2026-05-09) : `shared.audio_utils.trim_to_speech_onset` détecte le début soutenu de la parole par RMS — remplace le `TRIM_S=0.4` aveugle qui mangeait du contenu sur les voix démarrant tôt (post-mortem v02 deep800)
5. Concat les chunks trimés → `full_voice_{voice}.wav`
6. **Garder les chunks** (`_chunk_{voice}_{N}.wav`) — JAMAIS supprimer
7. **Voix prod (depuis 2026-05-09)** :
   - **`youtube500`** = DEFAULT canal Petit Malin (cf `output/output_manifest.json`)
   - `deep600` = candidate alternative (acceptée)
   - `deep800` = **REJECTED_STYLISTIC** — timbre refusé par user, ne pas re-générer ni proposer dans le viewer (voir feedback_voice_deep800_rejected.md)
8. Script : `scripts/batch/clone_icl_all.py --episode {ep}`

### Étape 3 : Images
1. Générer les images D (page blanche, illustration encre) pour TOUS les shots
2. Style favori actuel : **channel D** — fond blanc pur, illustration éditoriale détaillée
3. Modèle : Flux 2 Dev FP8 (10 steps = 3x plus rapide, qualité quasi identique)
4. Exploration en cours : Flux.2 Klein 4B (potentiellement 15-20x plus rapide)
5. Channels B (close-up cahier) : quand GPU libre, pas prioritaire
6. Channels A + C : premier + dernier shot seulement

### État actuel (mis à jour 22/04/2026 — après audit complet, voir AUDIT_STATUS_20260422.md)

| Ep | Shots | F | E | D | A | B | C | Audio 3 voix | MP4 assemblé |
|----|-------|---|---|---|---|---|---|--------------|--------------|
| v02 dopamine | 104* | 104 | 17 | 38 | 18 | 16 | 16 | ✓ | 3/3 |
| v03 anxiete | 146 | 146 | 31 | 25 | 21 | 24 | 24 | ✓ | 3/3 |
| v04 confiance | 115 | 115 | 22 | 23 | 16 | 23 | 23 | ✓ | 3/3 |
| v05 procrastination | 122 | 122 | 18 | 16 | 0 | 0 | 0 | ✓ | 3/3 |
| v06 sommeil | 130 | 130 | 2 | 0 | 0 | 0 | 0 | ✓ | 3/3 |
| v07 memoire | 130 | 130 | 30 | 0 | 0 | 0 | 0 | ✓ | 3/3 |

*v02 : hook rework en cours (voir `_TODO_QUEUE.md`) — passera à 109 shots.

**Status production** : toutes les images F sont générées, les 18 MP4 finaux sont assemblés. Les épisodes sont au stade **review user** (verdicts partiellement saisis, aucun épisode 100% validé). Cf `tracking.json` + `AUDIT_STATUS_20260422.md` pour le détail par épisode.

### Guide opérationnel
Voir `CHECKLIST_PRODUCTION.md` pour le processus complet étape par étape (script → audio → images → review → assemblage).

## PRINCIPES FONDAMENTAUX

1. **Rétention > tout** — chaque choix (visuel, voix, rythme) est évalué sur "est-ce que ça donne envie de revenir ?"
2. **1 idée = 1 image** — jamais de scène complexe multi-concepts. Une image doit être comprise en < 2 secondes
3. **Le texte est overlay** — les modèles IA ne savent pas écrire. Labels, titres, chiffres = ajoutés en post-prod
4. **Fond BLANC préféré** — plus propre, plus lisible, plus pro que le beige papier
5. **Rythme dynamique** — l'image change toutes les 3-5 secondes. Pas de plan fixe > 8 secondes

## RÈGLES D'ÉCRITURE DES SCRIPTS

1. **ZÉRO RÉPÉTITION** — jamais deux shots qui disent la même chose, même reformulée. Relire le script entier avant de valider.
2. **Chaque phrase doit apporter une information NOUVELLE** — pas de redites, pas de "résumé de ce qu'on vient de dire"
3. **Ton viral / attention-catcher** — le viewer doit se sentir plus intelligent après chaque shot. Donner l'impression d'apprendre quelque chose d'utile et peu connu.
4. **Style micro-learning** — formulations directes, percutantes, pas de blabla. "Ton cerveau fait X parce que Y" > "En fait, il se trouve que..."
5. **Accroches chiffrées** — utiliser des stats, des %, des durées concrètes. "5 fois plus d'impact" > "beaucoup plus d'impact"
6. **Tutoiement systématique** — parler directement au viewer, pas de "on" générique

### BIAIS PSYCHOLOGIQUES POUR LA VIRALITÉ (CRITIQUE)

Exploiter systématiquement les biais cognitifs dans l'écriture des scripts :

- **Biais de confirmation** — Commencer par ce que l'auditeur croit déjà ("Tu sens que t'es pas comme les autres..."), puis renforcer. L'auditeur se sent compris → partage.
- **Biais de négativité** — Le négatif accroche 3x plus que le positif. Hook = problème douloureux, pas solution. "Pourquoi t'as PLUS envie de rien" > "Comment retrouver la motivation"
- **Biais d'ancrage** — Poser un chiffre choc en premier ("73% des gens"), tout le reste est évalué par rapport à cet ancre.
- **Biais émotionnel** — Toucher l'émotion AVANT la logique. Le viewer doit ressentir avant de comprendre. "T'es pas paresseux" (soulagement) → explication scientifique.
- **Biais d'autorité** — Citer la science, les études, le cerveau. "Des chercheurs de Stanford ont montré que..." = crédibilité instantanée.
- **Biais de rareté** — "Ce que personne ne te dit", "Le secret que...", "La technique que 90% des gens ignorent"
- **Biais de complétude** — "4 techniques" → l'auditeur DOIT voir les 4. Structurer en listes numérotées pour maximiser la rétention.
- **Biais de réciprocité** — Donner de la valeur gratuite ("Je vais t'expliquer exactement comment...") → l'auditeur se sent redevable → abonnement.

**Règle** : chaque script doit utiliser AU MINIMUM 4 de ces biais, identifiés explicitement dans les notes de production.

## STYLE VISUEL

### Illustrations
- **Bonhommes bâtons** en situations simples (1 action par image)
- **Infographies minimalistes** : flèches, icônes, listes, avant/après
- Style "dessin à main levée" / "tablette graphique" — pas parfait = authentique
- Couleurs : **noir** (traits) + **rouge** (négatif) + **vert** (positif). Pour les highlights de texte/sous-titre on utilise **`#FF6A00` (orange Petit Malin)** — pas jaune (jaune réservé aux post-its dans les illustrations).
- Fond : **BLANC** (pas beige/kraft — trop sale à l'écran)

### Sous-titres animés (depuis 2026-05-10)
Les sous-titres apparaissent dans les scenes (`shared/scene_renderer.py`)
avec sub-titre + image animés en SMM-style transitions (fade + slide).
Règles canon :

- **Highlight orange** : entourer 1-3 mots-clés MAX par scène avec `**markdown**` dans le champ optionnel `text_display` du shot. Le mot rendu apparaît en `accent_color` (`#FF6A00`) au lieu de `text_color` noir. Le champ `text` (lu par TTS) reste **intact** — la lineage voix n'est jamais mutée.
- **Pas de point final** : le `.` final de chaque sous-titre rendu est strippé automatiquement (`_strip_trailing_period_for_subtitle` dans `generate_scenes.py`). KEEP : `?`, `!`, `...`. Le script JSON garde TOUTE la ponctuation (TTS en a besoin pour la diction).
- **Image-mot (word-image)** : pour remplacer une image GenAI insatisfaisante OU créer du dynamisme visuel, set `SceneSpec.word_image_text="DOPAMINE"` ou via CLI `--word-image N:WORD` ou via le checkbox "🟧 Image-mot" dans le viewer storyboard. Rend un fond plein orange + mot blanc HUGE centré, fond+texte avec timings indépendants (fond fade rapide 0.30s, texte 0.50s normal).
- **List-card intro** : sur les shots qui démarrent une section "Technique numéro N", "Étape N", "Règle N", etc., le viewer + le pipeline assemblent le **list-card MP4** (`segments/<ep>/list_cards/technique_<n>.mp4`) en place de l'image GenAI. Détecteur strict text-match dans `shared/list_card_intro_detect.py` (audited zéro faux-positif sur v02-v07 — voir `feedback_scenes_highlight_word_image.md`).
- **Cycle transitions** (anti-monotonie) : 8 paires (enter, exit) cycliques. **Règle de cohérence** : enter/exit doivent partager la **même direction nommée** (ex: `fade_slide_up + fade_slide_up` = motion UP continue), JAMAIS opposites — sinon l'image entre par le bas et ressort par le bas (bug 2026-05-10).

### Ce qui marche (AB test du 05-06/04)
- Prompts SDXL atomiques : 1 concept, 1 personnage, 1 action
- LoRA "doodle" (DoodleRedmond) : le plus proche du style voulu
- **Style "sketchnote sur bureau"** : bord de carnet visible à gauche, livre ouvert vu de dessus, dessins dans le carnet. Donne un côté "présentation" / "dessin main levée" très apprécié (ref: balance_scale_doodle et balance_scale_raw)
- SVG programmatique : structure propre, utile pour les layouts complexes (checklists, avant/après)

### RÈGLES ANTI-HALLUCINATION FLUX (CRITIQUE — mis à jour 07/04/2026)

Flux 2 hallucine systématiquement sur certains types d'éléments. Les prompts doivent être **simples, concrets, centrés sur des personnages humains**.

**CE QUI CAUSE DES HALLUCINATIONS (INTERDIT) :**
- **Texte/mots/labels** dans les dessins → TOUJOURS hallucinés. **PROHIBITION TOTALE** de tout texte dans les prompts E/F. Les chiffres seuls (1, 2, 3...) sont OK.
- **Horloges** (toutes formes) → les aiguilles sont systématiquement hallucinées, même sans heure précise. **PROHIBITION TOTALE** — utiliser un sablier ou un calendrier à la place.
- Boutons, interrupteurs, jauges, compteurs, thermomètres → déformés ou illisibles
- Verrous, cadenas, serrures, mécanismes → formes aléatoires
- Checklists, listes numérotées → nombre d'items faux, texte halluciné
- Concepts abstraits ("stuck/glued", "alternance") → Flux simplifie ou invente
- Cerveaux avec des éléments mécaniques (bouton ON/OFF, levier) → déformés

**CE QUI FONCTIONNE (À PRIVILÉGIER) :**
- **Personnages avec émotions claires** : posture, expression faciale, geste
- **Objets et décors simples** : livre, téléphone, bureau, canapé, parc, arbre, maison — TOUS OK tant qu'ils sont décrits précisément et simplement
- **Métaphores physiques concrètes** : boule de neige, escalier, chemin, rocher, balance
- **Scènes du quotidien** : personne au bureau, dans un lit, sur un banc
- **Comparaisons côte à côte** : avant/après, gauche/droite, 2 personnages contrastés
- **Chiffres seuls** (1, 2, 3, 4) sans texte autour — OK
- **Max 2-3 éléments visuels** par image

**RÈGLE D'OR : décrire EXACTEMENT et PRÉCISÉMENT ce qui doit apparaître visuellement. Pas de concept abstrait — une description physique complète de chaque élément, sa position, sa taille, son apparence. Si tu ne peux pas le dessiner toi-même en lisant le prompt, c'est trop abstrait.**

### Style visuel VALIDÉ : "CAHIER SUR BUREAU" — marque distinctive de la chaîne

**Concept** : Chaque image montre un cahier/carnet ouvert vu de dessus posé sur un bureau. Le dessin (doodle) est DANS le cahier. Le cahier, le bureau et le stylo sont des éléments RÉCURRENTS qui forment l'identité visuelle de la chaîne.

**Éléments fixes (identité reconnaissable) :**
- Toujours le MÊME cahier (reliure spirale ou couture visible)
- Toujours la MÊME table/bureau en bois derrière
- Toujours le MÊME stylo posé à côté (noir, fin, type feutre/Pilot)
- Le stylo ne fait PAS partie du dessin — il est posé à côté

**Variations autorisées (pas de copier-coller) :**
- Le stylo peut être posé à différents endroits (haut, bas, côté)
- On peut voir la page de gauche OU de droite du cahier
- Les pages peuvent être tournées (plus ou moins avancé dans le cahier)
- La table peut montrer d'autres éléments de bureau (gomme, tasse, trombones)
- L'angle de vue peut varier légèrement (toujours top-down mais pas identique)

**Ce qui ne change JAMAIS :**
- Vue de dessus (top-down)
- Cahier ouvert au centre
- Bureau en bois/surface derrière
- Stylo visible quelque part

**Style FINAL validé (06/04/2026) : "cahier spiral discret"**

Le rendu idéal est obtenu avec les seeds 500-650. Caractéristiques :
- Reliure spirale visible mais discrète sur le côté gauche
- Bout de stylo/crayon qui dépasse sur le bord (NE fait PAS partie du dessin)
- Très peu de table/bureau visible — le cahier remplit la majeure partie du cadre
- Moins d'hallucinations que les seeds plus éloignées
- Seeds de référence : 500 (H) et 600 (I) comme best-of

**Seeds de production** : 500, 550, 575, 600, 625, 650 (6 propositions par shot)

**Prompt SDXL validé :**
```
doodle, doodleredm, [SUJET DU DESSIN], hand-drawn doodle in an open spiral notebook on a wooden desk seen from above, black ink drawing on white notebook page, a black pen lying beside the notebook, top-down flat lay view, minimalist clean sketch, notebook binding visible
```

**Paramètres SDXL Turbo :**
- Checkpoint : sd_xl_turbo_1.0_fp16.safetensors
- LoRA : DoodleRedmond (strength 0.85)
- Steps : 4
- CFG : 1.0
- Dimensions : 768x512
- Sampler : euler_ancestral / sgm_uniform

**Exemple concret :**
```
doodle, doodleredm, A tired stick figure lying in bed reaching for a phone, hand-drawn doodle in an open spiral notebook on a wooden desk seen from above, black ink drawing on white notebook page, a black pen lying beside the notebook, top-down flat lay view, minimalist clean sketch, notebook binding visible
```

### Ce qui ne marche PAS
- Prompts multi-éléments → résultat fouillis et illisible
- Texte dans le prompt → lettres aléatoires, toujours raté
- Trop d'éléments dans une image → perte de lisibilité
- Fond beige/kraft → fait sale sur écran, réduit le contraste

### Prompts SDXL — bonnes pratiques
```
STRUCTURE : [sujet simple] + [style] + [fond] + [qualité]

BON :  "A stick figure slumped on a couch holding a phone, simple doodle, white background, black ink drawing, minimalist"
BON :  "A smiling brain with sparkles, simple hand-drawn doodle, white background, clean lines"
BON :  "Two stick figures - sad one on left, happy one on right, simple before and after doodle, white background"

MAUVAIS : "Left side labeled DOPAMINE FACILE in red: stressed stick figure with phone, brain icon saturated, surrounded by TikTok Netflix icons..."
```

### Template de prompt validé
```
[SUJET en 1 phrase], simple hand-drawn doodle, white background, black ink, minimalist, clean educational illustration
```

## VOIX

### Critères validés
- Masculine, grave, profonde, calme, met en confiance
- Ton rapide et dynamique, surtout CLAIR
- Style podcast intellectuel

### 3 VOIX DE PRODUCTION (revised 2026-05-09 + 2026-05-10)

| # | Nom | Ref source | Ref crop 14s | Transcription | Verdict prod |
|---|-----|-----------|-------------|---------------|---------|
| 1 | **youtube500** | `voice_samples/v4_design_youtube_s500.wav` | `_voice_tests/_ref_youtube500_14s.wav` | `_voice_tests/_ref_youtube500_14s.txt` | **DEFAULT (canon Petit Malin)** |
| 2 | **deep600** | `voice_samples/v5_design_deep_s600.wav` | `_voice_tests/_ref_deep600_14s.wav` | `_voice_tests/_ref_deep600_14s.txt` | candidate alternative |
| 3 | ~~**deep800**~~ | `voice_samples/v5_design_deep_s800.wav` | `voice_samples/ref_deep800_14s.wav` | `_voice_tests/_ref_deep800_14s.txt` | **REJECTED_STYLISTIC** (timbre refusé user 2026-05-09 — ne pas proposer dans viewer ni regen) |

**Source de vérité** : `output/output_manifest.json::voice_status`. Le viewer + la pipeline lisent ce fichier pour masquer les voix rejetées et défaut sur `selected_voice` per-épisode.

#### Instruct "deep confident" (deep800, deep600)
```
Very deep-voiced French male, late 30s. Extremely grave and low baritone, almost bass register.
Calm, slow, and profoundly reassuring — like a trusted mentor speaking late at night.
Rich warm timbre that inspires deep confidence. Perfect diction, unhurried deliberate pace.
Gravitas without being monotone.
```

#### Instruct "youtube podcast" (youtube500)
```
Deep-voiced French male in his early 30s. Grave, calm and confident baritone, but speaks
with dynamic engaging rhythm like a popular YouTube podcast host. Crystal clear diction,
warm resonant timbre. Slightly faster pace than conversational, with natural emphasis on key words.
```

### IMPORTANT — VoiceDesign N'EST PAS REPRODUCTIBLE

**VoiceDesign (tts_qwen_raw.py) ne produit PAS la même voix entre sessions**, même avec le même seed + instruct. Les fichiers WAV de référence sont les **SEULES sources de vérité**. Ne JAMAIS les supprimer, écraser, ou tenter de les régénérer.

### Pipeline audio de production : Clone ICL Chunked

```
1. CROP ref à 14s → _ref_{voice}_14s.wav (déjà fait, LOCKED)
2. TRANSCRIRE ref 14s avec faster-whisper → _ref_{voice}_14s.txt (persisté)
3. SPLITTER le texte du script en 4 chunks à frontière de shot (~700 chars chacun)
4. CLONE ICL chaque chunk :
     .venv_qwen_tts/bin/python 04_tts/tts_qwen_clone.py \
       --text "texte du chunk" \
       --ref-audio _ref_{voice}_14s.wav \
       --ref-text "$(cat _ref_{voice}_14s.txt)" \
       --language French \
       --max-tokens 2048 \
       --temperature 0.9 \
       --repetition-penalty 1.05 \
       --output _chunk_{voice}_{N}.wav
5. CONCATÉNER les 4 chunks → full_voice_{voice}.wav
6. SEGMENTER via shared/audio_segmenter.segment_narration() → 24 clips per-shot
7. MANIFEST JSON avec lineage complète
```

**Script** : `scripts/batch/clone_icl_all.py` (V02-only `clone_icl_v02.py` est archivé — il supprimait les chunks après concat).

### Ce qui NE FONCTIONNE PAS (documenté pour ne pas refaire)

| Méthode | Problème |
|---------|----------|
| VoiceDesign direct sur texte long (>1500 chars) | Hallucinations en fin d'audio |
| VoiceDesign 2-pass (même seed entre passes) | Voix DIFFÉRENTE entre sessions — non reproductible |
| Clone x-vector (sans --ref-text) | Qualité plate, infidèle au timbre original |
| Clone ICL single-call (~3000 chars, max_tokens=4096) | Audio "étiré" 2x la durée attendue (327s au lieu de 150s) |
| Clone ICL single-call avec max_tokens=2048 | Fonctionne parfois mais non fiable sur texte long |

### Rounds historiques (archivés)

- Round 1 (CustomVoice warm/energetic/calm) : rejetés
- Round 2 (pote/youtuber/soeur/science/radio) : rejetés
- Round 3 (podcast100/200, docu150) : refs conservées dans voice_samples/ mais non utilisées en production — qualité inférieure au Round 4-5
- Round 4 (youtube300/500) : youtube500 validé, youtube300 acceptable, youtube400 rejeté
- Round 5 (deep600/800) : deep800 #1, deep600 validé, deep700 rejeté

## RYTHME / MONTAGE

### Durée par image
- **Cible : 2-5 secondes par image** (moyenne ~3.5s)
- Hook : 2-3s par plan (rapide, accrocheur)
- Explication/narration : 3-5s par plan
- Techniques : 2-4s par plan (dynamique)
- Récap : 2-3s par plan
- CTA : 4-5s plan final

### Structure vidéo (5 min minimum)
```
[0:00-0:20]  HOOK — 8-10 images percutantes (problème relatable, chiffres choc)
[0:20-1:00]  CONTEXTE NEURO — 15-20 images (cerveau, mécanismes, études)
[1:00-4:00]  TECHNIQUES — 4-5 techniques x (15-20 images chacune) = 60-100 images
             Chaque technique : intro → mini-histoire → science → application → résultat
[4:00-4:30]  RÉCAP — 8-12 images (résumé des techniques, visuels forts)
[4:30-5:00]  CTA — 3-4 images (engagement, abonnement, teaser prochain épisode)
[4:00-4:30]  CTA — 1 image finale (abonne-toi)
```

**Total : 104-146 images par vidéo de 5+ min (1 image = 1 shot = 2-5s)**

## PIPELINE TECHNIQUE

### Génération d'images
1. **SDXL Turbo + Doodle LoRA** : 3-4s/image, 768x512, upscale en post
2. Prompt atomique (1 idée), fond blanc, style doodle
3. 3+ seeds par concept pour A/B testing
4. Labels/texte ajoutés en overlay (Pillow ou FFmpeg drawtext)

### Modèle installé
- Checkpoint : `sd_xl_turbo_1.0_fp16.safetensors` (6.5 GB) dans `workspace/.cache/comfyui/checkpoints/`
- LoRA doodle : `DoodleRedmond-Doodle-DoodleRedm.safetensors` (228 MB) dans `workspace/.cache/comfyui/loras/`
- LoRA sketch : `sketch-style-xl.safetensors` (47 MB) — backup
- Builder : `SDXLTurboPromptBuilder` dans `shared/workflow_builder.py`

### Voix
- Qwen3 CustomVoice via `.venv_qwen_tts/`
- Script : `04_tts/tts_qwen_customvoice.py`
- Venv séparé (ne pas mélanger avec le .venv principal)

## FEEDBACK LOG

- 05/04 : Premières images SDXL trop chargées → prompts atomiques = résolution
- 05/04 : Fond beige → fond BLANC préféré par l'user
- 05/04 : SVG "surprenamment OK" mais pas YouTube-ready → garder pour wireframing
- 05/04 : "Beaucoup de bonnes choses" dans les visuels SDXL atomiques
- 05/04 : Besoin de A/B test massif avec variations de prompts, dans le viewer

### Images Flux 2 (haute qualité, 1 par shot)

En plus des 6 variantes SDXL Turbo (rapides, style doodle), chaque shot a une variante Flux 2 :
- **Modèle** : Flux 2 Dev FP8
- **Résolution** : 1024x576 (16:9 horizontal YouTube)
- **Steps** : 28
- **CFG** : 3.5
- **Seeds** : 3 propositions par shot (s42, s100, s200)
- **Nommage** : `shot_{NN}_flux_s{seed}.png`
- **Prompt** : `flux_prompt` dans le script JSON (ultra-détaillé, hyper-réaliste 3D du cahier)

**Flux prompt template** :
```
Hyper-realistic 3D render, top-down view of an open spiral notebook on a clean wooden desk. On the white notebook page, a hand-drawn black ink doodle shows: [CONTENU DU SHOT]. A black fine-tip pen lies beside the notebook. Warm natural lighting from the left. Shallow depth of field on the desk edges. 16:9 horizontal composition, 1024x576.
```

**Différence SDXL vs Flux** :
- SDXL Turbo : 3-4s/image, 768x512, style doodle LoRA, 6 variants → exploration rapide
- Flux 2 : 30-40s/image, 1024x576, photo-réaliste du cahier, 3 variants → qualité finale

## RÈGLES DE SEGMENTATION AUDIO (CUT)

1. **NE JAMAIS couper au milieu d'une liste/énumération** — la liste complète reste dans UN segment
2. **Lire le texte ENTIÈREMENT** avant de segmenter — identifier les blocs logiques
3. **Points de coupure autorisés** : entre phrases complètes, entre paragraphes, après une conclusion de section
4. **Points de coupure INTERDITS** : milieu d'une phrase, milieu d'une liste, entre un sujet et son verbe
5. **Vérifier manuellement** chaque point de coupure avant de générer les TTS/vidéos

## RÈGLES POUR LES TEXTES DANS LES IMAGES

1. **Tout texte visible dans une image DOIT être en français** (jamais d'anglais)
2. Les modèles de diffusion ne savent pas bien écrire → éviter les textes longs dans les prompts
3. Si un prompt demande du texte visible (labels, annotations), le formuler en français
4. Le texte final sera ajouté en overlay post-prod (pas généré par le modèle)

## RÈGLES DE CADRAGE FLUX (4 variantes)

1. **Variante A** (seed=42) : Vue d'ensemble — cahier complet visible, table en fond, stylo diagonal à droite. Spiral binding visible bord gauche. Shallow DOF sur les bords. Le "plan large".
2. **Variante B** (seed=500) : Extreme close-up — le cahier remplit 90% du cadre. Spiral binding visible bord GAUCHE uniquement. Page blanche domine. JAMAIS de stylo. AUCUNE table visible. Ultra-sharp focus sur l'encre. Le "gros plan intime".
3. **Variante C** (seed=700) : Cahier retourné — spiral binding à DROITE (cahier flippé 180°). Incliné ~25° counter-clockwise sur le bureau. Stylo au-dessus du cahier. Fine bande de table aux bords. Lumière après-midi chaude. Le "plan alternatif décontracté".
4. **Variante D** (seed=900, à partir de V03/V04) : Page blanche pure — NI cahier, NI spirale, NI table, NI stylo. Illustration très détaillée encre noire directement sur fond blanc. Le "plan pure illustration éditoriale".
5. **Identité constante A/B/C** : MÊME cahier spirale, MÊME stylo noir fin, MÊME table en bois chaud. Seul l'angle/cadrage change.
6. **Identité D** : PAS d'accessoires. Seule l'illustration compte — style éditorial professionnel, cross-hatching, détails fins.
7. **Variante E** (seed=900, Flux Dev 10 steps, ~80s/img) : Style stick-figure, encre noire, fond blanc pur. Prompts courts descriptifs. Qualité haute, fallback quand F insuffisant.
8. **Variante F** (seed=900, Klein 4B 4 steps CFG 1.0, ~6s/img) : Même style stick-figure que E, mais prompts ultra-détaillés géométriques (chaque forme nommée, positions précises). **STYLE DE PRODUCTION PAR DÉFAUT** — 13x plus rapide que E. Fallback vers E si hallucinations.
9. **Seeds** : A=42, B=500, C=700, D=900, E=900, F=900

### Stratégie de production F-first
- **F (Klein)** : production par défaut, 146 images en ~7 min
- **E (Flux Dev)** : fallback pour les shots où F hallucine, ~80s/img
- **Prompts F** : `klein_prompt` dans le script JSON — description géométrique précise de chaque élément
- **Prompts E** : `flux_prompt_E` dans le script JSON — description plus courte, même style visuel
- **Modèle F** : `flux-2-klein-4b-fp8.safetensors` + `qwen_3_4b.safetensors` + `flux2-vae.safetensors`
- **Settings F** : steps=4, CFG=1.0, sampler=euler, scheduler=simple

### STRATÉGIE DE GÉNÉRATION (mise à jour 07/04/2026)

**Priorité de production par variante :**
1. **D** — TOUJOURS, pour TOUS les shots. C'est le standard de production.
2. **B** — quand le GPU est libre, pour tous les shots. Deuxième choix.
3. **A et C** — UNIQUEMENT pour le premier et le dernier shot de chaque épisode. Pas pour les shots intermédiaires.

**Ordre de génération :** D complet → B complet → A/C (premier + dernier shot uniquement)

**Format étendu (production) :** Les scripts font 104-146 shots (5+ minutes). Les anciennes versions 24/38/42 shots sont archivées en `_Nshots.json`. Le rythme cible est 2-3s par image.

### Templates de prompts Flux VALIDÉS

**Template B** (validé 06/04/2026 — 14 images produites et approuvées) :
```
Extreme close-up hyper-realistic photograph of an open spiral-bound notebook, shot from directly above. The notebook fills 90 percent of the frame. Only the spiral binding rings are visible along the left edge, the white page dominates the image. A black fine-tip pen lies at the very bottom edge, partially out of frame. On the white page, a bold hand-drawn black ink sketch shows: [CONTENU DU SHOT]. The drawing is centered with clean white space around it. Ultra-sharp focus on the ink lines. The spiral rings cast a tiny shadow. No desk visible. Intimate close framing. 16:9 horizontal composition.
```

**Template C** (validé 06/04/2026 — prêt pour génération) :
```
Hyper-realistic photograph looking down at an open spiral-bound notebook that has been flipped so the spiral binding runs along the RIGHT edge of the frame instead of the left. The notebook is rotated about 25 degrees counter-clockwise on a warm wooden desk. a sleek black fine-tip felt pen with a silver clip, cap removed showing the pen tip, matte black barrel lies horizontally above the notebook. On the white page, a hand-drawn black ink doodle shows: [CONTENU DU SHOT]. Only a thin strip of wooden desk is visible at the very top and bottom edges. The spiral rings on the right side catch a glint of warm light. Afternoon sunlight creates soft shadows. The drawing has a casual spontaneous quality. 16:9 horizontal composition.
```

**Template D** (nouveau 07/04/2026 — à partir de V03/V04) :
```
Pure white background, hyper-detailed black ink illustration filling the entire frame. No notebook, no desk, no pen, no spiral binding — only the drawing on a clean white surface. The illustration shows: [CONTENU DU SHOT]. The style is professional editorial illustration — precise confident linework, rich cross-hatching for depth and texture, fine details on faces and hands, dynamic composition with strong visual hierarchy. Pure black ink only, no color, no grey tones, no words, no labels, no letters. The drawing fills approximately 70 percent of the frame with generous white margins. Ultra-sharp focus. 16:9 horizontal composition.
```

## MÉTHODE "CONTINUESPLIT" (audio narration)

Pipeline pour une voix continue et naturelle (voir section VOIX pour le détail ICL) :
1. Splitter le texte du script en 4 chunks à frontière de shot (~700 chars)
2. Clone ICL chaque chunk avec la ref 14s + transcription (max_tokens=2048)
3. Concaténer les 4 WAV → full_voice_{voice}.wav
4. Transcrire le full avec Whisper (word-level timestamps)
5. Matcher chaque shot au transcript → déterminer les bornes
6. Découper l'audio aux bornes → fichiers per-shot
7. Le résultat : voix continue sans changement de timbre entre shots

**Outil** : `shared/audio_segmenter.py`
**Script de production** : `scripts/batch/clone_icl_all.py --episode {ep}`

**Manifests audio enrichis (08/04/2026) :**
Chaque manifest inclut désormais : `model`, `temperature` (0.9), `repetition_penalty` (1.05), `language` (French), `trim_per_chunk_s` (0.4), en plus de `n_shots`, `n_chunks`, `full_text_chars`, `total_duration`, `sample_rate`.

## STYLO — RÈGLE DE PRÉSENCE (mise à jour 06/04/2026)

Le stylo est un élément d'identité visuelle OPTIONNEL. Il ne doit PAS apparaître dans chaque image (effet copier-coller irréaliste).

### Règles par cadrage :
- **B (close-up)** : JAMAIS de stylo
- **D (pure illustration)** : JAMAIS de stylo (ni cahier, ni table, ni accessoire)
- **A (plan large) et C (retourné)** : stylo présent dans **~20% des shots** (~5 sur 24), absent des autres
- **Distribution** : répartir les shots avec stylo sur la durée (hook, milieu, fin) pour une variation naturelle

### Quand le stylo est présent (A et C uniquement) :
- **Type** : stylo-feutre noir à pointe fine (type Pilot V5 ou Staedtler triplus)
- **Couleur** : corps noir mat avec un clip argenté
- **Capuchon** : retiré (pointe visible)
- **Position** : variable (pas toujours au même endroit)

**Prompt fragment (à inclure UNIQUEMENT dans les shots sélectionnés) :**
```
a sleek black fine-tip felt pen with a silver clip, cap removed showing the pen tip, matte black barrel
```

### V02 Dopamine — shots avec stylo (A/C) :
1, 5, 10, 14, 18, 22, 24

# Checklist de Production — Épisode Microlearning YouTube

Guide opérationnel complet pour produire un épisode de A à Z.
Cas nominal : tous les shots F sont satisfaisants, pas besoin de fallback E.

---

## Prérequis

### Environnement
- [ ] `.venv/` activé (viewer, scripts généraux)
- [ ] `.venv_qwen_tts/` disponible (TTS — NE PAS mélanger avec .venv principal)
- [ ] `.venv_comfyui/` disponible (images)
- [ ] GPU libre (RTX 3090, 24 GB VRAM)
- [ ] Espace disque suffisant sur `/media/adam/ssd1to/`

### Services
- [ ] ComfyUI lancé (`bash launch_comfyui.sh`) — nécessaire pour les images, **tuer avant TTS**
- [ ] Viewer lancé (`python storyboard_viewer.py --port 8765`) — review

### Modèles requis
| Modèle | Chemin | Usage |
|--------|--------|-------|
| Klein 4B | `workspace/.cache/comfyui/diffusion_models/flux-2-klein-base-4b-fp8.safetensors` | Images F |
| Qwen 3 4B (text encoder) | `workspace/.cache/comfyui/clip/qwen_3_4b.safetensors` | Images F |
| Flux 2 VAE | `workspace/.cache/comfyui/vae/flux2-vae.safetensors` | Images E+F |
| Flux 2 Dev FP8 | `workspace/.cache/comfyui/diffusion_models/flux1-dev-fp8.safetensors` | Images E |
| Qwen3 TTS | `.venv_qwen_tts/` | Audio |
| faster-whisper large-v3 | `workspace/.cache/huggingface/` | Transcription ref |

### Voix de référence (VERROUILLÉES — NE JAMAIS modifier/supprimer)
| Voix | Ref 14s | Transcription |
|------|---------|---------------|
| deep600 | `segments/v02_dopamine_24shots/_voice_tests/_ref_deep600_14s.wav` | `_ref_deep600_14s.txt` |
| deep800 | `segments/voice_samples/ref_deep800_14s.wav` | `ref_deep800_14s.txt` |
| youtube500 | `segments/v02_dopamine_24shots/_voice_tests/_ref_youtube500_14s.wav` | `_ref_youtube500_14s.txt` |

---

## Étape 1 : Script

### Référence
→ `DIRECTION_ARTISTIQUE.md` (lignes 1-101) — guidelines complètes

### Format
- **Durée** : 5 min minimum
- **Shots** : ~120-146, chacun = 1 phrase narration (2-5s) + 1 image
- **Rythme** : 2-3s/image en moyenne, max 5s

### Structure narrative (format prof-qui-explique)
1. **Hook** (~12 shots) : situation relatable → stat choc → promesse
2. **Explication neuro** (~20-28 shots) : mécanisme cerveau spécifique au sujet
3. **4-5 techniques** (~15-22 shots chacune) : intro → anecdote → science → application → résultat
4. **Récap** (~8-12 shots) : résumé numéroté des techniques
5. **CTA** (~3-5 shots) : question commentaire + abo + teaser prochain épisode

### Écriture
- Tutoiement systématique
- Expert confiant, proche, bienveillant
- Phrases courtes percutantes, conversationnel intime
- Min 4 biais cognitifs (négativité, autorité, ancrage, complétude, rareté, réciprocité)
- Accroches chiffrées, zéro répétition entre shots
- Chaque section donne envie de voir la suite

### Champs requis par shot
```json
{
  "id": 1,
  "section": "hook",
  "text": "La narration du shot.",
  "image_prompt": "Description conceptuelle courte",
  "klein_prompt": "Description géométrique ultra-précise pour Klein 4B (F)",
  "flux_prompt_E": "1 ligne courte directe pour Flux Dev (E)",
  "duration_est": 3
}
```

### Prompts F (klein_prompt)
- Style géométrique précis : chaque forme nommée, positions exactes
- Personnages bâton avec expressions faciales claires
- Max 2-3 éléments visuels par image
- **INTERDIT** : tout texte/mot/label (chiffres seuls OK), toute horloge (aiguilles hallucinées → sablier/calendrier)
- Exemple : `"A stick figure with round head and downturned mouth sits on a rectangular chair. The figure's shoulders are slumped forward, arms hanging down. A large clock circle floats to the right with two straight lines for hands pointing at 3 o'clock. Black ink on white background."`

### Prompts E (flux_prompt_E)
- 1 ligne courte descriptive
- Style ep02_simple : `"A tired stick figure slumped at a desk with a laptop"`
- Pas de template complexe, juste l'essentiel
- **INTERDIT** : tout texte/mot/label (chiffres seuls OK), toute horloge (aiguilles hallucinées → sablier/calendrier)

### Unicité entre épisodes (CRITIQUE)
- [ ] Relire TOUS les épisodes existants avant d'écrire
- [ ] Hook unique par sujet (pas de copié-collé)
- [ ] Pas de métaphore/anecdote réutilisée
- [ ] Études citées différentes entre épisodes
- [ ] ep03 = référence — ne pas dupliquer ses motifs

### Vérifications script
- [ ] Nombre de shots ≥ 120
- [ ] Toutes les sections présentes (hook, neuro, techniques ×4-5, recap, cta)
- [ ] Chaque shot a `text` + `image_prompt` + `klein_prompt` + `flux_prompt_E`
- [ ] Zéro répétition entre shots
- [ ] Min 4 biais cognitifs identifiables
- [ ] Pas d'overlap avec les épisodes existants
- [ ] Fichier sauvé : `scripts/script_{episode}.json`
- [ ] Ancienne version archivée : `scripts/script_{episode}_{N}shots.json`

---

## Étape 2 : Voix (Audio)

### Référence
→ `scripts/batch/clone_icl_all.py` — script de production audio

### Prérequis
- [ ] ComfyUI **TUER** avant de lancer le TTS (conflit GPU)
- [ ] `.venv_qwen_tts/` opérationnel

### Pipeline ICL Chunked
```
1. Le script est splitté en N chunks à frontière de shot (~700-800 chars chacun)
   N = max(4, total_chars / 800 + 1)
2. Chaque chunk est cloné via ICL :
   .venv_qwen_tts/bin/python 04_tts/tts_qwen_clone.py \
     --text "texte du chunk" \
     --ref-audio <ref_14s.wav> \
     --ref-text "<transcription ref>" \
     --language French \
     --max-tokens 2048 \
     --temperature 0.9 \
     --repetition-penalty 1.05 \
     --output _chunk_{voice}_{N}.wav
3. Détection hallucination : si durée chunk > 2.5× attendue (~20 chars/s FR),
   retry avec seed+1 (max 3 tentatives)
4. Trim 0.4s au DÉBUT de chaque chunk (artefact TTS en attaque)
5. Concaténation des chunks trimés → full_voice_{voice}.wav
6. Sauvegarde manifest JSON (lineage)
```

### Commande
```bash
# Tuer ComfyUI d'abord
pkill -f "comfyui/main.py"

# Générer les 3 voix pour un épisode
python scripts/batch/clone_icl_all.py --episode v05_procrastination
```

### Outputs attendus
Pour chaque voix (deep600, deep800, youtube500) dans `segments/{episode}/` :
- `full_voice_{voice}.wav` — audio continu complet
- `voice_manifest_{voice}.json` — lineage
- `_chunk_{voice}_{N}.wav` — chunks intermédiaires (GARDER, ne jamais supprimer)

### Vérifications audio
- [ ] 3 fichiers `full_voice_*.wav` présents
- [ ] 3 manifests `voice_manifest_*.json` présents
- [ ] Manifest `n_shots` = nombre de shots du script actuel
- [ ] Manifest `full_text_chars` = nombre de chars du script actuel
- [ ] Durée audio réaliste : `total_chars / 20` ≈ durée attendue en secondes (±30%)
  - Attendu : ~235s pour 4690 chars, ~330s pour 6600 chars
- [ ] deep600 ≈ deep800 ≈ youtube500 en durée (écart max ~20%)
  - Si une voix est 2× plus longue que les autres → hallucination, régénérer
- [ ] Écouter les 30 premières et dernières secondes de chaque voix
- [ ] Vérifier absence d'artefacts aux jonctions de chunks (~0:40, ~1:20, etc.)
- [ ] Chunks intermédiaires conservés dans `segments/{episode}/`

---

## Étape 3 : Images F (Klein 4B)

### Référence
→ ComfyUI workflow : `comfyui/blueprints/Image Edit (Flux.2 Klein 4B).json`
→ `shared/workflow_builder.py` — Flux2PromptBuilder

### Prérequis
- [ ] ComfyUI lancé (`bash launch_comfyui.sh`)
- [ ] TTS **PAS** en cours (conflit GPU)

### Paramètres Klein 4B
| Paramètre | Valeur |
|-----------|--------|
| Modèle | `flux-2-klein-base-4b-fp8.safetensors` |
| Text encoder | `qwen_3_4b.safetensors` |
| VAE | `flux2-vae.safetensors` |
| Steps | 4 |
| CFG | 1.0 |
| Sampler | euler |
| Scheduler | simple |
| Résolution | 1024×576 (16:9) |
| Seed | 900 (channel F) |
| Vitesse | ~6s/image |

### Prompt
Utiliser le champ `klein_prompt` de chaque shot du script JSON.
Pas de template/prefix/suffix — le klein_prompt est le prompt complet.

### Nommage (corrigé 22/04/2026)
```
shot_{NN}_flux_F.png
```
Où `NN` = ID du shot (01, 02, ..., padded 2-digits jusqu'à 99, 3-digits à partir de 100). **Pas de suffixe `_s900`** dans le filename — le seed est stocké dans `_channel_F_manifest.json`.

Regens versionnés : `shot_{NN}_flux_F_v2.png`, `_v3.png`.

### Output
`segments/{episode}/shot_{NN}_flux_F.png` — 1 image par shot

### Vérifications images F
- [ ] Nombre d'images F = nombre de shots du script
- [ ] Toutes les images font ~1024×576 px
- [ ] Taille fichier > 10 KB (pas d'image vide/corrompue)
- [ ] Review visuelle dans le viewer (http://localhost:8765)
  - Filtrer canal F uniquement (checkbox)
  - Vérifier chaque image : sujet reconnaissable, pas d'hallucination majeure
  - Marquer les verdicts dans le viewer (approved / rejected)

---

## Étape 4 : Review images (Viewer)

### Référence
→ `storyboard_viewer.py` — viewer web unifié

### Accès
```
http://localhost:8765
```
Page épisode : cliquer sur l'épisode dans la sidebar.

### Workflow review
1. Filtrer canal **F** uniquement (décocher les autres dans les checkboxes)
2. Pour chaque shot, évaluer l'image F :
   - **✓ approved** : l'image correspond au prompt, sujet clair, pas d'hallucination
   - **~ passable** : acceptable mais pas idéal (orange)
   - **✗ rejected** : hallucination, sujet incorrect, illisible → sera remplacé par E
3. Les verdicts sont sauvés dans `tracking.json`

### Cas nominal (F-only)
Si tous les shots F sont approved → passer directement à l'Étape 6 (Assemblage).
Pas besoin de générer les images E.

### Si des shots F sont rejetés
→ Passer à l'Étape 5 (Images E fallback).

---

## Étape 5 : Images E — Fallback (si nécessaire)

### Paramètres Flux Dev (E)
| Paramètre | Valeur |
|-----------|--------|
| Modèle | `flux1-dev-fp8.safetensors` |
| Steps | 10 |
| CFG | 3.5 |
| Résolution | 1024×576 |
| Seed | 900 |
| Vitesse | ~80s/image |

### Prompt
Utiliser le champ `flux_prompt_E` de chaque shot rejeté en F.

### Nommage (corrigé 22/04/2026)
```
shot_{NN}_flux_E.png
```
Pas de suffixe `_s900` (seed dans manifest). Regens : `_v2.png`, `_v3.png`.

### Ne générer QUE les shots rejetés en F
Consulter `tracking.json` pour identifier les shots avec `verdict_F_image: "rejected"`.

### Vérifications E
- [ ] Images E générées uniquement pour les shots F rejetés
- [ ] Review dans le viewer (filtrer canal E)
- [ ] Mettre à jour `selected_image` dans tracking.json si E est mieux que F

---

## Étape 6 : Assemblage

### Référence
→ `scripts/generators/assemble_microlearning.py`

### Prérequis
- [ ] Audio `full_voice_{voice}.wav` présent et à jour (manifest match script)
- [ ] Images pour TOUS les shots (F ou E selon review)
- [ ] `tracking.json` à jour avec les `selected_image` et verdicts

### Commande
```bash
python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube \
  --episode {episode} \
  --voice deep600 \
  --resolution 1920x1080 \
  --fps 30
```

### Outputs
- `output/{episode}_{voice}.mp4` — vidéo finale
- Format : H.264 + AAC 192kbps, 1920×1080, 30fps

### Comment ça fonctionne
1. Charge `voice_timings_{voice}.json` pour les timestamps de chaque shot
2. Charge `tracking.json` pour le variant d'image sélectionné + zoom
3. Pour chaque shot : image + durée audio → segment vidéo
4. Concatène tous les segments → vidéo brute
5. Muxe avec `full_voice_{voice}.wav` (audio continu, pas de cut)

### Vérifications assemblage
- [ ] La vidéo se lit sans erreur
- [ ] Durée vidéo ≈ durée audio (écart < 1s)
- [ ] Durée totale ≥ 5 min
- [ ] Les images changent au bon rythme (toutes les 2-5s)
- [ ] L'audio est synchronisé avec les images
- [ ] Pas de frame noire ou d'image manquante

---

## Étape 7 : Vérification finale (Lineage)

### Checklist lineage
- [ ] `voice_manifest_{voice}.json` existe pour chaque voix utilisée
  - `n_shots` = nombre de shots du script actuel
  - `full_text_chars` = chars totaux du script actuel
  - `generated_at` récent (pas d'ancien manifest stale)
- [ ] `tracking.json` a un verdict pour CHAQUE shot de l'épisode
- [ ] Script JSON non modifié depuis la génération audio (sinon audio stale → régénérer)
- [ ] Tous les chunks audio intermédiaires conservés (`_chunk_*`)
- [ ] Aucun asset supprimé pendant le processus

### Résumé des fichiers produits
```
projects/microlearning_youtube/
├── scripts/
│   ├── script_{episode}.json                    # Script actuel
│   └── script_{episode}_{N}shots.json           # Archive ancienne version
├── segments/{episode}/
│   ├── full_voice_deep600.wav                   # Audio continu voix 1
│   ├── full_voice_deep800.wav                   # Audio continu voix 2
│   ├── full_voice_youtube500.wav                 # Audio continu voix 3
│   ├── voice_manifest_deep600.json              # Lineage voix 1
│   ├── voice_manifest_deep800.json              # Lineage voix 2
│   ├── voice_manifest_youtube500.json            # Lineage voix 3
│   ├── _chunk_deep600_{1..N}.wav                # Chunks intermédiaires
│   ├── _chunk_deep800_{1..N}.wav
│   ├── _chunk_youtube500_{1..N}.wav
│   ├── shot_01_flux_F.png                       # Images F (Klein)
│   ├── shot_02_flux_F.png
│   ├── ...
│   └── shot_{NN}_flux_E.png                     # Images E (fallback, si besoin)
├── tracking.json                                 # Verdicts + sélection image
└── DIRECTION_ARTISTIQUE.md                       # Guidelines de référence
```

---

## Règles absolues (à ne JAMAIS enfreindre)

1. **NE JAMAIS supprimer d'assets** — versionner (v1, v2, v3...)
2. **NE JAMAIS écraser une voix de référence** — elles sont VERROUILLÉES et non-reproductibles
3. **NE JAMAIS mélanger les venvs** — TTS = `.venv_qwen_tts/`, ComfyUI = `.venv_comfyui/`
4. **NE JAMAIS lancer TTS et ComfyUI en même temps** — conflit GPU
5. **NE JAMAIS générer avec un manifest stale** — vérifier que manifest match script actuel
6. **NE JAMAIS lancer de tâche GPU en background sans permission** de l'utilisateur
7. **Conserver TOUS les intermédiaires** — chunks audio, images rejetées, anciennes versions

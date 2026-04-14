# Guide de Production Microlearning YouTube — Agent Autonome

**Version**: 1.0 — 14 avril 2026
**Audience**: Agent IA ou développeur junior, aucune connaissance préalable du projet.
**Objectif**: Produire un épisode microlearning complet, de A à Z, prêt à publier.

---

## Table des matières

1. [Vue d'ensemble du projet](#1-vue-densemble)
2. [Architecture technique](#2-architecture-technique)
3. [Structure des fichiers](#3-structure-des-fichiers)
4. [Étape 1 — Écriture du script](#4-étape-1--écriture-du-script)
5. [Étape 2 — Génération audio (Clone ICL)](#5-étape-2--génération-audio)
6. [Étape 3 — Segmentation audio (Whisper)](#6-étape-3--segmentation-audio)
7. [Étape 4 — Génération images F (Klein 4B)](#7-étape-4--génération-images-f)
8. [Étape 5 — Review dans le Viewer](#8-étape-5--review-dans-le-viewer)
9. [Étape 6 — Génération images E fallback (Flux Dev)](#9-étape-6--génération-images-e)
10. [Étape 7 — Assemblage vidéo finale](#10-étape-7--assemblage-vidéo)
11. [Lineage et manifests](#11-lineage-et-manifests)
12. [Règles absolues](#12-règles-absolues)
13. [Paramètres ML de référence](#13-paramètres-ml)
14. [Annexe A — Analyse des échecs E](#annexe-a--analyse-des-échecs-e)

---

## 1. Vue d'ensemble

Le projet produit des vidéos YouTube de micro-apprentissage en santé mentale (3-6 min).

**Format final** : 1920×1080, 30fps, voix off continue + images statiques qui changent toutes les 2-5 secondes. Style "cahier sur bureau" — doodles dessinés dans un carnet spiral ouvert sur un bureau en bois.

**Pipeline de production** :
```
Script JSON (120-146 shots)
  → Audio (Qwen3 Clone ICL, 3 voix × 7-9 chunks)
    → Segmentation (Whisper, proportionnel par chunk)
      → Images F (Klein 4B, ~6s/image, 100% des shots)
        → Review humain (Viewer, verdicts approved/rejected)
          → Images E fallback (Flux Dev, ~80s/image, shots F rejetés uniquement)
            → Assemblage (FFmpeg, images + audio continu → MP4)
```

**Hardware cible** : RTX 3090 24 GB, Ubuntu 22.04, 64 GB RAM.
**GPU exclusivité** : UN SEUL job GPU à la fois. Kill ComfyUI avant TTS, et inversement.

---

## 2. Architecture technique

### Répertoire racine
```
/media/adam/ssd1to/ClaudeCode_video-dub/
```
TOUT fichier doit être écrit sur ce SSD. Jamais `/tmp`, jamais `/home`.

### Virtual environments (isolation stricte)

| Venv | Usage | Activation |
|------|-------|-----------|
| `.venv/` | Viewer, assemblage, scripts généraux | `source .venv/bin/activate` |
| `.venv_qwen_tts/` | Qwen3 TTS (Clone ICL) | Appelé via subprocess uniquement |
| `.venv_comfyui/` | ComfyUI (images, vidéo) | `bash launch_comfyui.sh` |

**JAMAIS** mixer les venvs. Le TTS s'appelle toujours via subprocess avec `.venv_qwen_tts/bin/python`.

### Modules clés

| Module | Fichier | Rôle |
|--------|---------|------|
| AssetDiscovery | `shared/asset_discovery.py` | Trouver images/audio/vidéo sans hardcoder de paths |
| Script Schema | `shared/script_schema.py` | Normaliser 4 formats de script → `Shot` dataclass |
| Audio Segmenter | `shared/audio_segmenter.py` | Découper l'audio en timings par shot (Whisper) |
| Workflow Builder | `shared/workflow_builder.py` | Construire les prompts ComfyUI (Klein, Flux, LTX) |
| ComfyUI Client | `shared/comfyui_client.py` | API client pour ComfyUI + helpers stop/ensure |
| Tracking | `shared/tracking.py` | Gestion des verdicts et sélections d'images |

---

## 3. Structure des fichiers

Pour un épisode `v08_exemple` :

```
projects/microlearning_youtube/
├── scripts/
│   └── script_v08_exemple.json          # Script (120-146 shots)
│
├── segments/
│   └── v08_exemple/
│       ├── _chunk_deep600_0.wav         # Chunks audio TTS (7-9 par voix)
│       ├── _chunk_deep600_1.wav
│       ├── ...
│       ├── full_voice_deep600.wav       # Audio concaténé (voix 1)
│       ├── full_voice_deep800.wav       # Audio concaténé (voix 2)
│       ├── full_voice_youtube500.wav    # Audio concaténé (voix 3)
│       ├── voice_manifest_deep600.json  # Lineage audio
│       ├── voice_manifest_deep800.json
│       ├── voice_manifest_youtube500.json
│       ├── voice_timings_deep600.json   # Timestamps par shot
│       ├── voice_timings_deep800.json
│       ├── voice_timings_youtube500.json
│       ├── shot_01_flux_F.png           # Images channel F (Klein 4B)
│       ├── shot_02_flux_F.png
│       ├── ...
│       ├── shot_14_flux_E.png           # Images channel E (Flux Dev, fallback)
│       ├── _channel_F_manifest.json     # Lineage images F
│       ├── _channel_E_manifest.json     # Lineage images E
│       └── _archive/                    # Manifests obsolètes
│
├── tracking.json                        # Verdicts par shot/channel
│
└── output/
    ├── v08_exemple_deep600.mp4          # Vidéo finale voix 1
    ├── v08_exemple_deep800.mp4          # Vidéo finale voix 2
    └── v08_exemple_youtube500.mp4       # Vidéo finale voix 3
```

### Voix de production (3 voix, toutes LOCKED)

| Nom | Caractère | Ref WAV |
|-----|-----------|---------|
| **deep600** | Grave, 35 ans, gravitas sans monotonie | `segments/voice_samples/ref_deep600_14s.wav` |
| **deep800** | Baryton extrême, lent, mentor rassurant | `segments/voice_samples/ref_deep800_14s.wav` |
| **youtube500** | Baryton grave, rythme YouTube podcast | `segments/voice_samples/ref_youtube500_14s.wav` |

Les fichiers WAV de référence sont **VERROUILLÉS**. Ne JAMAIS les régénérer, les déplacer, ou les écraser. Ce sont la seule source de vérité pour le clonage vocal.

---

## 4. Étape 1 — Écriture du script

### Format JSON

```json
{
  "title": "Titre de l'épisode",
  "shots": [
    {
      "id": 1,
      "text": "Tu te réveilles. Ton cerveau tourne déjà à fond.",
      "section": "hook",
      "duration_est": 3,
      "image_prompt": "Description visuelle libre",
      "klein_prompt": "Prompt géométrique précis pour Klein 4B (channel F)...",
      "flux_prompt_E": "Prompt court descriptif pour Flux Dev (channel E)..."
    }
  ]
}
```

### Champs obligatoires par shot

| Champ | Type | Description |
|-------|------|-------------|
| `id` | int | Numéro séquentiel (1, 2, 3...) |
| `text` | string | Texte narré par la voix off |
| `section` | string | Section : `hook`, `neuro`, `technique_1`...`technique_5`, `recap`, `cta` |
| `duration_est` | float | Durée estimée en secondes (2-5s typique) |
| `image_prompt` | string | Description visuelle libre (pour le réalisateur) |
| `klein_prompt` | string | Prompt géométrique pour Klein 4B (précision spatiale) |
| `flux_prompt_E` | string | Prompt court pour Flux Dev (descriptif, ~1 phrase) |

### Structure d'un épisode (120-146 shots)

```
[Shots 1-10]   HOOK — Question émotionnelle, scénario relatable
[Shots 11-20]  NEURO — Explication neuroscientifique vulgarisée
[Shots 21-40]  TECHNIQUE 1 — Hack concret + métaphore visuelle
[Shots 41-60]  TECHNIQUE 2
[Shots 61-80]  TECHNIQUE 3
[Shots 81-100] TECHNIQUE 4
[Shots 101-115] TECHNIQUE 5
[Shots 116-130] RECAP — Résumé en 1 phrase par technique
[Shots 131-146] CTA — "Dis-moi en commentaire" + "Abonne-toi"
```

### Règles de rédaction

1. **Tutoiement exclusif** — toujours "tu", jamais "vous" ni "on"
2. **Zéro répétition** — chaque shot doit apporter une information nouvelle
3. **Zéro doublon inter-épisodes** — pas de métaphores/formulations partagées entre épisodes
4. **Pas de MAJUSCULES** — Qwen3 TTS lit les majuscules lettre par lettre ("TDAH" → "T-D-A-H"). Utiliser des points : "T.D.A.H."
5. **Min 4 biais cognitifs** — négation, autorité, ancrage, complétude, rareté
6. **Chiffres concrets** — "7 études", "3 secondes", "70% des gens"

### Règles pour les prompts image

**INTERDIT dans klein_prompt ET flux_prompt_E** :
- Texte, mots, labels, lettres (chiffres 1-4 OK)
- Horloges, montres, aiguilles (utiliser sablier ou calendrier)
- Boutons, interrupteurs, jauges, cadenas
- Checklists, listes numérotées (les LLM hallucinent le nombre d'items)
- Concepts abstraits ("coincé", "alternance")
- Cerveaux avec éléments mécaniques

**CE QUI FONCTIONNE** :
- Personnages avec émotions claires (posture, expression, geste)
- Objets simples : livre, téléphone, bureau, canapé, parc
- Métaphores physiques concrètes : boule de neige, escalier, chemin, rocher
- Scènes du quotidien : personne au bureau, dans son lit, sur un banc
- Comparaisons côte à côte : avant/après, gauche/droite
- **Maximum 2-3 éléments visuels par image**

**Style Klein F (klein_prompt)** :
- Précision géométrique : nommer chaque forme, position exacte
- Inclure le cadre : "doodle, hand-drawn doodle in an open spiral notebook on a wooden desk seen from above, black ink drawing on white notebook page"
- Seed = 900, Steps = 4, CFG = 1.0

**Style Flux E (flux_prompt_E)** :
- Court et descriptif (~1 phrase)
- Même style visuel mais moins de détail géométrique
- Seed = 900, Steps = 10, CFG = 3.5

---

## 5. Étape 2 — Génération audio

### Prérequis
- ComfyUI doit être ARRÊTÉ (libérer la VRAM pour TTS)
- Chunks de référence vocale présents dans `segments/voice_samples/`

### Commande

```bash
# Arrêter ComfyUI d'abord
python -c "from shared.comfyui_client import stop_comfyui; stop_comfyui()"

# Générer les 3 voix pour un épisode
python scripts/batch/clone_icl_all.py --episode v08_exemple

# Ou toutes les voix pour tous les épisodes
python scripts/batch/clone_icl_all.py
```

### Ce que fait le script

1. **Charge le script** → extrait les textes de tous les shots
2. **Découpe en chunks** de ~700-800 caractères aux frontières de shots
3. **Pour chaque chunk** :
   - Lit le ref audio (14s) + sa transcription (.txt)
   - Appelle Qwen3 Clone ICL via `.venv_qwen_tts/bin/python 04_tts/tts_qwen_clone.py`
   - Paramètres : `--temperature 0.9 --repetition-penalty 1.05 --max-tokens 2048 --seed 42`
   - Détection d'hallucination : si durée > 2.5× attendu, retry avec seed+1 (max 3 retries)
   - Trim 0.4s du début de chaque chunk (artefact d'attaque TTS)
4. **Concatène** les chunks → `full_voice_{voice}.wav`
5. **Sauve le manifest** → `voice_manifest_{voice}.json`

### Fichiers produits (par voix)

| Fichier | Description |
|---------|-------------|
| `_chunk_{voice}_0.wav` ... `_chunk_{voice}_N.wav` | Chunks individuels (garder pour lineage) |
| `full_voice_{voice}.wav` | Audio concaténé complet |
| `voice_manifest_{voice}.json` | Lineage : modèle, params, durée, date |

### Manifest voix — structure

```json
{
  "source_method": "qwen3_clone_icl_chunked",
  "model": "Qwen3-TTS (via tts_qwen_clone.py ICL mode)",
  "episode": "v08_exemple",
  "voice_name": "deep600",
  "ref_audio": "segments/voice_samples/ref_deep600_14s.wav",
  "n_shots": 130,
  "n_chunks": 8,
  "full_text_chars": 6154,
  "max_tokens_per_chunk": 2048,
  "temperature": 0.9,
  "repetition_penalty": 1.05,
  "trim_per_chunk_s": 0.4,
  "total_duration": 312.5,
  "sample_rate": 24000,
  "generated_at": "2026-04-14T15:30:00.000000"
}
```

### Vérification post-génération

- [ ] 3 fichiers `full_voice_*.wav` existent et ont une taille raisonnable (10-20 MB)
- [ ] 3 manifests `voice_manifest_*.json` existent
- [ ] `full_text_chars` dans le manifest ≈ somme des chars du script (±3% acceptable)
- [ ] Les chunks sont conservés (lineage)

---

## 6. Étape 3 — Segmentation audio

### Prérequis
- Audio full_voice généré (étape 2)
- Chunks audio sur disque
- GPU disponible (Whisper large-v3, ~6 GB VRAM)

### Commande

```bash
# Générer les timings pour toutes les voix d'un épisode
python scripts/batch/generate_timings_all.py --episode v08_exemple

# Ou tous les épisodes
python scripts/batch/generate_timings_all.py
```

### Ce que fait le script

1. **Détecte les chunks** `_chunk_{voice}_*.wav` sur disque
2. **Reconstruit le mapping** shots→chunks (même logique que clone_icl_all.py)
3. **Pour chaque chunk** :
   - Lit le chunk, trim 0.4s du début
   - Transcrit avec Whisper large-v3 (float16, beam=5, word_timestamps=True)
   - Alloue les mots Whisper aux shots par budget proportionnel
4. **Applique l'offset cumulatif** pour des timestamps globaux
5. **Sauve** `voice_timings_{voice}.json`

### Fichier produit

```json
{
  "source": "full_voice_deep600.wav",
  "voice_name": "deep600",
  "language": "fr",
  "method": "chunked_whisper_proportional",
  "n_chunks": 8,
  "total_duration": 312.5,
  "shots": [
    {"id": 1, "start": 0.0, "end": 2.34, "text": "Tu te réveilles.", "n_words_matched": 3},
    {"id": 2, "start": 2.34, "end": 5.67, "text": "Ton cerveau tourne déjà.", "n_words_matched": 4}
  ]
}
```

### Vérification

- [ ] 3 fichiers `voice_timings_*.json` existent
- [ ] Nombre de shots dans le JSON = nombre de shots dans le script
- [ ] Le dernier shot.end ≈ total_duration (± 0.5s)
- [ ] Pas de shots < 0.3s (warning acceptable, pas bloquant)

---

## 7. Étape 4 — Génération images F (Klein 4B)

### Prérequis
- ComfyUI lancé : `bash launch_comfyui.sh`
- Script JSON avec `klein_prompt` pour chaque shot

### Commande

```bash
# Lancer ComfyUI
bash launch_comfyui.sh

# Générer toutes les images F pour un épisode
python scripts/batch/generate_images_fe.py --episode v08_exemple --channel F

# Dry run
python scripts/batch/generate_images_fe.py --episode v08_exemple --channel F --dry-run

# Shots spécifiques
python scripts/batch/generate_images_fe.py --episode v08_exemple --channel F --shots 20,25,28

# Force (même si image existe)
python scripts/batch/generate_images_fe.py --episode v08_exemple --channel F --force
```

### Paramètres Klein 4B (Channel F)

| Paramètre | Valeur | Note |
|-----------|--------|------|
| Modèle | `flux-2-klein-4b-fp8.safetensors` | Distillé, ultra-rapide |
| Text encoder | `qwen_3_4b.safetensors` | Spécifique Klein |
| VAE | `flux2-vae.safetensors` | Partagé avec Flux Dev |
| Steps | 4 | Optimal pour Klein (ADD training) |
| CFG | **1.0 exactement** | **CRITIQUE** — CFG ≠ 1.0 dégrade la qualité |
| Sampler | euler | Déterministe |
| Scheduler | simple | Linéaire |
| Seed | 900 | Fixe pour production |
| Resolution | 1024×576 | 16:9, natif Klein |
| Prompt field | `klein_prompt` | Lu depuis le script JSON |
| Vitesse | ~6s/image | ~130 images en ~13 min |

### Fichiers produits

- `shot_01_flux_F.png` ... `shot_NN_flux_F.png` — 1 image par shot
- `_channel_F_manifest.json` — Lineage : modèle, params, seed, count

### Manifest F — structure

```json
{
  "channel": "F",
  "model": "flux-2-klein-4b-fp8.safetensors",
  "text_encoder": "qwen_3_4b.safetensors",
  "vae": "flux2-vae.safetensors",
  "steps": 4,
  "cfg": 1.0,
  "sampler": "euler",
  "scheduler": "simple",
  "seed": 900,
  "resolution": "1024x576",
  "prompt_field": "klein_prompt",
  "episode": "v08_exemple",
  "n_shots": 130,
  "generated_at": "2026-04-14T16:00:00.000000"
}
```

**IMPORTANT** : `n_shots` doit être le nombre RÉEL de fichiers PNG sur disque, pas le compteur du batch. Le script a été corrigé pour compter via `glob()`.

### Vérification

- [ ] Nombre de fichiers `shot_*_flux_F.png` = nombre de shots dans le script
- [ ] `_channel_F_manifest.json` existe et `n_shots` = count réel
- [ ] Taille moyenne des PNG ~300-600 KB (trop petit = erreur, trop gros = anomalie)
- [ ] Pas de fichiers corrompus (ouvrir 3-4 images aléatoires)

---

## 8. Étape 5 — Review dans le Viewer

### Lancer le viewer

```bash
source .venv/bin/activate
python storyboard_viewer.py --port 8765
# Ouvrir http://localhost:8765
```

### Navigation

1. **Page index** : liste tous les épisodes, avec counts d'assets par channel
2. **Page épisode** : affiche chaque shot avec image + texte + prompts
3. **Preview mode** : lecture audio synchronisée avec défilement d'images

### Système de verdicts

Pour chaque shot, 3 verdicts possibles :
- **Approved** (vert, touche A) — image validée pour production
- **Passable** (jaune, touche P) — acceptable mais pas parfait, **NON validé**
- **Rejected** (rouge, touche R) — nécessite fallback E

Les verdicts sont sauvés dans `tracking.json` :
```json
{
  "episodes": {
    "v08_exemple": {
      "lines": {
        "0": {
          "selected_image": "F",
          "verdict_F_image": "approved",
          "verdict_F_image_timestamp": "2026-04-14T16:30:00"
        },
        "4": {
          "selected_image": "F",
          "verdict_F_image": "rejected",
          "verdict_F_image_notes": "texte halluciné"
        }
      }
    }
  }
}
```

**Note** : les index dans tracking.json sont `shot_id - 1` (0-based), stockés comme strings.

### Priorité d'affichage des images

```
approved (vert) > E existant > F > D > B > A > C
```

Si une image E existe et est approuvée, elle remplace F même si F n'est pas explicitement rejeté.

---

## 9. Étape 6 — Génération images E fallback (Flux Dev)

### Quand générer E

UNIQUEMENT après review humain. Quand un shot F est marqué "rejected" et n'a pas d'image E.

### Commande

```bash
# Voir les shots nécessitant un E
python scripts/batch/overnight_e_fallback.py --dry-run

# Générer (long : ~80s/image, lancer en overnight)
python scripts/batch/overnight_e_fallback.py

# Episode spécifique
python scripts/batch/overnight_e_fallback.py --episode v08_exemple
```

### Paramètres Flux Dev (Channel E)

| Paramètre | Valeur | Note |
|-----------|--------|------|
| Modèle | `flux2_dev_fp8mixed.safetensors` | Full Flux 2 Dev, quantisé fp8 |
| Text encoder | `mistral_3_small_flux2_fp8.safetensors` | Mistral pour Flux 2 |
| VAE | `flux2-vae.safetensors` | Partagé |
| Steps | 10 | Plus que Klein (meilleure qualité) |
| CFG | 3.5 | Guidance modérée |
| Seed | 900 | Fixe |
| Resolution | 1024×576 | 16:9 |
| Prompt field | `flux_prompt_E` | Lu depuis le script JSON |
| Vitesse | ~80s/image | Beaucoup plus lent que Klein |

### Cascade de fallback

```
F généré → F rejeté → E généré → E approuvé ✓
                                → E rejeté → Analyser le prompt → Corriger → Regénérer E
```

Si E est aussi rejeté, c'est un signal que le prompt est fondamentalement problématique. Voir l'Annexe A pour les patterns d'échec.

---

## 10. Étape 7 — Assemblage vidéo

### Prérequis

- `full_voice_{voice}.wav` (audio continu)
- `voice_timings_{voice}.json` (timestamps par shot)
- Images F ou E pour chaque shot
- `tracking.json` avec sélections d'image (optionnel, fallback automatique)

### Commande

```bash
# Assembler un épisode/voix spécifique
python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube \
  --episode v08_exemple \
  --voice deep600

# Assembler tout ce qui est disponible
python scripts/batch/assemble_all.py

# Dry run
python scripts/batch/assemble_all.py --dry-run
```

### Ce que fait le script

1. **Charge `voice_timings_{voice}.json`** → timestamps start/end par shot
2. **Charge `tracking.json`** → image sélectionnée + zoom par shot
3. **Pour chaque shot** :
   - Trouve l'image (tracking → selected_variant, fallback → glob `shot_*_flux_*.png`)
   - Applique le zoom si défini dans tracking
   - Crée un segment vidéo MP4 (image statique × durée) via FFmpeg
4. **Concatène** tous les segments → vidéo sans audio
5. **Muxe** avec `full_voice_{voice}.wav` → vidéo finale

### Paramètres d'encodage

| Paramètre | Valeur |
|-----------|--------|
| Resolution | 1920×1080 |
| FPS | 30 |
| Codec vidéo | libx264, CRF 18, preset fast |
| Codec audio | copie (WAV original) |
| Format | MP4 |

### Fichier produit

```
output/v08_exemple_deep600.mp4   (~12-18 MB pour 3-6 min)
output/v08_exemple_deep800.mp4
output/v08_exemple_youtube500.mp4
```

### Vérification

- [ ] 3 fichiers MP4 dans `output/`
- [ ] Durée ≈ `total_duration` du timing JSON (± 1s)
- [ ] Pas de frames noires (shots sans image)
- [ ] Audio synchronisé avec les images
- [ ] Lecture complète sans artefacts

---

## 11. Lineage et manifests

**Chaque asset généré DOIT avoir une lineage traçable.**

### Fichiers de lineage par type

| Type | Fichier | Contenu clé |
|------|---------|-------------|
| Audio | `voice_manifest_{voice}.json` | Modèle, temperature, rep_penalty, trim, full_text_chars, durée |
| Images F | `_channel_F_manifest.json` | Modèle, steps, CFG, seed, resolution, n_shots |
| Images E | `_channel_E_manifest.json` | Idem mais Flux Dev |
| Timings | `voice_timings_{voice}.json` | Méthode, n_chunks, total_duration, shots[] |
| Verdicts | `tracking.json` | Verdicts par shot/channel, timestamp, notes |

### Règles de lineage

1. **Avant TOUTE génération** : vérifier que le manifest correspond au script actuel
   - Si `full_text_chars` du manifest ≠ chars du script → regénérer l'audio d'abord
2. **Après TOUTE génération** : sauver/mettre à jour le manifest
   - `n_shots` = nombre RÉEL de fichiers sur disque (glob, pas compteur batch)
3. **JAMAIS** générer hors pipeline — toujours via les scripts batch
4. **Garder TOUS les intermédiaires** — chunks audio, images rejetées, anciennes versions
5. **Manifests obsolètes** → déplacer dans `_archive/` (jamais supprimer)

### Vérification de cohérence

```python
# Vérifier que manifest correspond à la réalité
import json
from pathlib import Path

seg = Path("projects/microlearning_youtube/segments/v08_exemple")

# Images
f_count = len(list(seg.glob("shot_*_flux_F*.png")))
f_manifest = json.loads((seg / "_channel_F_manifest.json").read_text())
assert f_count == f_manifest["n_shots"], f"Mismatch: {f_count} files vs {f_manifest['n_shots']} manifest"

# Audio
script_chars = sum(len(s["text"]) for s in json.loads(
    Path("projects/microlearning_youtube/scripts/script_v08_exemple.json").read_text()
)["shots"])
voice_manifest = json.loads((seg / "voice_manifest_deep600.json").read_text())
delta_pct = abs(voice_manifest["full_text_chars"] - script_chars) / script_chars * 100
assert delta_pct < 5, f"Audio stale: delta {delta_pct:.1f}% (regenerate)"
```

---

## 12. Règles absolues

### INTERDICTIONS

1. **JAMAIS supprimer un asset** — versionner (v1, v2, v3...) ou archiver
2. **JAMAIS écraser une voix de référence** — les WAV refs sont LOCKED et non reproductibles
3. **JAMAIS mixer les venvs** — TTS dans `.venv_qwen_tts`, ComfyUI dans `.venv_comfyui`
4. **JAMAIS lancer TTS et ComfyUI en même temps** — conflit GPU
5. **JAMAIS générer avec un manifest stale** — vérifier d'abord
6. **JAMAIS lancer de jobs GPU en background** sans permission explicite
7. **JAMAIS écrire hors du SSD** — tout sur `/media/adam/ssd1to/`
8. **JAMAIS mettre de texte dans les prompts image** — toujours halluciné par Flux/Klein
9. **JAMAIS d'horloges dans les prompts** — aiguilles toujours halluccinées
10. **JAMAIS de MAJUSCULES pour l'emphase dans le texte** — Qwen3 les lit lettre par lettre
11. **JAMAIS générer d'images hors du pipeline** — toujours via `generate_images_fe.py`

### OBLIGATIONS

1. **TOUJOURS** utiliser `AssetDiscovery` pour trouver des assets (jamais hardcoder des paths)
2. **TOUJOURS** mettre à jour le manifest après génération
3. **TOUJOURS** garder les chunks audio intermédiaires
4. **TOUJOURS** vérifier les verdicts avant de regénérer des images
5. **TOUJOURS** vérifier la VRAM avant de lancer un job GPU (`nvidia-smi`)
6. **TOUJOURS** tester le viewer après modifications du viewer code

---

## 13. Paramètres ML

### Récapitulatif des modèles et paramètres

| Stage | Modèle | Quantization | VRAM | Paramètres clés |
|-------|--------|-------------|------|-----------------|
| TTS (Clone ICL) | Qwen3-TTS-12Hz-1.7B-CustomVoice | native | ~6 GB | temp=0.9, top_p=1.0, rep_penalty=1.05, max_tokens=2048, seed=42 |
| ASR (Segmentation) | Whisper large-v3 (faster-whisper) | float16 | ~6 GB | beam=5, temperature=0.0, VAD=off (dans chunked), word_timestamps=True |
| Images F (Klein 4B) | flux-2-klein-4b-fp8 + qwen_3_4b | fp8 | ~12 GB | steps=4, **cfg=1.0**, seed=900, 1024×576 |
| Images E (Flux Dev) | flux2_dev_fp8mixed + mistral_3_small | fp8 | ~16 GB | steps=10, cfg=3.5, seed=900, 1024×576 |
| Assemblage | FFmpeg | CPU | 0 | libx264, crf=18, 1920×1080, 30fps |

### Cache modèles

Tout dans `workspace/.cache/` :
```
workspace/.cache/
├── comfyui/
│   ├── diffusion_models/    (Klein 4B, Flux Dev, LTX)
│   ├── text_encoders/       (Qwen 3 4B, Mistral)
│   ├── vae/                 (flux2-vae)
│   ├── checkpoints/         (SDXL Turbo — legacy)
│   └── loras/               (DoodleRedmond, SketchStyle)
└── huggingface/             (Whisper, NLLB, Qwen3-TTS)
```

---

## Annexe A — Analyse des échecs E (double rejet F+E)

### Statistiques globales

**21 shots avec double rejet** (F rejeté + E rejeté ou absent) sur l'ensemble des épisodes audités.

| Episode | Shots double-rejetés | % de l'épisode |
|---------|---------------------|---------------|
| v03_anxiete_24shots (legacy) | 15 | 62.5% — échec systémique |
| v04_confiance | 2 | 1.7% |
| v05_procrastination | 2 | 1.6% |
| v02_dopamine | 2 | 1.9% |

### Répartition des causes

- **85.7% (18/21)** : Aucune image E générée (fallback jamais exécuté)
- **14.3% (3/21)** : Image E générée mais aussi rejetée
- **85.7% (18/21)** : Aucune note de rejet documentée

### Les 3 échecs E documentés (images générées et rejetées)

#### 1. v04_confiance — Shot 20

- **Texte** : "C'est pas la réalité. C'est ta perception déformée."
- **F prompt** : Dial avec flèche distordue, perception vs réalité
- **E prompt** : "A large distorted mirror reflecting a stick figure..."
- **F rejet** : "Texte halluciné"
- **E rejet** : Image montre des checkmarks/X au lieu de miroir déformé
- **Diagnostic** : Le concept "perception déformée" est trop abstrait. Le miroir déformé est rendu comme un cadre avec des symboles.
- **Fix recommandé** : Remplacer par une métaphore physique — "A person looking at their own shadow, which appears much smaller and darker than them"

#### 2. v04_confiance — Shot 25

- **Texte** : "Succès : externe. Échec : interne."
- **F prompt** : Deux bulles côte à côte, succès extérieur vs échec intérieur
- **E prompt** : "Two speech bubbles side by side..."
- **F rejet** : "l'échec n'est pas représenté"
- **E rejet** : Image montre un cerveau pointant vers une figure (concept erroné)
- **Diagnostic** : La dualité interne/externe est trop abstraite pour la génération d'image. Ni Klein ni Flux ne savent représenter "internaliser l'échec".
- **Fix recommandé** : Simplifier en contraste visuel — "Left side: person with trophy and crowd cheering. Right side: same person alone, head down, dark cloud above"

#### 3. v05_procrastination — Shot 3

- **Texte** : "Le pire ? Tu le sais. Tu le fais quand même."
- **F prompt** : Personnage avec sablier et conscience
- **E prompt** : "A stick figure staring at a huge hourglass..."
- **F rejet** : "Texte halluciné"
- **E rejet** : Image partiellement correcte (sablier) mais composition confuse
- **Diagnostic** : Le prompt est correct mais le concept de "savoir sans agir" ne se traduit pas en image fixe.
- **Fix recommandé** : Métaphore plus directe — "A person sitting on a couch, looking at a to-do list on the wall but holding a phone, scrolling"

### Patterns d'échec systémiques

| Pattern | Fréquence | Exemples |
|---------|-----------|----------|
| **Concept abstrait irreprésentable** | 60% | "perception déformée", "échec internalisé", "conscience de soi" |
| **Texte halluciné par le modèle** | 25% | Mots anglais apparaissant sur l'image malgré l'instruction "no text" |
| **Composition multi-concept** | 15% | 2+ idées abstraites dans la même image |

### Recommandations pour éviter les doubles rejets

1. **Tester le prompt mentalement** : si tu ne peux pas dessiner le concept en 10 secondes, le LLM ne pourra pas non plus
2. **1 idée = 1 image** : jamais 2 concepts abstraits dans le même shot
3. **Privilégier les scènes du quotidien** : "personne au bureau" > "personne confrontée à son ego"
4. **Métaphores physiques UNIQUEMENT** : boule de neige, escalier, chemin, rocher, balance
5. **Si E échoue aussi** : réécrire le prompt ET le concept, pas juste reformuler
6. **Prompt E ≠ prompt F raccourci** : le prompt E doit être pensé indépendamment, avec sa propre approche visuelle. Si F a échoué sur "miroir déformé", E ne doit pas essayer "miroir déformé court" mais une métaphore complètement différente.

### Distribution de qualité observée (6 épisodes, 747 shots)

```
F approved directement :    639/747  (85.5%)
F rejeté → E approved :      47/747  ( 6.3%)
F rejeté → E pending :       19/747  ( 2.5%)
F rejeté → E rejeté/absent : 42/747  ( 5.6%)
```

Le taux de réussite F est de 85.5%, et la cascade F→E porte le total à ~94%. Les 5.6% restants sont des prompts fondamentalement problématiques (concepts abstraits, multi-concepts).

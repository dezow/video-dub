# Agent Guide — Production from scratch

**Version 2.0 — 2026-05-06**
**Audience** : agent IA ou ingénieur découvrant le projet pour la première fois.
**Objectif** : produire de A à Z une vidéo finale dans n'importe lequel des 3 pipelines actifs (microlearning YouTube, LinkedIn talking-selfie, sosie Instagram), en respectant la DA et le lineage.

> Ce guide remplace les bouts de doc épars. Sources de vérité complémentaires :
> - `CLAUDE.md` — règles projet impératives (paths, GPU exclusif, jamais supprimer, etc.)
> - `ARCHITECTURE.md` — vue technique des 10 bricks
> - `~/.claude/projects/.../memory/` — feedbacks accumulés (lus automatiquement par Claude)

---

## 1. Setup machine — first run

### 1.1 Hardware

| | |
|---|---|
| GPU | **2× RTX 3090 24 GB** (dual-GPU default depuis 2026-05-07). GPU 0 = bottom (PCIe ×16, cooler), GPU 1 = top (PCIe ×4, +13 °C). Power-cap 260 W chacun. CUDA 12.4 |
| RAM | 64 GB |
| OS | Ubuntu 22.04 |
| Storage | SSD `/media/adam/ssd1to/` — **toutes les sorties vont ici, jamais sur `/tmp` ni `/home`** |
| Disk free | ≥ 200 GB pour la cache modèles + outputs |

**GPU dispatch** : `shared/gpu_config.pick_gpu_for(job)` choisit le GPU (config-driven). Voir `BILAN_DUAL_GPU.md`.
- ComfyUI image / LTX → GPU 0 par défaut
- Qwen3 TTS → GPU 1 par défaut (coexistence avec ComfyUI sur GPU 0 = OK avec 2 GPUs)
- Whisper → GPU 1 par défaut
- Override par env : `GPU_PREFER_FOR_TTS=0`, etc.
- Thermal floor : `GPU_TEMP_THROTTLE=80 °C`, `GPU_TEMP_ABORT=88 °C` (overridables)

### 1.2 Repo + venvs

```bash
cd /media/adam/ssd1to/
git clone <repo> ClaudeCode_video-dub
cd ClaudeCode_video-dub

# 4 venvs séparés, conflits torch/transformers entre eux — ne JAMAIS mélanger
python3.11 -m venv .venv             # main: viewer, generators, ffmpeg, Whisper
python3.11 -m venv .venv_qwen_tts    # Qwen3 TTS (transformers==4.57.3 strict)
python3.11 -m venv .venv_comfyui     # ComfyUI server
python3.11 -m venv .venv_avatar      # MuseTalk lip-sync (rare)
```

### 1.3 Installation

```bash
# Main venv
source .venv/bin/activate
pip install -e .                     # installe le projet + shared/ comme package
pip install soundfile numpy Pillow requests faster-whisper
pip install -e .[dev]                # pytest, ruff, black (si pyproject.toml en place)

# Qwen3 TTS venv
deactivate; source .venv_qwen_tts/bin/activate
pip install transformers==4.57.3 torch==2.4 # exact pin
# + Qwen3-TTS dependencies (voir 04_tts/README.md)

# ComfyUI venv (séparé)
deactivate; source .venv_comfyui/bin/activate
cd comfyui && pip install -r requirements.txt && cd ..
```

### 1.4 Models cache — `workspace/.cache/`

**Tous les modèles vont dans `workspace/.cache/`** — jamais ailleurs (`HF_HOME` est forcé via `shared/config.py`).

```
workspace/.cache/
├── huggingface/           # Whisper, NLLB, Qwen3
└── comfyui/
    ├── checkpoints/       # sd_xl_turbo_1.0_fp16.safetensors, flux-2-dev-fp8...
    ├── diffusion_models/  # flux-2-klein-base-4b-fp8.safetensors, ltx_2.3_fp8...
    ├── clip/              # qwen_3_4b.safetensors (text encoder Klein)
    ├── vae/               # flux2-vae.safetensors
    └── loras/             # DoodleRedmond, sketch-style-xl
```

Les `extra_model_paths.yaml` de ComfyUI pointent vers ces chemins. Le launcher `launch_comfyui.sh` exporte les bons env vars.

### 1.5 Lancement services

```bash
# Viewer (à laisser tourner H24 pendant le travail)
source .venv/bin/activate
python storyboard_viewer.py --port 8765 &
# → http://localhost:8765

# ComfyUI (à lancer/killer selon les besoins, GPU EXCLUSIF)
bash launch_comfyui.sh &
# → http://127.0.0.1:8188

# Stop ComfyUI proprement avant de lancer Qwen3 TTS :
pkill -f "comfyui/main.py"; sleep 2
```

---

## 2. Vue d'ensemble des 3 pipelines actifs

| Pipeline | Output | Entry script | Audio | Image | Video |
|---|---|---|---|---|---|
| **microlearning_youtube** | YouTube 5+ min, 1920×1080 | `scripts/batch/clone_icl_all.py` + `scripts/batch/generate_images_fe.py` + `scripts/generators/assemble_microlearning.py` | Qwen3 Clone ICL chunked, 3 voix locked | Klein 4B (F) + Flux Dev (E fallback), seed 900 | ffmpeg image-strip + audio mux |
| **linkedin_talking_selfie** | LinkedIn 9:16, 768×1024 / 720×448 | `scripts/generators/generate_linkedin.py` (1-pass) ou `scripts/generators/generate_linkedin_cut.py` (cut) | Qwen3 Clone (voice ref par speaker) | selfie utilisateur | LTX 2.3 fp8 audio-conditioned |
| **sosie_instagram** | Posts Insta photo | `scripts/generators/generate_project.py` + personalities/ | — | Flux 2 Klein/Dev ref-grounded char_block | — |

**Règle qui domine tout** : `1-pass préféré par défaut sur LinkedIn` ([feedback_linkedin_1pass_preferred_default.md](memory)). Cut-mode uniquement si texte > 60s, source ultra-HD ≥ 1024×1024 portrait, ou multi-images.

---

## 3. Pipeline microlearning YouTube — étape par étape

Cible : épisode de 5+ min, 120-146 shots, 3 voix produites en parallèle.

### 3.1 Écriture du script

→ Lire `projects/microlearning_youtube/DIRECTION_ARTISTIQUE.md` AVANT toute modification.

Format JSON :
```json
{
  "episode": "v08_focus",
  "shots": [
    {
      "id": 1,
      "section": "hook",
      "text": "Tu te réveilles.",
      "klein_prompt": "Simple stick figure...",
      "flux_prompt_E": "Stick figure sitting up in bed",
      "duration_est": 2
    }
  ]
}
```

Règles d'écriture :
- 5 sections : hook (12 shots) / neuro (20-28) / techniques (4-5 × 15-22) / récap (8-12) / CTA (3-5)
- Tutoiement, ton expert proche, min 4 biais cognitifs
- Phrases courtes, chaque shot finit par `. ? ! : ; …` (sinon le matcher Whisper period-counting cassera — voir 3.3)
- Pas de duplication entre épisodes
- CTA standalone (pas "la semaine prochaine")
- `klein_prompt` géométrique précis, max 2-3 éléments visuels, INTERDIT : texte, horloges, jauges, line graphs, multi-panel
- `flux_prompt_E` : 1 ligne courte stick-figure

### 3.2 Génération audio (TTS Clone ICL)

**ComfyUI doit être killed**. Le venv Qwen3 prend 8 GB VRAM.

```bash
pkill -f "comfyui/main.py"; sleep 2
source .venv/bin/activate
python scripts/batch/clone_icl_all.py --episode v08_focus
# Sans --episode → tourne sur tous les épisodes
# --force → regénère même si full_voice_*.wav existe
```

Pipeline interne (par voix par épisode) :
1. Charge la ref 14s + transcription (locked dans `segments/voice_samples/`)
2. Split le script en N chunks de ~700-800 chars à frontière de shot
3. Clone ICL chaque chunk (max_tokens=2048, temp=0.9, rep_pen=1.05)
4. Si chunk dur > 2.5× attendu (~20 chars/s FR) → retry seed+1 (max 3 tentatives)
5. Trim 0.4s du début de chaque chunk (artefact TTS)
6. Concat → `full_voice_{voice}.wav`
7. **Garder les chunks** `_chunk_{voice}_{N}.wav` — JAMAIS supprimer

Manifest produit : `voice_manifest_{voice}.json` (model, temp, rep_pen, n_shots, full_text_chars, etc.)

Vérifications :
- 3 fichiers `full_voice_*.wav` présents (deep600, deep800, youtube500)
- Durées plausibles : `full_text_chars / 20 ≈ duration_s ± 30%`
- Écart entre voix < 20% sinon hallucination

### 3.3 Segmentation audio (Whisper period-counting)

```bash
python scripts/batch/generate_timings_all.py --episode v08_focus
# → voice_timings_{voice}.json par voix
```

**Algorithme** (`shared/audio_segmenter.py::segment_narration_chunked`) :
1. Pour chaque chunk, transcript Whisper word-level (large-v3, GPU)
2. Matcher **period-counting primary** (`_match_shots_by_punctuation`) :
   - Compte les tokens Whisper finissant par `. ? ! … : ;`
   - Si `count == n_shots` → mapping ordinal (rock-solid)
   - Sinon → **fallback LCS** (`difflib.SequenceMatcher`)
3. Safety nets : shot[0].start = 0, min duration 0.4s, no backward overlap

**Pourquoi pas LCS direct ?** Les répétitions ("pas envie ×4"), les chiffres ("1" → "un" en FR), l'asymétrie d'apostrophe ("T'as" → "tas" script vs "T", "'as" Whisper) cassaient le LCS — voir [feedback_audio_alignment_period_counting.md](memory). Cas connu : v02 deep800 shot 1 collapsait à 5ms.

### 3.4 Génération images F (Klein 4B)

ComfyUI doit tourner :

```bash
bash launch_comfyui.sh &
sleep 15  # warm-up
python scripts/batch/generate_images_fe.py --episode v08_focus --channel F
# → segments/v08_focus/shot_NN_flux_F.png
```

Paramètres Klein 4B (production par défaut) :
- Modèle : `flux-2-klein-base-4b-fp8.safetensors`
- Text encoder : `qwen_3_4b.safetensors`
- VAE : `flux2-vae.safetensors`
- Steps : 4, CFG : 1.0, Sampler : euler, Scheduler : simple
- Résolution : 1024×576 (16:9), Seed : 900
- Vitesse : ~6s/image
- Prompt : `klein_prompt` du script (= prompt complet, pas de prefix/suffix)

Manifest produit : `_channel_F_manifest.json` (model, steps, cfg, seed, n_shots, generated_at).

### 3.5 Review images dans le viewer

```
http://localhost:8765/storyboard?project=microlearning_youtube&script=v08_focus
```

- Filtrer canal **F** uniquement (checkboxes en haut)
- Pour chaque shot : verdicts approved (vert) / passable (orange = NON validé) / rejected (rouge)
- Mode "Preview" = défile les images sync avec audio (= reconstitue la vidéo dans le navigateur, utile avant assemblage)
- Mode "Final video" = lit le MP4 assemblé directement (apparaît grisé tant qu'il n'est pas généré ou stale)

### 3.6 Génération images E (fallback)

Pour les shots `verdict_F_image: rejected` uniquement :

```bash
python scripts/batch/generate_images_fe.py --episode v08_focus --channel E --shots 7,12,33,...
```

Paramètres Flux Dev (E) : `flux2_dev_fp8mixed.safetensors`, steps 10, CFG 3.5, ~80s/image. Prompt : `flux_prompt_E`.

Re-review dans le viewer, marquer E approved/rejected.

### 3.7 Assemblage vidéo finale

ComfyUI peut être killed (pas besoin GPU pour ffmpeg) :

```bash
python scripts/generators/assemble_microlearning.py \
  --project microlearning_youtube \
  --episode v08_focus \
  --voice deep600
# → output/v08_focus_deep600.mp4
```

Pipeline interne (`assemble_microlearning.py::assemble`) :
1. Charge `voice_timings_{voice}.json`
2. Charge `tracking.json` pour `selected_image` + zoom par shot
3. Pour chaque shot : `_resolve_shot_image` (cascade approved F→E→D→C→B→A, fallback canonical)
4. Crée segment vidéo statique + scale 1920×1080 + zoom crop si verrouillé
5. Concat tous les segments + mux avec `full_voice_{voice}.wav` (audio continu)

Répéter pour les 3 voix.

### 3.8 Vérifications finales

- 3 MP4 dans `output/`, durées ~équivalentes (±10%)
- Bouton "Final video" actif (vert) dans le viewer pour les 3 voix
- Si stale → re-segmenter timings + ré-assembler

---

## 4. Pipeline LinkedIn talking-selfie — étape par étape

Cible : 9:16 portrait, ~30-90s. Voix clonée + selfie animé via LTX.

### 4.1 Préparation sous-projet

Pour un nouveau speaker (ex. `valentin_dupont`) :

```
projects/linkedin_talking_selfie/
├── valentin_dupont.jpeg                  # selfie utilisateur
├── script_valentin_dupont.json           # post LinkedIn + ltx_prompt
└── segments/valentin_dupont/
    ├── voice_reference.wav               # 14s mono 24 kHz, ref TTS
    └── selfie_ltx.png                    # selfie redimensionné dims multiples de 8
```

### 4.2 Extraction voice ref (Demucs + trim)

Si on a une URL YouTube/TikTok du speaker :

```bash
# 1. Download
python 00_downloader/downloader.py --url "https://youtube.com/watch?v=XXXXX"

# 2. Demucs (vocals only)
python 01_separator/separator.py \
  --video workspace/input/downloads/XXXXX*.mp4 \
  --job-id valentin_raw
# → workspace/intermediate/valentin_raw/vocals.wav

# 3. Trim 14s (segment face-cam, sans musique, intonation variée)
ffmpeg -y -ss 40 -i workspace/intermediate/valentin_raw/vocals.wav \
  -t 14 -ac 1 -ar 24000 \
  projects/linkedin_talking_selfie/segments/valentin_dupont/voice_reference.wav
```

Best practices :
- 10-15s : <10s = robotique, >15s = tronqué Qwen3
- Mono 24 kHz forcé via `-ac 1 -ar 24000`
- Pas de musique de fond résiduelle (tester différents `-ss`)
- `voice_manifest.json` à créer avec lineage (URL source, timestamps, channel)
- **VOIX VALIDÉE = LOCKED** — ne jamais regen une fois validée

### 4.3 Préparer selfie_ltx.png

Le selfie utilisateur doit être :
- Portrait 9:16 ou crop carré
- Visage face cam ou 3/4, bouche visible
- Dimensions **multiples de 8** (sinon LTX crash)

```bash
# Resize + pad si nécessaire
ffmpeg -i valentin_dupont.jpeg -vf "scale=768:1024:force_original_aspect_ratio=decrease,pad=768:1024:(ow-iw)/2:(oh-ih)/2" \
  segments/valentin_dupont/selfie_ltx.png
```

### 4.4 Choix du mode — décision tree

```
Durée texte estimée ?
├── ≤ 25s     → 1-pass (zéro doute)
├── 25-45s    → 1-pass DÉFAUT (Patrice 42s + Lucie 37s validés)
├── 45-60s    → 1-pass si source ≥ 720×448, sinon cut 2 segs
└── > 60s     → cut obligatoire
   ├── Multi-images source → cut avec images distinctes par seg (pas de relay)
   └── Sinon → cut 2-3 segs (max=3 hardcoded), anchor-frame strategy
```

Sources de vérité : [feedback_linkedin_1pass_preferred_default.md](memory) (règle maîtresse).

### 4.5 Mode 1-pass (texte court)

```bash
source .venv/bin/activate
python scripts/generators/generate_linkedin.py --project valentin_dupont
# → output/valentin_dupont_onepass.mp4
```

Pipeline : texte → normalize_acronyms (T.R.I.) → Qwen3 TTS → pad 0.5/0.3 → LTX 1 call → depad start → replace audio → final.

Flags utiles :
- `--skip-tts` (TTS déjà prête, ex `tts_qwen3_full.wav`)
- `--audio-pad 0.5 --pad-end 0.3` (défauts production)

### 4.6 Mode cut — anchor-frame strategy par défaut

```bash
python scripts/generators/generate_linkedin_cut.py --project valentin_dupont
```

Pipeline (`generate_linkedin_cut.py` après refactor 06/05) :

**Step 1-3** : split Gemma 3 SLM → segments 6-20s (90-300 chars) → TTS Qwen3 par segment + acronym normalizer → pad 0.5/0.3.

**Step 4 (LTX) — anchor-frame** :
- seg 0 : init = `selfie_ltx.png`
- Après seg 0 : extraction automatique d'une **anchor frame** via `find_anchor_audio_time(tts_000.wav)` :
  - RMS sur fenêtres 50ms, seuil -40 dB
  - Cherche les silences inter-phrases (gaps ≥ 0.2s, hors zone fade `t > duration - pad_end - 0.1`)
  - Prend le **dernier** silence acceptable → midpoint = anchor
  - Frame extraite à `t = anchor + pad_start` (compense le décalage LTX)
- TOUS les seg N≥1 partent du MÊME anchor → 0 chaîne de relay → 0 drift cumulatif + graceful wraparound terminal

Fallback : si aucun silence acceptable, clean lastframe à `t = ltx_dur - pad_end - 0.05` (avant fade).

**Step 5 (depad + concat) — adaptive trim** :
- Pour chaque segment, calculer `speech_end_t = pad_start + clean_speech_dur`
- `cut_t = speech_end_t` pour internes (= cut tout fade post-speech)
- `cut_t = min(ltx_dur - 0.05, speech_end_t + 0.15)` pour LAST seg (= garde 0.15s smooth-close, cut last 0.05s wraparound)
- `end_trim = ltx_dur - cut_t` (compense la truncation LTX variable)
- `audio_end_pad` per-segment = `depadded_dur - clean_speech_dur` (exact-fit, 0 truncation)

Output : `output/{name}_cut.mp4`.

### 4.7 LTX prompt — 6 règles d'or

Source : [project_linkedin_complete.md](memory) "Méthodologie LTX prompt".

1. **JAMAIS** "preserve / stay unchanged / keep stable" — bouffe l'énergie du modèle, lip-sync mort
2. **Insister lip-sync en termes forts** : `He SPEAKS CONTINUOUSLY — every syllable, jaw visibly moving, lips clearly articulating each word`
3. **Initial action ~0-1s** ancre la scène ("close the laptop", "turn head from profile to camera")
4. **Moins de segments > plus** — sweet spot 4-6 × 15-20s
5. **Détails textuels = TOUJOURS hallucinés** — faire disparaître via motion plutôt que tenter de préserver
6. **Pas de pad_end interne en cut-mode** — le 0.3s silence darkit LTX. Géré automatiquement par adaptive trim depuis 06/05.

### 4.8 Validation user

Compare via le viewer LinkedIn (`http://localhost:8765/storyboard?project=linkedin_talking_selfie&script=valentin_dupont`).

Boutons disponibles dans la timeline "🏁 Final Output" :
- Lecture inline des MP4 finaux par run

Quand validé, swap canonical :
```bash
cp output/valentin_dupont_cut_v3.mp4 output/valentin_dupont_cut.mp4
# + update output_manifest.json: selected: true sur l'entrée canonical
```

### 4.9 Paramètres TTS Qwen3 — production

| | |
|---|---|
| Backend | `qwen3` via `04_tts/tts_qwen_clone.py` |
| Sample rate | 24 kHz mono |
| Temperature | 0.90 (défaut) |
| Repetition penalty | 1.05 |
| Seed | par speaker (Mounir=600, Anis=700, etc. — locked dans script) |
| Max chars/seg | **~280 chars FR strict** — au-delà Qwen3 tronque silencieusement |
| max_tokens | 2048 (~340s max théorique) |
| Acronymes FR | normalisé via `T.R.I.` dots (helper `shared/tts_text_normalizer.py`) |
| Majuscules emphase | INTERDIT — lues lettre-par-lettre |

---

## 5. Lineage & manifests — règles absolues

### 5.1 Manifests obligatoires par projet

| Projet | Manifests minimums |
|---|---|
| microlearning | `voice_manifest_{voice}.json` (×3) + `_channel_F_manifest.json` + `_channel_E_manifest.json` (si E) + `tracking.json` (verdicts) |
| LinkedIn | `voice_manifest.json` + `ltx_manifest.json` + `output/output_manifest.json` |
| sosie | `_manifest.json` par test (model, prompt, seed) |

### 5.2 `asset_registry.json` (LinkedIn)

Source de vérité fine-grain. Chaque asset (`tts_audio`, `padded_audio`, `ltx_video`, `depadded_video`, `final_video`) a une entrée avec model, params, sources, timestamp.

Le viewer LinkedIn group par `run_ts` (1 run = 1 exécution complète du pipeline cut) pour afficher la timeline.

### 5.3 `tracking.json` (microlearning + zizi fruits)

```json
{
  "episodes": {
    "v02_dopamine": {
      "lines": {
        "0": {
          "verdict_F_image": "approved",
          "verdict_F_image_file": "...shot_01_flux_F.png",
          "selected_image": "F",
          "zoom_F_image": 1.0
        }
      }
    }
  }
}
```

Indexing CRITIQUE : `tracking.lines[N]` = shot N+1 sur disque (0-indexed vs 1-indexed). Voir [feedback_tracking_index_semantics.md](memory).

### 5.4 Règles absolues lineage

- **JAMAIS supprimer** un asset (versionner v1, v2, v3)
- **JAMAIS écraser** une voice ref validée
- **TOUJOURS** garder les chunks intermédiaires (`_chunk_*.wav`)
- **TOUJOURS** mettre à jour le manifest si on regen quelque chose
- `n_shots` manifest = glob(disk) — pas le compteur batch
- Manifest stale (script_chars ≠ manifest.full_text_chars) → regen TTS d'abord

---

## 6. GPU dispatch — règles dual-3090 (depuis 2026-05-07)

**2 GPUs disponibles** → coexistence Qwen3 + ComfyUI = OK (TTS auto-pinné GPU 1, ComfyUI GPU 0).
**1 GPU seulement** → ancienne règle d'exclusivité (kill ComfyUI avant TTS).

`scripts/batch/clone_icl_all.py` détecte automatiquement le nombre de GPUs et adapte. Voir `BILAN_DUAL_GPU.md` pour les seuils thermiques + stratégies de batch parallèle.

```bash
# Dual-GPU pattern (default depuis 2026-05-07)
bash launch_comfyui_dual.sh &              # 2 instances ports 8188 + 8189
source .venv_qwen_tts/bin/activate
# Qwen3 auto-pin GPU 1 via shared.gpu_config.cuda_visible_devices_for("tts")
python scripts/batch/clone_icl_all.py --episode v02_dopamine
# ComfyUI sur GPU 0 reste actif pendant le TTS — pas besoin de kill

# Single-GPU fallback (toujours dispo si 1 carte connectée)
pkill -f "comfyui/main.py"; sleep 2
source .venv_qwen_tts/bin/activate
python scripts/batch/clone_icl_all.py --episode ...
deactivate
nvidia-smi --query-gpu=memory.used --format=csv,noheader  # < 1 GB
bash launch_comfyui.sh &
```

Le script `clone_icl_all.py` détecte ComfyUI et refuse de démarrer si présent.

---

## 7. Points d'attention par étape — réflexes à acquérir

### 7.1 Avant TOUTE génération

- [ ] Lire la DA du projet (`projects/<P>/DIRECTION_ARTISTIQUE.md` si existe)
- [ ] Lire le `~/.claude/.../memory/MEMORY.md` (auto-loaded par Claude)
- [ ] Vérifier que le manifest correspond au script actuel (chars, n_shots)
- [ ] Dry-run quand possible : `--dry-run` ou logique manuelle
- [ ] Vérifier GPU libre

### 7.2 Klein 4B / Flux Dev — anti-hallucination

INTERDIT dans `klein_prompt` / `flux_prompt_E` :
- Texte / mots / labels (chiffres seuls 1, 2, 3 OK)
- Horloges (aiguilles hallucinées → sablier ou calendrier)
- Boutons, jauges, compteurs, thermomètres
- Verrous, cadenas
- Checklists numérotées (n_items faux + texte halluciné)
- Concepts abstraits ("alternance", "stuck") → physiquement décrits ou métaphores concrètes
- Cerveaux mécaniques (ON/OFF, levier)
- Line graphs, multi-panel (Klein hallucine systématiquement)

OK :
- Personnages avec émotions claires (posture, expression, geste)
- Objets quotidiens décrits précisément
- Métaphores physiques (escalier, balance, boule de neige)
- Comparaisons avant/après gauche/droite
- Max 2-3 éléments visuels

Source : [feedback_klein_failure_patterns_confirmed.md](memory).

### 7.3 Qwen3 TTS — tuning

9 leviers : ref_audio (qualité critique), ponctuation (acccents FR + `!` + `...` + `?!` = 2× plus efficace que bump temperature), temperature 0.85-1.05, repetition_penalty 1.05-1.10, max_tokens 2048, seed (par speaker), top-p 0.9, ICL mode (production), trim 0.4s post-chunk.

Pour scripts drama : ponctuation maxed-out >>> tweaks numériques. Voir [feedback_tts_punctuation_drama.md](memory).

### 7.4 LTX 2.3 — ce qu'il faut savoir

- Audio-conditioned : lit l'audio pour guider le mouvement labial
- Truncation variable 0.05-0.2s (rend moins long que padded audio)
- Pre-fade 0.2-0.4s avant silence terminal (anticipe scene-end → darken)
- Wraparound : derniers 0.05-0.1s retombent vers init image
- Sweet spot durée : 15-25s par seg, ≤45-50s en 1-pass
- 768×1024 fp8 sur RTX 3090 : ~15 min pour 21s, **>1h pour 45s** (non viable, voir audit Mounir B2)
- Toujours 30 fps fixe

### 7.5 Quand un MP4 final est "stale"

Le viewer détecte automatiquement (mtime du MP4 < mtime de audio/script/tracking/timings). Bouton "Final video" devient grisé "stale".

Action : ré-assembler. C'est cheap (~1 min/MP4).

---

## 8. Ce qui ne marche PAS — leçons documentées

| Tentative | Échec |
|---|---|
| Klein 4B avec text dans prompt | Toujours halluciné |
| Klein 4B avec horloge | Aiguilles foireuses |
| Qwen3 1-pass texte 1500+ chars | Hallucinations en queue |
| Qwen3 VoiceDesign sur 2 sessions | Voix DIFFÉRENTE entre runs (non-reproductible) |
| LTX 1-pass 45s à 768×1024 | >1h compute (timeout pratique) |
| LinkedIn cut-mode pad_end uniforme 0.3 | Flicker noir + relay-frame contaminée (résolu 06/05 via adaptive trim) |
| Whisper LCS matcher sur "pas envie ×4" | Shot collapsé à 5ms (résolu 01/05 via period-counting) |
| Anis cut 5 segs / Julie cut 4 segs | Validés en avril mais bugs latents — ABANDONNÉS |

---

## 9. Outillage qui aide

```bash
# Statut GPU + processes
nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader

# Probe d'un asset
ffprobe -v error -show_entries format=duration -of csv=p=0 path/to/file.mp4

# Brightness sample (pour debug LTX fade)
.venv/bin/python -c "
from PIL import Image; import numpy as np
img = np.array(Image.open('frame.png').convert('L'))
print(f'luma mean={img.mean():.1f}')
"

# Re-segment microlearning timings
python scripts/batch/generate_timings_all.py --episode v02_dopamine

# Audit lineage (CLI à coder, voir AUDIT_2026-05-06.md proposition #11)
# python -m shared.lineage_audit microlearning_youtube
```

---

## 10. Quand quelque chose foire

| Symptôme | Cause probable | Fix |
|---|---|---|
| Shot 1 microlearning à 0.005s | Whisper LCS — déjà fixé via period-counting | `python scripts/batch/generate_timings_all.py --episode <ep>` |
| LinkedIn cut a un flicker noir entre segs | Anciens MP4 pré-06/05 | Re-run `generate_linkedin_cut.py` avec le code actuel |
| LinkedIn cut a un parasite 0.2s en fin | Init image pas dans un silence — anchor-frame fix | Le code actuel fait ça automatiquement |
| Bouton "Final video" grisé "stale" | MP4 plus vieux que ses inputs | Ré-assembler |
| ComfyUI timeout après 30 min | Job LTX très long | timeout=3600 dans le client |
| Klein hallucine du texte | Prompt en a (même implicite) | Réécrire avec formes physiques |
| Qwen3 prononce "T-R-I" au lieu de "tri" | Texte contient "TRI" | Le normalizer doit transformer en "T.R.I." (déjà branché Step 2) |

---

## 11. Priorités de stabilisation (cf. AUDIT_2026-05-06.md)

L'audit du 06/05 identifie 10 améliorations engineering possibles, sans toucher à la DA :

1. `pyproject.toml` + `pip install -e .` (élimine 51 hacks sys.path)
2. Tests pivots (`audio_segmenter`, `ffmpeg_utils.find_anchor_audio_time`, `workflow_builder`)
3. Logging structuré (`shared/logging_config.py`)
4. Cleanup `scripts/batch/` (archiver consommés)
5. Custom exceptions (`shared/exceptions.py`)

Voir `AUDIT_2026-05-06.md` pour le plan détaillé.

---

## Annexe A — Fichiers à NE JAMAIS toucher

- `projects/microlearning_youtube/segments/voice_samples/ref_*.wav` + `.txt` (= 3 voix de prod LOCKED)
- `projects/linkedin_talking_selfie/segments/<speaker>/voice_reference.wav` (= LOCKED si user a validé)
- `workspace/.cache/comfyui/` (modèles, jamais dans git, jamais déplacer)
- `comfyui/` (fork tiers, ne pas modifier)
- Tout asset déjà validé `verdict_*: approved` dans `tracking.json`

## Annexe B — Sources d'autorité

| Question | Lire |
|---|---|
| Règles projet (paths, GPU, jamais delete) | `CLAUDE.md` |
| Architecture technique | `ARCHITECTURE.md` |
| DA microlearning | `projects/microlearning_youtube/DIRECTION_ARTISTIQUE.md` |
| Bible LinkedIn | `~/.claude/.../memory/project_linkedin_complete.md` |
| Audit engineering | `AUDIT_2026-05-06.md` |
| Lineage Mounir (history) | `projects/linkedin_talking_selfie/output/output_manifest.json` + `asset_registry.json` |
| Pourquoi tel ou tel choix | `~/.claude/.../memory/feedback_*.md` (~80 fichiers, indexés dans `MEMORY.md`) |

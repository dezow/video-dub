# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Multi-project content production pipeline. Four project types: episode-based dialogue videos (bebe_animaux, fraise_vs_avocat), LinkedIn talking selfies, and YouTube micro-learning. Unified viewer for all project types.

**Target hardware (since 2026-05-07):** **2× RTX 3090 24 GB** (dual-GPU default). CUDA 12.4, Ubuntu 22.04, 64 GB RAM.

- **GPU 0** (bottom card, PCIe 4.0 × 16, idle ~47 °C) = primary workhorse for ComfyUI / LTX / heavy image gen.
- **GPU 1** (top card, PCIe 4.0 × 4, idle ~60 °C — sandwich position runs ~13 °C hotter) = secondary for Qwen3 TTS, Whisper, parallel batch halves.
- Both power-capped at **240 W** (vs 350/370 W default, `nvidia-smi -pl 240` applied at boot via `~/Bureau/fix_dual_3090_setup.sh`) — never raise without sustained thermal test.
- **Use `shared/gpu_config.py` for dispatch** — `pick_gpu_for("comfyui"/"tts"/"whisper")` handles defaults + busy/hot fallback. Override via `GPU_PREFER_FOR_<JOB>` env.
- **Dual launchers** :
  - `bash launch_comfyui_dual.sh` : ComfyUI ×2 (port 8188 GPU 0, port 8189 GPU 1).
  - `bash launch_ollama_dual.sh` : Ollama ×2 (port 11434 GPU 0 = system service, port 11435 GPU 1 = adam user). Handles full-GPU offload warmup (`num_gpu=49`) automatically.
- **Coexistence Qwen3 + ComfyUI** : with 2 GPUs the "kill ComfyUI before TTS" rule is relaxed — Qwen3 auto-pins to GPU 1 via `cuda_visible_devices_for("tts")`. Single-GPU setups keep the old exclusion.
- **Thermal floor** (defaults in `shared/gpu_config.py`, configurable via env) :
  - `GPU_TEMP_THROTTLE=82 °C` (workers pause)
  - `GPU_TEMP_COOLDOWN=78 °C` (resume target)
  - `GPU_TEMP_ABORT=83 °C` (hard limit per user spec — kill job)
  - Rebalanced 2026-05-13 — old 75/70/83 was too strict, oscillating dropped sustained throughput by 3×. 82/78/83 leaves 1°C headroom to abort under sustained 240W. See `memory/tech_ollama_dual.md`.
- **Ollama dual** : per-request `options.num_gpu=49` is REQUIRED on Gemma3:12b — without it, GPU 1 (PCIe x4) auto-offloads 1 layer to CPU → 10× slowdown. The `04_vision_caption.py` script enforces this since 2026-05-13.
- See `BILAN_DUAL_GPU.md` for the full assessment + per-project gain estimates.

## Key Architecture Principles

1. **AssetDiscovery** (`shared/asset_discovery.py`) — ALWAYS use this for finding assets. Never hardcode file paths or glob patterns in viewer/generator code.
2. **Script normalization** (`shared/script_schema.py`) — All 4 script formats (scenes, shots, segments, lines) are normalized to `Shot` dataclass. Use `normalize_script()`.
3. **Unified viewer** (`storyboard_viewer.py`) — ONE `generate_page_html()` function handles ALL project types. Never add project-type-specific generators.
4. **Lineage tracking** — Every validated asset MUST have its generation parameters documented (seed, prompt, model, CLI command). See `DIRECTION_ARTISTIQUE.md` in each project.
5. **Voice refs are LOCKED** — Validated voice references must NEVER be overwritten. Version instead.

## Project Structure

```
├── orchestrator.py              # Main dubbing pipeline
├── storyboard_viewer.py         # Unified web viewer
├── 00_downloader/               # TikTok/YouTube batch downloader
├── 01_separator/ → 06_renderer/ # Core dubbing bricks (standalone)
├── 04_tts/                      # TTS engines (VoiceDesign, Clone, CustomVoice)
├── 07_videowizard/              # Remotion video templates
├── 08_avatar/                   # MuseTalk face lip-sync
├── 09_echomimic/                # EchoMimic V2 semi-body avatar (draft)
├── shared/                      # 23 shared modules (see below)
├── scripts/generators/          # Content generation scripts
├── scripts/batch/               # Batch/overnight processing
├── projects/                    # All project data + configs + scripts + segments
├── comfyui/                     # ComfyUI installation
└── workspace/.cache/            # Model cache (checkpoints, loras, vae)
```

### Shared Modules (`shared/*.py`) — 34 modules

| Module | Purpose |
|--------|---------|
| `asset_discovery` | Asset finding (images, audio, video) — ALWAYS use this |
| `asset_registry` | Complete asset tracking registry |
| `audio_segmenter` | Segment narration audio into per-shot clips (Whisper) |
| `audio_utils` | RMS-based adaptive trim (replaces blind 0.4s trim) |
| `blur_detect` | Automatic blur zone detection in vertical video |
| `comfyui_client` | Unified ComfyUI API client |
| `comfyui_pool` | Round-robin dispatch across multiple ComfyUI instances (dual-GPU) |
| `config` | Central configuration, env var overrides, cache paths |
| `exceptions` | Project-wide exception hierarchy (VideoDubError, GPUSelectionError, etc.) |
| `ffmpeg_utils` | extract_last_frame, concat_segments, etc. |
| `frame_extractor` | Frame extraction (time/dialogue modes) |
| `gpu_config` | Dual-GPU dispatch — ALWAYS use `pick_gpu_for(job)` / `device_for(job)` |
| `gpu_thermal_log` | Continuous nvidia-smi logger with throttle/abort thresholds |
| `guidelines` | Production rules with validators (raises on violation) |
| `intro_outro` | Intro/outro generation for episodes |
| `lineage_audit` | Asset lineage validator (manifest matches script) |
| `list_card_intro_detect` | Strict text-match detector for "Technique numéro N" intros |
| `list_card_renderer` | Section-transition list card MP4 (Petit Malin orange + Poppins) |
| `logging_config` | Project-wide logging setup |
| `models` | Lightweight dataclasses for inter-brick exchange |
| `music_mixer` | Music selection and mixing |
| `naming` | Single source of truth for asset file naming |
| `post_effects` | Transitions, zoom, color grading |
| `project_state` | Global project state aggregation |
| `scene_renderer` | Per-shot scene MP4 (image + sub-titre + transition + highlight orange) |
| `scene_timing` | Validated source-of-truth timing plan (Phase + progress per layer) |
| `script_schema` | Script normalization (4 formats → Shot dataclass) |
| `sfx_mixer` | Sound effect placement and mixing |
| `take_scorer` | Automatic quality scoring for video take variants |
| `text_splitter` | Text → timed segments for cut video generation |
| `tracking` | Generation tracking / lineage metadata |
| `tts_text_normalizer` | FR letter-by-letter acronym injection ("T.R.I.") |
| `vision_describer` | Ollama vision for frame descriptions |
| `workflow_builder` | LTX + Flux2 workflow builders |

## Running

```bash
# Viewer (all projects)
python storyboard_viewer.py --port 8765

# ComfyUI
bash launch_comfyui.sh

# Dubbing pipeline
python orchestrator.py --input video.mp4 --voice ref.wav --src-lang fr --tgt-lang en

# Microlearning audio (Clone ICL — KILL ComfyUI first)
python scripts/batch/clone_icl_all.py --episode v03_anxiete

# Microlearning assembly
python scripts/generators/assemble_microlearning.py --project microlearning_youtube --episode v03_anxiete --voice deep600

# Generators
python scripts/generators/generate_project.py --project bebe_animaux
python scripts/generators/generate_linkedin.py --project julien_song
```

## Virtual Environments

| Venv | Purpose | Key constraint |
|------|---------|----------------|
| `.venv/` | Main (viewer, generators, bricks) | Default |
| `.venv_comfyui/` | ComfyUI server | Separate torch build |
| `.venv_qwen_tts/` | Qwen3 TTS | STRICT transformers==4.57.3 |
| `.venv_avatar/` | MuseTalk lip-sync | Separate deps |

**Critical:** Never mix venvs. TTS scripts MUST run under `.venv_qwen_tts/`. ComfyUI MUST run under `.venv_comfyui/`.

**Critical:** ALL file writes MUST go to `/media/adam/ssd1to/` (the project SSD). NEVER write to the OS disk (`/tmp`, `/home`, or anywhere outside the SSD). Temp files, logs, test outputs — everything stays on `ssd1to`.

## ⚠️ RÈGLE ABSOLUE — CHANNEL Z = DA Z (2026-05-29)

**Le channel `Z` (suffix `_flux_Z` dans les filenames) est la sortie
CANONIQUE recipe-driven Petit Malin. Il prime sur tous les autres
channels (A-F legacy). C'est notre "DA ultime / DA Z" — produite par
la recette parfaite et Claude inline comme LLM.**

- **Naming** : `shot_NN_flux_Z.png` (channel Z) — pas `_v3` suffix
- **Modèle** : Klein 4B FP8 (production speed, 4 steps, ~6s/img)
- **Recette** : `shared/klein_prompt_recipe.py` (3 modes + orange #FF6A00)
- **LLM author** : Claude inline en conversation (PAS Ollama, PAS Gemma)
- **Apply pipeline** : `scripts/apply_klein_recipe.py --channel Z --gen`
- **Priorité viewer** : `channel_order = "ZFEDCBA"` — Z surface en premier
- **Lineage** : `_channel_Z_manifest.json` + `klein_prompt_kwargs` (JSON
  Claude) + `klein_prompt_version` + backup `klein_prompt_v2_template_only`

User vocabulary :
- **Klein** = `flux-2-klein-base-4b-fp8.safetensors` (petit, 4 steps)
- **Flux Dev** = `flux2_dev_fp8mixed.safetensors` (gros, 18 steps)
- Même famille Flux 2, deux tailles. Channel Z utilise **Klein**.

Cf RECIPE_KLEIN.md + feedback_klein_recipe_canon.md.

## ⚠️ RÈGLE ABSOLUE — KLEIN PROMPT RECIPE v3 (2026-05-29)

**Tout prompt Klein 4B / Flux 2 doodle pour la DA Petit Malin DOIT être
construit via la recette canon dans `shared/klein_prompt_recipe.py` —
3 modes (A/B/C) avec Mode B en DEFAULT (~55%) + MAX 2 objets + couleurs
naturelles autorisées (orange `#FF6A00` reste signature dominante ~60-70%
mais bleu eau / jaune lumière / vert nature sont permis quand pertinents).
JAMAIS de prompt ad-hoc hardcodé dans un script one-off.**

> *"Je veux plus de mode B. Soit un personnage est clairement nécessaire
> pour afficher une émotion, ou lorsqu'on s'addresse 'tu...' et que c'est
> PERTINENT. Sinon, mode B. ENVIRON 30% A / 55% B / 15% C. Avoir
> UNIQUEMENT orange n'est pas ce que je veux — laisser les autres couleurs
> lorsqu'elles sont pertinentes (eau bleue, lumière jaune…)." — user
> 2026-05-29.*

Doc complète : `projects/microlearning_youtube/RECIPE_KLEIN.md`.

**Les 3 modes (ordre de priorité)** :
- **Mode B — ICON** (~55%, DEFAULT) : symbole / objet / scène autonome.
  Numbered intros ("Signe numéro N"). Concepts qui SONT des objets
  (iceberg, labyrinthe, clé, balance, soleil…). `noun_phrase` 5-15 mots ;
  `orange_accent` par défaut OU `color_accent="with cool blue glow"` OU
  `None` pour laisser Klein peindre au naturel. Ref : v09 shots 34
  (iceberg bleu) + 111 (éponge bleue).
- **Mode A — HERO** (~30%) : UNIQUEMENT quand un personnage + émotion
  sont vraiment nécessaires OU "tu..." avec réaction physique pertinente.
  Personnage + action + émotion + élément orange tissé (glow / halo /
  crown / shield / aura / sparks / spotlight / sunrise). Alternative :
  `color_element="Yellow sunrise glowing behind them"`. Ref : 8 PNGs
  `output/v04_confiance/thumb_right_proposals/klein/*.png`.
- **Mode C — METAPHOR** (~15%, rare) : ni personne ni icône simple ne
  fit → métaphore concrète élaborée (théière qui déborde, labyrinthe).
  Orange accent optionnel ou `None`.

**MAX 2 objets / image — préférer 1.** Klein hallucine à partir de 3.
Le validateur compte les connecteurs `with` / `and` / `alongside` /
`plus` / `around` (les prépositions positionnelles `in front of` /
`beside` / `behind` / `next to` ne comptent PAS — elles décrivent la
position d'1 objet, pas l'introduction d'un nouvel objet). Plafond 2.

**🌐 VUE GLOBALE — MAX 2 occurrences même objet/concept dans l'épisode
(2026-05-30).** Tout author de concepts Klein DOIT garder une vue globale
de l'épisode (110-140 shots) et éviter qu'un même objet/concept apparaisse
plus de 2 fois (1 répétition OK, mais varier). Cas typique : si tu utilises
"brain silhouette with X" sur 4 shots, le viewer voit la même icône 4 fois →
échec narratif. Varier vers "lightbulb / maze / scroll / target" pour les
shots équivalents. *"On ne veut pas générer 4 fois le même objet / concept,
il faut éviter répétitions/overlap" — user 2026-05-29.* Enforcement :
`petitmalin_auto/pipeline/image_concepts.py::_build_instruction` mentionne
la règle ; manuel pour l'author Claude inline pendant le batch.

**🚫 CTA NEUTRE — pas de promesse de prochaine vidéo avec titre (2026-05-30).**
Le dernier shot CTA d'un épisode NE DOIT PAS contenir "Prochaine vidéo : <titre>".
On ne souhaite pas être contraint à un sujet précis. CTA acceptable : "Abonne-toi
pour ne rien rater", "À mardi prochain", "Dis-moi en commentaire X". *"Cela peut
nous porter préjudice, on ne souhaite pas être forcés" — user 2026-05-29.*
Enforcement : `petitmalin_auto/pipeline/script_writer.py::_SYSTEM` contient
l'interdiction ; v09 shot 116 retiré rétroactivement 2026-05-30.

**🎬 PADDING WHITE-SILENCE INTRO+OUTRO — canon final.mp4 (2026-05-30).**
Toute vidéo Petit Malin finale (production + auto) DOIT être encapsulée
par 1.0s de blanc pur + silence en intro ET 1.0s en outro. Donne au viewer
une respiration avant le contenu + une queue propre avant la transition
YouTube autoplay/recommended. Helper canonique : `shared/video_padding.py
::apply_padding(body, output, pad_start_s=1.0, pad_end_s=1.0, resolution,
fps, tmp_dir)`. Appliqué par défaut dans `scripts/generators/assemble_
microlearning.py` (CLI `--pad-start 1.0 --pad-end 1.0`, défaut ON) +
`petitmalin_auto/pipeline/assembler.py`. Pour désactiver en debug
uniquement : `--pad-start 0 --pad-end 0`. JAMAIS désactivé en publication.

**SCAFFOLD_SUFFIX (LOCKED)** : "Minimalist clean doodle style, thick
outlines, no text, **no arrow, no clock**." Klein hallucine flèches +
horloges → suffix négatif les exclut.

**LLM = Claude inline** (dans la conversation). Directive durable :
"N'utilise pas ollama et gemma — c'est toi qui remplace les LLMs
locaux, dernière fois que je te le dis !" L'agent `agents/
klein_prompt_writer.py` (Ollama) est DEPRECATED ; system prompt v3
canonique = `agents/klein_prompt_writer_system_v3.md` (à lire pour
rédiger).

**Channel Z = canon recipe-driven** (Klein 4B FP8, seed=900, steps=4,
cfg=1.0, 1024×576). `shot_NN_flux_Z.png` auto-versionné `_v2/_v3` si
canonical existe (préservation). Cascade viewer = `ZFEDCBA`.

**Workflow batch** :
1. Claude rédige JSON `{shot_id: {mode, kwargs, rationale}}` inline.
2. `python scripts/apply_klein_recipe.py --episode <ep> --concepts <json>
   --channel Z --gen` → écrit klein_prompt + klein_prompt_kwargs +
   klein_prompt_version + gen PNGs.
3. `python scripts/build_v09_selection_page.py --episode <ep> --recipe-only
   --auto-refresh --watch-pid <gen_pid> --out ...html` → page review
   multi-version / multi-channel avec badges mode couleur (A orange /
   B bleu / C vert).
4. User reviewe dans viewer → ajustements ciblés.

**Validation gates obligatoires avant scaling 100+ images** :
1. Step C — `python -m shared.klein_prompt_recipe` (selftest) puis
   `python scripts/generate_petitmalin_doodles.py --demo` → reproduit
   les 8 canon Mode A + 2 canon Mode B. User valide visuellement.
2. Step A — sample 10-15 shots variés via Claude inline → user valide.
3. Step B — full bulk (opt-in après Step A pass).

**Dual model profile** :
- `MODEL_PARAMS_PRODUCTION` (Klein 4B FP8, default — bulk channel Z).
- `MODEL_PARAMS_HERO` (Flux 2 Dev FP8, opt-in — thumbnails statiques
  hero seulement, jamais bulk).

**Anti-patterns** (le validateur raise) : "stick figure", "person
scratching", "brain illustration", "thought" seul, aiguilles d'horloge,
texte dans l'image, hex ≠ #FF6A00, "realistic" / "8K photoreal", > 2
connecteurs d'objets.

**petitmalin_auto** (`/media/adam/ssd1to/petitmalin_auto/`) hérite
de la recipe via le shim `pipeline/klein_prompt_builder.py` qui appelle
`shared.klein_prompt_recipe.build_from_concept()` à partir des
`klein_mode` + `klein_kwargs` écrits par `image_concepts.py` (système
prompt v3). Voir `petitmalin_auto/PLAYBOOK.md`.

Cf `feedback_klein_recipe_canon.md` (memory) pour l'historique.

## ⚠️ RÈGLE ABSOLUE — TOPIC UNIQUENESS auto (2026-05-29)

**Toute nouvelle vidéo Petit Malin (production ou auto) DOIT être brain-
stormée en consultant le catalogue des épisodes existants (techniques,
sujets, sources citées) — pour éviter de reproduire les MÊMES techniques /
le même angle. La pipeline `petitmalin_auto` enforce ce gate dans
`pipeline/topic_proposer.py` avant tout shortlist.**

> *"Ce qui est scandaleux pour v09, c'est le speech : overlap énorme avec
> les vidéos précédentes, les techniques conseillées… cela devrait être
> impossible dans auto car il devrait y avoir une phase de consultation
> approfondie des sujets, sources et techniques évoqués lors du brain-
> storm." — user 2026-05-29.*

Protocole :

1. **`petitmalin_auto/pipeline/utils/prior_episodes_catalog.py`** scanne
   2 roots : `microlearning_youtube/scripts/script_v*.json` (production)
   + `petitmalin_auto/projects/v*/script.json` (auto). Par épisode :
   `title`, `techniques` (via `shared.list_card_intro_detect`),
   `keywords` (top-30 distinctifs), `sources_cited` (regex sur "les psys
   appellent ça", "Steve Jobs", noms propres, autorités neuro). Cache
   horaire dans `workspace/.cache/prior_episodes_catalog.json`.

2. **`topic_proposer.propose()`** injecte le catalogue dans le prompt
   LLM (techniques + sources déjà couvertes — NE PAS reprendre).
   Le LLM doit brainstormer 5 sous-sujets NON-couverts avant de choisir.

3. **`topic_proposer.filter_redundant()`** applique 3 seuils sur chaque
   proposition (helper `overlap_score()`) :
   - `keyword_overlap_pct ≥ 60%` → redundant
   - `≥ 2 techniques` qui matchent une technique déjà conseillée → redundant
   - `title_word_overlap_pct ≥ 60%` → redundant

4. **`auto_pick()`** raise `ValueError` si TOUS les proposals sont
   rejetés → le caller relance la brainstorm avec un seed plus
   contraint (niche spécifique).

5. **v09_intelligence (incident origin)** reste publié tel quel (test
   final). Le gate s'applique aux PROCHAINS épisodes auto.

Cf `petitmalin_auto/PLAYBOOK.md` §1 phase 0a + §6 quality_gate, et
`SCRIPT_RECIPE.md` § Topic uniqueness.

## ⚠️ RÈGLE ABSOLUE — SCENE DURATION ANCHOR (2026-05-28)

**Pour calculer la durée d'une scene à partir de `voice_timings`, utiliser
`shots[N+1].start - shots[N].start` (delta entre starts) — JAMAIS
`shots[N].end - shots[N].start`. Pour le dernier shot, fallback sur
`end - start`.**

> *"V04 a toujours un drift entre audio et shots. A partir de 1min c'est
> vraiment visible. A partir de 2min, il a y carrément 1 shot de retard
> par rapport à l'audio." — user 2026-05-28.*

Incident origin : v04 → `_shot_duration_s` faisait `max(0.1, end-start)`.
Mais `voice_timings` overlapse chaque shot de 50 ms avec le suivant. Donc
chaque `(end-start)` est 50 ms trop long. Après 115 shots → +5.7 s cumulés
→ image visible "1 shot de retard à 2 min".

**Sanity check post-render** : `sum(scene_durs[0..N-1]) ≈
voice_timings.shots[N].start` à ±50 ms près sur TOUT le run. Sinon
re-rendre les scenes avec l'anchor correct.

Fix : `scripts/generators/generate_scenes.py::_shot_duration_s` lit le
`shots[i+1]["start"]` pour le delta. Test : drift v04 est passé de +0.082 s
à shot 105 à -0.114 s max, total final -10 ms.

Cf `feedback_drift_next_start_anchor.md` (memory).

## ⚠️ RÈGLE ABSOLUE — VOICE TIMINGS PATH (2026-05-28)

**Tous les writers / readers de timings DOIVENT utiliser
`voice_timings_<voice>.json` (voice-scoped). JAMAIS le path générique
`voice_timings.json`.**

> *Incident origin v05 2026-05-28 : `shared/audio_segmenter.py::
> segment_narration` écrivait `voice_timings.json` (generic). Re-segmenté
> v05 youtube500, fichier canon `voice_timings_youtube500.json` est resté
> daté du 1er mai → assembler aurait lu des timings désync.*

`shared/audio_segmenter.py` écrit maintenant 2 fichiers :
- `voice_timings_<voice>.json` (canon — assembler lit celui-ci)
- `voice_timings.json` (legacy mirror — pour callers anciens, à
  déprécier)

Tous les readers downstream (assembler, scene_renderer, audio_validator)
DOIVENT lire le voice-scoped. Cf `feedback_voice_timings_path.md` (memory).

## ⚠️ RÈGLE ABSOLUE — SCRIPT↔AUDIO DRIFT (2026-05-22)

**Toute édition du `script_<ep>.json` (ajout, suppression, retouche texte d'un
shot) DOIT marquer `voice_timings_<voice>.json` + `full_voice_<voice>.wav`
comme stale. L'assembler DOIT refuser de muxer un audio désaligné du script.**

> *"Speech parasite 'tu dors mais tu récupères pas' au moment de Technique 4
> → desync de toute la suite. J'ai failli publier l'erreur." — user
> 2026-05-22 (v06_sommeil shot 102).*

Incident origin : shot 102 archivé de `script_v06_sommeil.json` après TTS.
`full_voice_youtube500.wav` contenait toujours la ligne. Assembler skip la
vidéo (NO IMAGE FOUND) mais mux l'audio brut → 2.34 s de desync à partir
de Technique 4.

Protocole NON-NÉGOCIABLE :

1. **`shared/audio_validator.py`** : `audit_script_audio_drift(project,
   episode, voice)` compare ids+text de `script.shots[]` vs
   `voice_timings.shots[]`. Sévérité :
   - `error` : id manquant d'un côté → assembler raise via `assert_no_drift()`.
   - `warning` : `text_mismatch` (ratio < 0.85) → assembler continue, audit
     persisté dans `_audio_drift_audit.json`.

2. **`scripts/generators/assemble_microlearning.py`** appelle
   `assert_no_drift(project, episode, voice)` AVANT de charger les
   timings. Flag `--skip-drift-check` existe pour forensique uniquement,
   JAMAIS pour publication.

3. **Concurrent assembly = LOCKÉ** : `_assembly_lock(project, episode)`
   pose `workspace/.locks/assemble_<project>_<episode>.lock` non-bloquant.
   Évite la corruption de `_assembly_tmp/seg_NNN.mp4` par 2 runs parallèles
   (incident v06 : MP4 158 s + 342 s tronqués).

4. **Speed-up natif** : `assemble_microlearning.py --speed 1.10` applique
   `atempo+setpts` en deuxième pass + écrit `speed_factor` dans
   `output_manifest.episodes.<ep>`. Plus de scripts ad-hoc dans
   `workspace/v0X_assemble_with_speedup.sh`.

5. **Chapter generation** : `python -m shared.youtube_chapters --episode
   <ep> --voice <v> --speed <s> --write` ré-écrit le bloc `⏱ Chapitres`
   entre les sentinels `<!-- AUTO-CHAPTERS:BEGIN/END -->` dans
   `UPLOAD_<ep>.md`. Détecte automatiquement les "Technique numéro N"
   list-card intros + section changes.

6. **Pré-publish gate** : `POST /api/finalize_episode` exécute drift +
   staleness + mp4 sanity + UPLOAD pack et flag
   `output_manifest.episodes.<ep>.ready_to_upload`.

7. **Fix-it pattern post-incident** : si shot retiré post-TTS, soit (a)
   regen complet du TTS, soit (b) splice audio via le pattern dans
   `segments/<ep>/_archive_shot_102_removed_20260522/` (atrim+concat
   ffmpeg + rewrite voice_timings start/end).

8. **Chunk-session lineage (extension 2026-05-29)** — `voice_manifest_
   <voice>.json` DOIT capturer (`shared/audio_lineage.py`) :
   `manifest_schema_version: 2`, `ref_audio_sha256` + `ref_audio_size` +
   `ref_audio_mtime`, `session_id` (UUID4 unique par batch TTS),
   `tts_code_sha256`, et un tableau `chunks_lineage` avec par chunk :
   `session_id` + `ref_audio_sha256` + `tts_code_sha256` + `text_sha256`.
   L'assembler appelle `shared.audio_lineage.assert_chunks_consistent()`
   AVANT mux (intégré dans `scripts/generators/assemble_microlearning.py`).
   Mixer des chunks de sessions différentes produit des artefacts audibles
   aux frontières — incident v05 2026-05-29 : `full_voice_youtube500.wav`
   stitché des chunks 1/2/3/5/7 du run 19:26 (post-phonetic-fix) + chunks
   4/6/8 du run 12:14 (pre-fix), user a entendu les clicks dans le
   final.mp4 publié-ready. Manifests legacy (pré-2026-05-29) sont surfacés
   en `status=legacy` (warn, not block) ; migration lazy possible via
   `migrate_manifest_inplace()`. `petitmalin_auto/pipeline/tts_qwen.py` +
   `assembler.py` consomment le même module via sys.path shim.

## ⚠️ RÈGLE ABSOLUE — SCENE STALENESS DETECTION (2026-05-22)

**Tout changement de sélection dans `/studio` (qui modifie `tracking.json`)
DOIT être détecté comme rendant les scene MP4 stale. La pipeline ne peut
pas silencieusement servir une vieille scene MP4 avec l'ancienne image
quand le user a sélectionné autre chose.**

> *"La vidéo final output n'est pas composée des images que j'ai sélectionné
> dans le nouveau viewer — trouver pourquoi, fix en profondeur" — user
> 2026-05-22.*

Incident origin : v06 — tracking.json mtime 22/05 18:19 (sélections récentes),
mais scene MP4 datés 18/05 (4 jours plus tôt). Le code `_pick_image`
lisait bien `tracking.json` à scene-render-time, mais une fois les MP4
écrits ils sont servis tels quels sans validation.

Protocole NON-NÉGOCIABLE :

1. **`render_scene()` (shared/scene_renderer.py)** : embed
   `render_signature.tracking_mtime` + `image_path` + `image_mtime` dans
   chaque scene manifest JSON au moment du write.

2. **`shared/scene_staleness.py`** : `find_stale_scenes(project, episode)`
   compare `render_signature.tracking_mtime` vs current `tracking.json`
   mtime. Renvoie la liste des shots stale.

3. **Viewer storyboard** : à chaque load de `/storyboard?project=...
   &script=<ep>`, appeler `find_stale_scenes()` et décorer les shots stale
   d'un badge "⚠ tracking changed since render" + lien CTA "re-render".

4. **Generators** : `generate_scenes.py` peut optionnellement faire un
   pré-check staleness et ne re-render que les shots affectés (mode
   `--only-stale`).

5. **CLI debug** : `python -m shared.scene_staleness <project> <episode>
   [voice]` liste les scenes stale (exit 1 si stale > 0).

6. **Extension 2026-05-29 — voice_timings drift** : `find_stale_scenes()`
   détecte AUSSI les changements de `voice_timings_<voice>.json` (pas
   uniquement `tracking.json`). `scene_renderer.render_scene()` embed
   `render_signature.voice_timings_mtime` à chaque write. Quand le TTS
   est re-segmenté (ex : post-régen Qwen3), les voice_timings changent
   → les scenes deviennent stale même si tracking n'a pas bougé.
   Incident origin v05_procrastination 2026-05-29 : shot 76 "Ou un appel
   FaceTime silencieux" en avance de +0.25 s, drift cumulé +3.17 s à
   3:08 dans final.mp4 ; les scenes (mtime 18:23) n'avaient pas été
   ré-rendues après le re-segment du TTS (20:35). Le re-assemble a
   donc remuxé l'audio frais sur des scenes anciennes. `SceneSpec.voice`
   ajouté pour propager cette info.

Cf `gen_rules.md §scene-staleness` (memory) pour l'historique.

## ⚠️ RÈGLE ABSOLUE — IMAGE BG NORMALIZE (2026-05-22)

**Toute image GenAI (Klein 4B, Flux 2, …) utilisée dans un composite à côté
d'un panneau pur blanc DOIT passer par `normalize_to_pure_white()` AVANT
le paste. Sinon, le fond crème/gris (R,G,B ≈ 240-254) crée un seam visible
contre le pur 255,255,255.**

> *"Le fond des images GenAI est plus foncé que le fond blanc — on a déjà
> un traitement pour ça, que tu n'as pas utilisé" — user 2026-05-22.*

Incident origin : v06 thumbnails composés en utilisant Klein production
existants (`shot_02_flux_F.png`, `shot_94_flux_F.png`) sans appliquer la
normalisation. Le helper existait depuis des mois (dupliqué 5 fois dans le
codebase) mais n'était appliqué que sur les NEW gens, pas sur les anciens
PNG réutilisés en thumbnail.

Protocole NON-NÉGOCIABLE :

1. **Helper canonique** : `shared/image_bg_normalize.py`. Deux APIs :
   - `normalize_to_pure_white(path, threshold=235)` — in-place sur PNG (use
     dans les générateurs au moment du save).
   - `normalize_image(pil_image, threshold=235)` → returns NEW PIL Image
     (use dans les compositors juste avant le paste).
2. **HARDCODING INTERDIT** : ne pas réimplémenter `normalize_to_pure_white`
   dans tes scripts. Toujours importer depuis `shared.image_bg_normalize`.
3. **Composite pipelines** (`generate_youtube_thumbnails.py`, custom
   thumbnail scripts, list-card compositors, n'importe quel
   `paste(GenAI_img, ...)` à côté d'un fond blanc) DOIVENT normalize le
   bras droit avant `paste()`.
4. **Validation possible** : `assert_pure_white_bg(img)` raise si les 4
   coins ne sont pas à ≥95% pure white. À utiliser comme guard de
   composite-result.
5. **Generators d'images** (klein_images, fresh Klein/Flux gen) doivent
   appeler `normalize_to_pure_white(out_path)` immédiatement après le save
   ComfyUI — pour que tous les consumers downstream reçoivent un asset
   déjà propre.

Cf `gen_rules.md §image-bg-normalize` (memory) pour l'historique.

## ⚠️ RÈGLE ABSOLUE — DA COLOR CANON (2026-05-22)

**La couleur DA Petit Malin est `#FF6A00` (orange brûlé) UNIQUEMENT. JAMAIS
`#FF3B00` ni aucune autre. PLAYBOOK §DA : "JAMAIS #FF3B00 / red".**

> *"La couleur utilisée n'est pas celle de la DA — ça aussi je l'ai dit
> de nombreuses fois" — user 2026-05-22.*

Incident origin : v06 thumbnails négatifs produits avec `#FF3B00` (variante
"alert" inventée). Violation directe du PLAYBOOK + frustration cumulée du
user. Aucun "alert variant" autorisé — le ton négatif est porté par le
TEXTE, pas par la couleur.

Protocole NON-NÉGOCIABLE :

1. **Source unique** : `shared/da_canon.py::da_accent_hex()`. Lit
   `projects/microlearning_youtube/calibration.json` (canon production)
   + `petitmalin_auto/tools/da.json` (canon auto). Cross-check les deux
   matchent → raise `DAColorMismatchError` si divergence.

2. **HARDCODING INTERDIT** : aucun `"#FF6A00"`, `(255, 106, 0)`, ou
   variant orange dans un script Python. Toujours :
   ```python
   from shared.da_canon import da_accent_hex, da_accent_rgb
   ORANGE = da_accent_hex()       # "#FF6A00"
   ORANGE_RGB = da_accent_rgb()   # (255, 106, 0)
   ```

3. **Pour des variantes (hover, dark mode)** : utiliser
   `da_accent_hex_modulated(brightness=0.85)` — ne JAMAIS changer la teinte,
   seulement la luminosité.

4. **Validation possible** : `assert_color_is_da(hex_color)` raise si la
   couleur fournie n'est pas le canon. À utiliser dans les setters des
   paramètres qui acceptent une couleur (calibration tab, viewer accent
   override, etc.).

5. **CSS frontend reste exceptionnellement hardcoded** (`viewer/ui/css.py`,
   `viewer/pages/*.py`) car CSS lui-même n'a pas accès à Python. Mais
   un test devrait vérifier que ces CSS hex matchent `da_accent_hex()` au
   démarrage du viewer (TODO ticket).

Cf `gen_rules.md §DA color canon` (memory) pour l'historique.

## ⚠️ RÈGLE ABSOLUE — VIEWER FIRST (2026-05-22)

**Le user reviewe TOUT dans le viewer (`storyboard_viewer.py`), pas sur le filesystem.**

> *"Je ne vois pas tes modifications dans le viewer" — répété des centaines de fois.*

Toute production de fichier visible par l'user (thumbnails, scenes, klein PNG,
list-cards, composites…) suit ce protocole **NON-NÉGOCIABLE** :

1. **Écrire dans un emplacement servi par le viewer** — JAMAIS dans
   `workspace/` ou `/tmp/` comme état final. Si workspace est utilisé comme
   staging temporaire, le résultat **DOIT** ensuite être copié vers le path
   canon que le viewer scanne.

2. **Respecter le naming canon attendu par la route du viewer** — la regex
   de scan refuse les fichiers hors-format. Ex :
   - Thumbnails : `youtube_preview/variants/<variant>/assets/thumbnails/<ep_full>_<candidate>.png`
     où `<ep_full>` = `v\d+_[a-z]+` (ex: `v06_sommeil`, pas `v06`). Voir
     `viewer/pages/thumbnails_compare.py::_list_all_thumbnails_per_episode`.
   - Klein per-shot : `segments/<episode>/shot_{NN}_flux_{CH}.png`
     ou `shot_{NN}_flux_{CH}_v{N}.png` (versionning).
   - Scenes : `segments/<episode>/scenes/shot_{NN}_<transition>.mp4`.

3. **VÉRIFIER soi-même que le viewer surface le fichier** — avant de dire
   "c'est prêt" :

   ```bash
   curl -s "http://localhost:8765/<route>?project=...&episode=..." > /tmp/check.html
   for f in <expected_filenames>; do
       grep -q "$f" /tmp/check.html && echo "✓ $f" || echo "✗ $f MISSING"
   done
   ```

   Si ✗ → la production n'est PAS finie. Renommer/déplacer/patcher la route
   jusqu'à ce que ✓.

4. **Si une route attendue n'existe pas** (ex: page que l'user pointe →
   404), c'est un bug pipeline à fixer côté code du viewer, pas un workaround
   "voici les chemins fichier, ouvre-les". L'user ne lira jamais un chemin
   absolu.

5. **Tout script de génération asset DOIT terminer par un health-check
   automatique** qui curl-grep les URLs de viewer correspondantes. Si ko, le
   script doit retourner exit=1 avec message d'erreur clair sur ce qui manque.

Cf `gen_rules.md §viewer-always-up` (memory) pour l'historique des incidents.

## Script Formats (4 types, all JSON)

```python
from shared.script_schema import normalize_script
shots = normalize_script(script_dict)  # → list[Shot] regardless of format
```

| Format | Key | Projects | Example |
|--------|-----|----------|---------|
| `scenes[].lines[]` | Episode dialogue | bebe_animaux, fraise_vs_avocat | scenes with image_prompt + lines with speaker+text |
| `shots[]` | Micro-learning | microlearning_youtube | flat shots with section, image_prompt, duration_est |
| `segments[]` | LinkedIn | linkedin_talking_selfie | text blocks with emotion |
| `lines[]` | Legacy flat | — | simple speaker+text list |

## Asset Discovery

```python
from shared.asset_discovery import AssetDiscovery
disco = AssetDiscovery("bebe_animaux", "s01e01")
shots = disco.get_shots()           # Normalized Shot list
images = disco.get_images(1)        # {A: [...], B: [...], ...}
videos = disco.get_videos(1)        # {A: [...]}
voices = disco.get_voices()         # Available voice options
voice_refs = disco.get_voice_refs() # Character voice references
```

## Naming Conventions

| Project type | Images | Audio | Video |
|-------------|--------|-------|-------|
| Episode | `scene_{NN}_v{N}.png` | `{NNN}_{speaker}.wav` | `{NNN}_{speaker}_ltx_v{N}.mp4` |
| Microlearning | `shot_{NN}_flux_{CH}_s{seed}.png` (CH=A-F) | `full_voice_{name}.wav` (continuous) | — |
| LinkedIn | `selfie.jpeg` / `selfie_ltx.png` | `tts_{backend}_full.wav` | `seg_{NNN}_ltx.mp4` |

## Model Cache

ALL models in `workspace/.cache/`:
- `comfyui/checkpoints/` — Flux 2 Dev FP8, SDXL Turbo
- `comfyui/diffusion_models/` — LTX video, Klein 4B (`flux-2-klein-base-4b-fp8.safetensors`)
- `comfyui/clip/` — `qwen_3_4b.safetensors` (Klein text encoder)
- `comfyui/vae/` — `flux2-vae.safetensors`
- `comfyui/loras/` — DoodleRedmond, SketchStyle
- `huggingface/` — Whisper, NLLB, Qwen3

**Never download models to other locations.**

## Critical Rules

- **INTERDICTION ABSOLUE de supprimer des assets** — jamais de rm, unlink, ou suppression de PNG, WAV, ou tout fichier généré sans permission EXPLICITE de l'utilisateur. Les images ne sont JAMAIS corrompues — si le viewer montre la mauvaise image, c'est un problème de mapping, pas du fichier. Toujours copier, jamais déplacer ou supprimer.
- **Never delete validated outputs** — version instead (v1, v2, v3...)
- **Validated voice refs are LOCKED** — never regenerate, never overwrite
- **All model caches under `workspace/.cache/`** — respect disk constraints
- **Test before commit** — verify viewer pages render correctly for ALL project types
- **Viewer must auto-discover** — no manual path patching. If a new file exists, the viewer finds it.
- **No text in image prompts** — text/labels/words are ALWAYS hallucinated by Flux/Klein. Digits (1, 2, 3) are OK.
- **No clocks in image prompts** — clock hands are always hallucinated. Use hourglasses or calendars instead.
- **GPU dispatch (dual-3090 since 2026-05-07)** — never launch heavy GPU tasks in background without explicit permission. With 2 GPUs, Qwen3 TTS and ComfyUI can coexist (TTS auto-pinned to GPU 1, ComfyUI on GPU 0). With 1 GPU, the old exclusion still applies (kill ComfyUI before TTS, and vice versa). Always go through `shared/gpu_config.pick_gpu_for(job)`.
- **NEVER generate assets outside the pipeline** — ALL image generation MUST go through `generate_images_fe.py`, ALL audio through `clone_icl_all.py`. NEVER call ComfyUI API or TTS subprocess directly without updating the corresponding manifest. The manifest `n_shots` MUST equal the actual file count on disk, not just the batch count.
- **ALWAYS dry-run before GPU** — NEVER launch Flux or LTX without first running a dry-run that validates: (1) each shot uses the correct image, (2) each prompt matches the current script, (3) image character matches the speaker. A dry-run costs ZERO. A failed batch costs HOURS.

## LINEAGE (CRITICAL — read this every time)

**Every asset must have traceable lineage AT ALL TIMES.** This is non-negotiable.

### What lineage means:
- For every generated file (image, audio, video), you MUST be able to answer:
  - What prompt/text was used?
  - What model/script generated it?
  - What seed/parameters?
  - What source files were inputs?
  - When was it generated?
  - Does it match the CURRENT version of the script?

### How to maintain lineage:
1. **Voice manifests** : `voice_manifest_{voice}.json` with model, temperature, repetition_penalty, trim_per_chunk_s, full_text_chars
2. **Image manifests** : `_channel_F_manifest.json`, `_channel_E_manifest.json` per episode (model, steps, CFG, seed, resolution)
3. **Video manifests** : `ltx_manifest.json` per episode (iterations, depadded versions, relay technique)
4. **Output manifests** : `output/output_manifest.json` per project (all final videos with dates and selection)
5. **Script match** : manifest `full_text_chars` MUST equal current script chars. If not, regenerate.
6. **Prompts in scripts** : `klein_prompt` (F), `flux_prompt_E` (E) stored per-shot — the EXACT prompt sent to the model
7. **Seeds** : A=42, B=500, C=700, D/E/F=900
8. **Deprecated manifests** : moved to `_archive/` subdirectory (never deleted)

### Before EVERY generation:
- Verify manifest matches current script
- If mismatch → regenerate the full TTS first, then segment
- Check the DIRECTION_ARTISTIQUE.md for current guidelines
- Never generate with stale prompts/parameters

### After EVERY generation:
- Save/update the manifest — `n_shots` MUST equal actual file count on disk (glob), NOT the batch counter
- Verify the output exists and has reasonable size
- Log what was generated in the batch log
- **NEVER** generate images/audio outside the pipeline scripts (`generate_images_fe.py`, `clone_icl_all.py`). Direct API calls break lineage.

## Brick → Orchestrator Contract

10 bricks total (00-09). Core dubbing bricks (01-06) expose public functions:

| Brick | Function | Returns |
|-------|----------|---------|
| `00_downloader` | `download(url, registry_path)` | Downloaded video path |
| `01_separator` | `separate(video_path, job_id)` | `SeparateResult` |
| `02_asr` | `transcribe(audio_path, job_id, language)` | `TranscribeResult` |
| `03_translator` | `translate(transcript_path, job_id, src, tgt)` | `TranslateResult` |
| `04_tts` | `synthesize(translated_path, job_id, ref, tgt, ...)` | `SynthesizeResult` |
| `05_aligner` | `align(audio_path, text_path, job_id, lang, style)` | `AlignResult` |
| `06_renderer` | `render(video, dubbed, bg, subs, job_id, ...)` | `RenderResult` |
| `07_videowizard` | Remotion video templates | — |
| `08_avatar` | MuseTalk face lip-sync (`.venv_avatar`) | — |
| `09_echomimic` | EchoMimic V2 semi-body avatar (draft) | — |

## Configuration

`shared/config.py` — env var overrides:

| Var | Default | Purpose |
|-----|---------|---------|
| `ASR_MODEL` | `large-v3` | Whisper model |
| `TRANSLATOR_BACKEND` | `nllb` | nllb or ollama |
| `TTS_MAX_CHARS_PER_CHUNK` | `120` | Chatterbox chunk size |
| `BGM_VOLUME` | `0.07` | Background music gain |

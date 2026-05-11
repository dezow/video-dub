# Microlearning Petit Malin — Audit profond 2026-05-11

> Scope : pipeline microlearning_youtube (7 épisodes prod : v02-v08). Modules
> shared/ utilisés, scripts/ batch+generators, viewer/ pages microlearning.
> Hors scope : autres projets (linkedin/zizifruits/sosie/bebe_animaux), bricks
> 01-09 du pipeline dubbing, EchoMimic/MuseTalk.
>
> Méthode : reads end-to-end des 22 modules critiques + 2 agents Explore
> parallèles pour les couches data/timing.

## Architecture en couches

```
┌─────────────────────────────────────────────────────────────────┐
│ ENTRY POINTS                                                    │
│  scripts/batch/clone_icl_all.py   (TTS Qwen3 Clone ICL)         │
│  scripts/batch/generate_images_fe.py (Klein 4B + Flux 2 Dev)    │
│  scripts/batch/generate_timings_all.py (Whisper align)          │
│  scripts/generators/generate_scenes.py (scene MP4 per shot)     │
│  scripts/generators/generate_list_cards.py (intro section MP4s) │
│  scripts/generators/assemble_microlearning.py (final MP4)       │
│  scripts/generators/generate_youtube_thumbnails.py (A/B thumbs) │
│  04_tts/tts_qwen_clone.py (Qwen3 invocation)                    │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ SHARED MODULES (the 22 microlearning-critical)                  │
│                                                                 │
│  Data layer                                                     │
│   - script_schema.py    (Shot dataclass, normalize_script)      │
│   - asset_discovery.py  (file finder per project+episode)       │
│   - tracking.py         (verdict + selected_image per shot)     │
│   - naming.py           (file naming SSOT)                      │
│                                                                 │
│  Audio/timing layer                                             │
│   - audio_segmenter.py  (Whisper period-counting matcher)       │
│   - audio_utils.py      (adaptive trim sustained-onset)         │
│   - tts_text_normalizer.py (FR letter-by-letter acronyms)       │
│                                                                 │
│  Rendering layer                                                │
│   - scene_renderer.py   (image+text+transition composing)       │
│   - scene_timing.py     (Phase enum, layer timings)             │
│   - list_card_renderer.py (section intro MP4 animation)         │
│   - list_card_intro_detect.py (strict text-match)               │
│                                                                 │
│  GPU/Compute layer                                              │
│   - gpu_config.py       (dual-3090 dispatch + thermals)         │
│   - gpu_thermal_log.py  (continuous nvidia-smi)                 │
│   - comfyui_pool.py     (round-robin ComfyUI instances)         │
│   - comfyui_client.py   (REST/WebSocket queue + image fetch)    │
│   - workflow_builder.py (Klein4B + Flux2 prompt builders)       │
│                                                                 │
│  Misc                                                           │
│   - exceptions.py, config.py, models.py, frame_extractor.py     │
│   - ffmpeg_utils.py (get_assembly_image, concat)                │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│ VIEWER (web UI)                                                 │
│  storyboard_viewer.py (207 KB monolith, routes Microlearning)   │
│  viewer/pages/scenes.py       (preview scenes per ep)           │
│  viewer/pages/list_cards.py   (preview list-cards per ep)       │
│  viewer/pages/thumbnails_compare.py (A/B thumbs grid)           │
│  viewer/pages/youtube_channel.py (channel preview mockup)       │
│  viewer/ui/css.py, viewer/ui/js.py (extracted UI helpers)       │
└─────────────────────────────────────────────────────────────────┘
```

## Contracts inter-modules (état actuel)

### Indices : 0-based vs 1-based — **fragile**

| Module | Convention | Notes |
|---|---|---|
| `script_schema.Shot.id` | **1-based** | matches script `shots[i].id = i+1` |
| `tracking.py update_verdict(line=...)` | **0-based** | line = displayed_shot - 1 |
| `tracking.json line keys` | **0-based** strings | "0", "1", "2"... |
| `asset_discovery.get_images(shot_id)` | **1-based** | internal idx = shot_id - 1 |
| `asset_discovery.glob` for episode dialogue files | tries **1-based** first, then **0-based** | dual-convention support |
| `asset_discovery.glob` for episode VIDEO files | **0-based** only | inconsistent with images |
| `naming.py dialogue numbering` | **0-based** zero-padded `{idx:03d}` | `line_000_speaker_*.png` |
| `naming.py scene numbering` | **1-based** zero-padded `{scene_id:02d}` | `scene_01_*.png` |
| Storyboard JS dataset `data-shot` | **1-based** | `parseInt(panel.dataset.shot) - 1` to get tracking line |
| **PNG filenames microlearning** | **1-based** `shot_{NN:02d}_flux_F.png` | shot_01..shot_99 (2 digits), shot_100..shot_146 (3 digits implicit) |
| **MP4 scene filenames** | **1-based** `shot_{NNN:03d}_<layout>_<transition>.mp4` | always 3 digits zero-padded |

**Risque persistant** : un agent neuf qui voit `shot_01_flux_F.png` peut croire à du 0-based parce que `naming.py` documente 0-based pour dialogue. Le **microlearning suit sa propre convention** (`{shot_id:NN}` 1-based 2-digit) qui n'est documentée nulle part de central.

### Verdict cascade (assemble)

```
selected_image=X ∧ verdict_X_image=approved → ImageAsset[X][0]
  ↓ fail
F → E → D → C → B → A (premier "approved")
  ↓ fail
F → E → D → C → B → A (premier qui existe sur disque)
```

⚠ **Manque** : la cascade ne considère pas `W` (word-image). Si user a fait W approved et que generate_scenes n'a pas été rerun, l'assembly tombe sur F (l'ancien GenAI). C'est ce qui causait le bug "shot 57 10 POMPES → ancienne image".

**Fix actuel** : on s'appuie sur le fait que generate_scenes voit W via tracking et écrit un scene MP4 word-image. L'assembly alors picke le scene MP4 le plus récent (qui est le word-image). Mais si scenes pas regen → fallback static image → cascade ne contient pas W → ancienne image.

## Bugs spottés (par ordre de criticité)

### CRITIQUE — risques de re-corruption de prod

#### B1. `_pick_image` ignore tracking — channel selection broken (generate_scenes.py:105)

```python
def _pick_image(seg_dir: Path, shot_id: int) -> Path | None:
    """Priority : approved channel from tracking → F → E → D → A → B → C.
    For now we just take F (most common) and fallback to E.
    """
    for channel in ("F", "E", "D", "A", "B", "C"):
        ...
```

Le docstring promet "approved channel from tracking" mais le code **n'ouvre jamais tracking.json**. Si user fait `verdict_E_image=approved` + `selected_image=E`, le code prend toujours F. La cascade marche au niveau de l'assembly (`_resolve_shot_image` dans assemble_microlearning) mais pas dans generate_scenes → la scene MP4 est rendue avec F même si E est sélectionné.

**Impact réel sur prod** : pour l'instant 100% des verdicts non-W sont sur F (channels A-D pas utilisés en prod). Donc le bug ne se manifeste pas. Mais si un jour user choisit E, scene rendue avec F.

#### B2. `_pick_image` heuristique fragile (generate_scenes.py:112)

```python
if "v2" not in f.stem and "_z" not in f.stem:
    return f
```

Exclut les fichiers contenant "v2" ou "_z" dans le nom — heuristique non-documentée. Si v3 existe → picked. Si v2 → skipped. Pas de version-aware comparison. **Cassera silencieusement** quand on aura des `shot_NN_flux_F_v3.png` (lignée).

#### B3. `audio_segmenter` end-time override fragile (audio_segmenter.py:262-269)

L'agent a noté : `end_time = round(words[shot_first_wi[i+1]]["start"], 3)` utilise la start de la shot suivante comme boundary, sans check de fiabilité. Si shot+1 a 1 word matché sur 8, boundary peut tomber mid-phrase.

**Impact** : c'est exactement le pattern de cascade qui a créé le bug v04 shot 1 = 6.9s. La période-counting matcher a corrigé le cas v04 mais le code path d'override est toujours là.

### MAJEUR — affecte la prod sans la corrompre

#### B4. `_resolve_shot_image` n'inclut pas W dans la cascade (assemble_microlearning.py:76-85)

```python
for ch in "FEDCBA":
    if line_data.get(f"verdict_{ch}_image") == "approved":
        f = _approved_file_for(ch)
```

Iterate "FEDCBA" — W manquant. Si scene MP4 inexistant ET W approved sur disque, assembly tombe sur F. Le scene MP4 pour W est généré par generate_scenes (qui détecte W), donc tant qu'on regen les scenes après ajout W, OK. Mais si user oublie de re-run scenes, W ignoré.

**Recommandation** : `for ch in "WFEDCBA"`. Mais alors `_approved_file_for(W)` doit savoir construire le path du word-image PNG → fonction dédiée requise.

#### B5. `_render_frame` step 1.5 transparency suppose B&W (scene_renderer.py:638-643)

Si user pose une PHOTO couleur en image_path (rare pour microlearning mais arrivable pour autres projets), `_ink_to_alpha` force RGB à noir, détruisant la photo. La photo devient une silhouette noire transparent-where-was-white.

**Risque** : faible pour microlearning (Klein/Flux line-art). Élevé pour LinkedIn/Sosie si on partage le scene_renderer.

#### B6. `update_verdict` empty-line bug (tracking.py:165-176, per Agent Explore)

```python
all_rejected = all(
    v == "rejected" for k, v in line_data.items() if k.startswith("verdict_") and v
)
```

`all([])` est True → lines sans verdict sont comptés comme "all_rejected" dans `get_completion()`. Inflé les rejected counts.

#### B7. asset_discovery scene_id off-by-one (asset_discovery.py:416, per Agent Explore)

```python
for img in sorted(var_dir.glob(f"scene_{idx + 1:02d}*.png")):
```

`idx` déjà 0-based, glob cherche scene_01 mais conventions ailleurs utilisent 0-based pour scene → skip silencieux du premier variant B/C dans optionB/optionC dirs.

### MINEUR — smells / dette technique

#### M1. Silent exception swallowing (asset_discovery.py:428-454, tracking.py multiple)

Catch-all `except Exception: pass` autour de read tracking.json. Si corrompu, user voit "no verdict found" sans error trail.

#### M2. `_audio_cache` non initialisé (asset_discovery.py:538)

```python
if hasattr(self, "_audio_cache"):
    return self._audio_cache
```

Pas dans `__init__` → premier call build, suivants OK. Mais si AssetsDir change between calls (rare), cache stale silencieusement.

#### M3. `version_sort_key` ambigu (asset_discovery.py:78-87)

`v9c` (9,1) vs `v9` (9,0) : `v9c > v9` en sort, mais l'intention est probablement `v9 > v9c` (canonical > clean). Inverse possible.

#### M4. Concurrent tmp file collision (audio_segmenter.py:572-611)

`_tmp_trimmed_{voice_name}.wav` réutilisé. Si 2 process appellent en parallèle sur même voice → overwrite mutuel. Pas un issue actuel (séquentiel) mais piège pour parallel future.

#### M5. `_pick_image` glob avec `*.png` matche les word-images (generate_scenes.py:111)

```python
for f in seg_dir.glob(f"shot_{shot_id:02d}_flux_{channel}*.png"):
```

Pattern strict sur `_flux_{channel}*` donc OK — n'inclura pas `shot_NN_word_*.png`. Mais le wildcard `*` peut matcher `_v2` etc — voir B2.

#### M6. `concat.txt` quote-fragile (assemble_microlearning.py:295)

```python
concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in segment_paths))
```

Si un path contient `'`, ffmpeg concat casse. Très improbable pour notre arbo mais pas robuste.

#### M7. PLAYBOOK Phase 1.3 bis : audit auto incorrect

PLAYBOOK propose un audit avec `'**' in s.get('text_display','')`. Mais ne compte PAS les W approved ni les list-card intros. Le user doit savoir lire l'audit conjointement avec tracking pour mesurer le total orange.

### TRIVIAUX

- `assemble_microlearning.py:117` : `sorted(...)` puis `max(key=mtime)` — `sorted` est gaspillé (le max ignore l'ordre). Cosmetic.
- `generate_scenes.py:181` : `max(1.5, end - start)` impose un floor à 1.5s même si voice_timings dit 0.4s. Pas un bug mais surprend si on voit un shot court côté audio puis 1.5s côté scene.
- Multiple fichiers utilisent `import json as _json` puis `json` ailleurs — inconsistant.

## Inconsistances architecturales

### I1. Couches Layer-fragmentation entre scene_renderer et list_card_renderer

Deux renderers PIL+ffmpeg coexistent (scene_renderer + list_card_renderer) sans helper partagé pour :
- `_resolve_font` (dupliqué)
- `_hex` color parser (dupliqué)
- `_fit_image_to_slot` (manquant dans list_card)
- ffmpeg invocation (dupliqué dans `render_video`)

**Refactor proposé** : extraire `shared/pil_render_utils.py`.

### I2. `naming.py` ne couvre PAS microlearning

`naming.py` est documenté pour dialogue (line_000_speaker_*) et scenes (scene_01_*). Mais le microlearning utilise ses propres conventions (`shot_NN_flux_F.png`, `shot_NNN_layout_transition.mp4`, `technique_N.mp4`, etc.) **dispersées dans 5 scripts** sans helper central.

**Conséquence** : si on change la convention d'un fichier, il faut éditer 5 scripts. C'est ce qui a causé le bug v02 shot 57 word-image initialement (chaque script a sa propre logique de glob).

**Refactor proposé** : étendre `naming.py` avec sections microlearning :

```python
def microlearning_image(shot_id, channel, version=None): ...
def microlearning_word_image(shot_id, word_slug): ...
def microlearning_scene(shot_id, layout, transition): ...
def microlearning_list_card(n): ...
```

### I3. Tracking comme source of truth — pas appliqué uniformément

- `assemble_microlearning._resolve_shot_image` : lit tracking ✓
- `generate_scenes._pick_image` : ignore tracking ✗ (B1)
- `generate_scenes._selected_word_image_for_shot` : lit tracking ✓ (mais seulement pour W)
- `storyboard_viewer` : lit tracking ✓
- `asset_discovery` : ne lit pas tracking par défaut, mais expose `get_images()` qui ne sait pas quel variant est approved

L'asset_discovery devrait probablement avoir une méthode `selected_image_for_shot(sid)` qui consulte tracking et fait la cascade. Ça centraliserait la logique et éliminerait B1/B4.

### I4. Pipeline non-orchestré

Les 6 scripts en `scripts/generators/` doivent être appelés dans l'ordre exact (clone_icl → timings → images → list_cards → scenes → assemble) mais aucun orchestrator. Le PLAYBOOK décrit l'ordre mais ne le force pas. Si un user/agent inverse, le pipeline produit des assets stale.

**Refactor proposé** : `scripts/generators/build_microlearning.py --episode <ep>` qui sequencie les 6 étapes avec checks d'invariants entre chaque.

## Dette accumulée

- ~30 lignes deprecated dans `_pick_image` (cascade non-implémentée)
- ~40 lignes word-image overrides dans generate_scenes (CLI + script + tracking → 3 sources qui peuvent diverger)
- Dual-index convention dans asset_discovery (0-based ET 1-based) — héritage de migration
- `concat.txt` quote-fragility
- `_ink_to_alpha` couplé au cas Klein/Flux uniquement
- Storyboard viewer monolithic (207 KB) — pas modulaire

## Points forts à préserver

- ✅ `scene_timing.SceneTimingPlan` : abstraction validation+compute propre
- ✅ `audio_utils.trim_to_speech_onset` : robuste, edge cases gérés
- ✅ `list_card_intro_detect` : regex stricte, 0 faux positif audité
- ✅ `tracking.update_verdict` : enforce 1-selected-per-asset-type rule
- ✅ `script_schema.normalize_script` : abstraction 4 formats → 1 Shot dataclass
- ✅ Verdict cascade dans assemble : logique propre (sauf W manquant)
- ✅ `_ink_to_alpha` : approche universelle (luminance → alpha + RGB noir pur)
- ✅ Per-episode verdict_timestamp pour stale-detection

## Conclusion

**Production readiness : 7/10** — l'état actuel produit des MP4 valides pour les 7 épisodes. Mais plusieurs failure modes silencieux subsistent :

- generate_scenes ignore tracking pour le channel selection (B1)
- Assembly cascade exclut W (B4)
- audio_segmenter peut re-introduire alignment drift sur edge cases (B3)
- Empty-verdict line counted as rejected (B6)

Aucun de ces bugs n'a impacté la prod actuelle (8 épisodes shipped) car :
1. F est utilisé partout (cascade ne se déclenche pas)
2. generate_scenes a un fix pour W spécifiquement
3. v04 timings a été régénéré
4. get_completion() peu utilisé en prod

Mais ils restent des **piège tendus pour un agent neuf** ou pour des extensions futures.

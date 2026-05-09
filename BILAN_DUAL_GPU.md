# Dual-GPU adaptation — bilan + plan (2026-05-07)

Configuration matérielle de référence depuis le 2026-05-07 : **2× RTX 3090 24 GB**.

## 1. État matériel constaté (snapshot 2026-05-07)

```
nvidia-smi --query-gpu=index,name,memory.total,power.limit,
                       pcie.link.gen.max,pcie.link.width.max,
                       temperature.gpu --format=csv
```

| GPU | Position | VRAM | Power cap | PCIe | Idle temp | VBIOS |
|---:|---|---:|---:|---|---:|---|
| **0** | Bottom (existante) | 24576 MiB | 260 W | Gen4 × **16** | **47 °C** | 94.02.42.80.1F |
| **1** | Top (nouvelle) | 24576 MiB | 260 W | Gen4 × **4**  | **60 °C** | 94.02.42.00.F1 |

> ⚠ **+13 °C de delta entre GPU 1 et GPU 0 au repos.** GPU 1 est mécaniquement défavorisée (carte du dessus, sandwich, air chaud des deux cartes). Sous charge, ce delta va probablement croître à 15-25 °C. Implication directe : **GPU 0 = workhorse principal, GPU 1 = workload secondaire / intermittent / plus tolérant à throttle**.

### Conséquences sur les choix
- **Power limit 260W sur les 2** = bon point de départ (vs défaut 350W). À ne pas remonter sans surveillance.
- **PCIe x4 sur GPU 1** = perte ~5% au chargement initial du modèle (PCIe 4.0 × 4 = 7.9 GB/s vs × 16 = 31.5 GB/s). Sur un Klein 4B fp8 (~8 GB) le load passe de 0.25s à 1s — **négligeable** comparé aux 6-30s d'inférence par image. ✓ utilisable normalement.
- Throttle thermique 3090 = 83 °C, shutdown = 93 °C. Marge utilisable jusqu'à ~80 °C avec pause auto-déclenchée.

## 2. Workloads GPU du projet — inventaire

| Tâche | Modèle | VRAM peak | Compute time | Venv | Default GPU |
|---|---|---:|---|---|---|
| ComfyUI Klein 4B (microlearning F) | flux-2-klein-base-4b-fp8 | ~14 GB | ~6 s/img | `.venv_comfyui` | 0 (was implicit) |
| ComfyUI Flux 2 Dev (microlearning E) | flux-2-dev-fp8 | ~22 GB | ~80 s/img | `.venv_comfyui` | 0 |
| ComfyUI Flux 2 Klein (zizi fruits) | flux-2-klein-base-4b-fp8 | ~14 GB | ~6 s/img | `.venv_comfyui` | 0 |
| ComfyUI Flux 2 (sosie — abandonné) | — | — | — | — | — |
| ComfyUI SDXL Turbo (legacy) | sd_xl_turbo_1.0_fp16 | ~6 GB | 3-4 s/img | `.venv_comfyui` | 0 |
| ComfyUI LTX 2.3 (LinkedIn talking-selfie) | ltx_2.3_fp8 | ~18 GB | 15s comp/s vid | `.venv_comfyui` | 0 |
| Qwen3 Clone ICL (TTS) | Qwen3-TTS-12Hz-1.7B | ~8 GB | ~4 min/voice/ep | `.venv_qwen_tts` | 0 (CUDA implicit) |
| Whisper large-v3 (segmentation) | faster-whisper-large-v3 fp16 | ~10 GB | 15× realtime | `.venv` | 0 (CUDA implicit) |
| Demucs htdemucs_ft | demucs | ~3 GB | rare/one-shot | `.venv` | 0 |
| MuseTalk avatar (rare) | MuseTalk | ~6 GB | varies | `.venv_avatar` | 0 |

**Avant** : tout sur GPU 0, exclusivité GPU = seul un job tourne à la fois (kill ComfyUI avant TTS, etc.). Pipeline sériel.

## 3. Stratégies d'utilisation enabled par 2 GPU

### A. Side-by-side workloads (gain immédiat, complexité minimale)
- **GPU 0** : ComfyUI (image gen)
- **GPU 1** : Qwen3 TTS OU Whisper segmentation OU 2nd ComfyUI
- → **Élimine la règle "kill ComfyUI avant TTS"**

### B. Parallélisation de batch ComfyUI (gain ×2 throughput)
- 2 instances ComfyUI sur ports différents (8188 + 8189), chacune épinglée à son GPU
- Dispatch d'un batch de N images : N/2 sur instance A, N/2 sur instance B
- Implementation : `ComfyUIPool` qui round-robin sur 2 clients
- **Microlearning Klein 4B** : 130 shots × 6s = 13 min → ~7 min en dual ✓
- **Zizi fruits Flux** : 73 images/épisode × 30s = 36 min → ~18 min en dual

### C. Pipeline parallèle (gain par chevauchement)
- GPU 0 : Klein F (production par défaut) sur shots 1-130
- GPU 1 : Flux Dev E (fallback) sur shots déjà rejetés EN PARALLÈLE
- Pas besoin d'attendre la review F complète avant de pré-générer E sur les candidats à risque

### D. Modèles plus gros (futur — clarification)
**Important** : 48 GB cumulés ≠ 48 GB par modèle. En **data parallel** (notre choix
phase 5), chaque modèle doit toujours tenir sur **une seule carte (24 GB max)**.

- **Modèles qui tiennent déjà sur 1× 3090 (24 GB)** et qu'on pourrait substituer
  sans changer d'architecture :
    - **HunyuanVideo 13B fp8** (~15 GB) — alternative LTX 2.3 plus polyvalente
      t2v/i2v, qualité supérieure sur benchs publics. Lent (~3-5 min / 5 s vidéo).
    - **Wan 2.2 14B fp8** (~16-20 GB) — déjà dans notre cache (`workspace/.cache/comfyui/diffusion_models/`),
      jamais utilisé en prod. À évaluer comme concurrent LTX.
    - **CogVideoX 5B/13B** — moins bon que Hunyuan/LTX.
- **Modèles >24 GB** (ex. LLM 32B+, Flux 2 Dev fp16, futur LTX 13B+) :
  nécessitent **VRAM splitting via `ComfyUI-MultiGPU`** custom node (text encoder
  sur GPU 1, transformer sur GPU 0). Pénalité PCIe ×4 → lent. À éviter sauf besoin.
- **Pas de "Klein 12B"** : Klein **est** la version distillée 4B. Le 12B équivalent
  est **Flux 2 Dev**, déjà déployé comme channel E (fallback). Pas de gain à
  basculer E par défaut (×13 plus lent pour qualité marginale).
- **Whisper large-v3 + Demucs en parallèle** = vrai gain pipeline LinkedIn (data parallel TTS-amont).

### E. Coexistence Qwen3 + ComfyUI (vraie nouveauté)
- Avant : `pkill comfyui` obligatoire avant TTS (16 GB partagés contestés)
- Maintenant : **Qwen3 sur GPU 1 (CUDA_VISIBLE_DEVICES=1), ComfyUI sur GPU 0** → coexistence native
- Permet d'enchaîner script → TTS + Klein image gen simultanément

## 4. Garde-fous thermiques (priorité critique au démarrage)

Le sandwich physique (carte du haut collée à celle du bas) impose :

1. **Monitor temp toutes les 30s** pendant batch long (GPU 1 surtout)
2. **Pause-if-hot** : si température `> 80 °C` sur l'une des 2, attendre que les 2 redescendent à `< 75 °C` avant de soumettre la prochaine inference
3. **Power cap conservateur** : maintenir 260 W les 2 premières semaines, monter à 280 W si températures restent OK sous charge soutenue
4. **Logger tout** : `gpu_thermal_log.csv` avec timestamp + GPU id + temp + power.draw, par run long. Permet une revue post-mortem.
5. **Démarrage prudent** : tester d'abord 1 batch dual-GPU léger (10 images Klein) avant de lancer l'overnight 600+ images.
6. **Air flow** : si possible, vérifier physiquement que les ventilos GPU 1 ne sont pas obstrués + augmenter ventilo case.

### Seuils proposés (configurables)
```python
GPU_TEMP_THROTTLE = 80   # °C — pause submission, attendre cooldown
GPU_TEMP_COOLDOWN = 75   # °C — reprendre après cooldown
GPU_TEMP_ABORT = 88      # °C — kill job en cours, alerter user
```

## 5. Adaptations code nécessaires (par phase)

### Phase 1 — Discovery + config layer (LOW RISK, FAIT EN PREMIER)

`shared/gpu_config.py` (nouveau) :
- `available_gpus()` → liste des GPUs détectés via `nvidia-smi`
- `gpu_thermal_status()` → temp + power.draw par GPU
- `pick_gpu_for(job_type)` → renvoie l'index GPU à utiliser pour un job donné, selon stratégie
- `wait_until_cool(threshold=75, max_wait=300)` → blocking, pour garde-fou batch

Tests unitaires sur fixtures + smoke test E2E sur la machine actuelle.

### Phase 2 — Dual ComfyUI launcher (LOW RISK)

`launch_comfyui_dual.sh` (nouveau) :
```bash
#!/bin/bash
# Lance 2 instances ComfyUI épinglées GPU 0 / GPU 1
CUDA_VISIBLE_DEVICES=0 .venv_comfyui/bin/python comfyui/main.py \
  --listen 127.0.0.1 --port 8188 --extra-model-paths-config ... &
CUDA_VISIBLE_DEVICES=1 .venv_comfyui/bin/python comfyui/main.py \
  --listen 127.0.0.1 --port 8189 --extra-model-paths-config ... &
wait
```

`launch_comfyui.sh` (existant) reste mono-GPU pour les cas de test/économie.

### Phase 3 — Coexistence TTS + ComfyUI (MEDIUM IMPACT)

`scripts/batch/clone_icl_all.py` :
- Avant : check que ComfyUI ne tourne pas → exit
- Après : lit `gpu_config.pick_gpu_for("tts")` → set `CUDA_VISIBLE_DEVICES` env pour subprocess Qwen3 → ne tue plus ComfyUI

### Phase 4 — Batch parallelization (HIGH IMPACT) — **LIVRÉE**

`shared/comfyui_pool.py` (nouveau) :
- `ComfyUIPool([url_a, url_b])` : pool de N ComfyUIClient avec lock par client
- `pool.queue(prompt)` : block jusqu'à client free → run → release back to pool
- `default_urls()` : auto-discovery basé sur `len(available_gpus())` (1 GPU →
  port 8188 ; 2+ GPUs → 8188 + 8189). Override env `COMFYUI_POOL_URLS`.
- 10 tests unitaires couvrant concurrence, sérialisation per-client, release on exception.

Update `scripts/batch/generate_images_fe.py` :
- `--workers N` (défaut = `pool.size`) — `--workers 1` force séquentiel.
- 1ère passe : filtre des shots (skip existants/no-prompt). 2ème passe :
  dispatch via `ThreadPoolExecutor` + `as_completed`.
- Compteurs mutés en main thread uniquement (pas de race).

À porter ensuite (même pattern, copier-coller) :
- `scripts/batch/generate_zizifruits_images.py` (V-C 73 imgs/ep × 8 eps)
- Équivalent bébé animaux quand le projet redémarre.

### Phase 5 — Thermal watchdog (SAFETY NET) — **LIVRÉE**

`shared/gpu_thermal_log.py` (nouveau) :
- `ThermalLogger(csv_path, interval_s, abort_temp)` : context manager
  background thread, sample nvidia-smi → CSV + raise `GPUSelectionError` si abort.
- CLI standalone : `python -m shared.gpu_thermal_log -o file.csv -i 5 -d 1800`.
- 5 tests + smoke CLI vérifié sur la machine (47/54 °C idle, 8/24 W).
- Refuse d'écrire hors `/media/adam/ssd1to/` (project rule).

### Phase 6 — Modèles alternatifs single-card (FUTUR, pas urgent)

À évaluer si qualité production l'exige (pas besoin actuel) :
- **HunyuanVideo 13B fp8** (~15 GB) en alternative LTX 2.3 — qualité publique meilleure mais 3-5× plus lent.
- **Wan 2.2 14B fp8** déjà cached, jamais testé en prod — concurrent LTX direct.
- **Flux 2 Dev fp16** (>24 GB) → nécessite VRAM split, pénalité PCIe ×4, gain qualité marginal.
- **Whisper large-v3 batch sur GPU 1** pendant Klein tourne sur GPU 0 = data parallel pipeline LinkedIn.
- **LLMs >24 GB** (Qwen 3 32B, Llama 3.3 70B Q4) : possibles via VRAM split mais use-case projet flou (NLLB et Whisper restent meilleurs sur leurs niches).

## 6. Bilan attendu par projet

### Microlearning YouTube
| Tâche | Avant | Après dual-GPU |
|---|---|---|
| Klein F batch (130 shots) | 13 min sur GPU 0 | **~7 min** dispatch 65/65 |
| Flux E fallback (~25 shots) | 33 min sur GPU 0 | **~17 min** dispatch 12/13 |
| Qwen3 TTS 3 voix (chunked) | 12 min, kill ComfyUI avant | **~12 min, mais en parallèle** d'image gen |
| Whisper segmentation 3 voix | 7 min × 1 GPU | **3-4 min** dispatch ou parallèle TTS |
| **Pipeline complet 1 episode** | ~65 min séquentiel | **~30-35 min** avec parallélisation Klein || + ComfyUI/TTS coexistence |

### Bébé animaux (en pause production, pipeline générique)
- Si reprise : même gain ×2 sur génération images Flux
- LTX dialogue (si utilisé) : sequential car relay-frame chain reste

### Zizi fruits télé-réalité
- Génération images Flux 2 par épisode : **~×2 plus rapide** sur batch
- Re-gen v2 (rounds 3-4) : si batch large, parallélisable
- TTS Qwen3 par perso : 8 persos × ~30 lignes — petit, gain plus marginal mais coexistence ComfyUI utile

### LinkedIn talking-selfie (sosie pas concerné, persona-photo only)
- LTX 2.3 audio-conditioned : **utilise toute la VRAM d'un GPU** — pas parallélisable easily sur 2 GPUs (sharding LTX = projet R&D)
- BUT : pendant LTX sur GPU 0, Whisper / TTS pré-prochain seg sur GPU 1 = pipeline parallèle possible
- Mounir/Patrice/Lucie/Anis/Julie déjà finis. Si nouveaux speakers : gain via TTS et Whisper en parallèle

## 7. Doutes ouverts à arbitrer

1. **Faut-il monter le power cap à 280W maintenant ?** → Non, garde 260 W les 2 premières semaines, mesurer tempÉratures sous charge réelle avant de bouger.
2. **Faut-il pinner systématiquement Qwen3 TTS sur GPU 1 ?** → Oui par défaut, mais GPU 1 chauffe plus → pour les très long TTS (microlearning ep avec 7 chunks × 3 voix), peut-être préférer GPU 0 si idle. Décider via `pick_gpu_for("tts")` qui regarde temp temps réel.
3. **ComfyUI-MultiGPU pour LTX 2.3** → projet R&D plus tard, pas critique.
4. **Validation thermique** → faire un run de stress-test (10 images Klein × 5 cycles) AVANT d'ouvrir la parallélisation aux pipelines de prod.

## 8. Plan d'exécution recommandé (ordre)

| # | Action | Coût | Risque |
|---:|---|---|---|
| 1 | Doc + `shared/gpu_config.py` + tests | 1h | Low |
| 2 | Update `CLAUDE.md` + `AGENT_GUIDE.md` | 30 min | None |
| 3 | `launch_comfyui_dual.sh` | 30 min | Low |
| 4 | `clone_icl_all.py` GPU pinning (TTS sur GPU 1) | 30 min | Low — testé sans ComfyUI |
| 5 | Stress-test thermique (10 img × 5 cycles dual-GPU) | 30 min | Medium — observation thermique |
| 6 | `ComfyUIPool` + batch dispatcher microlearning | 1h | Medium |
| 7 | Watchdog thermique | 1h | Low |
| 8 | Étendre dispatcher à zizi fruits + bébé animaux | 30 min | Low |

Total ≈ 5h.

**Ce commit livre #1 + #2 + #3 + #4** (les fondations sans risque). Les phases 5+ nécessitent un test thermique observé (idéalement par toi avec nvidia-smi en watch) avant de s'engager.

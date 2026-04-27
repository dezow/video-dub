# File d'attente génération — microlearning

Tâches requérant GPU, régénération, ou écrasement. **Ne pas lancer sans validation user.**

⚠ **23/04/2026 — VOIR EN PREMIER : `AUDIT_STATUS_20260423.md`** pour l'état complet post-session nuit 22-23/04 + pipeline de reprise étape par étape (attendre fin ComfyUI → TTS v02/v05/v06 --force → Whisper seg → v02 assembly).

## 1. v02 dopamine — hook rework (2026-04-22) ⚠ PRIORITÉ

**Script actif** : `scripts/script_v02_dopamine.json` = **109 shots** (swap fait).
**Archive** : `scripts/_archive/script_v02_dopamine_pre_hook_rework_20260422.json` (104 shots).
**Mapping** : `segments/v02_dopamine/_lineage_hook_rework_20260422.json`.
**Backup images** : `segments/v02_dopamine/_archive/pre_hook_rework_20260422/` (255 PNG, intouchables).
**Shift log** : `segments/v02_dopamine/_hook_shift_log_20260422.json` (80 creates + 156 overwrites).
**Tracking backup** : `tracking_backup_pre_hook_resync_20260422.json`.

### 1.1 ✅ FAIT — Shift images disque (old_id >= 5 → +5)

Exécuté 2026-04-22 via cp source=backup, target=seg_dir, ordre décroissant, 236 ops total.
MD5 vérifié sur 8 shots (nouvelles positions == backup des anciennes positions).

### 1.2 ✅ FAIT — Nouveau script 109 shots

Shots 1,2 inchangés. Shots 3-9 nouveaux (splits du hook). Shot 11 texte raccourci. Shots 10-109 = shift +5 des anciens 5-104.

### 1.3 ✅ FAIT — Tracking resync

109 entries (0-108). Verdicts old sids 5-104 shiftés +5. Old sids 3-4 archivés dans `episodes.v02_dopamine._archive_hook_rework_20260422`. New sids 3-9 pending.

### 1.4 ✅ FAIT — Génération F (24 shots = 7 rework + 17 historical rejections)

Exécuté 2026-04-22 23:08-23:10 (1.5 min, 24 × 3s/image Klein 4B).
17/18 historical regen ont donné contenu différent (non-déterminisme CUDA). 6 rework ✓ fresh.

Backup audio: `_archive/pre_hook_rework_20260422/` (57 files).
Backup tracking: `tracking_backup_pre_hook_resync_20260422.json`.

### 1.4-legacy — Génération initiale (référence) ⚠ archivée

Shots actuellement MISALIGNÉS (affichent le contenu obsolète des anciens shots 3-9 du script pré-rework). À régénérer :

| new_id | text | klein_prompt (dans script) |
|--------|------|----------------------------|
| 3 | "Pas envie de te lever." | Stick figure sous couverture, réveil barré |
| 4 | "Pas envie de bosser." | Stick figure slumped face-down sur laptop fermé |
| 5 | "Pas envie de voir tes potes." | Stick figure seul sur canapé, potes silhouettes qui partent |
| 6 | "Même les trucs que t'adorais avant." | Stick figure devant boîte ouverte avec cœur vide outline |
| 7 | "Les jeux vidéo." | Controller sur sol + poussière + toile araignée |
| 8 | "La musique." | Casque pendu, câble débranché, note dashed |
| 9 | "Le sport." | Haltères + basket abandonnés dans un coin |

Commande :
```bash
pkill -f tts_qwen_clone
bash launch_comfyui.sh &
sleep 60
source .venv/bin/activate
python scripts/batch/generate_images_fe.py --episode v02_dopamine --channel F --shots 3,4,5,6,7,8,9
```

**Note** : l'écriture de ces 7 F écrase les fichiers existants (qui contiennent le contenu obsolète). Le contenu obsolète est préservé dans le backup.

### 1.5 ✅ FAIT — TTS regen (3 voix)

Exécuté 2026-04-22 23:13-23:26 (~13 min, 7 chunks × 3 voix). `clone_icl_all.py` patché avec flag `--force`.

- full_voice_deep600.wav: 265.0s, 7 chunks, n_shots=109, chars=4930
- full_voice_deep800.wav: 248.7s, 7 chunks, n_shots=109, chars=4930
- full_voice_youtube500.wav: 272.6s, 7 chunks, n_shots=109, chars=4930

Chunked segmentation (Whisper) appliquée pour voice_timings_*.json (109 entries chaque). Tous shots >= 0.3s (min 0.46s, max 6.30s).

```bash
pkill -f "comfyui/main.py"
source .venv/bin/activate
python scripts/batch/clone_icl_all.py --episode v02_dopamine
```

**Impact** : remplace les 3 `full_voice_*.wav` de v02_dopamine (les originaux sont déjà versionnés en `_v1.wav`, `_v2.wav`, etc. — rien ne sera perdu).

### 1.6 ✅ FAIT — Re-assemblage MP4

Exécuté 2026-04-22 23:30-23:31. 3 MP4s générés à `output/` :
- v02_dopamine_deep600.mp4 (15 MB, 232s)
- v02_dopamine_deep800.mp4 (15 MB, 232s)
- v02_dopamine_youtube500.mp4 (15 MB, 232s)

**v02 hook rework + régen complet terminés.** Backlog restant = autres épisodes (v03-v07) + refactors code.

---

### 1.6-legacy — Commande de référence

```bash
for v in deep600 deep800 youtube500; do
  python scripts/generators/assemble_microlearning.py \
    --project microlearning_youtube --episode v02_dopamine --voice $v
done
```

**Prérequis** : TTS regénéré, tracking resync, toutes images new_3..new_9 présentes.

## 2. Drifts mineurs (optionnels, faible priorité)

### 2.1 Audio v04 / v07 (drift 2-3 chars)

Script actuel a 2-3 chars de plus que `full_text_chars` dans le manifest audio. Éditions mineures post-TTS. Impact audio ~nul.

Re-TTS pour aligner strictement manifest↔script :
```bash
python scripts/batch/clone_icl_all.py --episode v04_confiance
python scripts/batch/clone_icl_all.py --episode v07_memoire
```

Si décidé de skipper : noter dans manifest un `script_drift_accepted: true`.

## 3. Refactors code (non bloquants, bonne hygiène)

### 3.1 `assemble_microlearning.py` → AssetDiscovery

Ré-architecture pour utiliser `shared/asset_discovery.py` (CLAUDE.md:13) au lieu du glob custom. Implémenter priorité `approved > E > F > D` (feedback_preview_image_priority.md).

Fichier concerné : `scripts/generators/assemble_microlearning.py` (lignes 73-117 à refactorer).

### 3.2 Test golden-path microlearning

Créer `tests/test_microlearning_pipeline.py` qui vérifie pour chaque épisode :
- `len(script.shots) == voice_manifest.n_shots`
- `f_image_count_on_disk == channel_F_manifest.n_shots`
- `audio_duration_ratio` ~ `full_text_chars / 20` (±30%)

### 3.3 Supprimer le code mort archivé

Après période de garde (~1 mois), faire `git rm` sur :
- `scripts/batch/clone_icl_v02.py`
- `scripts/batch/generate_flux2_tests.py`
- `scripts/batch/run_overnight_microlearning.py`
- `projects/microlearning_youtube/render_scenes.py`

(Les copies dans `_deprecated/` restent par sécurité, même à long terme.)

## 4. Review user — backlog

Viewer: `python storyboard_viewer.py --port 8765` → http://localhost:8765

| Ep | À reviewer |
|----|------------|
| v02 | 8 F pending + 1 untracked = 9 (après hook rework : +7 new shots à valider) |
| v03 | 1 F pending |
| v04 | tout validé côté F |
| v05 | 1 F pending + 9 untracked = 10 |
| v06 | 40 untracked |
| v07 | 1 F pending + 1 untracked = 2 |

**Total shots à reviewer** : ~69 (hors v02 rework).

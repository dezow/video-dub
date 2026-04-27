# Microlearning YouTube — Audit complet 2026-04-22

Snapshot de référence après audit systématique (counts disque, manifests, tracking, code). Remplace les mentions périmées de DIRECTION_ARTISTIQUE.md / CHECKLIST_PRODUCTION.md qui dataient du 08/04.

## Statut global

Les 6 épisodes sont au stade **review user**. Images F complètes pour les 6 eps, audio 3 voix complet, vidéos finales assemblées mais non validées visuellement. Les verdicts utilisateur sont partiellement saisis (jamais terminés sur aucun épisode).

## Inventaire réel disque (counts corrects, naming `shot_NN_flux_X.png` SANS `_s900`)

| Ep | Script shots | F | E | D | A | B | C | v2/v3 | PNG total |
|----|--------------|---|---|---|---|---|---|-------|-----------|
| v02 dopamine | 104 | **104** | 17 | 38 | 18 | 16 | 16 | 16 | 255 |
| v03 anxiete | 146 | **146** | 31 | 25 | 21 | 24 | 24 | 7 | 291 |
| v04 confiance | 115 | **115** | 22 | 23 | 16 | 23 | 23 | 0 | 240 |
| v05 procrastination | 122 | **122** | 18 | 16 | 0 | 0 | 0 | 0 | 156 |
| v06 sommeil | 130 | **130** | 2 | 0 | 0 | 0 | 0 | 0 | 132 |
| v07 memoire | 130 | **130** | 30 | 0 | 0 | 0 | 0 | 0 | 160 |

## Naming convention RÉELLE

```
shot_NN_flux_{A|B|C|D|E|F}.png           # NN padded 2-digits (1-99) ou 3-digits (100+)
shot_NN_flux_X_v2.png / _v3.png          # regens versionnés
```

Pas de suffixe `_s{seed}` dans les noms. Le seed est dans le manifest channel, pas dans le filename. La CHECKLIST qui mentionnait `_s900` est obsolète (corrigée 2026-04-22).

## État review utilisateur (tracking.json)

Clés correctes: `verdict_F_image`, `verdict_E_image` (pas `verdict`). Tracking IDs **0-indexés**, script IDs **1-indexés**. Viewer fait `ep_lines.get(str(sid - 1), {})`.

| Ep | Tracked | F ok | F rej | F pending | E ok | E rej | Script-tracking gap |
|----|---------|------|-------|-----------|------|-------|---------------------|
| v02 | 103 | 79 | 16 | 8 | 7 | 5 | 1 |
| v03 | 146 | 118 | 27 | 1 | 28 | 12 | 0 |
| v04 | 115 | 104 | 11 | 0 | 9 | 2 | 0 |
| v05 | 113 | 95 | 17 | 1 | 4 | 2 | 9 |
| v06 | 90 | 78 | 12 | 0 | 1 | 0 | 40 |
| v07 | 129 | 112 | 17 | 0 | 0 | 0 | 1 |

Le "gap script-tracking" est visible dans le viewer comme shots pending (pas d'entrée tracking = pending par défaut). Pas un drift visible utilisateur, juste une hygiène JSON.

Entries legacy `v0X_*_24shots` encore présentes dans `tracking.json` (v02=24, v03=24, v04=1). À archiver.

## Lineage manifests

- `voice_manifest_{voice}.json` (18/18 fichiers) — format enrichi: `temperature=0.9`, `repetition_penalty=1.05`, `trim_per_chunk_s=0.4`, `max_tokens=2048`.
- `_channel_F_manifest.json` + `_channel_E_manifest.json` présents partout, seed=900.
- **Mini-drift texte script↔manifest** : v04 (+3 chars), v07 (+2 chars). Éditions post-TTS mineures, impact audio ~null. v02/v03/v05/v06 = match exact.
- Audio généré 2026-04-08 (v04-v07) et 2026-04-13 (v02-v03).

## Code canonique vs obsolète

### Canoniques (à maintenir)
- `scripts/batch/clone_icl_all.py` — pipeline TTS production (6 eps × 3 voix, chunks ~700-800 chars, trim 0.4s, concat)
- `scripts/batch/generate_images_fe.py` — pipeline images F/E production
- `scripts/generators/assemble_microlearning.py` — assemblage vidéo final (**besoin refactor AssetDiscovery**)

### Obsolètes (copiés dans `scripts/batch/_deprecated/` + notice ajoutée)
- `scripts/batch/clone_icl_v02.py` — ancien TTS V02-only, **supprime les chunks après concat** (viole DA:52)
- `scripts/batch/generate_flux2_tests.py` — test standalone, appelle ComfyUI directement (viole CLAUDE.md:158)
- `scripts/batch/run_overnight_microlearning.py` — hardcode 3 eps + duplique pipeline TTS
- `projects/microlearning_youtube/render_scenes.py` — orphelin V02-only, jamais appelé

## Violations d'architecture connues (non-bloquantes, à traiter)

1. **`assemble_microlearning.py`** : glob custom au lieu de `AssetDiscovery` (viole CLAUDE.md:13). `shared/asset_discovery.py:191` a le discover microlearning natif prêt à l'emploi.
2. **`assemble_microlearning.py`** : priorité `approved > E > F > D` non implémentée (voir `feedback_preview_image_priority.md`).
3. **`generate_flux2_tests.py`** : appel ComfyUI direct au lieu de passer par `generate_images_fe.py`. Archivé.

## Tests

Zéro couverture du pipeline microlearning. `tests/test_all_models.py`, `tests/test_shared.py`, `tests/test_text_splitter_list.py` ne testent rien de microlearning-specific (format manifest, script↔images, script↔audio, assembly golden path).

## Actions prises 2026-04-22

- Audit consigné ici.
- `DIRECTION_ARTISTIQUE.md` + `CHECKLIST_PRODUCTION.md` corrigés (naming + état + références `clone_icl_v02` → `clone_icl_all`).
- Code mort copié dans `scripts/batch/_deprecated/` (sans supprimer les originaux — à `git rm` manuellement si souhaité).
- `_TODO_QUEUE.md` créé pour tâches génération différées.
- **v02 hook rework : Path A exécuté** — 255 PNG backupés dans `segments/v02_dopamine/_archive/pre_hook_rework_20260422/`, shift descendant old_id+5 effectué (236 ops, 80 creates + 156 overwrites), nouveau script 109 shots actif, tracking resynchronisé (109 entries, verdicts old sids 5-104 shiftés +5, old sids 3-4 archivés, new sids 3-9 pending). MD5 vérifié. **Reste** : génération F pour 7 new shots 3-9 + TTS regen 3 voix + re-assembly (voir `_TODO_QUEUE.md`).
- Tracking v05/v06/v07 resync (entries untracked ajoutées avec verdicts vides).
- Entries tracking `_24shots` déplacées vers `tracking.json::_archive` (non détruites).

## Ce qui reste à faire (voir `_TODO_QUEUE.md`)

1. **v02 hook rework** — 7 nouvelles images F + TTS 3 voix + rename old→new IDs + re-assemble 3 MP4.
2. Refactor `assemble_microlearning.py` sur `AssetDiscovery` + priorité approved/E/F/D.
3. Test golden-path microlearning (`tests/test_microlearning_pipeline.py`).
4. Review utilisateur : ~60 shots pending (F+E) + ~51 shots untracked à évaluer dans viewer.
5. Optionnel : re-TTS v04/v07 pour supprimer drift 2-3 chars.

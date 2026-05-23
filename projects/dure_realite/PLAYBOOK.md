# Dure Réalité — PLAYBOOK

> Shorts YouTube **vertical 1080×1920**, sans narration (musique de fond
> seulement), thème **vérités psychologiques crues + argument d'autorité**.
> Inspirations : @meninge, @risedzufe, @PenséesP, @Merci-M.

## Concept éditorial

- Format : 6-10s, 1 image statique + texte superposé + musique cinematic
- Thèmes : vérités sombres, psychologie comportementale, sagesse antique,
  manipulation invisible, force vs faiblesse
- Personnage TOUJOURS reconnaissable : **figures historiques connues**
  (Marc Aurèle, Nietzsche, Freud, Sun Tzu, Confucius, Schopenhauer…) =
  argument d'autorité
- CTA : watermark "Abonne-toi à Dure Réalité" en script doré jaune en bas

## 4 méthodes visuelles canon (verrouillé 2026-05-23)

| # | Méthode | Caractère | Réf canon |
|---|---|---|---|
| **A** | Seamless atmospheric | Fondu doux du bg, perso droite chest-up 3/4, négatif gauche en dégradé | `bg_v5_marc_aurele`, `bg_v6_nietzsche`, `bg_v7_freud` |
| **B** | Split franc + blend | Rupture nette parchemin/couleur sur ligne verticale, perso magnifié | `bg_v3_greek_philosopher_turq` |
| **C** | Torn parchment edges | Bords parchemin ragged, palettes saturées (indigo, bordeaux, vert) | `bg_v2_african_sage_blue` |
| **D** | Parchment-dominant | Tout en parchemin, figure intégrée façon manuscrit illuminé | `bg_flux2_s100` |

## Pipeline

```
1. (Manuel ou LLM) script JSON dans projects/dure_realite/scripts/
2. Génération bg AI :
   shared.shorts.flux2_dure_realite.generate_batch(figures, method)
   → ComfyUI Flux 2 dual-GPU (:8188 + :8189)
   → bg_<id>.png + entry dans _image_manifest.json (lineage)
3. Composite :
   shared.shorts.composite_card_renderer.render_composite(bg, script, da, out)
   → composite_<id>.png 1080×1920
4. MP4 final :
   ffmpeg loop image + Chopin music → MP4 8s
```

## DA palette (Dure Réalité)

| Élément | Valeur |
|---|---|
| Title primary | `#F4ECD7` (blanc cassé sur dark bg) |
| Title accent | `#C03030` (rouge bordeaux) |
| Body on dark | `#F4ECD7` |
| Body emphasis | `#FFB070` |
| Marker positive | `#3FA757` (✓ vert) |
| Marker negative | `#C73E2E` (✗ rouge) |
| Watermark | `#FFD83A` (jaune doré) |
| Title font | Poppins Bold (continuité signature) |
| Body font | Cormorant Garamond (serif sage) |
| Signature font | Great Vibes Regular (script) |

Toutes ces valeurs sont dans `config.json::da`.

## Lineage (CRITIQUE)

Chaque image AI générée doit avoir un entry dans
`projects/dure_realite/_strategies/B_flux2/_image_manifest.json` avec :
- `id`, `file`, `method` (A/B/C/D)
- `subject` (libellé figure)
- `model`, `prompt`, `seed`, `steps`, `cfg`, `width`, `height`, `endpoint`
- `generated_at` (ISO timestamp)
- `verdict` (`pending` → `approved` / `refine` / `rejected`)

Append-only via `shared.shorts._image_manifest.register_image()`. Set verdict
via `set_verdict(strategy_dir, image_id, "approved")`.

## Music

`music_library/chopin_nocturne_op9_no2_frank_levy.mp3` (CC0 PD, archive.org).
Voir `music_library/_manifest.json` pour la library complète.

## Lancer la pipeline

```bash
# Génère 16 images Flux 2 (4 méthodes × 4 figures)
.venv/bin/python scripts/dure_realite_v0_batch.py

# Compose les composites avec text overlay
.venv/bin/python scripts/dure_realite_v0_composite_all.py

# Assemble 4 MP4 demos (1 par méthode)
.venv/bin/python scripts/dure_realite_v0_assemble_mp4.py
```

## Roster figures testées (v0 2026-05-23)

| Méthode | Figures (4 par méthode) |
|---|---|
| **A — Seamless** | (déjà ref) Marc Aurèle, Nietzsche, Freud + Lao Tseu, Sun Tzu, Schopenhauer, Bouddha |
| **B — Split franc** | (déjà ref) Greek philosopher + Socrate, Platon, Aristote, Carl Jung |
| **C — Torn parchment** | (déjà ref) African sage + Sénèque, Spinoza, Kant, Voltaire |
| **D — Parchment-dominant** | (déjà ref) v0_s100 monk + Confucius, Pascal, Diogène, Épictète |

## Cadence cible

**1 short/jour ≈ 7/semaine**. v0 valide les 4 méthodes, v1 implémente le
LLM script_writer + topic_bank anti-doublons sur 90j rolling.

## Notes / dépendances

- ComfyUI dual-GPU lancé via `bash launch_comfyui_dual.sh` (:8188 GPU 0,
  :8189 GPU 1)
- Flux 2 Dev FP8 : `workspace/.cache/comfyui/diffusion_models/flux2_dev_fp8mixed.safetensors`
- Pour les nouveaux modèles ou LoRAs : **TOUJOURS** `workspace/.cache/comfyui/`,
  JAMAIS le disque OS.
- Dispatch parallèle : 1 prompt par endpoint à la fois (PAS 2 sur le même =
  queue serial → timeout). Le wrapper `generate_batch` gère ça.

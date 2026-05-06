# Mounir LinkedIn — checkpoint reprise (2026-05-01 ~14:55)

État précis pour reprendre EXACTEMENT où on en était. Lire ce fichier en premier au retour.

## Contexte session

L'utilisateur a identifié 4 issues structurelles sur le pipeline LinkedIn cut-mode (LTX 2.3 audio-conditioned), diagnostiquées et résolues progressivement de v6 à v11.

### Les 4 issues identifiées

| # | Symptôme | Cause root | Fix |
|---|---|---|---|
| 1 | Flicker noir 0.3s en fin de seg interne | LTX fade-out le 0.3s silence end-pad | Trim adaptatif côté video |
| 2 | Cut brutal au début seg suivant (reset pose) | `extract_last_frame` capture pendant le fade → relay-frame contaminée | Extract clean lastframe à `t = duration - pad_end - 0.05` |
| 3 | "0.2-0.3s manquantes" en fin de seg | LTX truncation variable (0.05-0.2s) + trim fixe → mange parole | Adaptive `end_trim = ltx_dur - speech_end_t` |
| 4 | Glitch 0.1s pose différente fin LAST seg | LTX wraparound vers init image quand audio silencieux | Trim 0.05s du LAST seg + `keep_close=0.15s` |

Voir `feedback_ltx_dark_tail_smooth_close.md` pour analyse complète.

## État FINAL des outputs Mounir

| Fichier | Date | Mode | Adaptive trim | Issues résolues |
|---|---|---|---|---|
| `mounir_laggoune_cut.mp4` (= v6 canonical actuel) | 17/04 17:06 | cut 3 segs canonical | aucun | 0/4 (selected:false maintenant) |
| `mounir_laggoune_cut_v7.mp4` | 01/05 13:25 | cut + seg2 L1 | aucun | 0/4 (juste virgule TTS) |
| `mounir_laggoune_cut_v8.mp4` | 01/05 13:43 | cut + L1 + trim 0.3 fixe seg1 | seg1 trim fixe | 1/4 (issue 1 partiel, mais speech tronqué seg1) |
| `mounir_laggoune_cut_v9.mp4` | 01/05 14:18 | cut + L1 + B1 (clean lastframe) + trim 0.3 fixe partout | seg0+seg1 trim fixe | 2/4 (1+2) mais speech seg0 tronqué + glitch fin |
| **`mounir_laggoune_cut_v11.mp4`** | **01/05 14:53** | **cut + L1 + B1 + adaptive trim** | **0.094s/0.307s/0.05s** | **4/4** |
| `mounir_laggoune_cut_v12.mp4` | TODO (B2 1-pass) | cut 2 segs (1-pass seg 1+2) | adaptive | non créé |

**v11 = candidat pour validation user** (pending review au retour).

## State files sur disque (à NE PAS toucher)

```
projects/linkedin_talking_selfie/segments/mounir_laggoune/cut_segments/
├── ltx_000.mp4              # 14.434s | seg 0 LTX original (kept)
├── ltx_001.mp4              # 24.567s | seg 1 LTX original (kept)
├── ltx_002.mp4              # 21.634s | seg 2 LTX canonical (kept)
├── ltx_002_L1.mp4           # 21.634s | seg 2 LTX with L1 TTS (kept)
├── tts_000.wav              # 13.840s clean speech
├── tts_001.wav              # 23.760s clean speech
├── tts_002_L1.wav           # 20.960s clean speech (L1 = virgule au lieu de point avant "coucou")
├── tts_002.wav              # 20.800s canonical (point version, plus utilisé)
├── _b1_b2/
│   ├── ltx_001_lastframe_clean.png   # extracted at t=23.05s (luma 114 steady)
│   ├── ltx_002_L1_b1.mp4             # 21.634s | B1 regen with clean init ✓
│   ├── tts_001_002.wav               # 44.72s | concat seg 1+2 audio (for B2)
│   ├── tts_001_002_padded.wav        # 45.52s | + pad 0.5/0.3 (for B2)
│   └── _v11_v11/                     # adaptive depad workdir
└── _archive/                # historical
```

## Tâches dans la file (queue précise)

### À faire en priorité au retour (ordre)

1. **User valide v11** dans le viewer (page `linkedin_talking_selfie/mounir_laggoune`)
   - Si OK → swap `mounir_laggoune_cut.mp4` ← v11 (cp + update output_manifest selected)
   - Si KO → adresser le retour spécifique avant de continuer

2. **B2 (1-pass seg 1+2) — relaunch nécessaire** car timeout client à 30 min
   - Script : `scripts/batch/_mounir_b1_b2.py` (juste la partie B2, B1 est ✓)
   - **Bug à fixer avant relance** : timeout client `client.queue(prompt, timeout=1800)` → passer à `timeout=3600` (1h) car LTX 45s prend ~30-45 min de compute
   - Inputs déjà préparés sur disque : `tts_001_002_padded.wav` + `ltx_000_lastframe.png` comme init
   - Lancer : ComfyUI → LTX 1-pass sur 45s padded audio → `_b1_b2/ltx_001_002.mp4`
   - Estimation : 30-50 min compute GPU exclusive

3. **v12 = assembler B2** une fois `ltx_001_002.mp4` créé
   - Variante v12 à ajouter dans `scripts/batch/_mounir_assemble_v11.py::VARIANTS`:
     ```python
     'v12': {
         'segments': [
             {'ltx': CUT_DIR/'ltx_000.mp4', 'audio': CUT_DIR/'tts_000.wav'},
             {'ltx': LAB/'ltx_001_002.mp4', 'audio': LAB/'tts_001_002.wav'},
         ],
         'desc': 'B2 1-pass seg 1+2 (single LTX run, only 1 internal cut left)',
     },
     ```
   - Run : `.venv/bin/python scripts/batch/_mounir_assemble_v11.py`
   - Comparer v11 vs v12 dans le viewer → user choisit

4. **B3 (anchor-frame strategy) — optionnel** si v11 et v12 pas convaincants
   - Script prêt : `scripts/batch/_mounir_b3_anchor.py`
   - Idée : extraire 1 frame de seg 0 (silence inter-phrase, pas en fade) et l'utiliser comme init pour TOUTES les segs suivantes (kills cumulative drift)
   - 2 LTX runs (regen seg 1 + regen seg 2) ~30-40 min total
   - Output → `_b1_b2/ltx_001_b3.mp4` + `ltx_002_L1_b3.mp4`
   - Build v13 avec adaptive trim sur ces 3 segs

5. **Code fix dans `generate_linkedin_cut.py`** quand v11/v12/v13 validé
   - Activer les blocs PROPOSAL en commentaire (Step 4 + Step 5)
   - Implémenter en helper `shared/ffmpeg_utils.extract_frame_at(video, output, t)` pour clean lastframe
   - Implémenter audio_end_pad per-segment dans `replace_audio_per_segment` (param list au lieu de scalar)
   - Logique adaptive `end_trim = max(0, ltx_dur - speech_end_t)` pour internes, `min(0.05, ltx_dur - speech_end_t - keep_close)` pour last
   - Tester sur un nouveau projet linkedin (pas Anis/Julie qui sont abandonnés)

## Doutes ouverts à arbitrer au retour

- **Anchor-frame B3 — choix du silence** : ma reco = "dernier silence inter-phrase acceptable AVANT zone fade". User a dit "vers la fin, entre deux phrases (mais pas à la toute fin)". Si v11 ou v12 convainquent, B3 n'est peut-être plus nécessaire. À voir.
- **B2 1-pass — init image** : j'utilise `ltx_000_lastframe.png` (relay de seg 0). Cette frame est elle-même contaminée par le fade-darkening de seg 0 (luma probable ~95-100). Pour B2 propre, il faudrait extraire une CLEAN lastframe de seg 0 (à `t=ltx_000_dur - pad_end - 0.05` = 14.434 - 0.35 = 14.084s). À faire avant de relancer B2.

## Code patches en mode commenté (PAS encore actifs)

- `scripts/generators/generate_linkedin_cut.py` :
  - Lignes ~340-370 : bloc PROPOSAL Step 4 (FIX A clean lastframe + FIX B anchor-frame)
  - Lignes ~360-378 : bloc PROPOSAL Step 5 (per-segment depad/end-pad)
  - Aucune ligne active modifiée. Activer après validation user.

## Documentation MAJ (memory + repo)

- ✅ `feedback_ltx_dark_tail_smooth_close.md` (NEW) — diagnostic central
- ✅ `feedback_audio_alignment_period_counting.md` (NEW) — fix microlearning Whisper LCS
- ✅ `feedback_linkedin_1pass_preferred_default.md` — exception (b) HD nuancée
- ✅ `project_linkedin_complete.md` — pipeline cut Step 5 + audio padding v2 + règle d'or 6
- ✅ `MEMORY.md` — pointeur vers nouveau feedback dark-tail
- ✅ `projects/linkedin_talking_selfie/PRODUCTION_NOTES.md` — règles LTX prompt enrichies
- ⚠ MANQUANT au retour : ajouter section "v11 adaptive trim" dans `project_linkedin_complete.md` une fois v11 validé

## Microlearning — état stable (rien à faire)

- 18/18 MP4 ré-assemblés à 13:30-13:39 avec `chunked_whisper_punctuation_v2` (period-counting matcher)
- Tous les timings cohérents (shot 1 = 0s, min duration 0.4s)
- Bouton "Final video" actif sur les 6 episodes × 3 voix = 18 boutons verts dans viewer
- Logique stale-detection ajoutée au viewer (mtime check vs audio + tracking + script + timings)

## Scripts ad-hoc créés cette session (à conserver, pas archive)

- `scripts/batch/_mounir_b1_b2.py` — B1+B2 LTX runner (B1 OK, B2 timeout à fix)
- `scripts/batch/_mounir_b3_anchor.py` — B3 anchor-frame runner (prêt, jamais lancé)
- `scripts/batch/_mounir_assemble_v9_v10.py` — assembly v9 (B1) + v10 (B2)
- `scripts/batch/_mounir_assemble_v11.py` — assembly v11 (adaptive trim) + structure pour v12

## État services au shutdown

- ❌ ComfyUI : tué (était sur B2 timeout, GPU libéré)
- ✅ Viewer storyboard : encore en route sur port 8765 (peut servir au retour)
- ✅ Aucun process orphan

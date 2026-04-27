# Microlearning YouTube — Status session 2026-04-23

Snapshot de reprise après session intensive 22-23/04. Complète `AUDIT_STATUS_20260422.md` et invalide les mentions "F à générer" de la DA.

## Statut global par épisode

| Ep | Script shots | F approved | F rejected | E fallback | Audio current | MP4 final |
|----|--------------|-----------|-----------|-----------|---------------|-----------|
| **v02 dopamine** | 109 | 85 (post-rework) | 24→regen→re-reviewed by user | 6 new v2 prompts + E gen | ⚠ stale (CTA purge 23/04) | à refaire après TTS |
| **v03 anxiete** | 146 | 118 | — | — | ✓ valide | ✅ 3/3 MP4 (23/04 02:03-02:05) |
| **v04 confiance** | 115 | 104 | — | — | ✓ valide | ✅ 3/3 MP4 (23/04 02:06-02:08) |
| **v05 procrastination** | 122 | 95 | — | — | ⚠ stale (CTA purge 23/04) | en attente |
| **v06 sommeil** | 130 | 110 | 19→E fallback in-progress | 19 E generating (02:23-~02:48) | ⚠ stale (CTA purge 23/04) | en attente |
| **v07 memoire** | 130 | 113 + 3 via E | 1 F rejected→E | 14 new (13 rewrites + shot 120) ✅ done 02:23 | ✓ valide (pas de text change) | en attente user review |

## Session 23/04 — ce qui est fait

### v02 hook rework complet
- Script 104→109 shots (splits hook old 3→new 3/4/5 + old 4→new 6/7/8/9)
- 24 F shots rejetés initialement → regen F avec prompts originaux → user re-review (6 restaient rejetés)
- 6 shots (2, 4, 35, 51, 60, 81) avec nouveaux prompts DA-compliant (pas de jauges/charts) + F+E regénérés 23/04
- TTS 3 voix regen 23/04 à partir du script 109 shots (chars=4930)
- **MP4 v02 actuels (23/04 23:30) basés sur script pré-CTA-purge** → à REFAIRE après TTS v02 tomorrow

### CTA purge (standalone episodes)
- v02 shot 108 "La semaine prochaine : ..." → "Ton cerveau a encore plein de secrets à te révéler."
- v05 shot 121 "La semaine prochaine, on parle de sommeil." → "Le changement commence dès maintenant."
- v06 shot 130 "La semaine prochaine : comment retenir..." → "Tes nuits ne seront plus jamais les mêmes."
- Scripts mis à jour. **TTS NON regénéré** (reste pour tomorrow).

### Images v06 + v07 (deep-dive reviewer)
- **v07** : 13 shots F+E rejetés (7, 30, 33, 38, 62, 67, 86, 93, 95, 97, 115, 122, 128) → prompts réécrits avec métaphores physiques concrètes, F+E regen ✅
- **v07** : shot 120 E missing → E généré ✅
- **v06** : 19 shots F rejetés sans E (48, 49, 50, 58, 67, 70, 75, 78, 81, 82, 83, 90, 97, 110, 113, 115, 116, 124, 125) → E fallback generating (02:23→~02:48)
- **v07** : 3 shots F rejetés mais E approved → no action
- **v06** : 1 shot F rejeté + E approved → no action

### v03 + v04 assembly
- v03 : 3 MP4s 23/04 02:03-02:05 (duration ~335s, 17-18 MB). Audio depuis 08/04 validé (match script chars).
- v04 : 3 MP4s 23/04 02:06-02:08 (duration ~252-275s, 12-13 MB). Audio depuis 08/04 validé.

### Viewer
- **Bug fix** : carte avec image régénérée après verdict → affiche bordure gold + badge "NEW" au lieu de la couleur verdict (cf `feedback_viewer_stale_verdict_badge.md`). Détection automatique via `os.path.getmtime(image) > verdict_timestamp`.
- Viewer restarté sur port 8765 avec code fix.

### Code
- `scripts/batch/clone_icl_all.py` : flag `--force` ajouté (sinon script skip quand full_voice existe, mauvais quand text changé).

## Pipeline de reprise demain — ordre exact

### Étape 1 : ComfyUI déjà killed (shutdown user 02:45 nuit 23/04)

**État final avant shutdown** :
- v06 E batch : **16/19 shots terminés** (48, 49, 50, 58, 67, 70, 75, 78, 81, 82, 83, 90, 97, 110, 113, 115)
- **3 shots pending** : 116, 124, 125

Relancer ComfyUI puis finir le batch SANS --force (skip les existants) :
```bash
bash launch_comfyui.sh &
# Attendre ready (~15s) : curl http://127.0.0.1:8188/system_stats
sleep 20
source .venv/bin/activate
python scripts/batch/generate_images_fe.py --episode v06_sommeil --channel E --shots 116,124,125
```

Durée : ~3 shots × ~80s = ~4 min. Kill ComfyUI après.

### Étape 2 : TTS regen v02 + v05 + v06 (3 eps dont le texte a changé)

GPU exclusive : ComfyUI doit être killed.

```bash
source .venv/bin/activate
for ep in v02_dopamine v05_procrastination v06_sommeil; do
  python scripts/batch/clone_icl_all.py --episode $ep --force
done
```

Durée : ~4 min/voix × 3 voix × 3 eps = ~36 min total. Les chunks + full_voice_* seront écrasés (backups existent dans `segments/{ep}/_archive/pre_hook_rework_20260422/` pour v02, pas de backup explicite pour v05/v06 — les versions antérieures sont déjà dans les fichiers `full_voice_*_v1.wav`, etc.).

### Étape 3 : Whisper segmentation pour les 3 eps

```bash
source .venv/bin/activate
python << 'EOF'
import json, sys
from pathlib import Path
from dataclasses import asdict
ROOT = Path('/media/adam/ssd1to/ClaudeCode_video-dub')
sys.path.insert(0, str(ROOT))
from shared.audio_segmenter import segment_narration_chunked

for ep in ['v02_dopamine','v05_procrastination','v06_sommeil']:
    seg_dir = ROOT / f'projects/microlearning_youtube/segments/{ep}'
    script = json.loads((ROOT / f'projects/microlearning_youtube/scripts/script_{ep}.json').read_text())
    shots = script['shots']
    for voice in ['deep600','deep800','youtube500']:
        print(f"\n{ep} / {voice}")
        timings = segment_narration_chunked(chunk_dir=str(seg_dir), voice_name=voice, shots=shots, trim_s=0.4, language='fr')
        out = {"source": f"full_voice_{voice}.wav", "voice_name": voice, "language": "fr", "n_shots": len(timings), "shots": [asdict(t) for t in timings]}
        (seg_dir / f'voice_timings_{voice}.json').write_text(json.dumps(out, indent=2, ensure_ascii=False))
        print(f"  ✓ voice_timings_{voice}.json written")
EOF
```

### Étape 4 : v02 assembly (les MP4 actuels sont basés sur script pré-CTA-purge)

```bash
source .venv/bin/activate
for v in deep600 deep800 youtube500; do
  python scripts/generators/assemble_microlearning.py --project microlearning_youtube --episode v02_dopamine --voice $v
done
```

### Étape 5 — optionnel selon validation user

- v05 + v06 : user doit valider les nouvelles images régénérées (viewer), puis assembly possible.
- v07 : déjà validé côté text, mais 14 new E images à re-reviewer (via viewer, elles s'affichent en badge NEW gold).

## Nouvelles best practices (session 23/04)

1. **CTA standalone** : pas d'annonce "la semaine prochaine". Terminer par hook générique court (10-15 chars) qui invite à continuer à regarder du contenu de la chaîne.
2. **Klein 4B pitfalls confirmés** : charts / line graphs / meters / jauges / calendriers-avec-numéros / multi-panel = hallucination quasi systématique du texte. Stratégie : métaphores physiques concrètes, digits seuls OK, X-overlay OK, arcs de shapes OK.
3. **E comme fallback naturel de F rejeté** : quand F rejeté sans autre verdict et user pas sûr des prompts, lancer E avec le même prompt (flux_prompt_E) — cascade DA validée. Si les deux rejetés → réécrire.
4. **TTS --force obligatoire** si texte script modifié post-TTS. Le skip-si-existe défaut ne détecte pas les changements de contenu.
5. **Viewer stale badge** : aucune mutation tracking requise lors de la regen. Le viewer compare mtime dynamiquement → badge "NEW" auto.

## Blockers / attention demain

- **ComfyUI potentiellement encore en cours** → vérifier + kill avant TTS.
- **GPU libre requis pour TTS**. `nvidia-smi` avant de lancer.
- v07 audio est OK (script.text inchangé). Pas besoin de TTS regen pour v07.
- v03/v04 MP4 finaux pointent sur timings pré-scripts-changes mais ceux-là n'ont PAS changé → safe.
- Le tracking viewer v05/v06/v07 pour les nouvelles images montrera badge NEW automatiquement (mtime récent).

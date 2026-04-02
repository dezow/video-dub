# PLAN DE PRODUCTION GLOBAL — Video-Dub Pipeline

*Dernière mise à jour : 2 avril 2026*

---

## 1. INFRASTRUCTURE & OUTILS

### 1.1 Viewer Storyboard (priorité haute)

| Tâche | Statut | Détail |
|-------|--------|--------|
| 3 modes (prompts/images/vidéos) | ✅ Implémenté | Clic molette cycle |
| Superposition A/B/C par scène | ✅ Implémenté | Colonnes côte à côte |
| Boutons ✓/✗ (vert/rouge) par variante | ❌ À faire | Petits boutons en bas à droite de chaque image/vidéo |
| Sélection vert = "je garde" | ❌ À faire | Cadre vert brillant, sauvegardé dans tracking.json |
| Sélection rouge = "je rejette" | ❌ À faire | Cadre rouge, opacité réduite, marque "rejected" |
| Right-click vidéo B/C | ⚠ Bugué | Seule la vidéo A se lance en fullscreen |
| Sélection B ne fonctionne pas | ⚠ Bugué | Event delegation ne capture pas les clics sur B |
| Pause audio | ✅ Implémenté | Clic gauche = play/pause toggle |

### 1.2 Tracking projet (priorité haute)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `tracking.json` par projet | ❌ À créer | Voix, images, vidéos, sélections, verdicts, avancement |
| `shared/tracking.py` module | ❌ À créer | Read/write tracking, calcul completion %, auto-update |
| Intégration viewer → tracking | ❌ À faire | Verdict vert/rouge sauvegardé dans tracking.json |
| Intégration scripts → tracking | ❌ À faire | Chaque génération met à jour le tracking |

### 1.3 Mode Cut (LinkedIn) (priorité moyenne)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `generate_linkedin_cut.py` | ✅ Implémenté | SLM split → TTS → pad → LTX → depad → concat |
| `shared/text_splitter.py` | ✅ Implémenté | Ollama-based + fallback rule-based |
| Padding début/fin | ✅ Implémenté | pad_audio() + depad_video() dans ffmpeg_utils |
| PuLID-Flux (cohérence faciale) | ❌ À installer | ~2.7 GB de modèles, pour variantes d'une personne réelle |

---

## 2. VOIX

### 2.1 Voix verrouillées

| Projet | Personnage | Modèle | Statut | Fichier |
|--------|-----------|--------|--------|---------|
| Fruits | Fraise | Qwen3 VoiceDesign v6 | ✅ Verrouillée | voice_ref_fraise.wav |
| Fruits | Avocat | Qwen3 CustomVoice (ryan) | 🔄 Test en cours | voice_test_avocat_customvoice_ryan.wav |
| Animaux | Luna | Qwen3 VoiceDesign | ✅ Verrouillée | voice_ref_luna.wav |
| Animaux | Kiwi | Qwen3 VoiceDesign | ✅ Verrouillée | voice_ref_kiwi.wav |
| Animaux | Pepper | Qwen3 VoiceDesign | ✅ Verrouillée | voice_ref_pepper.wav |
| Animaux | Mango | Qwen3 VoiceDesign v2 | ✅ Verrouillée | voice_ref_mango.wav |
| LinkedIn | Julien | Qwen3 Clone (Demucs ref) | ✅ Verrouillée | voice_reference.wav |
| LinkedIn | Mounir | Qwen3 Clone (Demucs 15s) | ✅ Verrouillée | voice_reference_15s.wav |
| LinkedIn | Thomas | Qwen3 Clone (Demucs 15s) | ✅ Verrouillée | voice_reference.wav |

### 2.2 Tests voix à faire

| Test | Modèle | Instruct | Statut |
|------|--------|----------|--------|
| Avocat warm/intime | CustomVoice ryan | "extremely warm seductive intimate, slow breathy" | ❌ À faire |
| Avocat confiant/alpha | CustomVoice ryan | "deep confident dominant, charming alpha male" | ❌ À faire |

---

## 3. ÉPISODES — ÉTAT D'AVANCEMENT

### 3.1 Fraise vs Avocat

| Épisode | Images A | Images B | Images C | TTS | LTX HD | Post-prod | Final |
|---------|----------|----------|----------|-----|--------|-----------|-------|
| S00 Présentation | ✅ 2 | ✅ 6 | ✅ 6 | ✅ 6 | ✅ HD | ❌ | ❌ |
| S01E01 Confessionnal | ✅ 7 | ✅ 10 | ✅ 10 | ✅ 10 | ✅ 10 HD | ❌ | ❌ |
| S01E02 Les Preuves | ✅ 7 | ❌ 0 | ❌ 0 | ✅ 14 | ❌ | ❌ | ❌ |

### 3.2 Bébés Animaux

| Épisode | Images A | Images B | Images C | TTS | LTX HD | Post-prod | Final |
|---------|----------|----------|----------|-----|--------|-----------|-------|
| S00 Présentation | ✅ 4 | ✅ 12 | ✅ 12 | ✅ 12 | ✅ HD | ❌ | ❌ |
| S01E01 Secret de Kiwi | ✅ 8 | ✅ 16 | ✅ 16 | ✅ 16 | ✅ HD | ❌ | ❌ |
| S01E02 Réponse de Luna | ✅ 7 | ❌ 0 | ❌ 0 | ✅ 14 | ❌ | ❌ | ❌ |

### 3.3 LinkedIn

| Projet | TTS | Vidéo | Post-prod | Statut |
|--------|-----|-------|-----------|--------|
| Julien Song | ✅ Qwen3 Clone | ✅ 1-pass HD | ❌ | ✅ Publié |
| Mounir Laggoune | ✅ Qwen3 Clone (vrai texte) | ✅ Mode Cut (4 segments) | ❌ | 🔄 À review |
| Thomas Pesquet | ✅ Qwen3 Clone | ✅ 2 segments concat | ❌ | ✅ Publié |

---

## 4. POST-PRODUCTION (6 features)

### 4.1 Sous-titres (priorité 1 — impact max, effort min)

| Tâche | Statut | Détail |
|-------|--------|--------|
| Module `05_aligner` (ASS generation) | ✅ Existe | Style hormozi validé TikTok |
| `burn_subtitles()` dans post_effects.py | ✅ Existe | FFmpeg subtitles filter |
| Intégration dans generate_project.py | ❌ À faire | Appeler aligner → burn sur chaque segment |
| Intégration dans generate_linkedin_cut.py | ❌ À faire | Même chose |
| Test sur Fruits S01E01 | ❌ À faire | Premier épisode avec sous-titres |

### 4.2 Transitions (priorité 2 — polish, effort min)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `concat_with_transitions()` | ✅ Existe | xfade: fade, dissolve, wipe, slide |
| Paramètre `--transition fade:0.3` | ❌ À ajouter | Dans generate_project.py et linkedin_cut.py |
| Test sur Fruits S01E01 | ❌ À faire | Fade 0.3s entre scènes |

### 4.3 Musique de fond (priorité 3 — professionnalisme)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `shared/music_mixer.py` | ✅ Existe | mix_music + mix_music_with_ducking |
| Librairie musicale locale | ❌ À créer | workspace/music/{mood}/ — 10-20 tracks libres |
| Sélection par mood dans config | ❌ À ajouter | "music_mood": "dramatic" dans config.json |
| Envelope dynamique (ducking) | ✅ Code prêt | Nécessite speech_segments timestamps |
| Test sur Fruits S01E01 | ❌ À faire | Track dramatique sous le dialogue |

### 4.4 Intro / Outro (priorité 4 — branding)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `shared/intro_outro.py` | ✅ Existe | create_intro + create_outro + wrap_episode |
| Image titre par projet | ❌ À générer | Flux 2 : logo/titre + personnages |
| Jingle audio | ❌ À trouver | 3s musique d'intro par projet |
| Template outro CTA | ❌ À créer | "Abonnez-vous" + liens sociaux |
| Test sur Fruits S01E01 | ❌ À faire | Intro titre + outro CTA |

### 4.5 Sound Design / SFX (priorité 5 — dynamisme)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `shared/sfx_mixer.py` | ✅ Existe | detect_sfx_moments + mix_sfx |
| Librairie SFX locale | ❌ À télécharger | ~50 MB : whoosh, ding, impact, ambiance |
| Auto-détection moments clés | ✅ Code prêt | Changement scène → whoosh, ! → ding |
| Test sur Fruits S01E01 | ❌ À faire | SFX sur les transitions et punchlines |

### 4.6 Best-Take Selection (priorité 6 — qualité)

| Tâche | Statut | Détail |
|-------|--------|--------|
| `shared/take_scorer.py` | ✅ Existe | Score auto: duration match + file size |
| Scores dans le viewer | ❌ À afficher | Sous chaque variante A/B/C |
| `--auto-select-best` | ❌ À implémenter | Dans generate_project.py |
| Assembly final depuis selection.json | ❌ À implémenter | Pioche le meilleur take par scène |

---

## 5. EFFETS VISUELS

| Tâche | Statut | Détail |
|-------|--------|--------|
| Zoom Ken Burns | ✅ Code prêt | `apply_zoom()` dans post_effects.py |
| Color grading (LUT) | ✅ Code prêt | `apply_lut()` — fichiers .cube à télécharger |
| Fichiers LUT | ❌ À télécharger | ~100 KB, 3-5 presets |

---

## 6. COHÉRENCE FACIALE (mode cut LinkedIn)

| Tâche | Statut | Détail |
|-------|--------|--------|
| PuLID-Flux node ComfyUI | ❌ À installer | git clone + modèles (~2.7 GB) |
| Workflow PuLID : ref image → variantes | ❌ À créer | Même visage, poses différentes |
| Intégration dans generate_linkedin_cut.py | ❌ À faire | Option `--image-mode pulid` |

---

## 7. PROCHAINES ACTIONS (priorité)

### Immédiat (cette session)
1. **Viewer : boutons ✓/✗** + fix bug sélection B + right-click B/C vidéo
2. **tracking.json** : module shared/tracking.py + intégration viewer
3. **Voix Ryan warm** : 2 tests CustomVoice avec instruct plus chaud
4. **Post-prod test** : sous-titres + transitions sur Fruits S01E01

### Court terme (prochaine session)
5. Librairie musicale + SFX (téléchargement manuel)
6. Post-prod complète Fruits S01E01 (musique + intro/outro + sous-titres + transitions)
7. Rendus LTX B/C pour les épisodes validés
8. PuLID-Flux installation + test LinkedIn

### Moyen terme
9. Épisodes S01E02 complets (images B/C + LTX + post-prod)
10. Nouvelles voix si Ryan ne convient pas
11. Épisodes S02 (nouveaux scripts)

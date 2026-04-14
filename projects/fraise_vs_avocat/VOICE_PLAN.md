# Plan de production des voix — Les Fruits de l'Amour

## État actuel

| Personnage | Voice ref LOCKED | Versions testées | Pipeline |
|-----------|-----------------|-----------------|---------|
| Fraise | NON | 6 versions (v1-v6 archivées) | VoiceDesign |
| Avocat | NON | 5 tests (customvoice, voicedesign) | VoiceDesign |
| Mangue | NON | 0 | Aucun |
| Citron | NON | 0 | Aucun |
| Cerise | NON | 0 | Aucun |
| Grenadine | NON | 0 | Aucun |

## Problème

VoiceDesign (Qwen3 tts_qwen_raw.py) n'est PAS reproductible entre sessions.
Le même (seed + instruct) peut donner une voix différente la prochaine fois.
Le fichier WAV de référence est la SEULE source de vérité.

Les voix EP03 actuelles (11 WAVs) ont été générées avec VoiceDesign SANS voice ref.
Si on regénère, les voix seront différentes.

## Pipeline cible

```
1. VoiceDesign → générer 3-5 variantes par personnage (seeds différents)
2. Écouter → choisir la meilleure pour chaque personnage
3. LOCK → copier dans voice_samples/ comme voice_ref_{personnage}.wav
4. Clone ICL → utiliser le ref LOCKED pour tous les épisodes
5. JAMAIS regénérer un ref LOCKED
```

## Étapes concrètes

### Phase 1 : Générer les voice refs (4 personnages manquants)

Pour Mangue, Citron, Cerise, Grenadine :
- Kill ComfyUI (libérer VRAM pour TTS)
- Générer 3 variantes par personnage avec des seeds différents
- Texte de test : une réplique typique du personnage (~80-120 chars)
- Sauver dans `segments/voice_samples/voice_test_{personnage}_s{seed}.wav`

### Phase 2 : Écoute et sélection

L'utilisateur écoute chaque variante et choisit la meilleure.
Le viewer devrait permettre cette écoute (player audio dans la page).

### Phase 3 : LOCK

Copier la variante choisie vers `segments/voice_samples/voice_ref_{personnage}.wav`
Marquer comme LOCKED dans le manifest.
JAMAIS toucher à ce fichier après.

### Phase 4 : Regénérer le TTS avec Clone ICL

Pour chaque épisode, utiliser `clone_icl_all.py` adapté au projet Fruits
(ou `generate_project.py` avec backend=clone au lieu de VoiceDesign).

## Pour Fraise et Avocat

Déjà 6+5 variantes testées dans `_archive/`. L'utilisateur doit choisir
quelle version LOCK parmi les existantes. Pas besoin de regénérer.

## Textes de test suggérés

- **Mangue** : "Mangue est arrivée. Vous pouvez applaudir. Mon nectar c'est du premium."
- **Citron** : "Frère c'est un six seven cette situation. Wallah c'est une dinguerie."
- **Cerise** : "Oh mon dieu c'est trop beau. Ma jumelle a un peu faim mais on va être sages."
- **Grenadine** : "Bienvenue dans la Villa des Fruits. Croyez-moi mes bébés, ça va partir en coulis."

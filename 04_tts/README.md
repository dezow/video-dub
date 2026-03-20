# Brique 4 — TTS + Voice Cloning (Chatterbox)

## Installation

```bash
# Depuis la racine du repo, venv activé
bash 04_tts/install_chatterbox.sh
```

Le script gère l'ordre d'installation et le repinning des versions pour éviter les conflits avec les briques 01-03 (Demucs, faster-whisper, NLLB-200).

> **Note Gradio** : Chatterbox installe Gradio comme dépendance (pour sa démo). Cela n'interfère pas avec le pipeline — Gradio n'est pas importé par `tts.py`.

## Usage

```bash
python 04_tts/tts.py \
  --translated workspace/intermediate/test01/translated_en.json \
  --reference  workspace/input/ref_voice.wav \
  --tgt-lang   en \
  --job-id     test01
```

## Paramètres Chatterbox

| Paramètre | Défaut | Plage conseillée | Effet |
|-----------|--------|-----------------|-------|
| `--exaggeration` | 0.5 | 0.3 – 0.7 | Expressivité / prosodie. Monter = plus dramatique. |
| `--cfg-weight` | 0.5 | 0.4 – 0.7 | Fidélité à la voix de référence. Monter = plus proche de la ref. |

## Voix de référence — conseils

- Durée idéale : **10 à 20 secondes**
- Audio **propre** : pas de bruit de fond, pas de musique, pas d'écho
- Débit naturel, phrase complète (éviter les fragments)
- Si votre fichier est bruité :
  ```bash
  ffmpeg -i ref_dirty.wav -af "afftdn=nf=-25,loudnorm" ref_clean.wav
  ```

## Stratégie anti-hallucination

Chatterbox peut produire des répétitions ou du charabia si le texte d'un appel `generate()` est trop long (>~220 caractères).

Corrections appliquées dans `tts.py` :

| # | Problème | Solution |
|---|----------|----------|
| A | Un segment du JSON = tout le texte en une fois | Synthèse **segment par segment** |
| B | Segments > 220 chars = instabilité | Découpage automatique aux frontières de phrases |
| C | Sauts temporels entre segments ignorés | Silences proportionnels aux gaps JSON |
| D | Chunks audio < 50 ms = artefacts | Post-filtrage automatique |

### Si les hallucinations persistent

1. Baisser `--exaggeration` à **0.3**
2. Inspecter `translated_<lang>.json` : un segment très long (>300 chars) ? Coupez-le à la main
3. Tester avec une référence plus courte et plus propre (8-12 s)

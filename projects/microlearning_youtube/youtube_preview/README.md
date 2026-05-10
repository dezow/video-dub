# YouTube preview — DA experiments

Mockup de la chaîne YouTube tel qu'un visiteur la verrait. Sert à itérer sur la
direction artistique de la chaîne (nom, banner, profile pic, palette, layout
homepage, thumbnails) **avant** la publication réelle.

Pattern inspiré du mode sosie Instagram (`projects/sosie_instagram/` +
`viewer/pages/sosie_instagram.py`).

## Structure

```
youtube_preview/
├── README.md                        # ce fichier
├── active_variant.txt               # nom du variant courant (1 ligne)
├── variants/
│   ├── _archive/                    # variants abandonnés (jamais delete)
│   ├── v1_doodle_minimal/           # variant initial
│   │   ├── channel.json             # tous les champs customisables
│   │   ├── overrides.json           # OPTIONNEL — overrides per-épisode
│   │   └── assets/
│   │       ├── profile_pic.png      # 800×800 (rendu rond ~98 px dans le viewer)
│   │       ├── banner.png           # 2560×1440, safe area centrée 1546×423
│   │       └── thumbnails/
│   │           ├── v02_dopamine.png # 1280×720
│   │           └── …                # 1 par épisode du projet
│   └── v2_<autre_DA>/               # à dupliquer quand on veut comparer
└── _shared/                         # ressources réutilisables entre variants
```

## Mode d'emploi

1. **Éditer le `channel.json` du variant courant** (champs auto-documentés via
   leurs descriptions).
2. **Lancer le viewer** : `python storyboard_viewer.py --port 8765`
3. **Ouvrir** : `http://localhost:8765/youtube?project=microlearning_youtube&variant=v1_doodle_minimal`
4. **Recharger** la page après chaque édition de `channel.json` pour voir le rendu.

Pour comparer 2 variants côte à côte :
`http://localhost:8765/youtube/compare?project=microlearning_youtube&variants=v1_doodle_minimal,v2_xxx`

## Champs `channel.json`

Tout est documenté inline dans le JSON via des clés `_doc_*`. Sections :

| Section | Sert à |
|---|---|
| `identity` | Nom de chaîne, handle, tagline |
| `branding` | Profile pic, banner, couleurs, style thumbnails |
| `stats_displayed` | Subs / vidéos / vues affichées (fakeable pour preview) |
| `about` | Description courte+longue, email, links, country, topics |
| `homepage_layout` | Vidéo featured, sections de la home (videos récentes, playlists) |
| `video_card_style` | Aspect thumbnail, overlay durée, lignes titre |

## Overrides per-épisode (`overrides.json`, optionnel)

Chaque script `scripts/script_v0X_*.json` contient déjà
`title` / `description_template` / `hashtags` / `thumbnail_concept`. L'overrides
ne sert qu'à **tester une variante de meta sans toucher au script source**. Si
un champ n'est pas surchargé → fallback automatique sur le script.

## Règles

- **Ne jamais supprimer** : un variant abandonné part dans `_archive/`
- **Tout sous git** : channel.json + assets/ sont commités (≤ 10 Mo / variant)
- **Pas de code de génération ici** : les thumbnails sont générées par
  `scripts/generators/generate_youtube_thumbnails.py` (à venir)

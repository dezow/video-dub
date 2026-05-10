# List-card renderer — système réutilisable

Génère les **cartes de transition de section** type SimpleMindMap
("1. They Overanalyze Simple Things"), avec :

1. **Fond pattern animé** (grid / dots / diagonal / hexagons / waves / crosses)
2. **Texte sur bandes coloured** (couleur DA = orange `#FF6A00` pour Petit Malin)
3. **Animation par slide** du pattern (loop seamless)

Pas de GenAI. Tout est en code (PIL + ffmpeg). Reproductible bit-pour-bit
via le manifest JSON.

## Architecture

```
shared/list_card_renderer.py        # module : ListCardSpec + render_*
scripts/generators/generate_list_cards.py   # CLI batch (par épisode)
viewer/pages/list_cards.py          # /list_cards?project=...&episode=...
viewer/pages/thumbnails_compare.py  # /thumbnails/compare?project=...
```

## Outputs (par carte)

```
projects/<proj>/segments/<ep>/list_cards/
    technique_1_poster.png       (1 frame statique pour preview)
    technique_1.mp4              (loop animé seamless, ~50-200 KB)
    technique_1_manifest.json    (tous les params → reproductibilité)
```

## Manifest schema

```json
{
  "name": "technique_1",
  "spec": {
    "text": "Technique numéro un : le jeûne dopaminergique réaliste.",
    "pattern": "grid",
    "accent_color": "#FF6A00",
    "bg_color": "#131312",
    "line_color": "#262626",
    "text_color": "#FFFFFF",
    "size": [1920, 1080],
    "fps": 30,
    "duration_s": 2.5,
    "pattern_period_px": 80,
    "pattern_speed_px_per_loop": 80,
    "pattern_angle_deg": 0.0,
    "text_padding_px": [28, 14],
    "text_band_radius_px": 12
  },
  "renderer_version": 1
}
```

## Patterns disponibles

| key | description | mp4 size typique |
|---|---|---:|
| `grid` | grille rectangulaire (default, match SMM) | ~50 KB |
| `dots` | polka dots espacés | ~55 KB |
| `diagonal` | bandes diagonales | ~90 KB |
| `hexagons` | nid d'abeilles | ~160 KB |
| `waves` | sinusoïdes horizontales | ~200 KB |
| `crosses` | petits + scattered | ~55 KB |

## Animation

- Pattern translate de `pattern_speed_px_per_loop` au total sur `n_frames`
  (= duration_s × fps). Si `speed` == `period`, le pattern revient
  exactement à son point de départ → loop sans saut visuel.
- Direction : `pattern_angle_deg` (0° = →, 90° = ↓, 45° = diagonale)
- `pattern_speed_px_per_loop` peut être ajusté pour vitesse perçue.

## CLI usage

```bash
# Générer toutes les list-cards d'un épisode (auto-détection des shots
# "Technique numéro X / 1. / Étape 2", etc.)
python scripts/generators/generate_list_cards.py --episode v02_dopamine

# Tester plusieurs patterns côte à côte (chaque card × chaque pattern)
python scripts/generators/generate_list_cards.py --episode v02_dopamine \
    --pattern grid,dots,hexagons

# Carte ad-hoc en dehors d'un script
python scripts/generators/generate_list_cards.py \
    --text "1. La règle des 5 minutes" \
    --output-dir /tmp/test --name test1 \
    --pattern diagonal
```

## Tagging dans le script JSON

Les cards sont auto-détectées par 3 heuristiques (priorité décroissante) :

1. **Marker explicite** : ajoute `"is_list_card": true` au shot
2. **Section nommée** : section commençant par `technique_`, `etape_`, `step_`,
   `raison_` → 1ère shot de la section devient la card
3. **Regex sur le texte** : "1.", "1)", "1:", ou "Technique numéro un",
   "Étape 1", "Raison N°…", etc.

## Viewer pages

- **`/list_cards?project=microlearning_youtube&episode=v02_dopamine`**
  Grille des cartes générées (poster + MP4 autoplay/loop) avec specs visibles.
- **`/thumbnails/compare?project=microlearning_youtube`**
  Tableau N variants × M épisodes pour comparer les thumbnails côte-à-côte.

## Décisions DA

- **Couleur fond** : noir profond `#131312` (sample exact du SMM)
- **Couleur lignes** : `#262626` (un peu plus clair que le bg, lisible mais discret)
- **Couleur accent** : `#FF6A00` (orange Petit Malin, vs jaune `#FCCC0E` de SMM)
- **Couleur texte** : blanc pur `#FFFFFF` (max contraste sur orange)
- **Padding band** : 28px H / 14px V (testé visuellement, équilibre lisibilité / poids)
- **Border radius** : 12px (matche le rounded de SMM, pas trop dur)
- **Period grille** : 80px (assez grand pour être lisible à 1920×1080, assez serré pour densité)
- **Speed pattern** : 80px par loop = 1 cellule entière → loop seamless invisible
- **Duration loop** : 2.5s par défaut (peut tourner en boucle pendant 5-10s d'audio)

## À itérer

- [ ] Tester d'autres couleurs de bandes (ex : noir + texte orange, inverse SMM)
- [ ] Pattern hybrides (grid + dots overlay)
- [ ] Variation de speed selon longueur du texte (texte long = pattern plus lent)
- [ ] Effet "reveal" : le band apparaît mot par mot (animation progressive)
- [ ] Version verticale (1080×1920) pour Shorts

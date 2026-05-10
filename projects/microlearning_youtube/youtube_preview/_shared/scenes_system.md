# Scene renderer — système de composition image + texte + transitions

Génère les **scènes** d'un épisode au pattern SimpleMindMap : fond blanc fixe,
image + texte sur des **calques séparés** qui apparaissent et disparaissent
avec **fade + slide** (et autres transitions disponibles).

Pas de GenAI. Tout est composé en code (PIL + ffmpeg). Reproductible
bit-pour-bit via le manifest JSON.

## Architecture

```
shared/scene_renderer.py             # module : SceneSpec + render_scene
scripts/generators/generate_scenes.py # CLI batch (par épisode)
viewer/pages/scenes.py               # /scenes?project=...&episode=...
```

## Outputs (par scène)

```
projects/<proj>/segments/<ep>/scenes/
    shot_001_text_below_poster.png       (1 frame statique mid-hold)
    shot_001_text_below.mp4              (video durée scene complète)
    shot_001_text_below_manifest.json    (tous les params → reproductibilité)
```

## SceneSpec — paramètres

```python
SceneSpec(
    text="Tu te réveilles. T'as pas envie de te lever.",
    image_path="path/to/shot_01_flux_F.png",
    layout="text_below",                  # 7 layouts au choix
    duration_s=3.2,                       # = durée audio shot

    bg_color="#FFFFFF",                   # fond blanc fixe
    text_color="#0F0F0F",
    accent_color="#FF6A00",

    enter_transition="fade_slide_up",     # 7 transitions
    exit_transition="fade_slide_up",
    enter_duration_s=0.5,
    exit_duration_s=0.35,
    enter_easing="ease_out",              # ease_out / ease_in / ease_in_out / linear
    exit_easing="ease_in",
    slide_distance_px=80,

    image_enter_offset_s=0.0,             # image entre immédiatement
    text_enter_offset_s=0.10,             # texte entre 100ms après l'image
)
```

## 7 layouts disponibles

| Key | Image slot | Text slot | Usage |
|---|---|---|---|
| `text_below`         | Top 56% | Bottom 28% | **Default** (image héro + caption) |
| `image_below`        | Bottom 56% | Top 28% | Texte d'intro suivi de l'illustration |
| `text_left`          | Right 45% | Left 40% | Concept côte-à-côte (texte = guide) |
| `text_right`         | Left 45% | Right 40% | Concept côte-à-côte (image = guide) |
| `full_image`         | Plein cadre | — | Pour les shots où l'image parle seule |
| `text_overlay_top`   | Plein cadre | Bandeau haut 20% | Texte par-dessus image |
| `text_overlay_bottom`| Plein cadre | Bandeau bas 20% | Sous-titre style |

## 7 transitions disponibles

| Key | Effet |
|---|---|
| `fade_slide_up` (default) | Opacité 0→1 + monte de +80px à 0 (apparait par le bas) |
| `fade_slide_down` | Opacité 0→1 + descend de -80px à 0 (apparait par le haut) |
| `fade` | Opacité seulement, sans déplacement |
| `scale` | Zoom 0.92 → 1.0 + opacité |
| `slide_left` | Glisse de la droite vers position normale |
| `slide_right` | Glisse de la gauche vers position normale |
| `none` | Apparaît instantanément |

## Easing curves

`enter_easing="ease_out"` = vif au début, doux à la fin (entrée naturelle)
`exit_easing="ease_in"` = doux au début, accélère à la fin (sortie élégante)

Combiné, ça donne le rendu SMM : l'élément "tombe" en place puis "s'évade"
en accélérant. C'est cette signature qui rend le tout vivant sans être
brusque.

## Layer offsets (asymétrie)

`image_enter_offset_s=0.0` + `text_enter_offset_s=0.10` :
l'image entre **avant** le texte (par défaut décalage 100ms). Pour un effet
"révélation par l'image" on peut inverser : `image_enter_offset_s=0.20` et
`text_enter_offset_s=0.0` → le texte arrive en premier puis l'image se révèle.

## CLI usage

```bash
# Smoke test : 5 shots de v02 en layout cyclique
python scripts/generators/generate_scenes.py --episode v02_dopamine --limit 5

# Tous les shots de v02 (109 shots, ~5 min de render)
python scripts/generators/generate_scenes.py --episode v02_dopamine

# 1 shot précis avec layout forcé
python scripts/generators/generate_scenes.py --episode v02_dopamine \
    --shots 39 --layout text_left

# Customiser les transitions
python scripts/generators/generate_scenes.py --episode v02_dopamine --limit 8 \
    --enter-transition scale --exit-transition fade
```

## Layout cyclique par défaut

Pour éviter la monotonie visuelle, le générateur batch alterne entre layouts
avec ce cycle (basé sur l'analyse SMM) :

```
text_below → text_below → text_right → text_below →
text_left  → text_below → full_image → text_below
```

= 1 layout différent toutes les 2-3 shots, avec `text_below` comme ancre dominante.

## Décisions DA

| Élément | Valeur | Rationale |
|---|---|---|
| Fond | `#FFFFFF` blanc pur | Match SMM exact, le doodle ressort net |
| Couleur texte | `#0F0F0F` quasi-noir | Contraste max sur blanc, jamais 100% noir (trop sec) |
| Police | Poppins Bold | Cohérent avec banner / list cards / thumbnails |
| `enter_duration_s` | 0.5 s | Assez long pour être perçu, court pour ne pas alourdir |
| `exit_duration_s` | 0.35 s | Plus court que enter (la sortie doit être plus discrète) |
| `slide_distance_px` | 80 px | ~7% de la hauteur 1080 — visible sans être agressif |
| `text_enter_offset_s` | 0.10 s | L'image arrive d'abord (ancre visuelle), texte suit |

## À itérer

- [ ] Auto-pick du layout selon `shot.section` (hook = full_image, technique = text_left, etc.)
- [ ] Auto-detect des **mots-clés** dans le texte → highlight orange (comme thumbnails)
- [ ] Ajouter rotation 3D légère (perspective) sur certains shots
- [ ] Mode vertical 1080×1920 pour Shorts
- [ ] Inversion enter/exit pour certains shots (image sort par le HAUT pour suggérer "évacuation mentale")

## Lineage

- Renderer créé : 2026-05-10
- Inspiré de SimpleMindMap, observation des layers + transitions
- Polices et couleurs partagés avec list cards / thumbnails (cohérence DA)

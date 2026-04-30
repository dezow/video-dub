# PuLID/RefLatent reference images — intake

## Structure

- `v1/` (legacy, fichiers à la racine du dir) : 3 refs initiales 27/04/2026, web-compressed (0.9-1.1 MP, 80-120 KB), images presse Closer + sosie PurePeople
- `v2/` : 2nd batch (29/04/2026), refs fournies par user après audit "rendus étranges"

## Convention de nommage

```
refN_{source}_{quality_tag}.{ext}

  N           = numéro séquentiel (1, 2, 3...)
  source      = origine (closer, getty, instagram-real, custom)
  quality_tag = highres / webres / thumb / portrait / event-flash / studio
  ext         = jpg, png, webp
```

Exemples :
- `ref1_getty_highres-studio.jpg`
- `ref2_official_print-quality.png`
- `ref3_user-provided_4k-frontal.jpg`

## Audit qualité (29-30/04/2026)

### v1 — leçons retenues

| Issue | Conséquence |
|-------|-------------|
| Refs web-compressées (~1 MP) | Face embedding moins précis, traits flous |
| Lumière paparazzi event (jaune chaude) | Tout le rendu prend une teinte orangée |
| Maquillage soutenu (eye-liner, cils chargés) | Le maquillage se "bake" dans l'embedding et apparaît sur les refs |
| Pas de version studio neutre | Pas de baseline propre pour isoler l'identité de l'éclairage |

### Pour v2 — critères qualité

✅ Format : ≥2 MP, idéalement 4K+, peu compressé (PNG ou JPG quality≥90)
✅ Lumière : neutre, diffuse, pas de flash direct, pas de tonalité chromatique forte
✅ Cadrage : portrait frontal ou 3/4, visage occupant 50%+ de l'image
✅ Maquillage : minimal, naturel
✅ Background : neutre, uniforme (pas d'ambiance événementielle)
✅ Plusieurs angles si possible (frontal + 3/4) pour cross-validation

## Manifest auto

Chaque ref ajouté dans v2/ doit avoir un manifest sidecar `refN_*.manifest.json` :
```json
{
  "ref_id": "v2_ref1",
  "filename": "ref1_getty_highres-studio.jpg",
  "source_url": "https://...",
  "downloaded_at": "2026-04-30T...",
  "pixel_dimensions": [width, height],
  "file_size_kb": 0,
  "lighting_tag": "studio_neutral",
  "expression_tag": "frontal_neutral",
  "makeup_tag": "minimal",
  "test_jobs": [],
  "notes": ""
}
```

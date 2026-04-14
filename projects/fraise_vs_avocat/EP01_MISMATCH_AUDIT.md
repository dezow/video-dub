# EP01 Image-Speaker Mismatch Audit

**Episode:** s01e01 — Bienvenue dans la Villa
**Total shots:** 77 (25 scenes)
**Mismatched shots:** 21 (27.3%)
**Date:** 2026-04-14

## Problem

EP01 uses scene-level images (`scene_NN_A/B/C.png`). Multi-speaker scenes show only the scene's primary character. When a different speaker talks, the displayed image is wrong (e.g., Fraise speaks but Grenadine's face is shown).

## Mismatch Table

| Shot | Scene | Speaker | Image Shows | Character Card (config.json) | Seeds A/B/C | Line Text (excerpt) |
|------|-------|---------|-------------|------------------------------|-------------|---------------------|
| 4 | 2 | **fraise** | grenadine | Strawberry, red head, green leaf crown, green eyes, pink mini dress, gold earrings | 555/655/755 | "Putain c'est magnifique ici..." |
| 6 | 2 | **fraise** | grenadine | (same as above) | 555/655/755 | "L'amour. Enfin j'espere..." |
| 11 | 4 | **mangue** | grenadine | Mango, orange-red head, golden highlights, amber eyes, gold lame dress | 557/657/757 | "Mangue est arrivee. Vous pouvez applaudir." |
| 13 | 4 | **mangue** | grenadine | (same as above) | 557/657/757 | "Mangue connait. Mangue est venue montrer..." |
| 18 | 6 | **citron** | grenadine | Lemon, yellow head, green leaf antennae, dark eyes, neon green hoodie, AirPod | 558/658/758 | "Moi ? Le spectacle. J'suis la en touriste..." |
| 20 | 6 | **citron** | grenadine | (same as above) | 558/658/758 | "J'suis sur Twitch. Enfin, j'essaye..." |
| 25 | 8 | **cerise** | grenadine | Cherry pair, glossy dark red head, twin on shoulder, white crop top, red skirt | 559/659/759 | "Oh mon dieu, merci, c'est trop gentil..." |
| 27 | 8 | **cerise** | grenadine | (same as above) | 559/659/759 | "C'est ma jumelle. Elle dort beaucoup..." |
| 32 | 10 | **avocat** | grenadine | Avocado, dark green head, brown pit mark, leather jacket, gold chain, gold tooth | 556/656/756 | "Bonsoir mesdames. L'homme est arrive..." |
| 34 | 10 | **avocat** | grenadine | (same as above) | 556/656/756 | "Comme un roi dans son chateau..." |
| 36 | 10 | **mangue** | grenadine | Mango (see shot 11) | 557/657/757 | "Pas mal." |
| 37 | 10 | **fraise** | grenadine | Strawberry (see shot 4) | 555/655/755 | "Il a de la confiance en lui, c'est sur." |
| 38 | 10 | **cerise** | grenadine | Cherry pair (see shot 25) | 559/659/759 | "Oh mon dieu il est grand." |
| 39 | 10 | **citron** | grenadine | Lemon (see shot 18) | 558/658/758 | "Frere il a fait un tour sur lui-meme. Un TOUR." |
| 48 | 14 | **mangue** | avocat | Mango (see shot 11) | 557/657/757 | "C'est toi. Mangue a besoin de beaucoup d'espace." |
| 54 | 17 | **mangue** | grenadine | Mango (see shot 11) | 557/657/757 | "Mangue va dans le jacuzzi..." |
| 59 | 19 | **mangue** | avocat | Mango (see shot 11) | 557/657/757 | "T'as quand meme ose dire ca." |
| 61 | 19 | **fraise** | avocat | Strawberry (see shot 4) | 555/655/755 | "Ah, vous etes la. Cool." |
| 62 | 19 | **mangue** | avocat | Mango (see shot 11) | 557/657/757 | "Plus on est de fous, plus Mangue s'amuse." |
| 68 | 22 | **fraise** | cerise | Strawberry (see shot 4) | 555/655/755 | "Nan nan ca va." |
| 70 | 22 | **fraise** | cerise | Strawberry (see shot 4) | 555/655/755 | "Quoi ? T'as vu quoi ?" |

## Mismatch Breakdown by Wrong Character Shown

| Image Shows | Count | Affected Speakers |
|-------------|-------|-------------------|
| grenadine | 16 | fraise (4), mangue (4), citron (3), avocat (2), cerise (2), mangue (1) |
| avocat | 4 | mangue (3), fraise (1) |
| cerise | 1 | fraise (1) |

Grenadine is the host/interviewer in scenes 2, 4, 6, 8, 10, 17. These are all interview/accueil scenes where the scene image shows Grenadine but other characters also speak.

## Affected Scenes Summary

| Scene | Type | Primary Char | Mismatched Speakers | Mismatch Count |
|-------|------|-------------|---------------------|----------------|
| 2 | Accueil Fraise | grenadine | fraise | 2 |
| 4 | Accueil Mangue | grenadine | mangue | 2 |
| 6 | Accueil Citron | grenadine | citron | 2 |
| 8 | Accueil Cerise | grenadine | cerise | 2 |
| 10 | Accueil Avocat | grenadine | avocat, mangue, fraise, cerise, citron | 6 |
| 14 | Diner | avocat | mangue | 1 |
| 17 | Transition Jacuzzi | grenadine | mangue | 1 |
| 19 | Le Jacuzzi | avocat | mangue, fraise | 3 |
| 22 | Cerise Manipule | cerise | fraise | 2 |

## Character Cards Reference (from config.json)

### fraise (image_seed=555)
An anthropomorphic strawberry with a smooth red strawberry-shaped head, small green leaf crown on top, large expressive green cartoon eyes with long black eyelashes. Humanoid female body with red-tinted skin showing subtle seed texture, generous voluptuous curves, tiny waist, wide hips. Sparkly pink mini dress, gold hoop earrings, pink stiletto heels, gold anklet bracelet. Her face is very expressive and dramatic with a small cute nose.

### avocat (image_seed=556)
An anthropomorphic avocado with a smooth dark green avocado-shaped head, a flat circular brown marking on the forehead like a natural birthmark, small confident brown eyes. Stocky broad-shouldered humanoid male body with green-tinted skin, thick muscular arms, wide chest. Black leather biker jacket with gold studs, thick gold chain necklace, aviator sunglasses pushed up on head, small gold tooth visible when he smirks. Permanent charming smirk.

### mangue (image_seed=557)
An anthropomorphic mango with a smooth gradient orange-to-red mango-shaped head, golden highlights on the cheeks, large sultry amber eyes with thick black lashes and gold eyeshadow. Humanoid female body with golden-orange tinted skin, extremely generous hourglass figure, voluptuous curves, wide hips, tiny waist, thick thighs. Tight gold lame bodycon dress that barely reaches mid-thigh, chunky gold bracelets on both wrists, gold belly chain visible at the waist, platform gold heels. Lips always slightly parted in a pouty expression.

### citron (image_seed=558)
An anthropomorphic lemon with a smooth bright yellow lemon-shaped head, two small green leaves on top like antennae, large round dark eyes with permanent skeptical raised eyebrow, thin sarcastic mouth twisted in a smirk. Humanoid male body with pale yellow skin, lean but toned, narrow waist, slightly shorter than other characters. Oversized neon green hoodie with hood down, white sneakers, one AirPod visible in left ear, phone always in hand. Posture slouched and unbothered.

### cerise (image_seed=559)
An anthropomorphic cherry pair connected by a green stem — only the main cherry has a face. Main cherry has a smooth glossy dark red cherry-shaped head, the second smaller cherry hangs behind her shoulder like a silent twin with tiny closed eyes. Large innocent round dark eyes with thick black lashes, small rosebud mouth that always looks surprised. Humanoid female body with dark red tinted glossy skin, petite but curvy, generous proportions on a small frame, doll-like figure. White crop top with cherry print, red pleated mini skirt, white knee-high boots, small quilted red handbag.

### grenadine (image_seed=560)
An anthropomorphic pomegranate with a smooth deep garnet-red pomegranate-shaped head, a small golden crown-like calyx on top, warm confident brown eyes with subtle gold eyeliner. Humanoid female body with deep red-tinted skin, elegant and toned, not overly curvy. Fitted deep red dress with a slit, small gold hoop earrings, black stiletto heels, a microphone always in her right hand. Her expression is warm but knowing.

## Overnight Generation Plan

### Command

```bash
python scripts/batch/generate_fruits_images.py --episode s01e01 --seeds 3
```

This generates per-line images (`line_NNN_speaker_A/B/C.png`) for ALL 77 shots using the speaker's character card + scene context hints. The 21 mismatched shots get correct speaker images; the 56 non-mismatched shots also get per-line images (for visual consistency).

**Alternatively**, to generate ONLY the 21 mismatched lines, a filtered run would be needed (script modification required).

### Expected Output

| Metric | Value |
|--------|-------|
| Total per-line images (full run) | 77 shots x 3 seeds = **231 images** |
| Mismatch-only images (targeted) | 21 shots x 3 seeds = **63 images** |
| Model | flux2_dev_fp8mixed.safetensors |
| Text encoder | mistral_3_small_flux2_fp8.safetensors |
| Resolution | 720x1280 (9:16) |
| Steps | 20 |
| CFG | 3.5 |
| Estimated time (per image) | ~15-20s on RTX 3090 |
| Estimated total time (63 images) | ~16-21 min |
| Estimated total time (231 images) | ~58-77 min |

### Seed Mapping

| Variant | Offset | fraise | avocat | mangue | citron | cerise | grenadine |
|---------|--------|--------|--------|--------|--------|--------|-----------|
| A | +0 | 555 | 556 | 557 | 558 | 559 | 560 |
| B | +100 | 655 | 656 | 657 | 658 | 659 | 660 |
| C | +200 | 755 | 756 | 757 | 758 | 759 | 760 |

### Output Naming

Per-line images are named: `line_{NNN}_{speaker}_{A/B/C}.png`

Examples for the 21 mismatched shots:
- `line_003_fraise_A.png` (shot 4, 0-indexed=3)
- `line_003_fraise_B.png`
- `line_003_fraise_C.png`
- `line_005_fraise_A.png` (shot 6, 0-indexed=5)
- `line_010_mangue_A.png` (shot 11, 0-indexed=10)
- ...

Note: The script uses 0-indexed line numbers for filenames (`line_000` = shot 1).

## EP08 Additional Mismatch: Shot 12

| Shot | Scene | Speaker | Image Shows | Notes |
|------|-------|---------|-------------|-------|
| 12 | 6 | **avocat** | fraise+avocat (dual) | Scene 6 is the unique couple confessional — the image_prompt explicitly includes BOTH fraise and avocat together. This is a **soft mismatch**: the image does show avocat, but it also shows fraise. When avocat speaks in shot 12, the dual image is displayed. This is acceptable for a couple scene but inconsistent with the per-speaker approach used elsewhere. |

**EP08 Scene 6 image_prompt includes:** "On the left, an anthropomorphic strawberry [...] On the right, an anthropomorphic avocado [...] They sit together, her head slightly tilted toward him."

**Recommendation:** This dual-character scene is intentional and may not need per-line images. If consistency is desired, generate:
- Shot 11 (fraise): close-up of fraise in gold dress, confessional, reluctant smile
- Shot 12 (avocat): close-up of avocat, confessional, genuine smile, no smirk

This would add 2 shots x 3 seeds = 6 images to the overnight batch.

## Pre-Generation Checklist

- [ ] Kill ComfyUI if running other tasks (GPU exclusivity)
- [ ] Verify `flux2_dev_fp8mixed.safetensors` in `workspace/.cache/comfyui/checkpoints/`
- [ ] Verify `mistral_3_small_flux2_fp8.safetensors` in `workspace/.cache/comfyui/clip/`
- [ ] Verify `flux2-vae.safetensors` in `workspace/.cache/comfyui/vae/`
- [ ] Run `bash launch_comfyui.sh` and confirm server ready
- [ ] Run with `--dry-run` first to confirm work list
- [ ] Ensure SSD has sufficient space (~500MB for 231 images, ~140MB for 63 images)

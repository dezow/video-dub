# Lineage & Tracking Audit -- fraise_vs_avocat -- 14 April 2026

Audit performed by automated agent. Read-only; no files modified.

---

## 1. tracking.json Integrity

**File:** `projects/fraise_vs_avocat/tracking.json`
**Last updated:** 2026-04-14T14:53:31

### Structure

4 episodes tracked: s01e01, s01e02, s01e03, s01e04.
Episodes s01e05 through s01e08 have NO tracking entries despite s01e05 having 3 images on disk.

### CRITICAL -- s01e01 video file references are BROKEN

tracking.json references these video files in s01e01:

| Line | File path in tracking | Exists on disk? |
|------|----------------------|-----------------|
| 1 | `segments/s01e01/001_fraise_ltx_v5.mp4` | **NO** -- moved to `_archive/` |
| 9 | `segments/s01e01/009_fraise_ltx_v5.mp4` | **NO** -- moved to `_archive/` |
| 8 | `segments/s01e01/008_avocat_ltx_v5.mp4` | **NO** -- moved to `_archive/` |

All 10 v5 MP4 files for s01e01 now reside in `segments/s01e01/_archive/` (confirmed present there). The tracking paths were never updated after the archive migration. **Any viewer or tool resolving these paths will get file-not-found.**

### ISSUE -- s01e02 line 0 missing selected_image / selected_image_file

Line 0 has `verdict_A_image: approved` and `verdict_A_image_file: segments/s01e02/scene_01_A.png` but lacks `selected_image` and `selected_image_file` keys. Compare to line 1 which has both. This line's approval is recorded but the selection is incomplete.

### ISSUE -- s01e04 lines missing image file paths

All s01e04 lines have `selected_image` (A or C) and verdict timestamps from today (14:13-14:14), but NONE have `verdict_A_image_file` or `selected_image_file` paths. There is no way to trace which physical file was selected.

Example: line 3 says `selected_image: A, verdict_A_image: approved` but no file path recorded. The implied file would be `scene_02_A.png` based on the script (scene 2, variant A), but this mapping is not explicit.

### ISSUE -- s01e04 null verdicts

- Line 8: `verdict_C_image: null` (timestamp 14:13:34) -- cleared/reset verdict
- Line 9: `verdict_A_image: null` (timestamp 14:13:39) -- cleared/reset verdict

Null verdicts with timestamps suggest verdicts were intentionally cleared but the null values pollute the tracking schema.

### ISSUE -- s01e03 deprecated_images contains non-existent path

`deprecated_images` for s01e03 contains `"test.png"` which does NOT exist on disk at any location under s01e03.

### OK -- s01e01 deprecated_images

All 17 paths in s01e01 `deprecated_images` verified present in `_archive/`:
- 10 lastframe PNGs (000-009)
- 7 scene PNGs (scene_01 through scene_07)

### OK -- s01e02 deprecated_images

Spot-checked 9 of 37 paths; all exist in `_archive/`. Archive contains 112 files total.

### No duplicate selected images

Checked s01e02 and s01e03 selected_image_file values -- each line references a unique file. No two lines select the same image.

---

## 2. Image Manifests

### s01e01 -- `_image_manifest.json`

| Field | Value | Status |
|-------|-------|--------|
| model | flux2_dev_fp8mixed.safetensors | OK |
| text_encoder | mistral_3_small_flux2_fp8.safetensors | OK |
| vae | flux2-vae.safetensors | OK |
| steps | 20 | OK |
| cfg | 3.5 | OK |
| resolution | 720x1280 | OK -- matches config.json |
| n_images | 75 | OK -- 75 scene_XX_Y.png on disk (25 scenes x 3 variants A/B/C) |
| generated_at | 2026-04-14T08:02 | OK -- all files dated April 14 |

Also has older `image_manifest.json` (7-scene format, pre-vB). This is a legacy manifest that references `scene_01.png` through `scene_07.png` (now in _archive). Not current.

### s01e02 -- `_image_manifest.json`

| Field | Value | Status |
|-------|-------|--------|
| n_images | 21 | OK -- 21 scene_XX_Y.png on disk (7 scenes x 3 variants) |
| generated_at | 2026-04-14T09:17 | OK |
| Same model/params as s01e01 | | OK |

Also has legacy `scene.png` (1.3 MB, dated March 31).

### s01e03 -- `_image_manifest.json`

| Field | Value | Status |
|-------|-------|--------|
| n_images | 18 | **MISMATCH** -- 18 scene_XX_Y.png + 6 line_XXX_speaker_Y.png = 24 generated images on disk |
| generated_at | 2026-04-14T14:30 | Manifest generated before the line_* images (14:36-14:53) |

The manifest only accounts for the 18 scene-level images (6 scenes x 3 variants). The 6 line-level images (`line_000_citron_{A,B,C}.png`, `line_001_citron_{A,B,C}.png`) were generated later and **not reflected in the manifest**. The manifest needs updating after the line-image generation pass.

### s01e04 -- `_image_manifest.json`

| Field | Value | Status |
|-------|-------|--------|
| n_images | 21 | OK -- 21 scene_XX_Y.png on disk (7 scenes x 3 variants) |
| generated_at | 2026-04-14T11:33 | OK |

### s01e05 -- NO manifest

3 images on disk (`scene_01_A.png`, `scene_01_B.png`, `scene_01_C.png`) but **no _image_manifest.json**. Incomplete generation (only 1 of 6 scenes generated).

### s01e06, s01e07, s01e08 -- empty directories

Directories exist (created April 14 03:09) but contain no files and no manifests.

---

## 3. Voice Manifests

### s01e01 -- `voice_manifest.json`

Present and detailed. Documents:
- 2 speakers (fraise, avocat) with full parameters (backend, temperature, repetition_penalty, seed)
- 10 audio lines with raw + padded WAV names
- Voice ref selection history (5 versions for fraise, 3 for avocat + 5 voice tests)

**ISSUE:** The voice manifest references raw WAV files (e.g., `000_fraise.wav`) and padded WAV files (e.g., `000_fraise_padded_v5.wav`), but ALL audio files for s01e01 are now in `_archive/`. No WAV files remain in the main s01e01 directory. The manifest file paths are stale.

Voice refs referenced in manifest exist on disk:
- `voice_ref_fraise.wav` -- in `_archive/` (confirmed)
- `voice_ref_avocat.wav` -- in `_archive/` (confirmed)
- All version variants (v2-v6) -- in `_archive/` (confirmed)

### s01e02 -- `voice_manifest.json`

Present. References voice refs "Shared from s00e01_presentation/voice_ref_fraise.wav" and "voice_ref_avocat.wav". Both verified to exist at `segments/s00e01_presentation/`.

### s00e01_presentation -- `voice_manifest.json`

Present. Documents the LOCKED voice references (voice_ref_fraise.wav, voice_ref_avocat.wav). Both files verified present.

### s01e03 -- NO voice manifest

s01e03 has 20 WAV files (raw + padded) and 8 MP4 video segments, but **no voice_manifest.json**. This is a significant lineage gap -- there is no record of which voice model, parameters, or refs were used for these audio files.

### s01e04, s01e05 -- NO voice manifests (no audio files either)

Expected. These episodes only have images so far.

---

## 4. File Integrity

### Zero-byte files

None found across all segment directories. All files have non-zero size.

### Files created today (April 14)

| Episode | PNG | WAV | MP4 | Other |
|---------|-----|-----|-----|-------|
| s01e01 | 75 scene images (03:35-08:02) | 0 | 0 | _image_manifest.json |
| s01e02 | 21 scene images (08:05-09:17) | 0 | 0 | _image_manifest.json |
| s01e03 | 18 scene + 6 line + 8 lastframe = 32 images (09:21-14:53) | 20 WAV (11:56-12:00 raw, padded later) | 8 MP4 (12:24-13:21) | _image_manifest, metadata.json |
| s01e04 | 21 scene images (10:26-11:33) | 0 | 0 | _image_manifest.json |
| s01e05 | 3 scene images (11:37-11:43) | 0 | 0 | none |
| s01e06-08 | 0 | 0 | 0 | dirs created at 03:09 |

**Total assets generated today:** 75+21+32+21+3 = 152 PNG, 20 WAV, 8 MP4, 5 JSON = **185 files**

### Naming convention compliance

| Episode | Expected pattern | Actual | Status |
|---------|-----------------|--------|--------|
| s01e01 | `scene_NN_X.png` (X=A/B/C) | `scene_01_A.png` ... `scene_25_C.png` | OK |
| s01e02 | `scene_NN_X.png` | `scene_01_A.png` ... `scene_07_C.png` | OK |
| s01e03 (scenes) | `scene_NN_X.png` | `scene_01_A.png` ... `scene_06_C.png` | OK |
| s01e03 (lines) | `line_NNN_speaker_X.png` | `line_000_citron_A.png` ... `line_001_citron_C.png` | OK |
| s01e03 (audio) | `NNN_speaker.wav` / `NNN_speaker_padded.wav` | `000_citron.wav` ... `010_fraise.wav` | OK |
| s01e03 (video) | `NNN_speaker.mp4` | `000_citron.mp4` ... `007_fraise.mp4` | OK |
| s01e04 | `scene_NN_X.png` | `scene_01_A.png` ... `scene_07_C.png` | OK |
| s01e05 | `scene_NN_X.png` | `scene_01_A.png` ... `scene_01_C.png` | OK |

### ISSUE -- s01e03 audio incomplete

11 dialogue lines in the vB script, but:
- 11 raw WAV files (000-010) -- OK
- Only 8 padded WAV files (000-007) -- lines 008, 009, 010 have raw audio but NO padded versions
- Only 8 MP4 video segments (000-007) -- lines 008-010 have no video
- Only 8 lastframe PNGs (000-007)

The LTX video generation stopped after line 007. Lines 008-010 (last 3 dialogue lines of s01e03) are audio-only with no video or lastframes.

---

## 5. Archive Integrity

### s01e01/_archive/ -- 90 files

Contains:
- 10 lastframe PNGs (old pipeline)
- 7 scene PNGs (old single-variant format)
- 30 MP4 files (hd, hd_clean, v5 versions for all 10 lines)
- 21 WAV files (padded variants for old + v5 + raw audio)
- 1 voice_ref_fraise_v5.wav
- All voice_ref and voice_test WAV files (12 files)

All deprecated_images paths from tracking verified present.

### s01e02/_archive/ -- 112 files

Contains:
- 23 lastframe PNGs (old pipeline, standard + HD variants)
- 7 scene PNGs (old single-variant format)
- 23 old MP4 segments (without _ltx suffix)
- 10 HD MP4 segments (with _ltx_hd suffix, lines 000-009)
- 23 raw WAV files (old format, short durations)
- 10 padded WAV files
- 10 HD lastframe PNGs

All spot-checked deprecated_images paths verified present.

### s01e03, s01e04, s01e05 -- NO archive directories

No _archive/ subdirectories exist. This is expected for newly generated episodes with no prior versions.

---

## 6. Cross-Reference Summary

### Tracking entries pointing to non-existent files

| Episode | Line | Field | Path | Issue |
|---------|------|-------|------|-------|
| s01e01 | 1 | verdict_A_video_file / selected_video_file | `segments/s01e01/001_fraise_ltx_v5.mp4` | File in _archive/ |
| s01e01 | 9 | verdict_A_video_file / selected_video_file | `segments/s01e01/009_fraise_ltx_v5.mp4` | File in _archive/ |
| s01e01 | 8 | verdict_A_video_file | `segments/s01e01/008_avocat_ltx_v5.mp4` | File in _archive/ |
| s01e03 | - | deprecated_images[0] | `test.png` | File does not exist |

### Tracking entries with incomplete data

| Episode | Line | Issue |
|---------|------|-------|
| s01e02 | 0 | approved but missing `selected_image` and `selected_image_file` |
| s01e04 | all (1,3,4,5,6,7,8,9) | have `selected_image` but no file path fields |
| s01e04 | 8 | `verdict_C_image: null` |
| s01e04 | 9 | `verdict_A_image: null` |

### Episodes with assets but NO tracking

| Episode | Assets on disk | Tracking entry? |
|---------|---------------|-----------------|
| s01e05 | 3 PNG | NO |
| s01e06 | empty dir | NO |
| s01e07 | empty dir | NO |
| s01e08 | empty dir | NO |

### Manifest vs script scene count

| Episode | Script scenes (vB) | Manifest n_images | Images on disk | Match? |
|---------|-------------------|-------------------|----------------|--------|
| s01e01 | 4 scenes / 10 lines -> 25 image groups | 75 (25x3) | 75 scene_*.png | OK |
| s01e02 | 5 scenes / 7 lines -> 7 image groups | 21 (7x3) | 21 scene_*.png | OK |
| s01e03 | 6 scenes / 11 lines -> 6 scenes | 18 (6x3) | 18 scene + 6 line = 24 | MISMATCH (line images not counted) |
| s01e04 | 6 scenes / 10 lines -> 7 image groups | 21 (7x3) | 21 scene_*.png | OK |
| s01e05 | 6 scenes / 11 lines | no manifest | 3 scene_*.png | INCOMPLETE (1/6 scenes) |

---

## 7. Severity Summary

### CRITICAL (blocks production / corrupts lineage)

1. **s01e01 tracking video paths broken** -- 3 lines reference MP4 files that were moved to _archive. Tracking must be updated to point to archive paths or files must be restored.
2. **s01e03 missing voice_manifest.json** -- 20 WAV files and 8 MP4 files with no lineage documentation (model, params, voice refs used).
3. **s01e04 tracking missing all file paths** -- 8 lines have verdicts but no file paths. Lineage cannot be reconstructed from tracking alone.

### HIGH (data inconsistency)

4. **s01e03 _image_manifest n_images=18 but 24 images on disk** -- 6 line-level images generated after manifest was written; manifest needs refresh.
5. **s01e02 line 0 incomplete tracking** -- approved verdict but missing selection fields.
6. **s01e03 deprecated "test.png" does not exist** -- stale entry in deprecated_images array.
7. **s01e03 video generation incomplete** -- lines 008-010 have raw audio but no padded audio, no video, no lastframes.

### LOW (cosmetic / minor)

8. **s01e04 null verdicts** -- lines 8 and 9 have null verdict values that should be cleaned up.
9. **s01e05 has no manifest or tracking** -- 3 images exist but episode is barely started.
10. **s01e06-08 empty directories** -- created but unused. Not an issue per se.
11. **s01e01 voice_manifest references files in main dir** -- all audio files are now in _archive.

---

## 8. Recommended Actions

1. Update s01e01 tracking video paths to include `_archive/` prefix (or restore files from archive to main dir).
2. Create `voice_manifest.json` for s01e03 documenting the TTS parameters used for today's generation.
3. Add file path fields (`verdict_A_image_file`, `selected_image_file`) to all s01e04 tracking lines.
4. Regenerate s01e03 `_image_manifest.json` with n_images=24 (or separate scene vs line counts).
5. Complete s01e03 audio pipeline: generate padded WAV + LTX video for lines 008-010.
6. Add `selected_image` and `selected_image_file` to s01e02 line 0.
7. Remove stale "test.png" from s01e03 deprecated_images.
8. Add tracking entries for s01e05 (and future episodes as images are generated).

---

*Audit completed 2026-04-14. 185 files generated today across 5 episodes. 3 critical, 4 high, 4 low issues found.*

# TODO — work items identified 2026-05-30 session

Generated from the post-session audit. 15 items grouped by priority.
Consumed + closed as we work through them. **Do not let this file
grow stale** — delete entries as fixed, archive the whole file once
all P1 done.

---

## 🔴 P1 — code fixes (gaps with publication risk)

### 1. TTS canon divergence — permanent fix
- **Symptom** : `petitmalin_auto/pipeline/tts_qwen.py::_call_tts` produces `tts_code_sha256=f054d1ad…` ≠ canon production `1ce945f8…` (`scripts/batch/clone_icl_all.py` main repo).
- **Current state** : Documented in `feedback_tts_canon_divergence.md` + tts_qwen.py docstring + PLAYBOOK. Work-around : invoke main repo's `clone_icl_all.py` directly via subprocess.
- **Fix needed** : Refactor `petitmalin_auto/pipeline/tts_qwen.py::_call_tts` to subprocess-invoke `clone_icl_all.py` from main repo end-to-end. Output lands in `segments/<ep>/` via symlink, manifest carries canon `1ce945f8`.
- **Files** : `petitmalin_auto/pipeline/tts_qwen.py` (replace `_call_tts` body) + remove now-unused local helpers.
- **Verification** : Run any auto episode TTS → manifest `tts_code_sha256` must equal canon `1ce945f8…`.
- **Why P1** : Every auto run currently reproduces the v10 audio quality bug.

### 2. AssetDiscovery cascade ZA/ZB/ZC
- **Symptom** : Default `channel_order="ZFEDCBA"` is a string iterated char-by-char. ZA/ZB/ZC (2-char) cannot fit. For v08, if user does not explicitly pick ZA/B/C → cascade falls through to F (legacy).
- **Fix needed** : Convert `channel_order` parameter to `tuple[str,…]`. Default = `("Z","ZA","ZB","ZC","F","E","D","C","B","A")`. Update callers in `shared/asset_discovery.py:selected_image_for_shot` + audit any other ref.
- **Files** : `shared/asset_discovery.py` (1 function + signature change). All callers use positional or default → minimal blast radius.
- **Verification** : v08 shot with NO explicit pick should resolve to ZA (or ZB/ZC) instead of F. Programmatic test via `AssetDiscovery('microlearning_youtube', 'v08_charisme').selected_image_for_shot(1)`.
- **Why P1** : Without this, v08 user pick is mandatory for every shot. With it, the default-ZA cascade gives an OK starting point + user picks deviations only.

### 3. Padding gate at publish
- **Symptom** : Padding default ON in assembler but nothing enforces it stayed in final.mp4 (a `--pad-start 0` debug run could silently publish).
- **Fix needed** : Add check in `POST /api/finalize_episode` handler. Compare `ffprobe(final.mp4).duration` against `(voice_timings.total + 2.0) / speed_factor` tolerance ±0.15s. Set `output_manifest.episodes.<ep>.has_padding=true|false`. Block `ready_to_upload=true` if `has_padding=false`.
- **Alternative simpler** : grep the assemble log for `[padding] Adding`. If missing → flag.
- **Files** : `storyboard_viewer.py` route `/api/finalize_episode` + helper in `shared/video_padding.py::assert_padding_in_mp4()`.
- **Verification** : Manually call finalize on v05 (padded) → pass. Manually run assemble with `--pad-start 0` then finalize → fail.
- **Why P1** : Publication compliance gate.

### 4. Padding helper accessibility from auto pipeline — end-to-end test
- **Symptom** : `petitmalin_auto/pipeline/assembler.py` imports `from shared.video_padding import apply_padding` via the existing `sys.path` shim (added for `shared.audio_lineage`). Not tested in production run.
- **Fix needed** : Run a smoke E2E auto episode (e.g. v11) end-to-end → verify final.mp4 has padding. If import fails → ImportError caught → `shutil.move(pre, final)` runs → publication WITHOUT padding (silent regression).
- **Files** : No code change needed — just verify shim works.
- **Verification** : `ffprobe final.mp4 duration` should match expected + 2.0s.
- **Why P1** : Silent regression risk.

### 5. 3-digit padding consistency audit
- **Symptom** : Fix AssetDiscovery 3-digit only. Other callsites might still assume 2-digit padding (`shot_{sid:02d}_...`).
- **Fix needed** : `grep -rn "shot_{.*:02d}" scripts/ shared/ viewer/ workspace/`. For each match, verify it handles 3-digit too OR delegates to AssetDiscovery.
- **Known suspect zones** : `viewer/pages/thumbnails_compare.py`, `shared/scene_renderer.py`, `scripts/batch/generate_images_fe.py`.
- **Why P1** : Subtle drift bugs where some routes show v10 PNGs and others miss them.

### 6. No-repetition global validator (programmatic)
- **Symptom** : Rule "MAX 2 occurrences per object/concept" is in prompts + docs but NOT enforced by code post-authoring. Manual check only.
- **Fix needed** : Add `shared/klein_concepts_audit.py::check_global_repetition(concepts_dict)` that :
  1. Extracts canonical "subject token" per concept (`noun_phrase` for Mode B, `subject` for Mode A, `metaphor_scene` head for Mode C).
  2. Normalises (lowercase, strip articles, stem).
  3. Counts occurrences; raises `RepetitionError` if any token > 2.
- **Hook in** : `scripts/apply_klein_recipe.py` before `apply_concepts` step.
- **Verification** : Pass v08 concepts (PASS expected) + craft a synthetic concept set with 4× "brain silhouette" (FAIL expected).
- **Why P1** : Prevents future 4×-same-object incidents.

---

## 🟡 P2 — features to finish

### 7. CTA audit retroactive v04–v08
- Run `grep -lE "Prochaine vidéo" projects/microlearning_youtube/scripts/script_v*.json` 
- If hits found → apply the same v09 procedure (remove last shot + audio splice + re-segment + re-assemble).
- Why : Some early scripts may still carry forbidden "Prochaine vidéo : titre" CTAs.

### 8. v08 ZA/ZB/ZC Klein lineage in manifests
- `_channel_ZA/ZB/ZC_manifest.json` currently has model + steps + cfg + seed only.
- Add `per_shot_kwargs` field (dict shot_id → klein_kwargs) OR symlink to `workspace/v08_klein_concepts_mode{A,B,C}.json`.
- Why : When debugging "why does shot 47 look this way", need to trace kwargs from manifest.

### 9. Bridge auto→main convention doc
- Files currently bridged from `petitmalin_auto/projects/<ep>/`:
  - `segments/v10_humour` → symlink dir
  - `scripts/script_v10_humour.json` → real copy (manual sync needed)
  - `output/v10_humour_youtube500.mp4` → real copy
  - `voice_timings_youtube500.json` → real file inside symlinked segments dir (special case)
- **Doc needed** : Section in `petitmalin_auto/PLAYBOOK.md` or new memo : which files are symlink vs copy + when manual sync needed (e.g. script edits).

### 10. TTS adaptive trim consolidation
- Main repo : `shared/audio_utils.trim_to_speech_bounds` (canonical).
- Auto pipeline : `petitmalin_auto/pipeline/audio_utils.trim_to_speech_bounds` (local copy, may have diverged).
- **Fix** : Delete auto pipeline copy ; sys.path-import the main repo's helper (same pattern as audio_lineage + video_padding).

### 11. v05 un-padded version archived?
- v05 final.mp4 was 299.93s without padding (intermediate v05 reassemble) then overwritten by 301.97s with padding.
- Project rule says "never delete validated outputs — version instead".
- Action : decide whether to keep both (rename old to `.no_padding.mp4`) or accept the overwrite as intentional (user asked for padding).

---

## 🔵 P3 — documentation gaps

### 12. CLAUDE.md — v08 3-mode workflow section
- Currently CLAUDE.md doesn't explain the ZA/ZB/ZC channels or the 3-mode authoring workflow.
- Add new §"v08+ 3-mode authoring" with :
  - Why : visual variety per shot for user pick
  - How : `apply_klein_recipe.py --channel {ZA,ZB,ZC} --concepts <json> --gen` x3
  - Viewer : Studio Select tab surfaces all 3 in GenAI strip
  - Pick : click ZA/ZB/ZC → tracking.json updated
  - Cascade : explicit pick required (until P2 #2 fixed)

### 13. PLAYBOOK microlearning — 3-mode authoring section
- Add §"3-mode Klein authoring" entry with concrete CLI snippets.

### 14. petitmalin_auto/PLAYBOOK — TTS work-around concrete snippet
- Already says "see feedback_tts_canon_divergence.md" but no concrete copy-pasteable command. Add :
  ```bash
  .venv_qwen_tts/bin/python /media/adam/ssd1to/ClaudeCode_video-dub/scripts/batch/clone_icl_all.py \
    --episode <ep> --voice youtube500 --force
  ```

### 15. output_manifest schema
- Document the per-episode fields : `selected_voice`, `speed_factor`, `has_padding`, `ready_to_upload`, etc.
- Best location : new section in `feedback_padding_canon.md` or new `tech_output_manifest.md` memo.

---

## ✅ Observations factuelles utiles (no action, just note)

- **v05 padding** : libx264 CRF 18 medium re-encode adds ~30s on 5-min video. Acceptable.
- **v08 viewer page** : 1.8 MB HTML with 420 PNG refs. Browser loads OK but slow (~3-4s first paint). If future episodes exceed 500 PNGs, prevoir pagination or lazy-load.
- **v10 TTS quality** : ref + tts_code canon CONFIRMED via TRIPLE CHECK. Subjective audio quality still pending user listen-test validation.

---

## 🗂️ Files referenced

- `shared/video_padding.py` (new)
- `shared/asset_discovery.py` (3-digit + ZA/ZB/ZC)
- `shared/audio_lineage.py` (existing, shim pattern reference)
- `scripts/generators/assemble_microlearning.py` (padding integrated)
- `scripts/apply_klein_recipe.py` (ZA/ZB/ZC channels)
- `scripts/batch/generate_images_fe.py` (ZA/ZB/ZC channels)
- `scripts/batch/clone_icl_all.py` (canonical TTS)
- `petitmalin_auto/pipeline/assembler.py` (padding patched)
- `petitmalin_auto/pipeline/tts_qwen.py` (canon divergence warning)
- `viewer/pages/studio.py` (regex extended for ZA/ZB/ZC)
- `CLAUDE.md` + `projects/microlearning_youtube/PLAYBOOK.md` + `petitmalin_auto/PLAYBOOK.md`
- Memory : `feedback_padding_canon.md`, `feedback_tts_canon_divergence.md`, `feedback_no_next_video_promise.md`, `feedback_global_no_repetition.md`
- Workspace : `v08_klein_3modes_*.json` (8 batches) + `v08_klein_concepts_mode{A,B,C}.json` (3 consolidated)

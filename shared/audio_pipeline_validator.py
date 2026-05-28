"""Post-TTS audio validator + auto-fixer.

Purpose : catch the failures that v04 had :
  1. Qwen3 TTS parasite (word inserted/repeated) → undetected by clone_icl_all's
     "audio too long" check because parasites are < 2.5× expected duration
  2. Too-short shots (< 0.8s) caused by Qwen3 speaking too fast → causes scene
     MP4 flash + cumulative speech↔shot drift
  3. Missing words → silent failure

Pipeline :
  1. Whisper-transcribe full_voice_{voice}.wav → word-level timestamps
  2. Compare word-by-word against script (LCS alignment)
  3. Flag : parasites (extra words), missing words, short shots, long shots
  4. (Optional) auto-fix mode :
     - Splice parasites out of audio
     - Pad silence after too-short shots
  5. Persist report to {seg_dir}/_audio_validation_report.json

Public API ::

    from shared.audio_pipeline_validator import validate_and_fix
    report = validate_and_fix(
        "microlearning_youtube", "v04_confiance", "youtube500",
        auto_fix=True,
    )
    if report.severity == "error":
        raise SystemExit("Audio validation failed, see report")

CLI ::

    python -m shared.audio_pipeline_validator microlearning_youtube v04_confiance \\
        --voice youtube500 [--fix] [--min-shot-dur 0.8]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field, asdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ── Tunable thresholds ──────────────────────────────────────────────────────
MIN_SHOT_DUR_S = 0.8       # below this → flag as too-short
MAX_SHOT_DUR_S = 8.0       # above this → flag as too-long
PAD_SILENCE_S = 0.6        # auto-pad target on too-short shots
WHISPER_LANG = "fr"


# ── Data classes ────────────────────────────────────────────────────────────
@dataclass
class WordIssue:
    kind: str               # "parasite" | "missing" | "drift"
    audio_time_s: float     # where in audio (approximate)
    detail: str
    extra: dict = field(default_factory=dict)


@dataclass
class ShotIssue:
    kind: str               # "too_short" | "too_long" | "text_mismatch"
    shot_id: int
    duration_s: float
    expected_text: str
    actual_text: str = ""
    extra: dict = field(default_factory=dict)


@dataclass
class ValidationReport:
    project: str
    episode: str
    voice: str
    severity: str           # "clean" | "warning" | "error"
    audio_duration_s: float
    word_issues: list[WordIssue]
    shot_issues: list[ShotIssue]
    auto_fix_applied: bool = False
    auto_fix_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        # Convert nested dataclasses
        d["word_issues"] = [asdict(w) for w in self.word_issues]
        d["shot_issues"] = [asdict(s) for s in self.shot_issues]
        return d


# ── Helpers ─────────────────────────────────────────────────────────────────
def _norm(s: str) -> str:
    """Normalize for word comparison.

    - Lowercase
    - Strip ALL punctuation (apostrophes + hyphens too, to align with Whisper's
      "C", "'est" tokenization vs script's "c'est")
    - Collapse spaces
    - Number → word? we skip for now (script uses digits = audio says "cinq")
    """
    s = s.lower()
    s = s.replace("'", "").replace("'", "")
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _tokenize(s: str) -> list[str]:
    return _norm(s).split()


def _tokenize_audio_words(audio_words: list[dict]) -> tuple[list[str], list[dict]]:
    """Join Whisper word fragments + re-tokenize uniformly with script.

    Whisper splits "C'est" → ["C", "'est"]. We concat all then re-tokenize on
    whitespace AFTER stripping punctuation. Map each final token back to its
    earliest source word's start time.
    """
    # Build cumulative text + char-to-source-word mapping
    parts = []
    char_to_audio_idx = []
    for i, w in enumerate(audio_words):
        word = w["word"]
        if parts and not word.startswith(("'", "-")) and not parts[-1].endswith(("-",)):
            parts.append(" ")
            char_to_audio_idx.append(i)
        for _ in word:
            char_to_audio_idx.append(i)
        parts.append(word)
    full_text = "".join(parts)
    normed = _norm(full_text)

    # Re-tokenize normed and map to original audio_words via char positions
    # Build a mapping: for each token in normed, find first matching char in full_text
    tokens = normed.split()
    # Simpler approach : iterate full_text, accumulate token, track first char idx
    tokens_with_idx = []
    cur_token = []
    cur_start = -1
    audio_idx_for_norm_pos = []
    norm_pos = 0
    for ch_idx, ch in enumerate(full_text):
        n = _norm(ch)
        if n.strip():
            if cur_start == -1:
                cur_start = ch_idx
            cur_token.append(n.strip())
        else:
            if cur_token:
                tokens_with_idx.append(("".join(cur_token), cur_start))
                cur_token = []
                cur_start = -1
    if cur_token:
        tokens_with_idx.append(("".join(cur_token), cur_start))

    final_tokens = [t for t, _ in tokens_with_idx]
    # Map each token to its source audio_word index (via char_to_audio_idx)
    final_audio_map = []
    for tok, ch_idx in tokens_with_idx:
        if ch_idx < len(char_to_audio_idx):
            final_audio_map.append(audio_words[char_to_audio_idx[ch_idx]])
        else:
            final_audio_map.append({"start": 0, "end": 0, "word": tok})
    return final_tokens, final_audio_map


def _ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output([
        "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
        "-of", "csv=p=0", str(path),
    ], text=True)
    return float(out.strip())


# ── Whisper transcription ───────────────────────────────────────────────────
def _whisper_words(audio_path: Path, language: str = WHISPER_LANG) -> list[dict]:
    """Run Whisper transcribe and return word-level timestamps.

    Returns list of {"start", "end", "word"} dicts.
    Uses shared.audio_segmenter._transcribe_with_timestamps (whisper-x backed).
    """
    sys.path.insert(0, str(ROOT))
    from shared.audio_segmenter import _transcribe_with_timestamps
    return _transcribe_with_timestamps(str(audio_path), language=language)


# ── Parasite + missing word detection (LCS alignment) ───────────────────────
def _detect_word_issues(script_words: list[str],
                        audio_words: list[dict],
                        ngram_size: int = 3) -> list[WordIssue]:
    """Detect parasites via REPEATED N-GRAMS in audio that are NOT repeated in script.

    Approach (robust to contractions/Whisper tokenization noise):
      1. Build normalized audio token list (with timestamps mapped)
      2. Find every consecutive N-gram pair (i, i+N) == (i+N, i+2N) in audio
      3. For each such pair, check if same pair exists in script — if NOT, it's
         a parasite (TTS hallucinated a repetition)

    This catches the "plus tu doutes plus tu doutes" pattern reliably while
    ignoring contraction-tokenization artifacts.

    Also detects MAJOR missing content : full-line absence (entire shot text
    not present in audio anywhere).
    """
    audio_tokens, audio_word_map = _tokenize_audio_words(audio_words)
    script_tokens = _norm(" ".join(script_words)).split()
    issues: list[WordIssue] = []

    # ── Detect adjacent N-gram repetitions : count audio vs script ────────
    n = ngram_size

    def _count_runs(tokens: list[str]) -> dict[str, list[int]]:
        """For each N-gram that appears as an adjacent run, return list of run-lengths.

        e.g. tokens ["A","B","C","A","B","C","A","B","C","X","Y"] →
             {"A B C": [3]} (one run of length 3).
        """
        out: dict[str, list[int]] = {}
        i = 0
        while i + n <= len(tokens):
            ngram_key = " ".join(tokens[i:i+n])
            run_len = 1
            j = i + n
            while j + n <= len(tokens) and tokens[j:j+n] == tokens[i:i+n]:
                run_len += 1
                j += n
            if run_len > 1:
                out.setdefault(ngram_key, []).append(run_len)
                i = j
            else:
                i += 1
        return out

    audio_runs = _count_runs(audio_tokens)
    script_runs = _count_runs(script_tokens)

    # Track where in audio each N-gram starts (for time mapping)
    audio_positions: dict[str, list[int]] = {}
    for i in range(len(audio_tokens) - n + 1):
        key = " ".join(audio_tokens[i:i+n])
        audio_positions.setdefault(key, []).append(i)

    for ngram_str, runs in audio_runs.items():
        script_max_run = max(script_runs.get(ngram_str, [1]))
        audio_max_run = max(runs)
        if audio_max_run > script_max_run:
            # PARASITE : audio repeats this N-gram more than script does
            # Locate the first parasite occurrence in audio
            for pos in audio_positions.get(ngram_str, []):
                run = 1
                jj = pos + n
                while jj + n <= len(audio_tokens) and audio_tokens[jj:jj+n] == audio_tokens[pos:pos+n]:
                    run += 1
                    jj += n
                if run == audio_max_run:
                    # Parasite = the EXTRA copy beyond script_max_run
                    parasite_start_idx = pos + n * script_max_run
                    parasite_end_idx = pos + n * audio_max_run
                    sw = audio_word_map[parasite_start_idx] if parasite_start_idx < len(audio_word_map) else {"start": 0, "end": 0}
                    ew = audio_word_map[parasite_end_idx - 1] if parasite_end_idx - 1 < len(audio_word_map) else sw
                    issues.append(WordIssue(
                        kind="parasite",
                        audio_time_s=sw["start"],
                        detail=(f"Audio repeats \"{ngram_str}\" {audio_max_run}× "
                                f"(script has it {script_max_run}× max)"),
                        extra={
                            "audio_time_end_s": ew["end"],
                            "ngram": ngram_str,
                            "audio_max_run": audio_max_run,
                            "script_max_run": script_max_run,
                            "audio_idx_start": parasite_start_idx,
                            "audio_idx_end": parasite_end_idx,
                        },
                    ))
                    break

    # ── Detect MAJOR missing content : whole shot lines absent from audio ──
    # (script line is X words → if NONE of its trigrams appear in audio, missing)
    audio_set = set()
    for k in range(len(audio_tokens) - 2):
        audio_set.add(" ".join(audio_tokens[k:k+3]))
    for line in script_words:
        line_tokens = _norm(line).split()
        if len(line_tokens) < 4:
            continue
        # Sample 3 trigrams from the line ; if none in audio → missing
        trigrams = [" ".join(line_tokens[k:k+3]) for k in range(len(line_tokens) - 2)]
        if trigrams and not any(t in audio_set for t in trigrams):
            issues.append(WordIssue(
                kind="missing", audio_time_s=0,
                detail=f"Line missing from audio (no 3-gram match) : \"{line[:80]}\"",
                extra={"line": line},
            ))

    return issues


def _detect_shot_issues(timings_path: Path) -> list[ShotIssue]:
    """Flag shots with abnormal duration."""
    data = json.loads(timings_path.read_text())
    issues: list[ShotIssue] = []
    for s in data.get("shots", []):
        dur = s["end"] - s["start"]
        if dur < MIN_SHOT_DUR_S:
            issues.append(ShotIssue(
                kind="too_short", shot_id=s["id"], duration_s=dur,
                expected_text=s.get("text", ""),
                extra={"audio_start": s["start"], "audio_end": s["end"]},
            ))
        elif dur > MAX_SHOT_DUR_S:
            issues.append(ShotIssue(
                kind="too_long", shot_id=s["id"], duration_s=dur,
                expected_text=s.get("text", ""),
                extra={"audio_start": s["start"], "audio_end": s["end"]},
            ))
    return issues


# ── Auto-fix : splice parasites + pad silence ───────────────────────────────
def _splice_audio(audio_path: Path,
                  cuts: list[tuple[float, float]],
                  pads: list[tuple[float, float]]) -> bool:
    """Rewrite audio_path : remove [cuts] intervals, insert [pads] silence chunks.

    cuts : list of (start_s, end_s) to remove (relative to original audio).
    pads : list of (insert_at_s, silence_dur_s) to insert.

    Applied in ONE ffmpeg pass via filter_complex with atrim + aselect + concat.
    Original audio is backed up to _archive_<basename>_pre_autofix_<ts>.wav.
    """
    if not cuts and not pads:
        return False

    # Backup
    from datetime import datetime
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = audio_path.parent / f"_archive_{audio_path.stem}_pre_autofix_{ts}.wav"
    backup.write_bytes(audio_path.read_bytes())

    # Build segment list : we walk through [0, total_dur], splitting at every
    # cut/pad anchor, and choose for each interval either "keep" or "silence".
    total = _ffprobe_duration(audio_path)
    anchors = {0.0, total}
    for s, e in cuts:
        anchors.add(s); anchors.add(e)
    for at, _ in pads:
        anchors.add(at)
    anchor_list = sorted(anchors)

    # Build operation list : [(kind, src_start, src_end_or_silence_dur)]
    cuts_set = [(s, e) for s, e in cuts]
    pads_by_anchor = {at: dur for at, dur in pads}

    ops = []  # ("keep", src_start, src_end) or ("silence", dur)
    for i in range(len(anchor_list) - 1):
        a, b = anchor_list[i], anchor_list[i+1]
        # Skip if interval falls inside a cut
        in_cut = any(cs <= a + 1e-6 and b - 1e-6 <= ce for cs, ce in cuts_set)
        if not in_cut:
            ops.append(("keep", a, b))
        # Insert silence anchored at b ? (when b is in pads_by_anchor)
        if anchor_list[i+1] in pads_by_anchor:
            ops.append(("silence", pads_by_anchor[anchor_list[i+1]]))

    # Build ffmpeg filter_complex
    filter_parts = []
    concat_inputs = []
    seg_idx = 0
    sr = "24000"
    for op in ops:
        if op[0] == "keep":
            _, s, e = op
            filter_parts.append(
                f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=N/SR/TB[seg{seg_idx}]"
            )
        else:
            _, dur = op
            filter_parts.append(
                f"anullsrc=channel_layout=mono:sample_rate={sr}:d={dur:.3f}[seg{seg_idx}]"
            )
        concat_inputs.append(f"[seg{seg_idx}]")
        seg_idx += 1

    concat = "".join(concat_inputs) + f"concat=n={len(ops)}:v=0:a=1[out]"
    filter_complex = ";".join(filter_parts) + ";" + concat

    tmp_out = audio_path.parent / f"_tmp_autofix_{ts}.wav"
    subprocess.run([
        "ffmpeg", "-y", "-i", str(audio_path),
        "-filter_complex", filter_complex,
        "-map", "[out]", "-ar", sr, str(tmp_out),
    ], capture_output=True)
    if not tmp_out.exists() or tmp_out.stat().st_size < 1000:
        return False
    # Replace
    audio_path.write_bytes(tmp_out.read_bytes())
    tmp_out.unlink()
    return True


# ── Public API ──────────────────────────────────────────────────────────────
def validate_and_fix(project: str, episode: str, voice: str,
                     auto_fix: bool = False) -> ValidationReport:
    """Validate audio against script; optionally auto-fix parasites + short shots.

    Steps :
      1. Whisper word transcription
      2. Compare vs script (parasites + missing)
      3. Shot duration audit (too_short + too_long)
      4. If auto_fix : splice parasites out + pad too-short shots
      5. Re-run Whisper segmentation if any fix applied (timings rewritten)
      6. Persist report JSON

    Returns ValidationReport (severity = "clean"|"warning"|"error").
    """
    seg_dir = ROOT / "projects" / project / "segments" / episode
    audio_path = seg_dir / f"full_voice_{voice}.wav"
    timings_path = seg_dir / f"voice_timings_{voice}.json"
    script_path = ROOT / "projects" / project / "scripts" / f"script_{episode}.json"

    if not audio_path.exists():
        raise FileNotFoundError(f"Audio not found: {audio_path}")
    if not timings_path.exists():
        raise FileNotFoundError(f"Voice timings not found: {timings_path}")
    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")

    # Read script lines, excluding list_card intros (e.g. "Technique numéro 3 : …")
    # which are rendered as VISUAL CARDS only, not spoken → false-positive missing.
    sys.path.insert(0, str(ROOT))
    from shared.list_card_intro_detect import list_card_intros_by_shot_id
    script = json.loads(script_path.read_text())
    list_card_shot_ids = set(list_card_intros_by_shot_id(script).keys())
    script_words = []
    for s in script.get("shots", []):
        if s.get("id") in list_card_shot_ids:
            continue
        script_words.append(s.get("text", ""))

    # Whisper
    audio_words = _whisper_words(audio_path)

    # Detect
    word_issues = _detect_word_issues(script_words, audio_words)
    shot_issues = _detect_shot_issues(timings_path)

    parasites = [w for w in word_issues if w.kind == "parasite"]
    missings = [w for w in word_issues if w.kind == "missing"]
    too_short = [s for s in shot_issues if s.kind == "too_short"]
    too_long = [s for s in shot_issues if s.kind == "too_long"]

    severity = "clean"
    if parasites or too_short or too_long:
        severity = "warning"
    if missings or len(parasites) > 3:
        severity = "error"

    report = ValidationReport(
        project=project, episode=episode, voice=voice,
        severity=severity,
        audio_duration_s=_ffprobe_duration(audio_path),
        word_issues=word_issues, shot_issues=shot_issues,
    )

    # Auto-fix
    if auto_fix and (parasites or too_short):
        # Build cut list from parasites (with optional small margin)
        cuts: list[tuple[float, float]] = []
        for p in parasites:
            t0 = p.audio_time_s
            t1 = p.extra.get("audio_time_end_s", t0 + 0.1)
            if t1 > t0:
                cuts.append((t0, t1))

        # Build pad list from too-short shots
        # Pad target : bring duration close to MIN_SHOT_DUR_S
        # Insert silence AT the shot end time
        # NB : after cuts, times shift — so we do cuts in one pass, then
        # re-segment + pad in a separate pass.
        timings_data = json.loads(timings_path.read_text())
        shot_lookup = {s["id"]: s for s in timings_data["shots"]}
        pads: list[tuple[float, float]] = []
        for ts in too_short:
            sd = shot_lookup.get(ts.shot_id, {})
            if sd:
                # Insert silence at shot end (audio time)
                pad_dur = max(0.2, MIN_SHOT_DUR_S - ts.duration_s + 0.1)
                pads.append((sd["end"], pad_dur))

        if cuts or pads:
            # CUT pass first (timings still valid before splice)
            cuts_sorted = sorted(cuts, key=lambda t: t[0])
            ok_cut = _splice_audio(audio_path, cuts_sorted, []) if cuts_sorted else True
            if ok_cut and cuts_sorted:
                report.auto_fix_actions.append(
                    f"splice : removed {len(cuts_sorted)} parasite(s), "
                    f"total {sum(e-s for s,e in cuts_sorted):.2f}s"
                )
            # PAD pass : need to recompute shot end times in the NEW audio
            # since cuts shifted everything. Re-run Whisper segmentation first.
            if cuts_sorted:
                from shared import audio_segmenter
                shots_meta = [{"id": s["id"], "text": s["text"]}
                              for s in script["shots"]]
                audio_segmenter.segment_narration(
                    str(audio_path), shots_meta,
                    str(seg_dir), voice, "fr",
                )
                # Re-import timings with new times
                gen_path = seg_dir / "voice_timings.json"
                if gen_path.exists():
                    timings_path.write_bytes(gen_path.read_bytes())
                timings_data = json.loads(timings_path.read_text())
                shot_lookup = {s["id"]: s for s in timings_data["shots"]}
                # Re-detect short shots (may have shifted)
                shot_issues = _detect_shot_issues(timings_path)
                too_short = [s for s in shot_issues if s.kind == "too_short"]
                pads = []
                for ts in too_short:
                    sd = shot_lookup.get(ts.shot_id, {})
                    if sd:
                        pad_dur = max(0.2, MIN_SHOT_DUR_S - ts.duration_s + 0.1)
                        pads.append((sd["end"], pad_dur))
            if pads:
                pads_sorted = sorted(pads, key=lambda t: t[0])
                ok_pad = _splice_audio(audio_path, [], pads_sorted)
                if ok_pad:
                    report.auto_fix_actions.append(
                        f"pad : inserted silence on {len(pads_sorted)} short shot(s), "
                        f"total {sum(d for _,d in pads_sorted):.2f}s"
                    )
                # Re-segment again
                from shared import audio_segmenter
                shots_meta = [{"id": s["id"], "text": s["text"]}
                              for s in script["shots"]]
                audio_segmenter.segment_narration(
                    str(audio_path), shots_meta,
                    str(seg_dir), voice, "fr",
                )
                gen_path = seg_dir / "voice_timings.json"
                if gen_path.exists():
                    timings_path.write_bytes(gen_path.read_bytes())

            report.auto_fix_applied = True
            # Update final audio duration in report
            report.audio_duration_s = _ffprobe_duration(audio_path)

    # Persist report
    report_path = seg_dir / "_audio_validation_report.json"
    report_path.write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return report


# ── CLI ─────────────────────────────────────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("project", help="Project id (e.g. microlearning_youtube)")
    p.add_argument("episode", help="Episode id (e.g. v04_confiance)")
    p.add_argument("--voice", required=True, help="Voice name (e.g. youtube500)")
    p.add_argument("--fix", action="store_true",
                   help="Auto-fix : splice parasites + pad short shots")
    global MIN_SHOT_DUR_S
    p.add_argument("--min-shot-dur", type=float, default=MIN_SHOT_DUR_S,
                   help=f"Min shot duration in s (default {MIN_SHOT_DUR_S})")
    args = p.parse_args()
    MIN_SHOT_DUR_S = args.min_shot_dur

    r = validate_and_fix(args.project, args.episode, args.voice, auto_fix=args.fix)
    print(f"=== Validation report — {args.project}/{args.episode} ({args.voice}) ===")
    print(f"  severity           : {r.severity}")
    print(f"  audio_duration     : {r.audio_duration_s:.2f}s")
    print(f"  parasites detected : {len([w for w in r.word_issues if w.kind=='parasite'])}")
    print(f"  missing words      : {len([w for w in r.word_issues if w.kind=='missing'])}")
    print(f"  shots too short    : {len([s for s in r.shot_issues if s.kind=='too_short'])}")
    print(f"  shots too long     : {len([s for s in r.shot_issues if s.kind=='too_long'])}")
    if r.auto_fix_applied:
        print(f"  auto_fix actions   :")
        for a in r.auto_fix_actions:
            print(f"    - {a}")
    print(f"\n  Report : {ROOT/'projects'/args.project/'segments'/args.episode/'_audio_validation_report.json'}")
    if r.severity == "error":
        sys.exit(1)


if __name__ == "__main__":
    main()

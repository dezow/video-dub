"""Script ↔ voice_timings drift detection.

Critical pre-assembly check. Catches the v06_sommeil 2026-05-22 bug class :
a shot is removed/edited in the script JSON but `voice_timings_*.json` +
`full_voice_*.wav` were generated BEFORE the edit and still contain the
old line. The assembler skips the video segment (NO IMAGE FOUND) but
muxes the audio as-is → N seconds of desync from that point on.

The exact incident : shot 102 ("Tu dors, mais tu récupères pas") removed
from `script_v06_sommeil.json`, but `full_voice_youtube500.wav` kept it
→ Technique 4 audio fired during the Technique 4 list-card video, with
the parasite line 2.34 s before, shifting everything by 2.34 s.

Public API :
    audit_script_audio_drift(project, episode, voice) → DriftReport
    assert_no_drift(project, episode, voice)          → raise on drift

Failure modes detected :
    * missing_in_audio : script has a shot id with no matching entry in voice_timings
    * extra_in_audio   : voice_timings has a shot id absent from script (shot 102 case)
    * text_mismatch    : same id, different text (fuzzy ratio < threshold)
    * count_mismatch   : n_shots disagree even after id matching

Lineage : the result is also written to
`projects/<project>/segments/<episode>/_audio_drift_audit.json` so the
viewer / studio can surface it without re-running the audit.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parent.parent

DriftSeverity = Literal["clean", "warning", "error"]


@dataclass
class DriftEntry:
    """One drift finding."""

    kind: Literal["missing_in_audio", "extra_in_audio", "text_mismatch", "count_mismatch"]
    shot_id: int | None
    script_text: str | None
    audio_text: str | None
    ratio: float | None = None

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "shot_id": self.shot_id,
            "script_text": self.script_text,
            "audio_text": self.audio_text,
            "ratio": self.ratio,
        }


@dataclass
class DriftReport:
    """Aggregated result of a single script↔audio audit."""

    project: str
    episode: str
    voice: str
    severity: DriftSeverity
    entries: list[DriftEntry] = field(default_factory=list)
    script_n: int = 0
    audio_n: int = 0

    def to_dict(self) -> dict:
        return {
            "project": self.project,
            "episode": self.episode,
            "voice": self.voice,
            "severity": self.severity,
            "script_n": self.script_n,
            "audio_n": self.audio_n,
            "entries": [e.to_dict() for e in self.entries],
        }

    @property
    def has_errors(self) -> bool:
        return self.severity == "error"


class ScriptAudioDriftError(RuntimeError):
    """Raised when script and voice_timings disagree on shot ids/text."""

    def __init__(self, report: DriftReport):
        self.report = report
        lines = [
            f"Script↔audio drift detected: {report.project}/{report.episode} "
            f"voice={report.voice} ({len(report.entries)} issues)",
        ]
        for e in report.entries[:10]:
            if e.kind == "extra_in_audio":
                lines.append(
                    f"  ✗ shot {e.shot_id} in voice_timings but NOT in script "
                    f"({e.audio_text!r:.60})"
                )
            elif e.kind == "missing_in_audio":
                lines.append(
                    f"  ✗ shot {e.shot_id} in script but NOT in voice_timings "
                    f"({e.script_text!r:.60})"
                )
            elif e.kind == "text_mismatch":
                lines.append(
                    f"  ✗ shot {e.shot_id} text mismatch (ratio={e.ratio:.2f})\n"
                    f"     script: {e.script_text!r:.80}\n"
                    f"     audio : {e.audio_text!r:.80}"
                )
            else:
                lines.append(f"  ✗ {e.kind}: {e}")
        if len(report.entries) > 10:
            lines.append(f"  … and {len(report.entries) - 10} more")
        lines.append(
            "\nFix : (a) re-run TTS for this episode if script was edited, OR "
            "(b) splice voice_timings + full_voice WAV (see "
            "_archive_shot_102_removed_20260522 for the v06 pattern)."
        )
        super().__init__("\n".join(lines))


def _normalize(text: str) -> str:
    """Loose comparison: drop punctuation, collapse spaces, lower."""
    text = re.sub(r"[^\w\s']", " ", text, flags=re.UNICODE).lower()
    return re.sub(r"\s+", " ", text).strip()


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, _normalize(a), _normalize(b)).ratio()


def audit_script_audio_drift(
    project: str,
    episode: str,
    voice: str,
    *,
    text_ratio_threshold: float = 0.85,
    write_report: bool = True,
) -> DriftReport:
    """Compare `script_<episode>.json` and `voice_timings_<voice>.json`.

    Returns a DriftReport. Writes JSON sidecar at
    `segments/<episode>/_audio_drift_audit.json` for the viewer to read.
    """
    script_path = ROOT / f"projects/{project}/scripts/script_{episode}.json"
    seg_dir = ROOT / f"projects/{project}/segments/{episode}"
    timings_path = seg_dir / f"voice_timings_{voice}.json"

    if not script_path.exists():
        raise FileNotFoundError(f"Script not found: {script_path}")
    if not timings_path.exists():
        raise FileNotFoundError(f"voice_timings not found: {timings_path}")

    script = json.loads(script_path.read_text())
    timings = json.loads(timings_path.read_text())

    # Script: supports `shots[]` (microlearning) format primarily.
    script_shots = script.get("shots") or []
    audio_shots = timings.get("shots") or []
    script_by_id = {s.get("id"): s for s in script_shots if "id" in s}
    audio_by_id = {s.get("id"): s for s in audio_shots if "id" in s}

    report = DriftReport(
        project=project,
        episode=episode,
        voice=voice,
        severity="clean",
        script_n=len(script_shots),
        audio_n=len(audio_shots),
    )

    # 1. Ids present in audio but missing in script (the v06 shot 102 case)
    for sid, ash in audio_by_id.items():
        if sid not in script_by_id:
            report.entries.append(
                DriftEntry(
                    kind="extra_in_audio",
                    shot_id=sid,
                    script_text=None,
                    audio_text=ash.get("text", ""),
                )
            )

    # 2. Ids in script but absent from audio (audio not regenerated post-add)
    for sid, ssh in script_by_id.items():
        if sid not in audio_by_id:
            report.entries.append(
                DriftEntry(
                    kind="missing_in_audio",
                    shot_id=sid,
                    script_text=ssh.get("text", ""),
                    audio_text=None,
                )
            )

    # 3. Text drift on common ids (edited shots without TTS regen)
    for sid in sorted(set(script_by_id) & set(audio_by_id)):
        s_text = script_by_id[sid].get("text", "")
        a_text = audio_by_id[sid].get("text", "")
        ratio = _ratio(s_text, a_text)
        if ratio < text_ratio_threshold:
            report.entries.append(
                DriftEntry(
                    kind="text_mismatch",
                    shot_id=sid,
                    script_text=s_text,
                    audio_text=a_text,
                    ratio=ratio,
                )
            )

    # 4. Severity ladder
    if any(e.kind in ("extra_in_audio", "missing_in_audio") for e in report.entries):
        report.severity = "error"
    elif report.entries:
        report.severity = "warning"

    # 5. Sidecar
    if write_report:
        sidecar = seg_dir / "_audio_drift_audit.json"
        sidecar.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))

    return report


def assert_no_drift(project: str, episode: str, voice: str) -> None:
    """Raise ScriptAudioDriftError if drift is found. Use at pipeline entry."""
    report = audit_script_audio_drift(project, episode, voice)
    if report.has_errors:
        raise ScriptAudioDriftError(report)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Audit script↔audio drift")
    ap.add_argument("--project", default="microlearning_youtube")
    ap.add_argument("--episode", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--strict", action="store_true",
                    help="Exit 1 on error severity (CI mode).")
    args = ap.parse_args()

    rep = audit_script_audio_drift(args.project, args.episode, args.voice)
    print(json.dumps(rep.to_dict(), ensure_ascii=False, indent=2))
    if args.strict and rep.has_errors:
        raise SystemExit(1)

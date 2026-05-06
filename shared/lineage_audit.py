"""Lineage audit CLI — detect drift between manifests, scripts, and disk.

Run as a module:
    .venv/bin/python -m shared.lineage_audit microlearning_youtube
    .venv/bin/python -m shared.lineage_audit linkedin_talking_selfie

Reports (and exits non-zero on errors) :
    - Manifest staleness vs current script (full_text_chars, n_shots)
    - MP4 outputs older than their inputs (audio / tracking / script / timings)
    - Image counts on disk vs manifest n_shots
    - Voice timings missing or outdated for episodes that have audio

Doesn't fix anything — diagnostic only. Pair with the suggested fix command.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Issue:
    severity: str  # "ERROR" or "WARNING"
    project: str
    category: str  # e.g. "manifest_drift", "stale_mp4", "missing_asset"
    message: str
    fix: str = ""

    def __str__(self) -> str:
        out = f"[{self.severity:7}] {self.project:30} {self.category:20} {self.message}"
        if self.fix:
            out += f"\n           → fix: {self.fix}"
        return out


@dataclass
class AuditReport:
    project: str
    issues: list[Issue] = field(default_factory=list)

    def add(self, severity: str, category: str, message: str, fix: str = "") -> None:
        self.issues.append(Issue(severity, self.project, category, message, fix))

    def has_errors(self) -> bool:
        return any(i.severity == "ERROR" for i in self.issues)

    def summary(self) -> str:
        n_err = sum(1 for i in self.issues if i.severity == "ERROR")
        n_warn = sum(1 for i in self.issues if i.severity == "WARNING")
        return f"{self.project}: {n_err} errors, {n_warn} warnings"


# ── Per-project audits ───────────────────────────────────────────────────────

def audit_microlearning(report: AuditReport) -> None:
    proj_dir = ROOT / "projects" / report.project
    scripts_dir = proj_dir / "scripts"
    seg_dir = proj_dir / "segments"
    out_dir = proj_dir / "output"
    tracking_path = proj_dir / "tracking.json"
    if not scripts_dir.exists():
        report.add("ERROR", "missing_dir", f"scripts/ missing in {proj_dir}")
        return

    tracking_mtime = tracking_path.stat().st_mtime if tracking_path.exists() else 0

    for script_path in sorted(scripts_dir.glob("script_v*.json")):
        if any(part in script_path.name for part in ("_24shots", "_38shots", "_42shots", "_76shots", "_35shots", "_37shots")):
            continue  # legacy archived
        ep_id = script_path.stem.replace("script_", "")
        ep_dir = seg_dir / ep_id
        if not ep_dir.exists():
            report.add("WARNING", "missing_segments", f"{ep_id}: segments/ dir missing")
            continue

        try:
            script = json.loads(script_path.read_text())
        except Exception as e:
            report.add("ERROR", "script_parse", f"{ep_id}: {e}")
            continue
        shots = script.get("shots", [])
        if not shots:
            report.add("WARNING", "empty_script", f"{ep_id}: no shots in script")
            continue
        n_shots = len(shots)
        full_chars = sum(len(s.get("text", "")) for s in shots)
        # Manifest's full_text_chars uses len(" ".join(text)) → off by (n_shots - 1)
        expected_manifest_chars = full_chars + max(0, n_shots - 1)
        script_mtime = script_path.stat().st_mtime

        # Voice manifests
        for voice in ["deep600", "deep800", "youtube500"]:
            mf = ep_dir / f"voice_manifest_{voice}.json"
            if not mf.exists():
                continue
            try:
                m = json.loads(mf.read_text())
            except Exception as e:
                report.add("ERROR", "manifest_parse", f"{ep_id}/{voice}: {e}")
                continue
            if m.get("n_shots") != n_shots:
                report.add("ERROR", "manifest_drift",
                    f"{ep_id}/{voice}: manifest n_shots={m.get('n_shots')} != script {n_shots}",
                    fix=f"clone_icl_all.py --episode {ep_id} --force")
            mc = m.get("full_text_chars", 0)
            if abs(mc - expected_manifest_chars) > 5:
                report.add("WARNING", "manifest_drift",
                    f"{ep_id}/{voice}: manifest_chars={mc} vs expected {expected_manifest_chars} (script_chars={full_chars})",
                    fix=f"clone_icl_all.py --episode {ep_id} --force (text changed since TTS)")

        # MP4 staleness
        for voice in ["deep600", "deep800", "youtube500"]:
            mp4 = out_dir / f"{ep_id}_{voice}.mp4"
            audio = ep_dir / f"full_voice_{voice}.wav"
            timings = ep_dir / f"voice_timings_{voice}.json"
            if not mp4.exists():
                continue
            mp4_mtime = mp4.stat().st_mtime
            thresholds = []
            for src in (audio, timings):
                if src.exists():
                    thresholds.append((src.name, src.stat().st_mtime))
            thresholds.append(("script", script_mtime))
            if tracking_mtime > 0:
                thresholds.append(("tracking", tracking_mtime))
            stale = [name for name, t in thresholds if mp4_mtime + 1 < t]
            if stale:
                report.add("WARNING", "stale_mp4",
                    f"{ep_id}/{voice}: MP4 older than {', '.join(stale)}",
                    fix=f"assemble_microlearning.py --episode {ep_id} --voice {voice}")

        # Image count vs F manifest
        f_manifest = ep_dir / "_channel_F_manifest.json"
        if f_manifest.exists():
            try:
                fm = json.loads(f_manifest.read_text())
                disk_count = len(list(ep_dir.glob("shot_*_flux_F.png")))
                if fm.get("n_shots", 0) != disk_count:
                    report.add("WARNING", "image_count_drift",
                        f"{ep_id}: F manifest n_shots={fm.get('n_shots')} vs disk {disk_count}")
            except Exception as e:
                report.add("WARNING", "manifest_parse", f"{ep_id} F manifest: {e}")


def audit_linkedin(report: AuditReport) -> None:
    proj_dir = ROOT / "projects" / report.project
    out_dir = proj_dir / "output"
    manifest_path = out_dir / "output_manifest.json"
    if not manifest_path.exists():
        report.add("WARNING", "missing_manifest", "output/output_manifest.json missing")
        return

    try:
        m = json.loads(manifest_path.read_text())
    except Exception as e:
        report.add("ERROR", "manifest_parse", f"{e}")
        return

    selected = [n for n, info in m.get("outputs", {}).items() if info.get("selected")]
    by_speaker: dict[str, list[str]] = {}
    for n, info in m.get("outputs", {}).items():
        sp = info.get("speaker", "unknown")
        by_speaker.setdefault(sp, []).append(n)
        if info.get("selected"):
            mp4 = out_dir / n
            if not mp4.exists():
                report.add("ERROR", "missing_asset",
                    f"selected {n} not on disk", fix=f"check {mp4}")

    # Each speaker should have 1 selected
    for sp, outputs in by_speaker.items():
        sels = [n for n in outputs if m["outputs"][n].get("selected")]
        if len(sels) > 1:
            report.add("WARNING", "multiple_selected",
                f"speaker {sp}: {len(sels)} selected: {sels}")
        elif len(sels) == 0:
            report.add("WARNING", "no_selected",
                f"speaker {sp}: 0 outputs selected (any of {len(outputs)} variants)")

    # Voice manifests per speaker
    seg_dir = proj_dir / "segments"
    for sp_dir in sorted(seg_dir.glob("*/")):
        if sp_dir.name.startswith("_"):
            continue
        vm = sp_dir / "voice_manifest.json"
        ref = sp_dir / "voice_reference.wav"
        if ref.exists() and not vm.exists():
            report.add("WARNING", "missing_manifest",
                f"{sp_dir.name}: voice_reference.wav present but no voice_manifest.json")


# ── CLI ──────────────────────────────────────────────────────────────────────

PROJECT_AUDITS = {
    "microlearning_youtube": audit_microlearning,
    "linkedin_talking_selfie": audit_linkedin,
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit lineage drift across project assets")
    parser.add_argument("project", nargs="?",
                        help="Project to audit (or 'all'). "
                             f"Available: {', '.join(PROJECT_AUDITS)}")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Print only summary + errors (skip warnings)")
    args = parser.parse_args()

    if not args.project or args.project == "all":
        projects = list(PROJECT_AUDITS)
    else:
        if args.project not in PROJECT_AUDITS:
            print(f"Unknown project: {args.project}")
            print(f"Available: {', '.join(PROJECT_AUDITS)}")
            return 2
        projects = [args.project]

    reports = []
    for proj in projects:
        report = AuditReport(project=proj)
        PROJECT_AUDITS[proj](report)
        reports.append(report)

    has_any_error = False
    for report in reports:
        print(f"\n═══ {report.project} ═══")
        for issue in report.issues:
            if args.quiet and issue.severity == "WARNING":
                continue
            print(issue)
        print(report.summary())
        if report.has_errors():
            has_any_error = True

    return 1 if has_any_error else 0


if __name__ == "__main__":
    sys.exit(main())

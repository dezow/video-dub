"""Smoke tests for shared.lineage_audit — runs against real projects."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.integration
def test_audit_microlearning_runs_without_crash():
    """The CLI must run end-to-end on the real microlearning_youtube project."""
    result = subprocess.run(
        [sys.executable, "-m", "shared.lineage_audit", "microlearning_youtube", "-q"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=30,
    )
    assert result.returncode in (0, 1), f"unexpected exit code {result.returncode}: {result.stderr}"
    assert "microlearning_youtube" in result.stdout


@pytest.mark.integration
def test_audit_linkedin_runs_without_crash():
    result = subprocess.run(
        [sys.executable, "-m", "shared.lineage_audit", "linkedin_talking_selfie", "-q"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=30,
    )
    assert result.returncode in (0, 1)
    assert "linkedin_talking_selfie" in result.stdout


@pytest.mark.integration
def test_audit_unknown_project_returns_2():
    result = subprocess.run(
        [sys.executable, "-m", "shared.lineage_audit", "nonexistent_proj"],
        capture_output=True, text=True, cwd=str(ROOT), timeout=10,
    )
    assert result.returncode == 2
    assert "Unknown project" in result.stdout


def test_audit_module_imports():
    """Just check the module imports cleanly without side effects."""
    from shared import lineage_audit
    assert hasattr(lineage_audit, "audit_microlearning")
    assert hasattr(lineage_audit, "audit_linkedin")
    assert hasattr(lineage_audit, "PROJECT_AUDITS")
    assert "microlearning_youtube" in lineage_audit.PROJECT_AUDITS
    assert "linkedin_talking_selfie" in lineage_audit.PROJECT_AUDITS


def test_issue_dataclass():
    from shared.lineage_audit import Issue
    i = Issue(severity="ERROR", project="x", category="manifest", message="m", fix="f")
    s = str(i)
    assert "ERROR" in s
    assert "x" in s
    assert "fix: f" in s


def test_audit_report_summary():
    from shared.lineage_audit import AuditReport, Issue
    r = AuditReport(project="test")
    r.add("ERROR", "x", "m1")
    r.add("WARNING", "y", "m2")
    r.add("WARNING", "y", "m3")
    summary = r.summary()
    assert "1 errors" in summary
    assert "2 warnings" in summary
    assert r.has_errors()

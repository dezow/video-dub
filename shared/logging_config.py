"""Centralized logging setup for video-dub scripts.

Use instead of bare `print()` when running long pipelines (TTS, LTX, batch
ops) — gives you levels (DEBUG/INFO/WARNING/ERROR), timestamps, structured
context, and the option to redirect to a file.

Usage:
    from shared.logging_config import get_logger
    log = get_logger(__name__)
    log.info("Starting batch")
    log.warning("Stale manifest, regenerating")
    log.error("LTX timeout — see comfyui.log")

Pipeline scripts (clone_icl_all, generate_linkedin_cut, etc.) should call
`setup_pipeline_logging(project="<name>")` once at startup to also write
to a per-project log file.

Why not just print()? print() doesn't carry level info, can't be easily
filtered, doesn't timestamp, and loses context when stdout is redirected.
We don't replace existing print()s en masse — new code should use this,
old code can migrate opportunistically.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path

# ── Handlers (idempotent setup) ──────────────────────────────────────────────

_DEFAULT_FORMAT = "[%(asctime)s][%(levelname)-7s][%(name)s] %(message)s"
_DEFAULT_DATEFMT = "%H:%M:%S"

_root_configured = False


def setup_logging(
    level: int = logging.INFO,
    log_file: Path | None = None,
    fmt: str = _DEFAULT_FORMAT,
    datefmt: str = _DEFAULT_DATEFMT,
) -> logging.Logger:
    """Configure the root logger. Idempotent — safe to call multiple times.

    Args:
        level: Min level to emit (default INFO).
        log_file: If set, also write to this file (in addition to stderr).
        fmt: log format string.
        datefmt: timestamp format.

    Returns: the root logger.
    """
    global _root_configured

    root = logging.getLogger()
    root.setLevel(level)

    if not _root_configured:
        # Stream handler → stderr (default for INFO+)
        stream = logging.StreamHandler(stream=sys.stderr)
        stream.setLevel(level)
        stream.setFormatter(logging.Formatter(fmt=fmt, datefmt=datefmt))
        root.addHandler(stream)
        _root_configured = True

    if log_file is not None:
        log_file = Path(log_file)
        log_file.parent.mkdir(parents=True, exist_ok=True)
        # Avoid duplicate FileHandler for the same path
        existing = [
            h for h in root.handlers
            if isinstance(h, logging.FileHandler)
            and Path(h.baseFilename).resolve() == log_file.resolve()
        ]
        if not existing:
            file_h = logging.FileHandler(log_file, mode="a", encoding="utf-8")
            file_h.setLevel(level)
            file_h.setFormatter(logging.Formatter(fmt=fmt, datefmt=datefmt))
            root.addHandler(file_h)

    return root


def setup_pipeline_logging(
    project: str,
    pipeline: str = "default",
    level: int = logging.INFO,
) -> logging.Logger:
    """Convenience wrapper for pipeline scripts. Logs to stderr + file
    `projects/<project>/_logs/<pipeline>_<YYYYMMDD>.log`.

    Args:
        project: project key (e.g. "microlearning_youtube", "linkedin_talking_selfie")
        pipeline: pipeline name (e.g. "tts", "ltx", "assemble")
        level: log level (default INFO)
    """
    from datetime import datetime

    ROOT = Path(__file__).resolve().parent.parent
    today = datetime.now().strftime("%Y%m%d")
    log_dir = ROOT / "projects" / project / "_logs"
    log_file = log_dir / f"{pipeline}_{today}.log"
    return setup_logging(level=level, log_file=log_file)


def get_logger(name: str) -> logging.Logger:
    """Get a named logger. Calls setup_logging() once if not already done."""
    if not _root_configured:
        setup_logging()
    return logging.getLogger(name)

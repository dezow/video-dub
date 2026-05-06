"""Custom exceptions for the video-dub pipeline.

Use these instead of bare `Exception` / `RuntimeError` to allow callers
to catch specific failure modes (lineage drift vs GPU OOM vs script
validation, etc.) and respond appropriately.

Hierarchy:
    VideoDubError                     # base class — catch-all for project errors
        ├── LineageError              # asset/manifest drift, stale state
        ├── ScriptValidationError     # malformed script JSON
        ├── ComfyUIError              # ComfyUI client/server issues
        │     ├── ComfyUITimeoutError # prompt didn't complete in time
        │     └── ComfyUIExecutionError # workflow failed (model crash, OOM)
        ├── LTXError                  # LTX 2.3 specific issues
        │     └── LTXTruncationError  # rendered video shorter than expected
        ├── TTSError                  # Qwen3 / other TTS issues
        │     └── TTSTruncationError  # silent truncation (>250 chars limit)
        ├── GPUOccupiedError          # tried to start GPU job while another running
        └── AssetNotFoundError        # expected asset missing on disk
"""


class VideoDubError(Exception):
    """Base class for all video-dub errors. Catch this to handle project errors."""


# ── Lineage / state ──────────────────────────────────────────────────────────


class LineageError(VideoDubError):
    """Lineage drift: manifest doesn't match disk, asset missing, mtime stale, etc."""


class AssetNotFoundError(VideoDubError):
    """An expected asset (image, audio, video) is missing from disk."""

    def __init__(self, path, context: str = ""):
        msg = f"Asset not found: {path}"
        if context:
            msg += f" — {context}"
        super().__init__(msg)
        self.path = path


# ── Script ───────────────────────────────────────────────────────────────────


class ScriptValidationError(VideoDubError):
    """Script JSON is malformed (missing keys, wrong type, invalid char count)."""


# ── ComfyUI ──────────────────────────────────────────────────────────────────


class ComfyUIError(VideoDubError):
    """Base for ComfyUI client/server issues."""


class ComfyUITimeoutError(ComfyUIError):
    """ComfyUI prompt didn't complete within the configured timeout."""

    def __init__(self, prompt_id: str, timeout_s: float):
        super().__init__(f"ComfyUI prompt {prompt_id} timed out after {timeout_s}s")
        self.prompt_id = prompt_id
        self.timeout_s = timeout_s


class ComfyUIExecutionError(ComfyUIError):
    """ComfyUI workflow execution failed (model crash, OOM, invalid input)."""


# ── LTX ──────────────────────────────────────────────────────────────────────


class LTXError(VideoDubError):
    """Base for LTX 2.3 audio-conditioned issues."""


class LTXTruncationError(LTXError):
    """LTX rendered a video significantly shorter than padded audio length.
    Ex: 14.43s for 14.64s padded → -0.21s truncation. Mild truncations
    (<0.3s) are normal and handled by adaptive trim; severe ones (>0.5s)
    indicate a deeper issue (OOM, audio clip too long, etc.).
    """

    def __init__(self, expected_dur: float, actual_dur: float, threshold: float = 0.5):
        delta = expected_dur - actual_dur
        super().__init__(
            f"LTX truncation {delta:.3f}s (expected {expected_dur:.3f}s, "
            f"got {actual_dur:.3f}s) exceeds threshold {threshold}s"
        )
        self.expected_dur = expected_dur
        self.actual_dur = actual_dur
        self.delta = delta


# ── TTS ──────────────────────────────────────────────────────────────────────


class TTSError(VideoDubError):
    """Base for TTS (Qwen3, XTTS2, F5, etc.) issues."""


class TTSTruncationError(TTSError):
    """Qwen3 silent truncation when text exceeds practical limit (~280 chars FR).

    Symptom: output WAV is too short for the input text. The model stops
    mid-sentence without raising an error.
    """

    def __init__(self, text_chars: int, output_dur: float, expected_dur: float):
        super().__init__(
            f"TTS truncation suspected: {text_chars} chars → {output_dur:.1f}s "
            f"(expected ~{expected_dur:.1f}s based on 20 chars/s FR rate)"
        )
        self.text_chars = text_chars
        self.output_dur = output_dur
        self.expected_dur = expected_dur


# ── GPU ──────────────────────────────────────────────────────────────────────


class GPUOccupiedError(VideoDubError):
    """Cannot start GPU job — another GPU process (ComfyUI, TTS, etc.) is running.

    Use this instead of letting CUDA OOM. Pre-flight check via `pgrep` /
    `nvidia-smi` should raise this BEFORE the heavy import step.
    """

    def __init__(self, occupied_by: str = "unknown"):
        super().__init__(
            f"GPU is currently occupied by: {occupied_by}. "
            f"Stop it first (pkill -f comfyui/main.py or kill TTS process)."
        )
        self.occupied_by = occupied_by

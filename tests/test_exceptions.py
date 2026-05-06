"""Tests for shared.exceptions — hierarchy + selective catching."""

import pytest

from shared.exceptions import (
    AssetNotFoundError,
    ComfyUIError,
    ComfyUIExecutionError,
    ComfyUITimeoutError,
    GPUOccupiedError,
    LineageError,
    LTXError,
    LTXTruncationError,
    ScriptValidationError,
    TTSError,
    TTSTruncationError,
    VideoDubError,
)


def test_all_inherit_from_video_dub_error():
    """Catching VideoDubError must catch every project-specific error."""
    for cls in [
        LineageError,
        AssetNotFoundError,
        ScriptValidationError,
        ComfyUIError,
        ComfyUITimeoutError,
        ComfyUIExecutionError,
        LTXError,
        LTXTruncationError,
        TTSError,
        TTSTruncationError,
        GPUOccupiedError,
    ]:
        assert issubclass(cls, VideoDubError), f"{cls.__name__} doesn't inherit VideoDubError"


def test_comfyui_timeout_inherits_comfyui_error():
    """Selective catch must work — ComfyUI errors as a family."""
    e = ComfyUITimeoutError(prompt_id="abc", timeout_s=1800.0)
    assert isinstance(e, ComfyUIError)
    assert isinstance(e, VideoDubError)
    assert e.prompt_id == "abc"
    assert e.timeout_s == 1800.0


def test_ltx_truncation_carries_metrics():
    e = LTXTruncationError(expected_dur=14.64, actual_dur=14.43, threshold=0.5)
    assert isinstance(e, LTXError)
    # delta computed
    assert abs(e.delta - 0.21) < 0.001
    assert "0.210s" in str(e) or "0.21" in str(e)


def test_tts_truncation_carries_context():
    e = TTSTruncationError(text_chars=380, output_dur=15.0, expected_dur=19.0)
    assert e.text_chars == 380
    assert "380" in str(e)


def test_asset_not_found_with_context():
    e = AssetNotFoundError("/path/to/foo.png", context="needed for seg 2 init")
    assert "/path/to/foo.png" in str(e)
    assert "seg 2 init" in str(e)


def test_gpu_occupied():
    e = GPUOccupiedError(occupied_by="ComfyUI (PID 12345)")
    assert "ComfyUI" in str(e)
    assert "pkill" in str(e)


def test_selective_catching_pattern():
    """Demonstrate the catching pattern callers should use."""

    def risky():
        raise LTXTruncationError(expected_dur=10.0, actual_dur=8.0, threshold=0.5)

    # Catch specific
    with pytest.raises(LTXTruncationError):
        risky()

    # Catch family — verify metric carried
    with pytest.raises(LTXError) as exc_info:
        risky()
    assert exc_info.value.delta == 2.0

    # Catch base — must work too
    with pytest.raises(VideoDubError):
        risky()

"""Tests for the dual-GPU device-pinning fix (2026-05-10).

Two surfaces under test :
  1. ``shared.gpu_config.device_for(job_type)`` — returns a PyTorch device
     string (``cuda:N`` or ``cpu``) suitable for an explicit ``--device``
     CLI flag, NOT the older ``CUDA_VISIBLE_DEVICES`` env-var trick which
     proved unreliable across grandchild processes.
  2. ``04_tts/tts_qwen_clone.py::_validate_device`` — argparse type-checker
     that rejects malformed device strings before model load.

Why explicit ``--device`` instead of env propagation : when ``clone_icl_all.py``
launches ``tts_qwen_clone.py`` as a subprocess and that script in turn loads
HuggingFace transformers, the env var ``CUDA_VISIBLE_DEVICES`` does not
always reach the grandchild Python process. Result : Qwen3 silently lands
on cuda:0 even when the parent expected cuda:1, defeating the dual-GPU
coexistence design. An explicit CLI flag is delivered intact by the OS.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from shared.gpu_config import GPUInfo, device_for


# ── helpers ────────────────────────────────────────────────────────────


def _make_gpu(idx: int, temp: float = 50, power: float = 20,
              vram_used: int = 100, name: str = "RTX 3090") -> GPUInfo:
    return GPUInfo(
        index=idx, name=name,
        vram_total_mb=24576, vram_free_mb=24576 - vram_used,
        vram_used_mb=vram_used,
        temperature_c=temp, power_draw_w=power, power_limit_w=260.0,
        pcie_link_width=16 if idx == 0 else 4, pcie_link_gen=4,
    )


def _import_validator():
    """Load tts_qwen_clone._validate_device without importing torch.

    The module top-level imports torch+soundfile which require the
    .venv_qwen_tts env. We skip those by tweaking sys.modules just for
    the validator function which has zero ML deps.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "04_tts"))
    # Stub heavy deps so the bare module import succeeds in the main venv
    for mod in ("torch", "soundfile"):
        sys.modules.setdefault(mod, type(sys)(mod))
    if "tts_qwen_clone" in sys.modules:
        del sys.modules["tts_qwen_clone"]
    mod = importlib.import_module("tts_qwen_clone")
    return mod._validate_device


# ── device_for ──────────────────────────────────────────────────────────


class TestDeviceFor:
    """`device_for` is the single source of truth for the device string."""

    def test_returns_cpu_when_no_gpu(self):
        with patch("shared.gpu_config.available_gpus", return_value=[]):
            assert device_for("tts") == "cpu"

    def test_returns_cpu_on_nvidia_smi_failure(self):
        """nvidia-smi missing on CI / headless dev box → cpu fallback."""
        with patch("shared.gpu_config.available_gpus",
                   side_effect=RuntimeError("nvidia-smi not found")):
            assert device_for("tts") == "cpu"

    def test_returns_cuda_index_dual_gpu(self):
        gpus = [_make_gpu(0), _make_gpu(1)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            # tts prefers GPU 1 per _DEFAULT_PREFERENCES
            assert device_for("tts") == "cuda:1"

    def test_returns_cuda_0_single_gpu(self):
        gpus = [_make_gpu(0)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert device_for("tts") == "cuda:0"

    def test_falls_back_when_preferred_busy(self):
        """If GPU 1 is busy + GPU 0 free → tts gets cuda:0 (avoid_busy)."""
        gpus = [_make_gpu(0, power=20, vram_used=18),
                _make_gpu(1, power=250, vram_used=20000)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert device_for("tts") == "cuda:0"

    def test_format_is_pytorch_compliant(self):
        """Ensure the string can be passed verbatim to torch.device()."""
        gpus = [_make_gpu(0), _make_gpu(1)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            d = device_for("tts")
            # PyTorch accepts "cuda", "cuda:0", "cuda:1", "cpu", "mps" etc.
            assert d in ("cuda:0", "cuda:1") or d == "cpu"


# ── --device CLI validator ──────────────────────────────────────────────


class TestValidateDevice:
    """The argparse type-checker that gates --device before model load."""

    @pytest.fixture
    def validate(self):
        return _import_validator()

    @pytest.mark.parametrize("good", [
        "cpu",
        "cuda:0",
        "cuda:1",
        "cuda:9",
        "CUDA:0",   # case-insensitive
        " cuda:1 ", # whitespace-tolerant
    ])
    def test_accepts_valid(self, validate, good):
        result = validate(good)
        # Always normalised lowercase + stripped
        assert result == good.strip().lower()

    @pytest.mark.parametrize("bad", [
        "",
        "cuda",         # no index
        "cuda:",        # empty index
        "cuda:10",      # 2-digit index (we cap at 9 — single-digit)
        "cuda:-1",
        "cuda:a",
        "gpu:0",
        "rocm:0",       # AMD not supported here
        "cuda:0,1",     # multi-device strings forbidden
        "cpu0",
    ])
    def test_rejects_invalid(self, validate, bad):
        with pytest.raises(argparse.ArgumentTypeError) as exc:
            validate(bad)
        msg = str(exc.value)
        assert "invalid --device" in msg
        assert "cpu" in msg or "cuda:N" in msg


# ── End-to-end : clone_icl_all passes correct --device ──────────────────


class TestCloneIclAllInjection:
    """Verify clone_icl_all.py forwards device_for('tts') as --device."""

    def test_cmd_includes_device_flag(self):
        """The subprocess cmd built by clone_icl_chunk should contain
        '--device cuda:N' (or cpu) — not rely on env propagation."""
        # Inspect the source : the cmd builder appends --device explicitly
        src = (Path(__file__).resolve().parent.parent
               / "scripts/batch/clone_icl_all.py").read_text()
        assert 'cmd.extend(["--device", device_for("tts")])' in src, (
            "clone_icl_all.py must inject --device explicitly via "
            "device_for('tts') — env-var propagation is unreliable."
        )
        # And must NOT *assign* CUDA_VISIBLE_DEVICES anymore — comments
        # mentioning it (explaining why we moved away) are fine.
        import re as _re
        assignments = _re.findall(
            r'^\s*(?:env\[)?["\']?CUDA_VISIBLE_DEVICES["\']?\]?\s*=',
            src, _re.MULTILINE,
        )
        assert not assignments, (
            "Stop assigning CUDA_VISIBLE_DEVICES for TTS pinning — "
            "rely on the explicit --device CLI flag instead. "
            f"Found assignments: {assignments}"
        )

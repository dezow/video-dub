"""Tests for shared.gpu_config — discovery + dispatch + thermal monitoring."""
import os
from unittest.mock import patch

import pytest

from shared.exceptions import VideoDubError
from shared.gpu_config import (
    GPU_TEMP_THROTTLE,
    GPUInfo,
    GPUSelectionError,
    available_gpus,
    cuda_visible_devices_for,
    pick_gpu_for,
    thermal_check_or_throttle,
)


def _make_gpu(idx: int, temp: float = 50, power: float = 20,
              vram_used: int = 100, name: str = "RTX 3090") -> GPUInfo:
    return GPUInfo(
        index=idx, name=name,
        vram_total_mb=24576, vram_free_mb=24576 - vram_used, vram_used_mb=vram_used,
        temperature_c=temp, power_draw_w=power, power_limit_w=260.0,
        pcie_link_width=16 if idx == 0 else 4, pcie_link_gen=4,
    )


class TestGPUInfo:
    def test_is_busy_threshold(self):
        idle = _make_gpu(0, power=20, vram_used=18)
        busy_power = _make_gpu(0, power=200)
        busy_vram = _make_gpu(0, vram_used=2000)
        assert not idle.is_busy
        assert busy_power.is_busy
        assert busy_vram.is_busy

    def test_is_hot_threshold(self):
        cool = _make_gpu(0, temp=70)
        hot = _make_gpu(0, temp=GPU_TEMP_THROTTLE + 1)
        assert not cool.is_hot
        assert hot.is_hot

    def test_vram_free_gb(self):
        g = _make_gpu(0, vram_used=2048)
        assert abs(g.vram_free_gb - (24576 - 2048) / 1024) < 0.01


class TestPickGPU:
    def test_prefers_default_if_idle(self):
        gpus = [_make_gpu(0, temp=50), _make_gpu(1, temp=60)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert pick_gpu_for("comfyui") == 0  # default for comfyui
            assert pick_gpu_for("tts") == 1      # default for tts

    def test_falls_back_to_other_gpu_when_preferred_busy(self):
        # GPU 0 (comfyui's default) is busy → must pick GPU 1
        gpus = [
            _make_gpu(0, temp=70, power=250),      # busy
            _make_gpu(1, temp=65, power=20),       # idle
        ]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert pick_gpu_for("comfyui") == 1

    def test_falls_back_when_preferred_too_hot(self):
        gpus = [
            _make_gpu(0, temp=GPU_TEMP_THROTTLE + 5),  # too hot
            _make_gpu(1, temp=70),                      # OK
        ]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert pick_gpu_for("comfyui") == 1

    def test_returns_preferred_when_both_filtered(self):
        # Both hot — last resort: return preferred
        gpus = [
            _make_gpu(0, temp=GPU_TEMP_THROTTLE + 5),
            _make_gpu(1, temp=GPU_TEMP_THROTTLE + 10),
        ]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert pick_gpu_for("comfyui") == 0

    def test_env_override(self, monkeypatch):
        gpus = [_make_gpu(0, temp=50), _make_gpu(1, temp=50)]
        monkeypatch.setenv("GPU_PREFER_FOR_TTS", "0")
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            assert pick_gpu_for("tts") == 0  # env override wins

    def test_raises_when_no_gpu(self):
        with patch("shared.gpu_config.available_gpus", return_value=[]):
            with pytest.raises(GPUSelectionError):
                pick_gpu_for("comfyui")


class TestThermalCheck:
    def test_passes_when_cool(self):
        gpus = [_make_gpu(0, temp=70), _make_gpu(1, temp=80)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            thermal_check_or_throttle(abort_threshold=88)  # no raise

    def test_raises_above_abort(self):
        gpus = [_make_gpu(0, temp=70), _make_gpu(1, temp=89)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            with pytest.raises(GPUSelectionError, match="89"):
                thermal_check_or_throttle(abort_threshold=88)

    def test_specific_gpu(self):
        gpus = [_make_gpu(0, temp=89), _make_gpu(1, temp=70)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            thermal_check_or_throttle(gpu_index=1, abort_threshold=88)  # GPU 1 cool: OK
            with pytest.raises(GPUSelectionError):
                thermal_check_or_throttle(gpu_index=0, abort_threshold=88)


class TestCudaVisibleDevices:
    def test_returns_string(self):
        gpus = [_make_gpu(0), _make_gpu(1)]
        with patch("shared.gpu_config.available_gpus", return_value=gpus):
            v = cuda_visible_devices_for("comfyui")
            assert v in ("0", "1")
            assert isinstance(v, str)


class TestExceptionsHierarchy:
    def test_gpu_selection_inherits_videodub(self):
        assert issubclass(GPUSelectionError, VideoDubError)


# Smoke tests against real machine — only run when nvidia-smi is present


class TestRealMachineSmoke:
    def test_available_gpus_smoke(self):
        gpus = available_gpus()
        # Don't assert count — could be 0 (no GPU), 1, 2, etc.
        for g in gpus:
            assert g.index >= 0
            assert g.vram_total_mb > 0
            assert g.temperature_c >= 0
            assert g.name  # non-empty

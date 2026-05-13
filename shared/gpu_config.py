"""GPU discovery + dispatch + thermal monitoring.

Single source of truth for the project's dual-GPU configuration (since
2026-05-07: 2× RTX 3090 24 GB, 260 W cap each, GPU 1 on PCIe x4 + warmer
because top-of-sandwich position).

Usage:
    from shared.gpu_config import (
        available_gpus, pick_gpu_for, gpu_thermal_status,
        wait_until_cool, GPUSelectionError,
    )

    gpu = pick_gpu_for("comfyui")        # → 0 (default cooler workhorse)
    tts_gpu = pick_gpu_for("tts")        # → 1 if GPU 0 busy, else 0
    os.environ["CUDA_VISIBLE_DEVICES"] = str(gpu)

Configurable via env vars (override defaults):
    GPU_TEMP_THROTTLE  (default 75)  — pause submission above this °C
    GPU_TEMP_COOLDOWN  (default 70)  — resume after this °C
    GPU_TEMP_ABORT     (default 85)  — abort job above this °C
    GPU_PREFER_FOR_<JOB>  e.g. GPU_PREFER_FOR_TTS=1 forces TTS on GPU 1
"""
from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass

from shared.exceptions import VideoDubError


class GPUSelectionError(VideoDubError):
    """Couldn't pick a suitable GPU (none free, all over-temp, etc.)."""


# ── Thermal thresholds (overridable via env) ─────────────────────────────────

def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


# Thermal floors rebalanced 2026-05-13 — previous 75/70/83 was too strict :
# the gate oscillated 70-75°C in continu sustained captioning workloads,
# pausing workers ~50% of wall-clock and dropping throughput from 1.69/s peak
# to 0.16/s sustained. Observed steady-state under dual-Ollama 240W cap is
# 78-82°C → throttle 82 gives 1°C headroom to the 83°C abort (user spec
# "je veux 83° de limite"). Throughput sustained ~0.80/s at these settings
# (measured 2026-05-13 22:30 with captioning batch).
# See `memory/tech_ollama_dual.md` for benchmark data.
GPU_TEMP_THROTTLE = _env_float("GPU_TEMP_THROTTLE", 82.0)
GPU_TEMP_COOLDOWN = _env_float("GPU_TEMP_COOLDOWN", 78.0)
GPU_TEMP_ABORT = _env_float("GPU_TEMP_ABORT", 83.0)


# ── GPU descriptor ───────────────────────────────────────────────────────────

@dataclass
class GPUInfo:
    index: int
    name: str
    vram_total_mb: int
    vram_free_mb: int
    vram_used_mb: int
    temperature_c: float
    power_draw_w: float
    power_limit_w: float
    pcie_link_width: int
    pcie_link_gen: int

    @property
    def vram_free_gb(self) -> float:
        return self.vram_free_mb / 1024

    @property
    def is_busy(self) -> bool:
        """Heuristic: GPU is currently doing something heavy."""
        return self.power_draw_w > 50 or self.vram_used_mb > 1500

    @property
    def is_hot(self) -> bool:
        return self.temperature_c >= GPU_TEMP_THROTTLE


# ── Discovery via nvidia-smi ─────────────────────────────────────────────────

_QUERY_FIELDS = (
    "index,name,memory.total,memory.free,memory.used,"
    "temperature.gpu,power.draw,power.limit,"
    "pcie.link.width.current,pcie.link.gen.current"
)


def _parse_nvidia_smi() -> list[GPUInfo]:
    """Run nvidia-smi --query-gpu and parse a list of GPUInfo."""
    if not shutil.which("nvidia-smi"):
        return []
    try:
        out = subprocess.run(
            [
                "nvidia-smi",
                f"--query-gpu={_QUERY_FIELDS}",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (subprocess.SubprocessError, OSError):
        return []
    if out.returncode != 0:
        return []

    gpus: list[GPUInfo] = []
    for line in out.stdout.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 10:
            continue
        try:
            gpus.append(
                GPUInfo(
                    index=int(parts[0]),
                    name=parts[1],
                    vram_total_mb=int(parts[2]),
                    vram_free_mb=int(parts[3]),
                    vram_used_mb=int(parts[4]),
                    temperature_c=float(parts[5]),
                    power_draw_w=float(parts[6]),
                    power_limit_w=float(parts[7]),
                    pcie_link_width=int(parts[8]),
                    pcie_link_gen=int(parts[9]),
                )
            )
        except (ValueError, IndexError):
            continue
    return gpus


def available_gpus() -> list[GPUInfo]:
    """Return all detected GPUs (empty list if nvidia-smi fails / no GPU)."""
    return _parse_nvidia_smi()


def gpu_thermal_status() -> list[tuple[int, float, float]]:
    """Return list of (gpu_index, temp_c, power_draw_w) — convenience helper."""
    return [(g.index, g.temperature_c, g.power_draw_w) for g in available_gpus()]


# ── Dispatch policy ──────────────────────────────────────────────────────────

# Job-type → preferred default GPU index. Hardware-aware: GPU 0 = bottom (better
# cooled) is the workhorse; GPU 1 = top (warmer + PCIe x4) for secondary jobs.
# Override via env: GPU_PREFER_FOR_TTS=1, GPU_PREFER_FOR_COMFYUI=0, etc.
_DEFAULT_PREFERENCES: dict[str, int] = {
    "comfyui": 0,    # primary image / video gen — keep on cooler GPU
    "ltx": 0,        # LTX 2.3 = high-VRAM, prefer best PCIe lanes
    "tts": 1,        # Qwen3 TTS — moderate VRAM, can tolerate warmer GPU
    "whisper": 1,    # faster-whisper — moderate, can pair with ComfyUI on 0
    "demucs": 1,     # rare one-shot, tolerates hot GPU
    "default": 0,
}


def _preferred_gpu_for(job_type: str) -> int:
    env_key = f"GPU_PREFER_FOR_{job_type.upper()}"
    if (raw := os.getenv(env_key)) is not None:
        try:
            return int(raw)
        except ValueError:
            pass
    return _DEFAULT_PREFERENCES.get(job_type.lower(), _DEFAULT_PREFERENCES["default"])


def pick_gpu_for(
    job_type: str,
    avoid_busy: bool = True,
    avoid_hot: bool = True,
) -> int:
    """Pick the best GPU index for a job type.

    Strategy:
      1. Try the preferred GPU for `job_type` (env-overridable).
      2. If preferred is busy (`avoid_busy=True`) or hot (`avoid_hot=True`),
         try the other GPU.
      3. If both fail filters, fall back to preferred (best effort).
      4. If no GPU found at all → raise GPUSelectionError.
    """
    gpus = available_gpus()
    if not gpus:
        raise GPUSelectionError("No GPU detected via nvidia-smi")

    preferred = _preferred_gpu_for(job_type)
    by_idx = {g.index: g for g in gpus}

    def is_acceptable(g: GPUInfo) -> bool:
        if avoid_busy and g.is_busy:
            return False
        if avoid_hot and g.is_hot:
            return False
        return True

    # Try preferred first
    if preferred in by_idx and is_acceptable(by_idx[preferred]):
        return preferred

    # Try the other(s)
    for g in gpus:
        if g.index != preferred and is_acceptable(g):
            return g.index

    # All filtered out — last resort: return preferred (still exists) or 0
    if preferred in by_idx:
        return preferred
    return gpus[0].index


def wait_until_cool(
    gpu_index: int | None = None,
    threshold: float | None = None,
    poll_interval: float = 5.0,
    max_wait: float = 300.0,
) -> bool:
    """Block until GPU(s) are below threshold temperature.

    Args:
        gpu_index: specific GPU to wait for (None = wait for ALL GPUs cool).
        threshold: cooldown target °C (default GPU_TEMP_COOLDOWN).
        poll_interval: seconds between checks.
        max_wait: give up after this many seconds.

    Returns: True if cooled in time, False on timeout.
    """
    target = threshold if threshold is not None else GPU_TEMP_COOLDOWN
    start = time.monotonic()
    while time.monotonic() - start < max_wait:
        gpus = available_gpus()
        if gpu_index is not None:
            relevant = [g for g in gpus if g.index == gpu_index]
        else:
            relevant = gpus
        if not relevant:
            return False
        max_temp = max(g.temperature_c for g in relevant)
        if max_temp <= target:
            return True
        time.sleep(poll_interval)
    return False


def cuda_visible_devices_for(job_type: str) -> str:
    """Convenience: return a string suitable for CUDA_VISIBLE_DEVICES env var
    based on `pick_gpu_for(job_type)`. Sets PCI bus ordering implicitly.

    NOTE: Using CUDA_VISIBLE_DEVICES requires that the env var actually
    propagates to the subprocess that loads PyTorch. We've observed that
    grandchild processes (e.g. transformers spawned by tts_qwen_clone.py)
    don't always inherit it cleanly. Prefer `device_for()` + an explicit
    `--device cuda:N` CLI flag for robust pinning. This helper is kept
    for callers that genuinely need the env-var form.
    """
    return str(pick_gpu_for(job_type))


def device_for(job_type: str) -> str:
    """Return the PyTorch device string (e.g. ``cuda:1`` or ``cpu``) for a
    given job type — the *single source of truth* for device pinning.

    Use this with an explicit ``--device`` CLI flag instead of the older
    ``CUDA_VISIBLE_DEVICES`` env-var trick. The env-var approach is
    fragile : grandchild Python processes (transformers / accelerate) do
    not always inherit the parent subprocess's environment, so the
    target GPU is silently mis-selected. An explicit device string
    cannot be lost in transit.

    Returns ``"cpu"`` if no CUDA GPU is detected (CI, headless dev box).
    """
    try:
        gpus = available_gpus()
    except Exception:  # noqa: BLE001 — nvidia-smi missing is "no GPU"
        return "cpu"
    if not gpus:
        return "cpu"
    return f"cuda:{pick_gpu_for(job_type)}"


def thermal_check_or_throttle(
    gpu_index: int | None = None,
    abort_threshold: float | None = None,
) -> None:
    """Raise GPUSelectionError if any GPU is above abort threshold.

    Use this BEFORE submitting a heavy job to avoid pushing into shutdown zone.
    """
    abort = abort_threshold if abort_threshold is not None else GPU_TEMP_ABORT
    gpus = available_gpus()
    if gpu_index is not None:
        gpus = [g for g in gpus if g.index == gpu_index]
    for g in gpus:
        if g.temperature_c >= abort:
            raise GPUSelectionError(
                f"GPU {g.index} at {g.temperature_c:.0f} °C exceeds abort "
                f"threshold {abort:.0f} °C — cool down before resubmitting"
            )

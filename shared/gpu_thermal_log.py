"""GPU thermal logger — sample nvidia-smi to CSV, optionally raise on overheat.

Two usage modes:

1. **Background watchdog** during a real batch — start before, stop after :

       from shared.gpu_thermal_log import ThermalLogger
       with ThermalLogger("projects/_thermal_v06_klein_dual.csv", interval_s=10):
           run_my_batch()

   Writes a CSV row per sample : timestamp, gpu_idx, temp_c, power_w, vram_mb.
   Raises `GPUSelectionError` if any GPU crosses `GPU_TEMP_ABORT` (default 88 °C).

2. **Standalone CLI** for ad-hoc monitoring (no Python wrapper) :

       python -m shared.gpu_thermal_log \\
              --output projects/_thermal_dual_test.csv \\
              --interval 5 --duration 1800

   Run in a second terminal while you launch your batch by hand.

Output CSV is append-safe — restarting the same path adds rows, never truncates.
All paths must stay on `/media/adam/ssd1to/` per project rule (never /tmp).
"""
from __future__ import annotations

import argparse
import csv
import logging
import sys
import threading
import time
from contextlib import AbstractContextManager
from pathlib import Path

from shared.gpu_config import (
    GPU_TEMP_ABORT,
    GPUSelectionError,
    available_gpus,
)

logger = logging.getLogger(__name__)

CSV_HEADER = ("timestamp_iso", "elapsed_s", "gpu_idx", "name",
              "temp_c", "power_w", "power_limit_w",
              "vram_used_mb", "vram_total_mb")


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime())


class ThermalLogger(AbstractContextManager):
    """Background thread that polls `available_gpus()` and writes CSV rows.

    Aborts (raises GPUSelectionError on next sample) if any GPU exceeds
    `abort_temp` °C. Can be disabled by setting `abort_temp=None`.
    """

    def __init__(
        self,
        output_path: str | Path,
        interval_s: float = 10.0,
        abort_temp: float | None = GPU_TEMP_ABORT,
    ) -> None:
        self.output_path = Path(output_path)
        self.interval_s = interval_s
        self.abort_temp = abort_temp
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._start_monotonic: float | None = None
        self._abort_msg: str | None = None
        # Project rule: never write outside the SSD
        if not str(self.output_path.resolve()).startswith("/media/adam/ssd1to/"):
            raise ValueError(
                f"Refuse to write outside /media/adam/ssd1to/: {self.output_path}"
            )

    def __enter__(self) -> "ThermalLogger":
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        # Append mode — preserve prior runs
        new_file = not self.output_path.exists()
        self._file = self.output_path.open("a", newline="", buffering=1)
        self._writer = csv.writer(self._file)
        if new_file:
            self._writer.writerow(CSV_HEADER)
        self._start_monotonic = time.monotonic()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info(
            "[thermal_log] start path=%s interval=%.1fs abort=%s",
            self.output_path, self.interval_s,
            f"{self.abort_temp:.0f}°C" if self.abort_temp else "off",
        )
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=self.interval_s + 2)
        try:
            self._file.close()
        except Exception:
            pass
        logger.info("[thermal_log] stop path=%s", self.output_path)
        # If we tripped abort during the run, surface it now
        if self._abort_msg and exc_type is None:
            raise GPUSelectionError(self._abort_msg)
        return False

    def _loop(self) -> None:
        assert self._start_monotonic is not None
        while not self._stop.is_set():
            try:
                gpus = available_gpus()
            except Exception as e:
                logger.warning("[thermal_log] sample failed: %s", e)
                self._stop.wait(self.interval_s)
                continue
            elapsed = time.monotonic() - self._start_monotonic
            ts = _now_iso()
            for g in gpus:
                self._writer.writerow((
                    ts, f"{elapsed:.1f}", g.index, g.name,
                    f"{g.temperature_c:.1f}",
                    f"{g.power_draw_w:.1f}",
                    f"{g.power_limit_w:.0f}",
                    g.vram_used_mb, g.vram_total_mb,
                ))
                if self.abort_temp is not None and g.temperature_c >= self.abort_temp:
                    self._abort_msg = (
                        f"GPU {g.index} hit {g.temperature_c:.1f}°C "
                        f">= abort {self.abort_temp:.0f}°C "
                        f"(t={elapsed:.0f}s) — see {self.output_path}"
                    )
                    self._stop.set()
                    return
            self._stop.wait(self.interval_s)


def _cli() -> int:
    p = argparse.ArgumentParser(description="Standalone GPU thermal logger")
    p.add_argument("--output", "-o", required=True,
                   help="CSV output path (must be under /media/adam/ssd1to/)")
    p.add_argument("--interval", "-i", type=float, default=10.0,
                   help="Sampling interval in seconds (default 10)")
    p.add_argument("--duration", "-d", type=float, default=0,
                   help="Stop after N seconds (0 = run forever, Ctrl-C to stop)")
    p.add_argument("--abort-temp", type=float, default=GPU_TEMP_ABORT,
                   help=f"Abort if any GPU exceeds this °C (default {GPU_TEMP_ABORT:.0f})")
    p.add_argument("--no-abort", action="store_true",
                   help="Disable abort threshold (just log)")
    args = p.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    abort = None if args.no_abort else args.abort_temp
    end_at = time.monotonic() + args.duration if args.duration > 0 else None

    try:
        with ThermalLogger(args.output, interval_s=args.interval, abort_temp=abort):
            try:
                while True:
                    if end_at and time.monotonic() >= end_at:
                        break
                    time.sleep(0.5)
            except KeyboardInterrupt:
                print("\n[thermal_log] interrupted, finalizing CSV …", file=sys.stderr)
    except GPUSelectionError as e:
        print(f"[thermal_log] ABORT: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(_cli())

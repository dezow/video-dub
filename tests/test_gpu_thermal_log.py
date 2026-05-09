"""Tests for shared.gpu_thermal_log — CSV logger + abort threshold."""
import csv
import time
from pathlib import Path
from unittest.mock import patch

import pytest

from shared.gpu_config import GPUSelectionError
from shared.gpu_thermal_log import CSV_HEADER, ThermalLogger
from tests.test_gpu_config import _make_gpu


SSD = Path("/media/adam/ssd1to/ClaudeCode_video-dub/tests/_thermal_tmp")


@pytest.fixture
def tmp_csv(tmp_path_factory):
    # Project rule: writes must stay on the SSD. Use a directory we own there.
    SSD.mkdir(parents=True, exist_ok=True)
    p = SSD / f"thermal_{int(time.time()*1000)}.csv"
    yield p
    if p.exists():
        p.unlink()


def test_writes_header_and_rows(tmp_csv):
    cool = [_make_gpu(0, temp=55), _make_gpu(1, temp=65)]
    with patch("shared.gpu_thermal_log.available_gpus", return_value=cool):
        with ThermalLogger(tmp_csv, interval_s=0.05, abort_temp=None):
            time.sleep(0.2)
    with tmp_csv.open() as f:
        rows = list(csv.reader(f))
    assert tuple(rows[0]) == CSV_HEADER
    assert len(rows) > 1                       # header + samples
    # Every data row has 9 columns and parsable temp
    for r in rows[1:]:
        assert len(r) == 9
        assert float(r[4]) > 0


def test_appends_to_existing(tmp_csv):
    cool = [_make_gpu(0, temp=50)]
    with patch("shared.gpu_thermal_log.available_gpus", return_value=cool):
        with ThermalLogger(tmp_csv, interval_s=0.05, abort_temp=None):
            time.sleep(0.15)
        first_count = sum(1 for _ in tmp_csv.open())
        with ThermalLogger(tmp_csv, interval_s=0.05, abort_temp=None):
            time.sleep(0.15)
    second_count = sum(1 for _ in tmp_csv.open())
    assert second_count > first_count          # appended, not truncated
    # Header appears exactly once
    with tmp_csv.open() as f:
        headers = [r for r in csv.reader(f) if tuple(r) == CSV_HEADER]
    assert len(headers) == 1


def test_abort_on_overheat(tmp_csv):
    hot = [_make_gpu(0, temp=92)]              # > default abort 88
    with patch("shared.gpu_thermal_log.available_gpus", return_value=hot):
        with pytest.raises(GPUSelectionError, match="92"):
            with ThermalLogger(tmp_csv, interval_s=0.05, abort_temp=88):
                time.sleep(0.5)


def test_no_abort_when_disabled(tmp_csv):
    hot = [_make_gpu(0, temp=92)]
    with patch("shared.gpu_thermal_log.available_gpus", return_value=hot):
        with ThermalLogger(tmp_csv, interval_s=0.05, abort_temp=None):
            time.sleep(0.15)                   # no exception


def test_refuses_write_outside_ssd(tmp_path):
    # tmp_path is /tmp/pytest-… — outside /media/adam/ssd1to/
    bad = tmp_path / "x.csv"
    with pytest.raises(ValueError, match="ssd1to"):
        ThermalLogger(bad, interval_s=1)

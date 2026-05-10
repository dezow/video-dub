"""Unit tests for shared.scene_timing — timing plan source-of-truth."""
import math

import pytest

from shared.scene_timing import (
    LayerTiming,
    LayerTimingRequest,
    Phase,
    SceneTimingPlan,
)


# ── LayerTiming.state_at ─────────────────────────────────────────────────────


class TestLayerTimingStateAt:
    def setup_method(self):
        self.lt = LayerTiming(
            enter_start_s=0.0,
            enter_end_s=0.5,
            exit_start_s=2.5,
            exit_end_s=3.0,
        )

    def test_before(self):
        # Negative t → BEFORE
        with pytest.raises(ValueError):
            LayerTiming(0, 0.5, 0.4, 1.0)  # exit_start < enter_end → invalid

    def test_enter_progress(self):
        phase, p = self.lt.state_at(0.0)
        assert phase == Phase.ENTER and abs(p - 0.0) < 0.01
        phase, p = self.lt.state_at(0.25)
        assert phase == Phase.ENTER and abs(p - 0.5) < 0.01
        phase, p = self.lt.state_at(0.49)
        assert phase == Phase.ENTER

    def test_hold_progress(self):
        phase, p = self.lt.state_at(0.5)
        assert phase == Phase.HOLD and abs(p - 0.0) < 0.01
        phase, p = self.lt.state_at(1.5)
        assert phase == Phase.HOLD and abs(p - 0.5) < 0.01

    def test_exit_progress(self):
        phase, p = self.lt.state_at(2.5)
        assert phase == Phase.EXIT and abs(p - 0.0) < 0.01
        phase, p = self.lt.state_at(2.75)
        assert phase == Phase.EXIT and abs(p - 0.5) < 0.01

    def test_after(self):
        phase, p = self.lt.state_at(3.0)
        assert phase == Phase.AFTER

    def test_zero_duration_phases(self):
        # Edge case : enter_start == enter_end (instant entry)
        lt = LayerTiming(0.5, 0.5, 1.5, 2.0)
        phase, p = lt.state_at(0.5)
        # Right at enter_end → HOLD
        assert phase == Phase.HOLD


# ── LayerTimingRequest helpers ───────────────────────────────────────────────


class TestLayerTimingRequest:
    def test_total_required(self):
        r = LayerTimingRequest(
            enter_offset_s=0.1,
            enter_duration_s=0.5,
            exit_duration_s=0.35,
        )
        assert abs(r.total_required_s(min_hold_s=0.2) - (0.1 + 0.5 + 0.2 + 0.35)) < 1e-6

    def test_total_animated(self):
        r = LayerTimingRequest(enter_duration_s=0.5, exit_duration_s=0.35)
        assert abs(r.total_animated_s() - 0.85) < 1e-6


# ── SceneTimingPlan.compute ──────────────────────────────────────────────────


class TestSceneTimingPlanCompute:
    def test_basic_two_layers(self):
        plan = SceneTimingPlan.compute(
            duration_s=3.0,
            layers={
                "image": LayerTimingRequest(
                    enter_offset_s=0.0, enter_duration_s=0.5, exit_duration_s=0.35
                ),
                "text": LayerTimingRequest(
                    enter_offset_s=0.10, enter_duration_s=0.5, exit_duration_s=0.35
                ),
            },
        )
        assert not plan.was_compressed
        img = plan.layers["image"]
        txt = plan.layers["text"]
        # Image enters at 0, ends at 0.5
        assert img.enter_start_s == 0.0
        assert img.enter_end_s == 0.5
        # Text enters at 0.10, ends at 0.60
        assert txt.enter_start_s == 0.10
        assert abs(txt.enter_end_s - 0.60) < 1e-6
        # Both exit in last 0.35s before scene end (3.0)
        assert abs(img.exit_end_s - 3.0) < 1e-6
        assert abs(img.exit_start_s - 2.65) < 1e-6

    def test_auto_compression(self):
        # Request 1.0s but ask for 0.5s enter + 0.5s exit + 0.2s hold = 1.2s needed
        plan = SceneTimingPlan.compute(
            duration_s=1.0,
            layers={
                "image": LayerTimingRequest(
                    enter_duration_s=0.5, exit_duration_s=0.5
                ),
            },
            min_hold_s=0.2,
        )
        assert plan.was_compressed
        # Compression factor = 1.0 / 1.2 ≈ 0.833
        assert abs(plan.compression_factor - (1.0 / 1.2)) < 0.01
        img = plan.layers["image"]
        # Enter dur scaled
        assert abs((img.enter_end_s - img.enter_start_s)
                    - 0.5 * plan.compression_factor) < 0.01

    def test_no_compression_when_fits(self):
        plan = SceneTimingPlan.compute(
            duration_s=10.0,
            layers={
                "image": LayerTimingRequest(
                    enter_duration_s=0.5, exit_duration_s=0.35
                ),
            },
        )
        assert not plan.was_compressed
        assert plan.compression_factor == 1.0

    def test_state_at_after_compression(self):
        plan = SceneTimingPlan.compute(
            duration_s=1.0,
            layers={
                "image": LayerTimingRequest(
                    enter_duration_s=0.5, exit_duration_s=0.5
                ),
            },
            min_hold_s=0.2,
        )
        # At t=0 → ENTER
        phase, p = plan.state_at("image", 0.0)
        assert phase == Phase.ENTER
        # At t=duration_s → AFTER
        phase, _ = plan.state_at("image", 1.01)
        assert phase == Phase.AFTER

    def test_empty_layers_raises(self):
        with pytest.raises(ValueError):
            SceneTimingPlan.compute(duration_s=3.0, layers={})

    def test_zero_duration_raises(self):
        with pytest.raises(ValueError):
            SceneTimingPlan.compute(
                duration_s=0,
                layers={"x": LayerTimingRequest()},
            )

    def test_warnings_recorded_on_compression(self):
        plan = SceneTimingPlan.compute(
            duration_s=0.5,
            layers={
                "image": LayerTimingRequest(
                    enter_duration_s=0.5, exit_duration_s=0.5
                ),
            },
        )
        assert plan.was_compressed
        assert plan.warnings
        assert "Auto-fit" in plan.warnings[0]

    def test_to_dict_serializable(self):
        plan = SceneTimingPlan.compute(
            duration_s=3.0,
            layers={
                "img": LayerTimingRequest(enter_duration_s=0.5, exit_duration_s=0.35),
            },
        )
        d = plan.to_dict()
        assert "duration_s" in d
        assert "layers" in d
        assert "img" in d["layers"]
        # JSON-serializable
        import json
        json.dumps(d)

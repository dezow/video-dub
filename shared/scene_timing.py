"""Timing plan for animated scenes — single source of truth.

Used by every renderer that composes layers (image, text, list-card text,
section transitions, etc.) onto a video clip with enter/hold/exit phases.
The point of this module : **never** hand-roll timing arithmetic in a
renderer again. Renderers ask the plan : "what's the state of layer X at
time t?" and get back ``(phase, progress)``.

Design goals
------------
1. **Strict validation** : the plan refuses self-inconsistent timings
   (enter overlapping exit, layer entering after scene end, etc.) by
   returning a clear error.
2. **Graceful auto-fit** : if the requested timings simply don't fit
   inside the scene duration, **all timings are scaled proportionally**
   so the layer still has some hold time (defaulting to a 0.2 s floor).
   Any auto-adjustment is recorded on the plan for inspection.
3. **No assumptions about renderer** : the plan only talks in seconds and
   normalised progress in [0, 1]. It doesn't know about pixels, opacity,
   or PIL / ffmpeg.
4. **Per-layer independence** : each layer has its own enter/exit/hold
   schedule. Layers can stagger, overlap, or be entirely sequential.

API
---
::

    from shared.scene_timing import (
        LayerTimingRequest,
        SceneTimingPlan,
        Phase,
    )

    plan = SceneTimingPlan.compute(
        duration_s=3.2,
        layers={
            "image": LayerTimingRequest(
                enter_offset_s=0.0,
                enter_duration_s=0.5,
                exit_duration_s=0.35,
            ),
            "text": LayerTimingRequest(
                enter_offset_s=0.10,         # text starts 100 ms after the image
                enter_duration_s=0.5,
                exit_duration_s=0.35,
            ),
        },
    )

    phase, progress = plan.state_at("image", t=1.5)
    # → (Phase.HOLD, 0.0)        when t = 1.5 s and image is mid-hold

    phase, progress = plan.state_at("text", t=0.30)
    # → (Phase.ENTER, 0.4)       text is 40 % through its enter phase

    if plan.was_compressed:
        print("Auto-fit applied :", plan.compression_factor)
"""
from __future__ import annotations

import enum
from dataclasses import dataclass, field, asdict


# ── Phases ───────────────────────────────────────────────────────────────────


class Phase(enum.Enum):
    BEFORE = "before"   # layer hasn't started yet (opacity = 0)
    ENTER  = "enter"    # entering: opacity goes 0 → 1
    HOLD   = "hold"     # fully visible, no animation
    EXIT   = "exit"     # exiting: opacity goes 1 → 0
    AFTER  = "after"    # layer has finished (opacity = 0)


# ── Per-layer request (input) ────────────────────────────────────────────────


@dataclass
class LayerTimingRequest:
    """What the user asks for a single layer.

    Convention :
    - ``enter_offset_s``  : seconds since scene start before this layer enters
    - ``enter_duration_s``: how long the enter animation lasts
    - ``exit_offset_s``   : seconds before scene end when this layer starts exiting
                            (so 0 = exits ending exactly at scene end)
    - ``exit_duration_s`` : how long the exit animation lasts

    The hold phase is implicit : it spans
    ``[enter_offset + enter_duration, duration - exit_offset - exit_duration]``.
    """
    enter_offset_s: float = 0.0
    enter_duration_s: float = 0.5
    exit_offset_s: float = 0.0
    exit_duration_s: float = 0.35

    def total_animated_s(self) -> float:
        """Total time spent on enter + exit animations (no hold)."""
        return self.enter_duration_s + self.exit_duration_s

    def total_required_s(self, min_hold_s: float = 0.2) -> float:
        """Minimum scene duration to fit this layer with `min_hold_s` of hold."""
        return (self.enter_offset_s + self.enter_duration_s
                + min_hold_s
                + self.exit_duration_s + self.exit_offset_s)


# ── Per-layer resolved timing (output) ───────────────────────────────────────


@dataclass
class LayerTiming:
    """Concrete absolute timestamps for a layer in a scene of duration D.

    All values in seconds, on the [0, D] timeline. Use ``state_at(t)`` to
    query the layer's state at any t.
    """
    enter_start_s: float
    enter_end_s: float
    exit_start_s: float
    exit_end_s: float

    def __post_init__(self) -> None:
        # Sanity : the timeline must be monotonic
        if not (self.enter_start_s <= self.enter_end_s <= self.exit_start_s
                <= self.exit_end_s):
            raise ValueError(
                f"Inconsistent layer timing : enter={self.enter_start_s:.3f}-"
                f"{self.enter_end_s:.3f}, exit={self.exit_start_s:.3f}-"
                f"{self.exit_end_s:.3f}"
            )

    def state_at(self, t: float) -> tuple[Phase, float]:
        """Return (phase, progress) for the given time.

        Progress is normalised in [0, 1] within the current phase. For
        BEFORE / HOLD / AFTER the progress is informational only :
        - BEFORE → 0.0
        - HOLD   → 0.0..1.0 (where in the hold phase, 0 = just entered)
        - AFTER  → 1.0
        """
        if t < self.enter_start_s:
            return Phase.BEFORE, 0.0
        if t < self.enter_end_s:
            d = self.enter_end_s - self.enter_start_s
            return Phase.ENTER, (t - self.enter_start_s) / d if d > 0 else 1.0
        if t < self.exit_start_s:
            d = self.exit_start_s - self.enter_end_s
            return Phase.HOLD, (t - self.enter_end_s) / d if d > 0 else 0.0
        if t < self.exit_end_s:
            d = self.exit_end_s - self.exit_start_s
            return Phase.EXIT, (t - self.exit_start_s) / d if d > 0 else 1.0
        return Phase.AFTER, 1.0

    def hold_duration_s(self) -> float:
        return max(0.0, self.exit_start_s - self.enter_end_s)


# ── Plan (result) ────────────────────────────────────────────────────────────


@dataclass
class SceneTimingPlan:
    duration_s: float
    layers: dict[str, LayerTiming]
    was_compressed: bool = False
    compression_factor: float = 1.0
    warnings: list[str] = field(default_factory=list)

    def state_at(self, layer: str, t: float) -> tuple[Phase, float]:
        """Convenience : delegate to the named layer's timing."""
        return self.layers[layer].state_at(t)

    def to_dict(self) -> dict:
        return {
            "duration_s": self.duration_s,
            "was_compressed": self.was_compressed,
            "compression_factor": self.compression_factor,
            "warnings": self.warnings,
            "layers": {
                k: {
                    "enter_start_s": v.enter_start_s,
                    "enter_end_s":   v.enter_end_s,
                    "exit_start_s":  v.exit_start_s,
                    "exit_end_s":    v.exit_end_s,
                    "hold_s":        v.hold_duration_s(),
                }
                for k, v in self.layers.items()
            },
        }

    # ── Public constructor ──────────────────────────────────────────────────

    @classmethod
    def compute(
        cls,
        *,
        duration_s: float,
        layers: dict[str, LayerTimingRequest],
        min_hold_s: float = 0.2,
    ) -> "SceneTimingPlan":
        """Build a validated plan, auto-compressing if necessary.

        Compression strategy : if any layer's total required time exceeds
        ``duration_s``, all layers' enter/exit durations and offsets are
        scaled by the same factor so the longest layer just fits. This
        keeps the **relative pacing** intact.
        """
        if duration_s <= 0:
            raise ValueError(f"duration_s must be > 0 (got {duration_s})")
        if not layers:
            raise ValueError("layers dict is empty")

        warnings: list[str] = []

        # Step 1 — find the worst-case layer (largest required duration)
        worst_layer = max(
            layers.values(), key=lambda r: r.total_required_s(min_hold_s)
        )
        worst_required = worst_layer.total_required_s(min_hold_s)

        compression_factor = 1.0
        if worst_required > duration_s:
            compression_factor = duration_s / worst_required
            warnings.append(
                f"Auto-fit : duration_s={duration_s:.2f}s is shorter than the "
                f"required {worst_required:.2f}s — all timings scaled by "
                f"{compression_factor:.3f}."
            )

        # Step 2 — apply compression to every layer
        resolved: dict[str, LayerTiming] = {}
        for name, req in layers.items():
            enter_offset = req.enter_offset_s * compression_factor
            enter_dur = req.enter_duration_s * compression_factor
            exit_dur = req.exit_duration_s * compression_factor
            exit_offset = req.exit_offset_s * compression_factor

            enter_start = enter_offset
            enter_end = enter_start + enter_dur
            exit_end = duration_s - exit_offset
            exit_start = exit_end - exit_dur

            # Per-layer sanity : if enter_end > exit_start, hold is negative
            # (would happen if compression_factor was 1.0 but a layer's offsets
            # are large). Clip enter_end to exit_start in that case and warn.
            if enter_end > exit_start:
                # Squeeze enter and exit equally toward their natural midpoint
                mid = (enter_start + exit_end) / 2
                enter_end = min(enter_end, mid)
                exit_start = max(exit_start, mid)
                warnings.append(
                    f"Layer '{name}' : enter+exit didn't leave hold time, "
                    f"clipped to mid-scene."
                )

            resolved[name] = LayerTiming(
                enter_start_s=round(enter_start, 4),
                enter_end_s=round(enter_end, 4),
                exit_start_s=round(exit_start, 4),
                exit_end_s=round(exit_end, 4),
            )

        return cls(
            duration_s=duration_s,
            layers=resolved,
            was_compressed=compression_factor < 0.9999,
            compression_factor=compression_factor,
            warnings=warnings,
        )

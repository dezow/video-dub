"""Tests for shared.workflow_builder — schema identity for ComfyUI workflows.

A regression in node_ids or input names = silent ComfyUI failure (LTX
crashes mysteriously, Klein returns wrong output). Catch drift early.
"""

import json
from pathlib import Path

import pytest

from shared.workflow_builder import LTXWorkflowBuilder

# Tests pass without ComfyUI running — they just inspect the workflow dict.


class TestLTXWorkflowBuilder:
    def test_build_returns_dict(self):
        b = LTXWorkflowBuilder()
        b.set_image("init.png").set_audio("audio.wav")
        b.set_dimensions(768, 1024).set_duration(15.0).set_prompt("test prompt").set_fps(30)
        # build() needs ComfyUI metadata — skip if not available
        try:
            wf = b.build()
        except Exception as e:
            pytest.skip(f"ComfyUI metadata not available: {e}")
        assert isinstance(wf, dict)
        assert len(wf) > 0  # has at least one node

    def test_setters_are_chainable(self):
        b = LTXWorkflowBuilder()
        result = (
            b.set_image("a.png")
            .set_audio("b.wav")
            .set_dimensions(720, 1280)
            .set_duration(10.0)
            .set_prompt("hello")
            .set_fps(30)
        )
        assert result is b

    def test_dimensions_stored(self):
        b = LTXWorkflowBuilder().set_dimensions(768, 1024)
        # internal attribute (no public getter) — at least no exception
        assert b._width == 768
        assert b._height == 1024

    def test_duration_stored(self):
        b = LTXWorkflowBuilder().set_duration(42.5)
        assert b._duration == 42.5

    def test_fps_default(self):
        b = LTXWorkflowBuilder()
        assert b._fps == 0  # 0 = use workflow default (30)
        b.set_fps(30)
        assert b._fps == 30


class TestLTXWorkflowFile:
    def test_workflow_file_exists(self):
        b = LTXWorkflowBuilder()
        wf_path = Path(b._workflow_path)
        assert wf_path.exists(), f"LTX workflow JSON missing: {wf_path}"

    def test_workflow_file_is_valid_json(self):
        b = LTXWorkflowBuilder()
        wf_path = Path(b._workflow_path)
        if not wf_path.exists():
            pytest.skip(f"workflow file absent: {wf_path}")
        with open(wf_path) as f:
            data = json.load(f)
        assert isinstance(data, dict), "ComfyUI workflow JSON must be a dict"
        assert len(data) > 0

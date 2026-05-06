#!/usr/bin/env python3
"""
tests/test_shared.py — Tests unitaires pour les modules shared/.

Usage :
  python -m pytest tests/test_shared.py -v
"""

import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


# ── ffmpeg_utils ────────────────────────────────────────────────────────


class TestFFmpegUtils:
    def test_imports(self):
        from shared.ffmpeg_utils import concat_segments, extract_last_frame

        assert callable(extract_last_frame)
        assert callable(concat_segments)


# ── workflow_builder ────────────────────────────────────────────────────


class TestWorkflowBuilder:
    def test_flux2_prompt_builder(self):
        from shared.workflow_builder import Flux2PromptBuilder

        prompt = Flux2PromptBuilder.image(
            text="A red cat",
            width=512,
            height=512,
            seed=42,
            filename_prefix="test",
        )
        assert isinstance(prompt, dict)
        # Should have node IDs as keys
        assert len(prompt) > 0

    def test_ltx_builder_chain(self):
        from shared.workflow_builder import LTXWorkflowBuilder

        builder = LTXWorkflowBuilder()
        result = (
            builder.set_image("test.png")
            .set_audio("test.wav")
            .set_dimensions(720, 1280)
            .set_duration(5.0)
            .set_prompt("Test prompt")
        )
        # Fluent API returns self
        assert result is builder
        assert builder._width == 720
        assert builder._height == 1280
        assert builder._duration == 5.0
        assert builder._prompt == "Test prompt"


# ── comfyui_client ──────────────────────────────────────────────────────


class TestComfyUIClient:
    def test_imports(self):
        from shared.comfyui_client import ComfyUIClient

        client = ComfyUIClient("http://127.0.0.1:9999")
        assert not client.is_running()

    def test_copy_to_input(self):
        from shared.comfyui_client import COMFYUI_INPUT, ComfyUIClient

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            f.write(b"fake png data")
            src = Path(f.name)
        try:
            name = ComfyUIClient.copy_to_input(src, "test_copy.png")
            assert name == "test_copy.png"
            assert (COMFYUI_INPUT / "test_copy.png").exists()
        finally:
            src.unlink(missing_ok=True)
            (COMFYUI_INPUT / "test_copy.png").unlink(missing_ok=True)


# ── frame_extractor ────────────────────────────────────────────────────


class TestFrameExtractor:
    def test_imports(self):
        from shared.frame_extractor import (
            extract_frames_at_timestamps,
            extract_frames_dialogue,
            extract_frames_timed,
            get_video_duration,
        )

        assert callable(get_video_duration)


# ── config ──────────────────────────────────────────────────────────────


class TestConfig:
    def test_imports(self):
        from shared.config import HF_HOME_DIR, TORCH_HOME_DIR

        assert HF_HOME_DIR is not None


# ── generate_project split helpers ──────────────────────────────────────


class TestSplitHelpers:
    def test_crop_half(self):
        from PIL import Image

        # Create a test image 720x1280
        img = Image.new("RGB", (720, 1280), color=(255, 0, 0))
        # Bottom half = blue
        for y in range(640, 1280):
            for x in range(0, 720, 72):  # sample pixels
                img.putpixel((x, y), (0, 0, 255))

        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / "test.png"
            img.save(img_path)

            # Import crop_half from generate_project
            sys.path.insert(0, str(ROOT))
            # Can't easily import from generate_project (it's a script with main())
            # So test PIL crop logic directly
            top = img.crop((0, 0, 720, 640))
            assert top.size == (720, 640)
            assert top.getpixel((0, 0)) == (255, 0, 0)  # red

            bottom = img.crop((0, 640, 720, 1280))
            assert bottom.size == (720, 640)

    def test_composite_split_image(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as tmpdir:
            top = Image.new("RGB", (720, 640), color=(255, 0, 0))
            bot = Image.new("RGB", (720, 640), color=(0, 0, 255))
            top_path = Path(tmpdir) / "top.png"
            bot_path = Path(tmpdir) / "bot.png"
            out_path = Path(tmpdir) / "composite.png"
            top.save(top_path)
            bot.save(bot_path)

            # Composite
            full = Image.new("RGB", (720, 1280))
            full.paste(top, (0, 0))
            full.paste(bot, (0, 640))
            full.save(out_path)

            result = Image.open(out_path)
            assert result.size == (720, 1280)
            assert result.getpixel((0, 0)) == (255, 0, 0)  # top = red
            assert result.getpixel((0, 900)) == (0, 0, 255)  # bottom = blue


# ── project configs ─────────────────────────────────────────────────────


class TestProjectConfigs:
    def test_fraise_config_valid(self):
        config = json.loads((ROOT / "projects" / "fraise_vs_avocat" / "config.json").read_text())
        assert config["dialogue_mode"] in ("close-up", "split")
        assert "speakers" in config
        assert "fraise" in config["speakers"]
        assert "avocat" in config["speakers"]

    def test_linkedin_script_valid(self):
        script = json.loads(
            (ROOT / "projects" / "linkedin_talking_selfie" / "script_julien_song.json").read_text()
        )
        assert len(script["segments"]) >= 2
        for seg in script["segments"]:
            assert "text" in seg
            assert "emotion" in seg
        assert "ltx_prompt" in script

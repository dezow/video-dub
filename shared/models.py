"""
shared/models.py — Dataclasses légères (sans FastAPI/Pydantic requis).
Utilisées pour typer les échanges entre briques en mode local.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import List


@dataclass
class WordTS:
    word: str
    start: float
    end: float


@dataclass
class Segment:
    text: str
    start: float
    end: float
    words: List[WordTS] = field(default_factory=list)


@dataclass
class SeparateResult:
    vocals_path: str
    background_path: str
    raw_audio_path: str
    duration_seconds: float


@dataclass
class TranscribeResult:
    transcript_path: str
    segments: List[Segment]
    detected_language: str


@dataclass
class TranslateResult:
    translated_path: str
    segment_count: int


@dataclass
class SynthesizeResult:
    audio_path: str
    duration_seconds: float
    backend_used: str


@dataclass
class AlignResult:
    ass_path: str
    srt_path: str
    emojis_json_path: str = ""
    videowizard_segments_path: str = ""


@dataclass
class RenderResult:
    output_path: str
    file_size_mb: float


@dataclass
class VideoWizardResult:
    output_path: str
    template: str


@dataclass
class AvatarResult:
    output_path: str
    avatar_video_path: str = ""   # intermediate MuseTalk output (reusable for overlaying other videos)
    duration_seconds: float = 0.0

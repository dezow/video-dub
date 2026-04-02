from .nodes_tts import (
    PipelineTTSXTTS2Node,
    PipelineTTSF5Node,
    PipelineTTSChatterboxNode,
    PipelineTTSQwen3Node,
    PipelineTTSQwen3CloneNode,
    PipelineTTSQwen3CustomNode,
    PipelineTTSKokoroNode,
    PipelineTTSVoxtralNode,
    PipelineTTSDialogueNode,
)
from .nodes_langdetect import PipelineLangDetectNode
from .nodes_translate import PipelineTranslateNode
from .nodes_separator import PipelineSeparatorNode
from .nodes_asr import PipelineASRNode
from .nodes_reformulate import PipelineReformulateNode
from .nodes_subtitles import PipelineSubtitlesNode
from .nodes_video_load import PipelineVideoLoadNode
from .nodes_wan import PipelineWanT2VNode, PipelineWanI2VNode
from .nodes_flux2 import PipelineFlux2ImageNode

NODE_CLASS_MAPPINGS = {
    "PipelineTTSXTTS2":      PipelineTTSXTTS2Node,
    "PipelineTTSF5":         PipelineTTSF5Node,
    "PipelineTTSChatterbox": PipelineTTSChatterboxNode,
    "PipelineTTSQwen3":      PipelineTTSQwen3Node,
    "PipelineTTSQwen3Clone": PipelineTTSQwen3CloneNode,
    "PipelineTTSQwen3Custom": PipelineTTSQwen3CustomNode,
    "PipelineTTSKokoro":     PipelineTTSKokoroNode,
    "PipelineTTSVoxtral":    PipelineTTSVoxtralNode,
    "PipelineTTSDialogue":   PipelineTTSDialogueNode,
    "PipelineLangDetect":    PipelineLangDetectNode,
    "PipelineTranslate":     PipelineTranslateNode,
    "PipelineSeparator":     PipelineSeparatorNode,
    "PipelineASR":           PipelineASRNode,
    "PipelineReformulate":   PipelineReformulateNode,
    "PipelineSubtitles":     PipelineSubtitlesNode,
    "PipelineVideoLoad":     PipelineVideoLoadNode,
    "PipelineWanT2V":        PipelineWanT2VNode,
    "PipelineWanI2V":        PipelineWanI2VNode,
    "PipelineFlux2Image":    PipelineFlux2ImageNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PipelineTTSXTTS2":      "Pipeline TTS — XTTS2",
    "PipelineTTSF5":         "Pipeline TTS — F5",
    "PipelineTTSChatterbox": "Pipeline TTS — Chatterbox",
    "PipelineTTSQwen3":      "Pipeline TTS — Qwen3",
    "PipelineTTSQwen3Clone": "Pipeline TTS — Qwen3 Clone",
    "PipelineTTSQwen3Custom": "Pipeline TTS — Qwen3 Custom",
    "PipelineTTSKokoro":     "Pipeline TTS — Kokoro",
    "PipelineTTSVoxtral":    "Pipeline TTS — Voxtral",
    "PipelineTTSDialogue":   "Pipeline TTS — Dialogue",
    "PipelineLangDetect":    "Pipeline Lang Detect",
    "PipelineTranslate":     "Pipeline Translate",
    "PipelineSeparator":     "Pipeline Separator",
    "PipelineASR":           "Pipeline ASR",
    "PipelineReformulate":   "Pipeline Reformulate",
    "PipelineSubtitles":     "Pipeline Subtitles",
    "PipelineVideoLoad":     "Pipeline Video Load",
    "PipelineWanT2V":        "Pipeline Wan 2.2 — Text to Video",
    "PipelineWanI2V":        "Pipeline Wan 2.2 — Image to Video",
    "PipelineFlux2Image":    "Pipeline Flux 2 — Image",
}

from .nodes_tts import PipelineTTSNode
from .nodes_langdetect import PipelineLangDetectNode
from .nodes_translate import PipelineTranslateNode
from .nodes_separator import PipelineSeparatorNode
from .nodes_asr import PipelineASRNode
from .nodes_reformulate import PipelineReformulateNode
from .nodes_subtitles import PipelineSubtitlesNode
from .nodes_video_load import PipelineVideoLoadNode

NODE_CLASS_MAPPINGS = {
    "PipelineTTS":         PipelineTTSNode,
    "PipelineLangDetect":  PipelineLangDetectNode,
    "PipelineTranslate":   PipelineTranslateNode,
    "PipelineSeparator":   PipelineSeparatorNode,
    "PipelineASR":         PipelineASRNode,
    "PipelineReformulate": PipelineReformulateNode,
    "PipelineSubtitles":   PipelineSubtitlesNode,
    "PipelineVideoLoad":   PipelineVideoLoadNode,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "PipelineTTS":         "Pipeline TTS",
    "PipelineLangDetect":  "Pipeline Lang Detect",
    "PipelineTranslate":   "Pipeline Translate",
    "PipelineSeparator":   "Pipeline Separator",
    "PipelineASR":         "Pipeline ASR",
    "PipelineReformulate": "Pipeline Reformulate",
    "PipelineSubtitles":   "Pipeline Subtitles",
    "PipelineVideoLoad":   "Pipeline Video Load",
}

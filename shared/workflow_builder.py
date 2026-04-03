"""
shared/workflow_builder.py
──────────────────────────
Builder pour construire des prompts API ComfyUI a partir de workflows sauvegardes.

Abstrait les node IDs hardcodes et le wiring LTX/Flux2.

=== INTEROPERABILITE UI <-> CLI ===

WORKFLOW SOURCE : comfyui/user/default/workflows/CC1_copy_and_present.json
  - NE PAS re-sauvegarder depuis l'UI ComfyUI (les node IDs changeraient)
  - Pour modifier le workflow : editer le JSON directement, puis tester via CLI
  - Si les node IDs changent, mettre a jour les constantes _NODE_* ci-dessous

MODELES REQUIS (dans workspace/.cache/comfyui/) :
  - diffusion_models/flux2_dev_fp8mixed.safetensors  (Flux 2 Dev)
  - clip/mistral_3_small_flux2_fp8.safetensors       (Flux 2 text encoder)
  - vae/flux2-vae.safetensors                        (Flux 2 VAE)
  - LTX models : inclus dans le workflow CC1 (pas de telechargement separe)

INPUTS/OUTPUTS :
  - CLI copie les inputs dans comfyui/input/ via ComfyUIClient.copy_to_input()
  - L'UI utilise directement comfyui/input/ et comfyui/output/
  - Les deux partagent le meme espace -> parfaitement interoperable

NAMING :
  - Utiliser shared/naming.py pour TOUS les noms de fichiers
  - Ne jamais inventer de convention locale dans les scripts

Usage :
    from shared.workflow_builder import LTXWorkflowBuilder, Flux2PromptBuilder

    # LTX-2.3 Image-to-Video
    builder = LTXWorkflowBuilder()
    prompt = (builder
        .set_image("scene.png")
        .set_audio("narration.wav")
        .set_dimensions(720, 1280)
        .set_duration(18.0)
        .set_prompt("Character speaks to camera. Static camera.")
        .build())

    # Flux 2 Image
    prompt = Flux2PromptBuilder.image(
        text="A strawberry...", width=720, height=1280, seed=555)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Ensure comfyui is importable for expand_workflow
if str(ROOT / "comfyui") not in sys.path:
    sys.path.insert(0, str(ROOT / "comfyui"))


class LTXWorkflowBuilder:
    """Builder for LTX-2.3 audio-conditioned image-to-video workflows."""

    # Node IDs in the CC1_copy_and_present.json workflow
    # These are internal to the LTX component after expand_workflow()
    _NODE_IMAGE = "269"      # LoadImage (original)
    _NODE_AUDIO = "369"      # PipelineTTSQwen3 (original, replaced by LoadAudio)
    _NODE_PIPELINE = ["366", "368", "367", "369"]  # VideoLoad, Sep, ASR, TTS
    _NODE_DURATION = "331"   # PrimitiveFloat (duration)
    _NODE_WIDTH = "330"      # PrimitiveInt (width)
    _NODE_HEIGHT = "324"     # PrimitiveInt (height)
    _NODE_PROMPT = "319"     # PrimitiveStringMultiline (text prompt)
    _NODE_FPS = "323"        # PrimitiveInt (frame rate)

    def __init__(self, workflow_name: str = "CC1_copy_and_present.json"):
        self._workflow_path = (
            ROOT / "comfyui" / "user" / "default" / "workflows" / workflow_name
        )
        self._image_name = ""
        self._audio_name = ""
        self._width = 720
        self._height = 1280
        self._duration = 0.0
        self._prompt = ""
        self._fps = 0  # 0 = use workflow default (30)
        self._api_url = "http://127.0.0.1:8188"

    def set_image(self, comfyui_input_name: str) -> "LTXWorkflowBuilder":
        """Set the image filename (must be in comfyui/input/)."""
        self._image_name = comfyui_input_name
        return self

    def set_audio(self, comfyui_input_name: str) -> "LTXWorkflowBuilder":
        """Set the audio filename (must be in comfyui/input/)."""
        self._audio_name = comfyui_input_name
        return self

    def set_dimensions(self, width: int, height: int) -> "LTXWorkflowBuilder":
        self._width = width
        self._height = height
        return self

    def set_duration(self, seconds: float) -> "LTXWorkflowBuilder":
        self._duration = seconds
        return self

    def set_prompt(self, text: str) -> "LTXWorkflowBuilder":
        self._prompt = text
        return self

    def set_fps(self, fps: int) -> "LTXWorkflowBuilder":
        self._fps = fps
        return self

    def set_api_url(self, url: str) -> "LTXWorkflowBuilder":
        self._api_url = url
        return self

    def build(self) -> dict:
        """Expand workflow and return API-ready prompt dict."""
        from run_workflow import get_object_info, expand_workflow

        with open(self._workflow_path) as f:
            wf = json.load(f)

        object_info = get_object_info(self._api_url)
        prompt = expand_workflow(wf, object_info)

        # Remove pipeline nodes
        for nid in self._NODE_PIPELINE:
            prompt.pop(nid, None)

        # Add LoadImage + LoadAudio
        if self._image_name:
            prompt["9990"] = {
                "class_type": "LoadImage",
                "inputs": {"image": self._image_name},
            }
        if self._audio_name:
            prompt["9991"] = {
                "class_type": "LoadAudio",
                "inputs": {"audio": self._audio_name},
            }

        # Rewire connections
        for nid, node in prompt.items():
            for inp_name, val in list(node["inputs"].items()):
                if isinstance(val, list):
                    ref = str(val[0])
                    if ref == self._NODE_IMAGE and self._image_name:
                        node["inputs"][inp_name] = ["9990", val[1]]
                    elif ref == self._NODE_AUDIO and self._audio_name:
                        node["inputs"][inp_name] = ["9991", 0]
                    elif ref in self._NODE_PIPELINE:
                        del node["inputs"][inp_name]

        # Set parameters
        if self._duration > 0 and self._NODE_DURATION in prompt:
            prompt[self._NODE_DURATION]["inputs"]["value"] = self._duration
        if self._NODE_WIDTH in prompt:
            prompt[self._NODE_WIDTH]["inputs"]["value"] = self._width
        if self._NODE_HEIGHT in prompt:
            prompt[self._NODE_HEIGHT]["inputs"]["value"] = self._height
        if self._prompt and self._NODE_PROMPT in prompt:
            prompt[self._NODE_PROMPT]["inputs"]["value"] = self._prompt
        if self._fps > 0 and self._NODE_FPS in prompt:
            prompt[self._NODE_FPS]["inputs"]["value"] = self._fps

        return prompt


class Flux2PromptBuilder:
    """Static builder for Flux 2 Dev image generation prompts."""

    _UNET = "flux2_dev_fp8mixed.safetensors"
    _CLIP = "mistral_3_small_flux2_fp8.safetensors"
    _VAE = "flux2-vae.safetensors"

    # Model location mapping for validation
    _MODEL_DIRS = {
        "flux2_dev_fp8mixed.safetensors": "diffusion_models",
        "mistral_3_small_flux2_fp8.safetensors": "text_encoders",
        "flux2-vae.safetensors": "vae",
    }

    @classmethod
    def validate_models(cls) -> list:
        """Check that all required Flux2 models exist. Returns list of missing."""
        cache_dir = ROOT / "workspace" / ".cache" / "comfyui"
        missing = []
        for model_file, subdir in cls._MODEL_DIRS.items():
            path = cache_dir / subdir / model_file
            if not path.exists():
                missing.append(f"{subdir}/{model_file}")
        return missing

    @classmethod
    def image(cls, text: str, width: int = 1024, height: int = 1024,
              seed: int = 42, steps: int = 28, cfg: float = 3.5,
              filename_prefix: str = "flux2_output") -> dict:
        """Build a complete Flux 2 image generation prompt."""
        missing = cls.validate_models()
        if missing:
            raise FileNotFoundError(
                f"Missing Flux2 models in workspace/.cache/comfyui/: {', '.join(missing)}"
            )
        return {
            "1": {"class_type": "UNETLoader", "inputs": {
                "unet_name": cls._UNET, "weight_dtype": "fp8_e4m3fn"}},
            "2": {"class_type": "CLIPLoader", "inputs": {
                "clip_name": cls._CLIP, "type": "flux2"}},
            "3": {"class_type": "VAELoader", "inputs": {
                "vae_name": cls._VAE}},
            "4": {"class_type": "CLIPTextEncode", "inputs": {
                "text": text, "clip": ["2", 0]}},
            "5": {"class_type": "EmptyFlux2LatentImage", "inputs": {
                "width": width, "height": height, "batch_size": 1}},
            "6": {"class_type": "KSampler", "inputs": {
                "model": ["1", 0], "positive": ["4", 0], "negative": ["4", 0],
                "latent_image": ["5", 0], "seed": seed, "steps": steps,
                "cfg": cfg, "sampler_name": "euler", "scheduler": "simple",
                "denoise": 1.0}},
            "7": {"class_type": "VAEDecode", "inputs": {
                "samples": ["6", 0], "vae": ["3", 0]}},
            "8": {"class_type": "SaveImage", "inputs": {
                "images": ["7", 0], "filename_prefix": filename_prefix}},
        }

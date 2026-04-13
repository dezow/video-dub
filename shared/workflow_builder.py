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
  - diffusion_models/flux2_dev_fp8mixed.safetensors  (Flux 2 Dev — channel E)
  - diffusion_models/flux-2-klein-4b-fp8.safetensors (Klein 4B — channel F)
  - text_encoders/mistral_3_small_flux2_fp8.safetensors (Flux 2 text encoder)
  - text_encoders/qwen_3_4b.safetensors              (Klein text encoder)
  - vae/flux2-vae.safetensors                        (shared VAE)
  - LTX models : inclus dans le workflow CC1 (pas de telechargement separe)

INPUTS/OUTPUTS :
  - CLI copie les inputs dans comfyui/input/ via ComfyUIClient.copy_to_input()
  - L'UI utilise directement comfyui/input/ et comfyui/output/
  - Les deux partagent le meme espace -> parfaitement interoperable

NAMING :
  - Utiliser shared/naming.py pour TOUS les noms de fichiers
  - Ne jamais inventer de convention locale dans les scripts

Usage :
    from shared.workflow_builder import LTXWorkflowBuilder, Klein4BPromptBuilder, Flux2PromptBuilder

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


class Klein4BPromptBuilder:
    """Static builder for Flux 2 Klein 4B image generation prompts.

    Klein 4B is the fast production model (~6s/image at 4 steps).
    Uses Qwen 3 4B as text encoder. Same VAE as Flux 2 Dev.
    Default resolution: 1024x576 (16:9 horizontal for microlearning).

    Models (in workspace/.cache/comfyui/):
      - diffusion_models/flux-2-klein-4b-fp8.safetensors
      - text_encoders/qwen_3_4b.safetensors
      - vae/flux2-vae.safetensors

    Usage:
        prompt = Klein4BPromptBuilder.image(
            text="Simple black and white line drawing...",
            seed=900, filename_prefix="shot_01_flux_F")
    """

    _UNET = "flux-2-klein-4b-fp8.safetensors"
    _CLIP = "qwen_3_4b.safetensors"
    _VAE = "flux2-vae.safetensors"

    _MODEL_DIRS = {
        "flux-2-klein-4b-fp8.safetensors": "diffusion_models",
        "qwen_3_4b.safetensors": "text_encoders",
        "flux2-vae.safetensors": "vae",
    }

    @classmethod
    def validate_models(cls) -> list:
        """Check that all required Klein 4B models exist. Returns list of missing."""
        cache_dir = ROOT / "workspace" / ".cache" / "comfyui"
        missing = []
        for model_file, subdir in cls._MODEL_DIRS.items():
            path = cache_dir / subdir / model_file
            if not path.exists():
                missing.append(f"{subdir}/{model_file}")
        return missing

    @classmethod
    def image(cls, text: str, width: int = 1024, height: int = 576,
              seed: int = 900, steps: int = 4, cfg: float = 1.0,
              filename_prefix: str = "klein4b_output") -> dict:
        """Build a complete Klein 4B image generation prompt.

        Default params match production manifest:
          steps=4, cfg=1.0, euler/simple, seed=900, 1024x576
        """
        missing = cls.validate_models()
        if missing:
            raise FileNotFoundError(
                f"Missing Klein 4B models in workspace/.cache/comfyui/: {', '.join(missing)}"
            )
        return {
            "1": {"class_type": "UNETLoader", "inputs": {
                "unet_name": cls._UNET, "weight_dtype": "default"}},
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


class SDXLTurboPromptBuilder:
    """
    Build ComfyUI API prompts for SDXL Turbo image generation.

    SDXL Turbo uses Adversarial Diffusion Distillation — generates in 1-4 steps.
    CFG must be 1.0. Negative prompts are not used.
    Native resolution: 512x512 (higher works but quality degrades).

    Models (in workspace/.cache/comfyui/):
      - checkpoints/sd_xl_turbo_1.0_fp16.safetensors
      - loras/DoodleRedmond-Doodle-DoodleRedm.safetensors  (optional)
      - loras/sketch-style-xl.safetensors                   (optional)

    Usage:
        prompt = SDXLTurboPromptBuilder.image("stick figure on beige paper, doodle style")
        prompt = SDXLTurboPromptBuilder.image("...", lora="doodle", lora_strength=0.85)
    """
    _CHECKPOINT = "sd_xl_turbo_1.0_fp16.safetensors"

    _LORAS = {
        "doodle": ("DoodleRedmond-Doodle-DoodleRedm.safetensors", "doodle, doodleredm, "),
        "sketch": ("sketch-style-xl.safetensors", "monochrome, greyscale, sketch, traditional media, "),
        None: (None, ""),
    }

    @classmethod
    def validate_models(cls, lora: str = None) -> list:
        """Check that required models exist. Returns list of missing."""
        cache_dir = ROOT / "workspace" / ".cache" / "comfyui"
        missing = []
        ckpt = cache_dir / "checkpoints" / cls._CHECKPOINT
        if not ckpt.exists():
            missing.append(f"checkpoints/{cls._CHECKPOINT}")
        if lora and lora in cls._LORAS:
            lora_file = cls._LORAS[lora][0]
            if lora_file and not (cache_dir / "loras" / lora_file).exists():
                missing.append(f"loras/{lora_file}")
        return missing

    @classmethod
    def image(cls, text: str, width: int = 512, height: int = 512,
              seed: int = 42, steps: int = 4,
              lora: str = None, lora_strength: float = 0.85,
              filename_prefix: str = "sdxl_turbo") -> dict:
        """Build a complete SDXL Turbo image generation prompt.

        Args:
            text: The prompt text
            width/height: Image dimensions (512x512 native, up to 768 OK)
            seed: Random seed
            steps: Number of steps (1-4, default 4)
            lora: Optional LoRA name ("doodle", "sketch", or None)
            lora_strength: LoRA weight (0.0-1.5, default 0.85)
            filename_prefix: Output filename prefix
        """
        missing = cls.validate_models(lora)
        if missing:
            raise FileNotFoundError(
                f"Missing SDXL Turbo models: {', '.join(missing)}"
            )

        # Prepend LoRA trigger words
        lora_info = cls._LORAS.get(lora, cls._LORAS[None])
        full_prompt = lora_info[1] + text

        # Base nodes: checkpoint + CLIP encode + latent + sampler + decode + save
        prompt = {
            "1": {"class_type": "CheckpointLoaderSimple", "inputs": {
                "ckpt_name": cls._CHECKPOINT}},
            "3": {"class_type": "CLIPTextEncode", "inputs": {
                "text": full_prompt, "clip": ["1", 1]}},
            "4": {"class_type": "CLIPTextEncode", "inputs": {
                "text": "", "clip": ["1", 1]}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {
                "width": width, "height": height, "batch_size": 1}},
            "6": {"class_type": "KSampler", "inputs": {
                "model": ["1", 0], "positive": ["3", 0], "negative": ["4", 0],
                "latent_image": ["5", 0], "seed": seed, "steps": steps,
                "cfg": 1.0, "sampler_name": "euler_ancestral",
                "scheduler": "sgm_uniform", "denoise": 1.0}},
            "7": {"class_type": "VAEDecode", "inputs": {
                "samples": ["6", 0], "vae": ["1", 2]}},
            "8": {"class_type": "SaveImage", "inputs": {
                "images": ["7", 0], "filename_prefix": filename_prefix}},
        }

        # Insert LoRA loader between checkpoint and sampler
        if lora and lora_info[0]:
            prompt["2"] = {"class_type": "LoraLoader", "inputs": {
                "model": ["1", 0], "clip": ["1", 1],
                "lora_name": lora_info[0],
                "strength_model": lora_strength,
                "strength_clip": lora_strength}}
            # Rewire: CLIP encodes use LoRA clip, sampler uses LoRA model
            prompt["3"]["inputs"]["clip"] = ["2", 1]
            prompt["4"]["inputs"]["clip"] = ["2", 1]
            prompt["6"]["inputs"]["model"] = ["2", 0]

        return prompt

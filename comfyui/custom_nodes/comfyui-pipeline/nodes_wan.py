"""
comfyui-pipeline/nodes_wan.py
──────────────────────────────
Nœuds Pipeline Wan 2.2 — Text-to-Video et Image-to-Video.

Encapsule le workflow MoE dual-expert (high/low noise) avec KSamplerAdvanced
séquentiel en une seule brique paramétrable.

Architecture interne :
  Load UNET (high) + Load UNET (low) + CLIP (wan) + VAE
  → [LoRA Lightning optionnel] → ModelSamplingSD3(shift)
  → KSamplerAdvanced pass 1 (high noise, steps 0→mid)
  → KSamplerAdvanced pass 2 (low noise, steps mid→end)
  → VAEDecode → VIDEO
"""
import sys
from pathlib import Path

import torch

# Ensure comfyui is importable
_COMFYUI_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_COMFYUI_ROOT) not in sys.path:
    sys.path.insert(0, str(_COMFYUI_ROOT))

import comfy.model_management
from nodes import UNETLoader, CLIPLoader, VAELoader, CLIPTextEncode, KSamplerAdvanced, VAEDecode, LoraLoaderModelOnly, CLIPVisionLoader, CLIPVisionEncode
from comfy_extras.nodes_model_advanced import ModelSamplingSD3
from comfy_extras.nodes_hunyuan import EmptyHunyuanLatentVideo
from comfy_extras.nodes_wan import WanImageToVideo

# ── Default negative prompt (official Wan 2.2 Chinese + English) ─────────
_WAN_NEGATIVE = (
    "色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，"
    "整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，"
    "画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，"
    "静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走，裸露，NSFW"
)

# Model file defaults
_T2V_HIGH = "wan2.2_t2v_high_noise_14B_fp8_scaled.safetensors"
_T2V_LOW = "wan2.2_t2v_low_noise_14B_fp8_scaled.safetensors"
_I2V_HIGH = "wan2.2_i2v_high_noise_14B_fp8_scaled.safetensors"
_I2V_LOW = "wan2.2_i2v_low_noise_14B_fp8_scaled.safetensors"
_T2V_LORA_HIGH = "wan2.2_t2v_lightx2v_4steps_lora_v1.1_high_noise.safetensors"
_T2V_LORA_LOW = "wan2.2_t2v_lightx2v_4steps_lora_v1.1_low_noise.safetensors"
_I2V_LORA_HIGH = "wan2.2_i2v_lightx2v_4steps_lora_v1_high_noise.safetensors"
_I2V_LORA_LOW = "wan2.2_i2v_lightx2v_4steps_lora_v1_low_noise.safetensors"
_CLIP_NAME = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
_VAE_NAME = "wan_2.1_vae.safetensors"
_CLIP_VISION_NAME = "clip_vision_h.safetensors"


def _wan_generate(
    text: str, negative_prompt: str,
    width: int, height: int, length: int,
    steps: int, cfg: float, shift: float, seed: int, fps: int,
    use_lightning_lora: bool,
    high_unet_name: str, low_unet_name: str,
    lora_high_name: str, lora_low_name: str,
    start_image=None, clip_vision_output=None,
):
    """Core Wan 2.2 MoE generation logic shared by T2V and I2V."""

    # 1. Load models
    loader = UNETLoader()
    high_model = loader.load_unet(_T2V_HIGH if "t2v" in high_unet_name else high_unet_name, "default")[0]
    low_model = loader.load_unet(_T2V_LOW if "t2v" in low_unet_name else low_unet_name, "default")[0]

    clip_loader = CLIPLoader()
    clip = clip_loader.load_clip(_CLIP_NAME, "wan")[0]

    vae_loader = VAELoader()
    vae = vae_loader.load_vae(_VAE_NAME)[0]

    # 2. Apply Lightning LoRA if requested
    if use_lightning_lora:
        lora_loader = LoraLoaderModelOnly()
        high_model = lora_loader.load_lora_model_only(high_model, lora_high_name, 1.0)[0]
        low_model = lora_loader.load_lora_model_only(low_model, lora_low_name, 1.0)[0]
        steps = 4
        shift = 5.0
        print(f"[wan] Lightning LoRA activé: 4 steps, shift=5.0")

    # 3. Encode text
    encoder = CLIPTextEncode()
    positive = encoder.encode(clip, text)[0]
    negative = encoder.encode(clip, negative_prompt)[0]

    # 4. Create latent (T2V or I2V)
    if start_image is not None:
        wan_node = WanImageToVideo()
        result = wan_node.execute(
            positive=positive, negative=negative, vae=vae,
            width=width, height=height, length=length, batch_size=1,
            start_image=start_image, clip_vision_output=clip_vision_output,
        )
        positive, negative, latent = result[0], result[1], result[2]
    else:
        latent_node = EmptyHunyuanLatentVideo()
        latent = latent_node.generate(width=width, height=height, length=length, batch_size=1)[0]

    # 5. Apply shift
    shift_node = ModelSamplingSD3()
    high_model_shifted = shift_node.patch(high_model, shift)[0]
    low_model_shifted = shift_node.patch(low_model, shift)[0]

    # 6. KSamplerAdvanced - two passes (MoE)
    sampler = KSamplerAdvanced()
    mid_step = steps // 2

    # Pass 1: high noise expert (steps 0 → mid)
    print(f"[wan] Pass 1: high noise expert (steps 0→{mid_step})")
    samples = sampler.sample(
        model=high_model_shifted,
        add_noise="enable", noise_seed=seed,
        steps=steps, cfg=cfg,
        sampler_name="euler", scheduler="simple",
        positive=positive, negative=negative, latent_image=latent,
        start_at_step=0, end_at_step=mid_step,
        return_with_leftover_noise="enable",
    )[0]

    # Pass 2: low noise expert (steps mid → end)
    print(f"[wan] Pass 2: low noise expert (steps {mid_step}→{steps})")
    samples = sampler.sample(
        model=low_model_shifted,
        add_noise="disable", noise_seed=seed,
        steps=steps, cfg=cfg,
        sampler_name="euler", scheduler="simple",
        positive=positive, negative=negative, latent_image=samples,
        start_at_step=mid_step, end_at_step=steps,
        return_with_leftover_noise="disable",
    )[0]

    # 7. VAE Decode
    print("[wan] VAE Decode...")
    decoder = VAEDecode()
    images = decoder.decode(vae, samples)[0]

    # 8. Create video
    from comfy_extras.nodes_video import CreateVideo
    video_node = CreateVideo()
    video = video_node.create_video(fps=fps, images=images)[0]

    comfy.model_management.soft_empty_cache()
    return video


# ══════════════════════════════════════════════════════════════════════════════
# Pipeline Wan T2V
# ══════════════════════════════════════════════════════════════════════════════

class PipelineWanT2VNode:
    """Génération vidéo Text-to-Video via Wan 2.2 14B MoE.

    Encapsule le workflow dual-expert (high/low noise) en une seule brique.
    Supporte le mode Lightning LoRA (4 steps, ultra-rapide) ou full quality (20 steps).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Describe the video scene in detail...",
                    "tooltip": "Prompt détaillé. Wan 2.2 répond bien aux descriptions longues et précises. Anglais ou chinois.",
                }),
            },
            "optional": {
                "width": ("INT", {"default": 640, "min": 128, "max": 1280, "step": 32,
                    "tooltip": "Largeur vidéo. 640 = sûr sur 24GB, 1280 = 720p (plus lent)."}),
                "height": ("INT", {"default": 640, "min": 128, "max": 1280, "step": 32}),
                "length": ("INT", {"default": 81, "min": 17, "max": 257, "step": 4,
                    "tooltip": "Nombre de frames. 81 = ~5s à 16fps, 49 = ~3s."}),
                "steps": ("INT", {"default": 20, "min": 1, "max": 50, "step": 1,
                    "tooltip": "Steps de sampling. 20 = qualité standard. Ignoré si Lightning LoRA activé (4 steps)."}),
                "cfg": ("FLOAT", {"default": 3.5, "min": 1.0, "max": 10.0, "step": 0.5}),
                "shift": ("FLOAT", {"default": 8.0, "min": 1.0, "max": 15.0, "step": 0.5,
                    "tooltip": "Shift ModelSamplingSD3. 8.0 = standard 20 steps. 5.0 = Lightning LoRA."}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 2147483647}),
                "fps": ("INT", {"default": 16, "min": 8, "max": 30,
                    "tooltip": "FPS de la vidéo de sortie. 16 = standard Wan."}),
                "use_lightning_lora": ("BOOLEAN", {"default": False,
                    "tooltip": "Active le LoRA Lightning (4 steps, ~5× plus rapide, qualité légèrement réduite)."}),
                "negative_prompt": ("STRING", {
                    "multiline": True, "default": _WAN_NEGATIVE,
                    "tooltip": "Prompt négatif. Le défaut chinois est optimisé pour Wan 2.2.",
                }),
            },
        }

    RETURN_TYPES = ("VIDEO",)
    RETURN_NAMES = ("video",)
    FUNCTION = "generate"
    CATEGORY = "pipeline/video"

    def generate(self, text: str, width: int = 640, height: int = 640,
                 length: int = 81, steps: int = 20, cfg: float = 3.5,
                 shift: float = 8.0, seed: int = 0, fps: int = 16,
                 use_lightning_lora: bool = False,
                 negative_prompt: str = _WAN_NEGATIVE):
        if not text.strip():
            raise ValueError("[Wan T2V] Texte vide.")

        print(f"[wan] T2V: {width}×{height}, {length} frames, {steps} steps, cfg={cfg}, shift={shift}")
        video = _wan_generate(
            text=text, negative_prompt=negative_prompt,
            width=width, height=height, length=length,
            steps=steps, cfg=cfg, shift=shift, seed=seed, fps=fps,
            use_lightning_lora=use_lightning_lora,
            high_unet_name=_T2V_HIGH, low_unet_name=_T2V_LOW,
            lora_high_name=_T2V_LORA_HIGH, lora_low_name=_T2V_LORA_LOW,
        )
        return (video,)


# ══════════════════════════════════════════════════════════════════════════════
# Pipeline Wan I2V
# ══════════════════════════════════════════════════════════════════════════════

class PipelineWanI2VNode:
    """Génération vidéo Image-to-Video via Wan 2.2 14B MoE.

    Anime une image de départ. Encapsule le dual-expert + CLIP Vision.
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "image": ("IMAGE",),
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Describe the motion and camera movement...",
                    "tooltip": "Décrivez le mouvement souhaité. L'image de départ fournit la composition.",
                }),
            },
            "optional": {
                "width": ("INT", {"default": 640, "min": 128, "max": 1280, "step": 32}),
                "height": ("INT", {"default": 640, "min": 128, "max": 1280, "step": 32}),
                "length": ("INT", {"default": 81, "min": 17, "max": 257, "step": 4}),
                "steps": ("INT", {"default": 20, "min": 1, "max": 50, "step": 1}),
                "cfg": ("FLOAT", {"default": 3.5, "min": 1.0, "max": 10.0, "step": 0.5}),
                "shift": ("FLOAT", {"default": 8.0, "min": 1.0, "max": 15.0, "step": 0.5}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 2147483647}),
                "fps": ("INT", {"default": 16, "min": 8, "max": 30}),
                "use_lightning_lora": ("BOOLEAN", {"default": False}),
                "negative_prompt": ("STRING", {
                    "multiline": True, "default": _WAN_NEGATIVE,
                }),
            },
        }

    RETURN_TYPES = ("VIDEO",)
    RETURN_NAMES = ("video",)
    FUNCTION = "generate"
    CATEGORY = "pipeline/video"

    def generate(self, image, text: str, width: int = 640, height: int = 640,
                 length: int = 81, steps: int = 20, cfg: float = 3.5,
                 shift: float = 8.0, seed: int = 0, fps: int = 16,
                 use_lightning_lora: bool = False,
                 negative_prompt: str = _WAN_NEGATIVE):
        if not text.strip():
            raise ValueError("[Wan I2V] Texte vide.")

        # Load CLIP Vision for image conditioning
        cv_loader = CLIPVisionLoader()
        clip_vision_model = cv_loader.load_clip(_CLIP_VISION_NAME)[0]

        cv_encoder = CLIPVisionEncode()
        clip_vision_output = cv_encoder.encode(clip_vision_model, image)[0]

        print(f"[wan] I2V: {width}×{height}, {length} frames, {steps} steps")
        video = _wan_generate(
            text=text, negative_prompt=negative_prompt,
            width=width, height=height, length=length,
            steps=steps, cfg=cfg, shift=shift, seed=seed, fps=fps,
            use_lightning_lora=use_lightning_lora,
            high_unet_name=_I2V_HIGH, low_unet_name=_I2V_LOW,
            lora_high_name=_I2V_LORA_HIGH, lora_low_name=_I2V_LORA_LOW,
            start_image=image, clip_vision_output=clip_vision_output,
        )
        return (video,)

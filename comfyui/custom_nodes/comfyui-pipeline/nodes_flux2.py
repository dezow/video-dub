"""
comfyui-pipeline/nodes_flux2.py
───────────────────────────────
Nœud Pipeline Flux 2 Dev — génération d'images.

Encapsule le workflow Flux 2 (UNET FP8 + Mistral 3 text encoder + VAE)
en une seule brique paramétrable.
"""
import sys
from pathlib import Path

import torch

_COMFYUI_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_COMFYUI_ROOT) not in sys.path:
    sys.path.insert(0, str(_COMFYUI_ROOT))

import comfy.model_management
from nodes import UNETLoader, CLIPLoader, VAELoader, CLIPTextEncode, KSampler, VAEDecode

_UNET_NAME = "flux2_dev_fp8mixed.safetensors"
_CLIP_NAME = "mistral_3_small_flux2_fp8.safetensors"
_VAE_NAME = "flux2-vae.safetensors"


class PipelineFlux2ImageNode:
    """Génération d'images via Flux 2 Dev FP8.

    Modèle 32B (FP8 quantisé), ultra-réaliste. Supporte le mode lowvram
    (offload vers RAM système quand VRAM insuffisante).
    """

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "text": ("STRING", {
                    "multiline": True,
                    "placeholder": "Describe the image in detail...",
                    "tooltip": "Flux 2 excelle avec les prompts détaillés. Décrivez : sujet, style, éclairage, angle, ambiance.",
                }),
            },
            "optional": {
                "width": ("INT", {"default": 1024, "min": 256, "max": 2048, "step": 64,
                    "tooltip": "Largeur image. 1024 = standard, 768 = portrait, 1280 = paysage."}),
                "height": ("INT", {"default": 1024, "min": 256, "max": 2048, "step": 64}),
                "steps": ("INT", {"default": 28, "min": 4, "max": 50, "step": 1,
                    "tooltip": "Steps de sampling. 28 = qualité standard, 20 = rapide, 40 = max qualité."}),
                "cfg": ("FLOAT", {"default": 3.5, "min": 1.0, "max": 10.0, "step": 0.5,
                    "tooltip": "Guidance scale. 3.5 = recommandé Flux 2. Plus haut = plus fidèle au prompt."}),
                "seed": ("INT", {"default": 0, "min": 0, "max": 2147483647}),
            },
        }

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("image",)
    FUNCTION = "generate"
    CATEGORY = "pipeline/image"

    def generate(self, text: str, width: int = 1024, height: int = 1024,
                 steps: int = 28, cfg: float = 3.5, seed: int = 0):
        if not text.strip():
            raise ValueError("[Flux 2] Texte vide.")

        print(f"[flux2] {width}×{height}, {steps} steps, cfg={cfg}, seed={seed}")

        # 1. Load models
        unet_loader = UNETLoader()
        model = unet_loader.load_unet(_UNET_NAME, "fp8_e4m3fn")[0]

        clip_loader = CLIPLoader()
        clip = clip_loader.load_clip(_CLIP_NAME, "flux2")[0]

        vae_loader = VAELoader()
        vae = vae_loader.load_vae(_VAE_NAME)[0]

        # 2. Encode text
        encoder = CLIPTextEncode()
        conditioning = encoder.encode(clip, text)[0]

        # 3. Create empty latent
        from comfy_extras.nodes_flux2 import EmptyFlux2LatentImage
        latent_node = EmptyFlux2LatentImage()
        latent = latent_node.generate(width=width, height=height, batch_size=1)[0]

        # 4. Sample
        print(f"[flux2] Sampling {steps} steps...")
        sampler = KSampler()
        samples = sampler.sample(
            model=model, positive=conditioning, negative=conditioning,
            latent_image=latent, seed=seed, steps=steps, cfg=cfg,
            sampler_name="euler", scheduler="simple", denoise=1.0,
        )[0]

        # 5. Decode
        print("[flux2] VAE Decode...")
        decoder = VAEDecode()
        image = decoder.decode(vae, samples)[0]

        comfy.model_management.soft_empty_cache()
        print(f"[flux2] Image générée ({width}×{height})")
        return (image,)

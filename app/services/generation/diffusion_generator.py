"""Local Diffusers background generation engine optimized for <=4GB VRAM GPUs."""

from __future__ import annotations
import gc
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from app.core.config import settings
from app.core.exceptions import CudaOOMError, GenerationError

logger = logging.getLogger("studio.generation")

class BackgroundGenerator(ABC):
    """Abstract interface for background image generators."""

    @abstractmethod
    def generate_background(
        self,
        prompt: str,
        negative_prompt: str,
        seed: int,
        width: int = 768,
        height: int = 768,
        num_inference_steps: int = 20,
        guidance_scale: float = 7.5,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate an empty background photograph. Returns (PIL.Image, metadata_dict)."""
        pass

class ProceduralBackgroundGenerator(BackgroundGenerator):
    """
    Deterministic procedural studio background generator.
    Used for instant offline smoke tests, CPU-only fallbacks, and unit testing.
    """

    def generate_background(
        self,
        prompt: str,
        negative_prompt: str,
        seed: int,
        width: int = 768,
        height: int = 768,
        num_inference_steps: int = 20,
        guidance_scale: float = 7.5,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        t0 = time.perf_counter()
        rng = np.random.RandomState(seed % (2**31 - 1))

        # Generate smooth multi-color studio backdrop gradient
        c1 = rng.randint(180, 240, size=3)
        c2 = rng.randint(120, 200, size=3)
        c3 = rng.randint(40, 100, size=3)

        y_coords = np.linspace(0, 1, height)[:, np.newaxis]
        x_coords = np.linspace(0, 1, width)[np.newaxis, :]

        # Gradient calculation
        grad = np.zeros((height, width, 3), dtype=np.float32)
        horizon = int(height * 0.65)

        # Upper wall / studio cyclorama
        wall_grad = y_coords[:horizon] / 0.65
        for i in range(3):
            grad[:horizon, :, i] = c1[i] * (1.0 - wall_grad) + c2[i] * wall_grad

        # Lower floor / tabletop podium
        floor_grad = (y_coords[horizon:] - 0.65) / 0.35
        for i in range(3):
            grad[horizon:, :, i] = c2[i] * (1.0 - floor_grad) + c3[i] * floor_grad

        # Add subtle lighting vignette
        center_x, center_y = width / 2, height * 0.5
        dist_from_center = np.sqrt((x_coords * width - center_x) ** 2 + (y_coords * height - center_y) ** 2)
        max_dist = np.sqrt(center_x**2 + center_y**2)
        vignette = 1.0 - 0.25 * (dist_from_center / max_dist)
        grad = np.clip(grad * vignette[:, :, np.newaxis], 0, 255).astype(np.uint8)

        img = Image.fromarray(grad, mode="RGB")
        # Soft gaussian blur for smooth photographic look
        img = img.filter(ImageFilter.GaussianBlur(radius=3))

        elapsed = time.perf_counter() - t0
        meta = {
            "model_name": "procedural-studio-generator",
            "seed": seed,
            "steps": num_inference_steps,
            "dimensions": (width, height),
            "generation_seconds": round(elapsed, 4),
            "device": "cpu",
        }
        return img, meta

class LocalDiffusersGenerator(BackgroundGenerator):
    """
    Diffusers Stable Diffusion generator with low-VRAM memory optimizations
    tailored for 4GB NVIDIA RTX 3050 GPUs.
    """

    def __init__(self, model_id: str = "runwayml/stable-diffusion-v1-5", low_vram: bool = True):
        self.model_id = model_id
        self.low_vram = low_vram
        self.pipe = None
        self.device = "cuda"

    def _init_pipeline(self):
        if self.pipe is not None:
            return

        import torch
        from diffusers import DPMSolverMultistepScheduler, StableDiffusionPipeline

        if not torch.cuda.is_available():
            logger.warning("CUDA not available, falling back to CPU for diffusion.")
            self.device = "cpu"
            self.pipe = StableDiffusionPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float32,
            )
            self.pipe.to("cpu")
            return

        self.device = "cuda"
        logger.info("Initializing StableDiffusionPipeline with float16 on CUDA...")

        # Load in float16
        self.pipe = StableDiffusionPipeline.from_pretrained(
            self.model_id,
            torch_dtype=torch.float16,
            safety_checker=None,
        )
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(self.pipe.scheduler.config)

        if self.low_vram:
            logger.info("Enabling memory optimizations: model_cpu_offload, attention_slicing, vae_tiling")
            self.pipe.enable_model_cpu_offload()
            self.pipe.enable_attention_slicing()
            if hasattr(self.pipe, "vae") and hasattr(self.pipe.vae, "enable_tiling"):
                self.pipe.vae.enable_tiling()
        else:
            self.pipe.to("cuda")

    def generate_background(
        self,
        prompt: str,
        negative_prompt: str,
        seed: int,
        width: int = 768,
        height: int = 768,
        num_inference_steps: int = 20,
        guidance_scale: float = 7.5,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        t0 = time.perf_counter()

        try:
            import torch
            self._init_pipeline()

            generator = torch.Generator(device=self.device).manual_seed(seed)

            # Generate empty background ONLY
            output = self.pipe(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
                generator=generator,
            )
            bg_image = output.images[0]

            # Immediate CUDA memory cleanup
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            gc.collect()

            elapsed = time.perf_counter() - t0
            meta = {
                "model_name": self.model_id,
                "seed": seed,
                "steps": num_inference_steps,
                "guidance_scale": guidance_scale,
                "dimensions": (width, height),
                "generation_seconds": round(elapsed, 4),
                "device": self.device,
            }
            return bg_image, meta

        except RuntimeError as e:
            if "out of memory" in str(e).lower():
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
                gc.collect()
                logger.error("CUDA OOM encountered during diffusion generation: %s", e)
                raise CudaOOMError(f"CUDA Out of Memory: {e}") from e
            raise GenerationError(f"Diffusion generation error: {e}") from e
        except Exception as e:
            logger.error("Diffusion generation failed: %s", e)
            raise GenerationError(f"Generation failed: {e}") from e


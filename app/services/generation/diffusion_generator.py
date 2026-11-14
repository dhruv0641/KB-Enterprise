"""V2 Background Generation Engines for RAJA AI Product Studio.
Includes LocalDiffusersGenerator (CUDA fp16 with <=4GB offload) and PhotorealisticStudioGenerator.
"""

from __future__ import annotations
import gc
import logging
import time
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
import numpy as np
from PIL import Image

from app.core.config import settings
from app.core.exceptions import CudaOOMError, GenerationError
from app.services.generation.photographic_synthesizer import photographic_synthesizer
from app.services.generation.studio_renderer import studio_renderer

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
        num_inference_steps: int = 25,
        guidance_scale: float = 7.5,
        concept: Optional[Any] = None,
        composition: Optional[Any] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        """Generate an empty background photograph. Returns (PIL.Image, metadata_dict)."""
        pass

class PhotorealisticStudioGenerator(BackgroundGenerator):
    """
    V4 Photographic Quality-First Commercial Background Generator.
    Synthesizes authentic commercial environments across 10 distinct scene families:
    luxury spa interiors, marble vanities, botanical greenhouses, still life sets,
    architectural washrooms, Mediterranean terraces, cosmetic podiums, chiaroscuro,
    and window-lit vanities with Gobo shadows, eliminating wall/floor splits.
    """

    def generate_background(
        self,
        prompt: str,
        negative_prompt: str,
        seed: int,
        width: int = 768,
        height: int = 768,
        num_inference_steps: int = 25,
        guidance_scale: float = 7.5,
        concept: Optional[Any] = None,
        composition: Optional[Any] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        surface_type = "travertine"
        scene_family = "editorial_minimalist_still_life"
        lighting = "softbox"

        if concept is not None:
            surface_type = getattr(concept, "surface", surface_type)
            scene_family = getattr(concept, "category", getattr(concept, "environment", scene_family))
            lighting = getattr(concept, "lighting", lighting)

        img, meta = photographic_synthesizer.render_photographic_scene(
            scene_family=scene_family,
            surface_material=surface_type,
            lighting_style=lighting,
            seed=seed,
            width=width,
            height=height,
            composition=composition,
            concept=concept,
        )

        meta.update({
            "model_name": "photographic-synthesizer-v4",
            "prompt": prompt,
            "seed": seed,
            "steps": num_inference_steps,
            "guidance_scale": guidance_scale,
            "dimensions": (width, height),
            "device": "cpu_accelerated",
        })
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
        num_inference_steps: int = 25,
        guidance_scale: float = 7.5,
        concept: Optional[Any] = None,
        composition: Optional[Any] = None,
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

# Backwards compatibility alias
ProceduralBackgroundGenerator = PhotorealisticStudioGenerator

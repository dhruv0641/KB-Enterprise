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
            try:
                self.pipe = StableDiffusionPipeline.from_pretrained(
                    self.model_id,
                    torch_dtype=torch.float32,
                    local_files_only=True,
                )
            except OSError:
                self.pipe = StableDiffusionPipeline.from_pretrained(
                    self.model_id,
                    torch_dtype=torch.float32,
                )
            self.pipe.to("cpu")
            return

        self.device = "cuda"
        logger.info("Initializing StableDiffusionPipeline with float16 on CUDA...")

        # Prefer cached local model files to avoid slow HuggingFace network roundtrips.
        try:
            self.pipe = StableDiffusionPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16,
                safety_checker=None,
                local_files_only=True,
            )
        except OSError:
            self.pipe = StableDiffusionPipeline.from_pretrained(
                self.model_id,
                torch_dtype=torch.float16,
                safety_checker=None,
            )
        self.pipe.scheduler = DPMSolverMultistepScheduler.from_config(
            self.pipe.scheduler.config,
            use_karras_sigmas=True,
            algorithm_type="dpmsolver++",
        )

        if self.low_vram:
            logger.info("Enabling memory optimizations: model_cpu_offload, attention_slicing, vae_tiling")
            self.pipe.enable_model_cpu_offload()
            self.pipe.enable_attention_slicing()
            if hasattr(self.pipe, "vae") and hasattr(self.pipe.vae, "enable_tiling"):
                self.pipe.vae.enable_tiling()
            if hasattr(self.pipe, "vae") and hasattr(self.pipe.vae, "enable_slicing"):
                self.pipe.vae.enable_slicing()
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

            scene_prompt = prompt
            if composition is not None:
                horizon_ratio = float(composition.horizon_y) / max(1, height)
                if horizon_ratio < 0.40:
                    horizon_hint = "high horizon"
                elif horizon_ratio > 0.58:
                    horizon_hint = "low horizon"
                else:
                    horizon_hint = "mid horizon"
                base_ratio = float(composition.bottom_contact_y) / max(1, height)
                surface_pct = max(12, min(42, int(round((1.0 - base_ratio) * 100))))
                base_hint = f"broad stage surface in lower {surface_pct}% of frame"
                # Append concise spatial hints at the end so SD 1.5's 77-token CLIP
                # window prioritizes the unique scene description at the front.
                scene_prompt = f"{prompt}, {horizon_hint}, {base_hint}, open empty backdrop wall behind center"

            # SD 1.5 is trained natively at 512px. Using 512px long-edge in low-VRAM
            # mode is ~2.25x faster than 768px and prevents multi-scale perspective drift.
            max_edge = 512 if self.low_vram else 640
            source_long_edge = max(width, height)
            target_long_edge = min(max_edge, max(512, source_long_edge))
            scale = target_long_edge / float(source_long_edge)
            gen_width = max(64, int(round((width * scale) / 8.0)) * 8)
            gen_height = max(64, int(round((height * scale) / 8.0)) * 8)

            generator = torch.Generator(device=self.device).manual_seed(seed)

            # Generate empty background ONLY
            output = self.pipe(
                prompt=scene_prompt,
                negative_prompt=negative_prompt,
                width=gen_width,
                height=gen_height,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
                generator=generator,
            )
            bg_image = output.images[0].convert("RGB")
            if bg_image.size != (width, height):
                bg_image = bg_image.resize((width, height), Image.Resampling.LANCZOS)

            # Immediate CUDA memory cleanup
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
            gc.collect()

            elapsed = time.perf_counter() - t0
            meta = {
                "model_name": self.model_id,
                "seed": seed,
                "prompt": scene_prompt,
                "steps": num_inference_steps,
                "guidance_scale": guidance_scale,
                "dimensions": (width, height),
                "model_dimensions": (gen_width, gen_height),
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

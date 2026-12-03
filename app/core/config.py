"""Configuration management and settings for RAJA AI Product Studio (V2 Quality-First Mode)."""

from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field
from app.core.paths import default_paths

logger = logging.getLogger("studio.config")

class StudioSettings(BaseModel):
    """User and system configurable settings."""

    # Storage and paths
    data_root: str = Field(default_factory=lambda: str(default_paths.data_root))
    min_free_disk_gb: float = Field(default=5.0, description="Minimum free disk space required in GB")

    # V3 Maximum Quality-First Generation Settings
    quality_mode: Literal["standard", "high_quality", "maximum_quality"] = Field(
        default="maximum_quality",
        description="Quality mode: maximum_quality (4+ candidates), high_quality (3 candidates), standard (1 candidate)"
    )
    candidates_per_output: int = Field(default=3, ge=2, le=8, description="Number of candidate backgrounds generated per output")
    min_quality_score: float = Field(default=88.0, description="Minimum automated image-check score (0-100) to accept a background")
    min_artifact_score: float = Field(default=90.0, description="Minimum artifact-cleanliness score (0-100) to accept a background (threshold 90.0 in V3)")
    reject_gradients: bool = Field(default=True, description="Strictly reject flat or gradient-only backgrounds in favor of photorealistic environments")
    first_review_checkpoint: int = Field(default=0, description="Disabled by default so batches complete continuously without auto-pausing")

    # Product preservation & output
    strict_product_preservation: bool = Field(default=True, description="Strict 100% exact RGB preservation on opaque pixels")
    master_format: Literal["PNG"] = "PNG"
    export_jpeg_copy: bool = False
    jpeg_quality: int = 95
    default_output_width: int = 768
    default_output_height: int = 768
    retain_raw_backgrounds: bool = True

    # Hardware & Performance
    low_vram_mode: bool = Field(default=True, description="Enable CPU offload and attention slicing for <=4GB VRAM")
    device_preference: Literal["auto", "cuda", "cpu"] = "auto"
    diffusion_steps: int = 16
    guidance_scale: float = 7.5

    # Models
    segmentation_engine: Literal["rembg-birefnet", "rembg-isnet", "rembg-u2net"] = "rembg-birefnet"
    diffusion_model_id: str = "runwayml/stable-diffusion-v1-5"
    diffusion_scheduler: str = "DPMSolverMultistepScheduler"

    # Gemini API (Prompt Intelligence only)
    gemini_enabled: bool = False
    gemini_model_id: str = "gemini-2.5-flash"

    # Uniqueness & Duplicate Filtering
    exact_duplicate_rejection: bool = True
    phash_rejection: bool = True
    phash_threshold: int = Field(default=12, description="Maximum pHash distance treated as a near-duplicate")
    dhash_threshold: int = Field(default=4, description="Maximum dHash distance treated as a repeated layout")
    max_duplicate_retries: int = 5

    # V5 4K Enhancement Pipeline
    enable_enhancement: bool = Field(default=False, description="Enable super-resolution 2K/4K enhancement stage")
    enhancement_target: Literal["original", "2k", "4k", "custom"] = Field(default="4k", description="Target output resolution")
    custom_enhancement_dimension: int = Field(default=3840, description="Target long-edge dimension for custom resolution")
    enhancement_strength: Literal["conservative", "balanced", "strong"] = Field(default="balanced", description="Detail reconstruction strength")
    enhance_background_only: bool = Field(default=True, description="Strict product mode: enhance background only, preserve original product")
    full_image_ai_enhancement: bool = Field(default=False, description="Opt-in: AI super-resolution across entire image (product may be altered)")
    enhancement_model: str = Field(default="photographic-edsr-lanczos", description="Active super-resolution model/method")

    def save_to_file(self, path: Path | None = None) -> None:
        target_path = path or default_paths.settings_file
        target_path.parent.mkdir(parents=True, exist_ok=True)
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(self.model_dump_json(indent=2))
        logger.info("Settings saved to %s", target_path)

    @classmethod
    def load_from_file(cls, path: Path | None = None) -> StudioSettings:
        target_path = path or default_paths.settings_file
        if not target_path.exists():
            instance = cls()
            instance.save_to_file(target_path)
            return instance
        try:
            with open(target_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            # Legacy defaults allowed visually repeated studio layouts through.
            # Upgrade those legacy defaults transparently on load.
            if data.get("phash_threshold") in (6, 10):
                data["phash_threshold"] = 12
            if data.get("dhash_threshold") in (1, 3):
                data["dhash_threshold"] = 4
            if data.get("first_review_checkpoint") == 5:
                data["first_review_checkpoint"] = 0
            return cls(**data)
        except Exception as e:
            logger.warning("Could not load settings from %s, using defaults: %s", target_path, e)
            return cls()

settings = StudioSettings.load_from_file()

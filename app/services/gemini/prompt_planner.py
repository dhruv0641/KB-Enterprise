"""Background variety scene planner with deterministic local generation and optional Gemini API."""

from __future__ import annotations
import hashlib
import json
import logging
import random
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from app.core.config import settings
from app.services.gemini.secret_storage import secret_manager

logger = logging.getLogger("studio.planner")

# Predefined stylistic dimensions for deterministic, rich local scene planning
ENVIRONMENTS = [
    "modern minimalist studio with smooth matte cyclorama backdrop",
    "warm beige architectural interior with clean plaster wall",
    "sunlit boutique showroom with soft ambient daylight",
    "dramatic low-key studio with dark graphite textured backdrop",
    "scandinavian aesthetic interior with clean geometric lines",
    "contemporary luxury display with polished marble accents",
    "calm organic studio with neutral warm stone surfaces",
    "bright airy conservatory with soft natural outdoor reflections",
    "high-end commercial podium in a sleek gallery setting",
    "vibrant pastel gradient studio backdrop with subtle bounce lighting",
    "rustic refined atelier with light oak wood wall panels",
    "crisp clean product photography stage with gentle rim glow",
]

SURFACES = [
    "smooth white matte acrylic table",
    "light grey polished concrete podium",
    "pale travertine stone slab",
    "natural light oak wooden tabletop",
    "honed black slate surface",
    "translucent frosted glass shelf",
    "soft textured linen surface",
    "neutral warm beige ceramic plinth",
    "brushed stainless steel surface",
    "fine porcelain countertop",
]

LIGHTING_STYLES = [
    "soft diffused daylight entering from the side, gentle ambient fill",
    "overhead large softbox lighting, clean neutral shadows",
    "dramatic warm directional side lighting with subtle rim illumination",
    "high-key clean studio lighting, pristine and bright",
    "golden hour warm horizontal light rays illuminating background only",
    "moody cinematic dual-tone lighting on the background walls",
    "crisp editorial commercial flash with subtle vignette",
    "gentle bounce fill creating very soft transitions",
]

PALETTES = [
    ["warm beige", "cream", "soft taupe"],
    ["cool grey", "white", "slate"],
    ["soft sage green", "sand", "off-white"],
    ["terracotta", "warm sand", "ivory"],
    ["deep charcoal", "warm grey", "bronze"],
    ["dusty rose", "champagne", "pale grey"],
    ["nordic pine", "chalk white", "light ash"],
    ["ocean mist", "pale cyan", "pure white"],
]

DEFAULT_NEGATIVE_PROMPT = (
    "product, object, item, mug, bottle, shoe, cosmetic, person, human, hands, body, "
    "text, watermark, logo, brand, typography, words, letters, blurry, noisy, low quality, "
    "distorted, oversaturated, replica, duplicate"
)

@dataclass
class SceneConcept:
    project_id: str
    sequence_number: int
    category: str
    environment: str
    surface: str
    palette: List[str]
    lighting: str
    positive_prompt: str
    negative_prompt: str
    seed: int
    prompt_hash: str = ""

    def __post_init__(self) -> None:
        if not self.prompt_hash:
            h = hashlib.sha256(f"{self.positive_prompt}_{self.seed}".encode("utf-8")).hexdigest()
            self.prompt_hash = h[:16]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class GeminiScenePlan(BaseModel):
    product_category: str = Field(description="Broad detected product category")
    visible_attributes: List[str] = Field(default_factory=list, description="Colors and materials")
    safe_scene_constraints: List[str] = Field(default_factory=list, description="Scene guardrails")
    scene_ideas: List[Dict[str, Any]] = Field(default_factory=list, description="Array of background concepts")

class ScenePlanner:
    """Generates unique, varied, empty-background scene plans."""

    def __init__(self, base_seed: int = 42) -> None:
        self.base_seed = base_seed

    def generate_local_plan(
        self,
        project_id: str,
        sequence_number: int,
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
    ) -> SceneConcept:
        """
        Deterministically generate a unique scene concept for an output sequence
        using orthogonal style variations.
        """
        rng = random.Random(self.base_seed + sequence_number * 10007)
        seed = rng.randint(1000, 2147483647)

        env_idx = (sequence_number - 1) % len(ENVIRONMENTS)
        surf_idx = ((sequence_number - 1) // len(ENVIRONMENTS) + sequence_number) % len(SURFACES)
        light_idx = (sequence_number * 3) % len(LIGHTING_STYLES)
        pal_idx = (sequence_number * 5) % len(PALETTES)

        env = ENVIRONMENTS[env_idx]
        surf = SURFACES[surf_idx]
        light = LIGHTING_STYLES[light_idx]
        palette = PALETTES[pal_idx]
        palette_str = ", ".join(palette)

        if custom_prompt.strip():
            positive_prompt = (
                f"Commercial product photography empty background stage, {custom_prompt.strip()}, "
                f"{surf}, {light}, color tones of {palette_str}, clean minimalist backdrop, "
                f"empty center podium ready for product placement, highly detailed, photorealistic 8k, sharp focus."
            )
        else:
            positive_prompt = (
                f"Professional empty product photography studio background, empty {surf} in foreground, "
                f"{env}, {light}, elegant color harmony of {palette_str}, clean uncluttered commercial stage, "
                f"vacant empty pedestal, 8k resolution, crisp architectural interior details, studio masterpiece."
            )

        return SceneConcept(
            project_id=project_id,
            sequence_number=sequence_number,
            category=style_preset,
            environment=env,
            surface=surf,
            palette=palette,
            lighting=light,
            positive_prompt=positive_prompt,
            negative_prompt=DEFAULT_NEGATIVE_PROMPT,
            seed=seed,
        )

    def plan_batch(
        self,
        project_id: str,
        total_quantity: int,
        style_preset: str = "automatic",
        custom_prompt: str = "",
        product_label: str = "",
    ) -> List[SceneConcept]:
        """Generate a complete batch of unique scene concepts."""
        return [
            self.generate_local_plan(
                project_id=project_id,
                sequence_number=i,
                style_preset=style_preset,
                custom_prompt=custom_prompt,
                product_label=product_label,
            )
            for i in range(1, total_quantity + 1)
        ]


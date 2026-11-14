"""Photorealistic Physical Studio Background Renderer for RAJA AI Product Studio.
Renders authentic physical materials (travertine, marble, oak, slate, concrete, ceramic),
architectural perspective, depth-of-field blur, ambient occlusion, and directional studio lighting.
"""

from __future__ import annotations
import math
import time
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image, ImageFilter

class PhotorealisticStudioRenderer:
    """
    Renders authentic, physically-grounded commercial product photography studio backgrounds.
    Synthesizes real material textures (marble veining, travertine pores, wood grain, concrete),
    perspective horizons, ambient occlusion, and directional lighting.
    """

    def __init__(self) -> None:
        pass

    def render_scene(
        self,
        surface_type: str,
        environment_type: str,
        lighting_style: str,
        palette_colors: List[str],
        seed: int,
        width: int = 768,
        height: int = 768,
        composition: Optional[Any] = None,
    ) -> Tuple[Image.Image, Dict[str, Any]]:
        t0 = time.perf_counter()
        rng = np.random.RandomState(seed % (2**31 - 1))

        # 1. Base Color Palette Parsing
        base_hues = self._resolve_palette(palette_colors, rng)
        c_wall_top = base_hues["wall_top"]
        c_wall_bottom = base_hues["wall_bottom"]
        c_surface_near = base_hues["surface_near"]
        c_surface_far = base_hues["surface_far"]

        # 2. Geometry & Perspective Planes
        # Horizon calibrated around product composition or default 58-64%
        if composition is not None and hasattr(composition, "horizon_y"):
            horizon_y = max(int(height * 0.35), min(int(height * 0.75), composition.horizon_y))
        else:
            horizon_y = int(height * (0.60 + rng.uniform(-0.04, 0.04)))

        # Coordinate grids
        y_coords = np.linspace(0.0, 1.0, height)[:, np.newaxis]
        x_coords = np.linspace(0.0, 1.0, width)[np.newaxis, :]

        canvas = np.zeros((height, width, 3), dtype=np.float32)

        # 3. Wall / Backdrop Plane (Top 0 to horizon_y)
        wall_h = horizon_y
        wall_y = np.linspace(0.0, 1.0, wall_h)[:, np.newaxis]

        # Base wall gradient
        for i in range(3):
            canvas[:wall_h, :, i] = c_wall_top[i] * (1.0 - wall_y) + c_wall_bottom[i] * wall_y

        # Backdrop architectural texture (lime plaster / stipple)
        wall_texture = self._generate_stucco_texture(wall_h, width, rng)
        canvas[:wall_h, :] += (wall_texture - 0.5) * 16.0

        # Architectural ambient shadow near horizon junction (wall meeting floor)
        junction_shadow = np.exp(-((wall_y - 1.0) ** 2) / 0.015) * 28.0
        canvas[:wall_h, :] -= junction_shadow[:, :, np.newaxis]

        # 4. Surface / Tabletop Plane (horizon_y to height)
        surf_h = height - horizon_y
        surf_y = np.linspace(0.0, 1.0, surf_h)[:, np.newaxis]

        for i in range(3):
            canvas[horizon_y:, :, i] = c_surface_far[i] * (1.0 - surf_y) + c_surface_near[i] * surf_y

        # Synthesize specific physical material on the surface
        s_lower = surface_type.lower()
        if "marble" in s_lower or "onyx" in s_lower:
            surf_tex = self._generate_marble_texture(surf_h, width, rng)
        elif "travertine" in s_lower or "limestone" in s_lower or "sandstone" in s_lower:
            surf_tex = self._generate_travertine_texture(surf_h, width, rng)
        elif "oak" in s_lower or "wood" in s_lower or "pine" in s_lower or "hinoki" in s_lower or "walnut" in s_lower:
            surf_tex = self._generate_wood_grain_texture(surf_h, width, rng)
        elif "slate" in s_lower or "graphite" in s_lower or "basalt" in s_lower or "lava" in s_lower:
            surf_tex = self._generate_slate_texture(surf_h, width, rng)
        elif "terrazzo" in s_lower or "quartz" in s_lower:
            surf_tex = self._generate_terrazzo_texture(surf_h, width, rng)
        elif "ceramic" in s_lower or "terracotta" in s_lower or "porcelain" in s_lower:
            surf_tex = self._generate_ceramic_texture(surf_h, width, rng)
        else:
            surf_tex = self._generate_concrete_texture(surf_h, width, rng)

        canvas[horizon_y:, :] += (surf_tex - 0.5) * 32.0

        # 5. Studio Lighting Simulation
        # Directional softbox light vector
        light_pos_x = width * (0.35 + rng.uniform(-0.15, 0.15))
        light_pos_y = height * 0.20

        dist_to_light = np.sqrt(((x_coords * width) - light_pos_x) ** 2 + ((y_coords * height) - light_pos_y) ** 2)
        max_dist = np.sqrt(width**2 + height**2)
        softbox_falloff = 1.0 - 0.35 * (dist_to_light / max_dist)
        canvas *= np.clip(softbox_falloff[:, :, np.newaxis], 0.65, 1.25)

        # Tabletop specular sheen (soft highlight on foreground presentation plane)
        spec_center_y = horizon_y + int(surf_h * 0.40)
        spec_dist_y = np.abs(np.arange(height)[:, np.newaxis] - spec_center_y) / (surf_h * 0.45)
        spec_dist_x = np.abs(x_coords * width - light_pos_x) / (width * 0.60)
        spec_mask = np.exp(-(spec_dist_y**2 + spec_dist_x**2)) * 18.0
        canvas[horizon_y:, :] += spec_mask[horizon_y:, :, np.newaxis]

        # 5b. Ground Contact Shadow (if composition is supplied)
        if composition is not None and hasattr(composition, "bottom_contact_y"):
            shadow_cx = float(composition.center[0])
            shadow_cy = float(min(height - 1, composition.bottom_contact_y + 2))
            shadow_w = float(max(14.0, (composition.right_x - composition.left_x) * 0.48))
            shadow_h = float(max(4.0, height * 0.024))
            dist_sx = (x_coords * width - shadow_cx) / shadow_w
            dist_sy = (np.arange(height)[:, np.newaxis] - shadow_cy) / shadow_h
            contact_shadow = np.exp(-(dist_sx**2 + dist_sy**2)) * 32.0
            canvas[horizon_y:, :] -= contact_shadow[horizon_y:, :, np.newaxis]

        # 6. Clip and convert to PIL Image
        canvas = np.clip(canvas, 0.0, 255.0).astype(np.uint8)
        img = Image.fromarray(canvas, mode="RGB")

        # 7. Cinematic Depth-of-Field: Soft blur on distant background wall only, crisp surface
        wall_img = img.crop((0, 0, width, horizon_y))
        # Subtle 2.5px blur for soft photographic depth
        wall_blurred = wall_img.filter(ImageFilter.GaussianBlur(radius=2.5))
        img.paste(wall_blurred, (0, 0))

        # Micro photographic film grain
        img = self._add_fine_photographic_grain(img, rng)

        elapsed = time.perf_counter() - t0
        meta = {
            "renderer": "photorealistic-studio-v3",
            "surface_material": surface_type,
            "lighting": lighting_style,
            "seed": seed,
            "render_seconds": round(elapsed, 4),
            "dimensions": (width, height),
        }
        return img, meta

    def _resolve_palette(self, palette_colors: List[str], rng: np.random.RandomState) -> Dict[str, np.ndarray]:
        """Convert named color list into calibrated RGB vectors."""
        # Defaults to warm travertine / architectural beige if unspecified
        pal_str = " ".join(palette_colors).lower()

        if "travertine" in pal_str or "sand" in pal_str or "taupe" in pal_str or "ivory" in pal_str:
            w_top = np.array([238, 232, 222], dtype=np.float32)
            w_bot = np.array([215, 206, 194], dtype=np.float32)
            s_far = np.array([195, 185, 172], dtype=np.float32)
            s_near = np.array([232, 224, 212], dtype=np.float32)
        elif "sage" in pal_str or "botanical" in pal_str or "green" in pal_str:
            w_top = np.array([218, 226, 218], dtype=np.float32)
            w_bot = np.array([184, 196, 184], dtype=np.float32)
            s_far = np.array([168, 180, 168], dtype=np.float32)
            s_near = np.array([210, 220, 210], dtype=np.float32)
        elif "slate" in pal_str or "charcoal" in pal_str or "graphite" in pal_str or "black" in pal_str:
            w_top = np.array([75, 78, 85], dtype=np.float32)
            w_bot = np.array([45, 48, 54], dtype=np.float32)
            s_far = np.array([38, 40, 46], dtype=np.float32)
            s_near = np.array([62, 65, 72], dtype=np.float32)
        elif "rose" in pal_str or "champagne" in pal_str or "terracotta" in pal_str:
            w_top = np.array([242, 230, 226], dtype=np.float32)
            w_bot = np.array([220, 198, 192], dtype=np.float32)
            s_far = np.array([196, 170, 164], dtype=np.float32)
            s_near = np.array([236, 218, 212], dtype=np.float32)
        elif "azure" in pal_str or "cyan" in pal_str or "mist" in pal_str:
            w_top = np.array([226, 235, 240], dtype=np.float32)
            w_bot = np.array([195, 210, 220], dtype=np.float32)
            s_far = np.array([175, 192, 204], dtype=np.float32)
            s_near = np.array([218, 230, 238], dtype=np.float32)
        else:
            # Clean editorial white / cool grey
            w_top = np.array([244, 244, 246], dtype=np.float32)
            w_bot = np.array([218, 220, 224], dtype=np.float32)
            s_far = np.array([198, 200, 206], dtype=np.float32)
            s_near = np.array([234, 236, 240], dtype=np.float32)

        # Subtle seed jitter for infinite subtle tonal uniqueness
        jitter = rng.uniform(-4.0, 4.0, size=(4, 3))
        return {
            "wall_top": np.clip(w_top + jitter[0], 10, 250),
            "wall_bottom": np.clip(w_bot + jitter[1], 10, 250),
            "surface_far": np.clip(s_far + jitter[2], 10, 250),
            "surface_near": np.clip(s_near + jitter[3], 10, 250),
        }

    def _generate_stucco_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        noise = rng.normal(0.5, 0.08, size=(h // 2, w // 2))
        im = Image.fromarray((noise * 255).astype(np.uint8)).resize((w, h), Image.Resampling.BICUBIC)
        return np.array(im, dtype=np.float32)[:, :, np.newaxis] / 255.0

    def _generate_travertine_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Porous horizontal sedimentation bands + mineral pores
        y = np.linspace(0, 15, h)[:, np.newaxis]
        x = np.linspace(0, 25, w)[np.newaxis, :]
        bands = np.sin(y * 1.8 + np.sin(x * 0.8)) * 0.08
        pores = (rng.uniform(0, 1, size=(h, w)) > 0.985).astype(np.float32) * -0.25
        fine_noise = rng.normal(0.5, 0.05, size=(h, w))
        tex = np.clip(fine_noise + bands + pores, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_marble_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Organic diagonal veining using compound sine turbulence
        y = np.linspace(0, 8, h)[:, np.newaxis]
        x = np.linspace(0, 10, w)[np.newaxis, :]
        angle = rng.uniform(0.6, 1.1)
        turb = np.sin(x * angle + y + np.sin(x * 2.5 + y * 1.5) * 1.8)
        veins = np.exp(-((turb - 0.2) ** 2) / 0.06) * 0.35
        fine = rng.normal(0.5, 0.03, size=(h, w))
        tex = np.clip(fine - veins, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_wood_grain_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Long horizontal wood grain with slight wavy fiber variations
        x = np.linspace(0, 4, w)[np.newaxis, :]
        y = np.linspace(0, 45, h)[:, np.newaxis]
        grain = np.sin(y * 2.5 + np.sin(x * 4.0) * 0.5) * 0.14
        fine_lines = rng.normal(0.5, 0.06, size=(h, w))
        tex = np.clip(fine_lines + grain, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_slate_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Honed cleft slate with subtle directional cleavage planes
        y = np.linspace(0, 12, h)[:, np.newaxis]
        x = np.linspace(0, 12, w)[np.newaxis, :]
        cleave = (np.sin(x * 1.5 + y * 0.5) + np.sin(x * 3.0)) * 0.06
        roughness = rng.normal(0.5, 0.07, size=(h, w))
        tex = np.clip(roughness + cleave, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_concrete_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Fine architectural aggregate stipple
        aggregate = rng.normal(0.5, 0.08, size=(h, w))
        small_voids = (rng.uniform(0, 1, size=(h, w)) > 0.992).astype(np.float32) * -0.20
        tex = np.clip(aggregate + small_voids, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_terrazzo_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Venetian terrazzo with crisp multi-mineral chips and marble aggregate
        base = rng.normal(0.5, 0.04, size=(h, w))
        chips = (rng.uniform(0, 1, size=(h, w)) > 0.97).astype(np.float32) * rng.choice([-0.28, 0.28], size=(h, w))
        fine_fleck = (rng.uniform(0, 1, size=(h, w)) > 0.985).astype(np.float32) * 0.18
        tex = np.clip(base + chips + fine_fleck, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _generate_ceramic_texture(self, h: int, w: int, rng: np.random.RandomState) -> np.ndarray:
        # Satin ceramic glaze with subtle micro-undulation
        y = np.linspace(0, 6, h)[:, np.newaxis]
        x = np.linspace(0, 6, w)[np.newaxis, :]
        undulation = (np.sin(x * 1.2) * np.cos(y * 1.2)) * 0.05
        glaze = rng.normal(0.5, 0.03, size=(h, w))
        tex = np.clip(glaze + undulation, 0.0, 1.0)
        return tex[:, :, np.newaxis]

    def _add_fine_photographic_grain(self, img: Image.Image, rng: np.random.RandomState) -> Image.Image:
        arr = np.array(img, dtype=np.float32)
        grain = rng.normal(0.0, 2.2, size=arr.shape)
        arr = np.clip(arr + grain, 0.0, 255.0).astype(np.uint8)
        return Image.fromarray(arr, mode="RGB")

studio_renderer = PhotorealisticStudioRenderer()

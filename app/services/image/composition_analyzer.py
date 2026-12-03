"""Product Composition Analyzer for RAJA AI Product Studio (V3 Specification).
Analyzes source image and foreground mask geometry to establish camera perspective,
bottom contact line, product placement center, negative space, and contact plane.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass
from typing import Any, Dict, Tuple
import numpy as np
from PIL import Image

logger = logging.getLogger("studio.composition_analyzer")

@dataclass
class ProductComposition:
    """Detailed geometric and composition analysis of the product in the canvas."""
    width: int
    height: int
    bbox: Tuple[int, int, int, int]         # (x_min, y_min, x_max, y_max)
    center: Tuple[float, float]            # (center_x, center_y) in pixels
    scale_relative_to_canvas: float        # 0.0 - 1.0 (bbox area / total canvas area)
    bottom_contact_y: int                  # Y coordinate of lowest product contact pixels
    top_y: int
    left_x: int
    right_x: int
    aspect_ratio: float                    # width / height
    horizon_y: int                         # Suggested perspective horizon line
    negative_space_top: float              # ratio of canvas above product
    negative_space_bottom: float           # ratio of canvas below product
    negative_space_sides: float            # ratio of canvas left/right
    perspective_estimate: str              # 'tabletop_eye_level', 'elevated_three_quarter', 'slight_downward'
    surface_plane_y: int                   # Tabletop/pedestal surface contact elevation

    def to_dict(self) -> Dict[str, Any]:
        return {
            "canvas_dimensions": [self.width, self.height],
            "bounding_box": list(self.bbox),
            "center": [round(self.center[0], 1), round(self.center[1], 1)],
            "scale_relative_to_canvas": round(self.scale_relative_to_canvas, 3),
            "bottom_contact_y": self.bottom_contact_y,
            "top_y": self.top_y,
            "horizon_y": self.horizon_y,
            "surface_plane_y": self.surface_plane_y,
            "aspect_ratio": round(self.aspect_ratio, 3),
            "negative_space_top": round(self.negative_space_top, 3),
            "negative_space_bottom": round(self.negative_space_bottom, 3),
            "negative_space_sides": round(self.negative_space_sides, 3),
            "perspective_estimate": self.perspective_estimate,
        }

class CompositionAnalyzer:
    """Analyzes product boundaries and orientation to align background rendering."""

    @staticmethod
    def analyze(source_image: Image.Image, mask: Image.Image) -> ProductComposition:
        """Analyze source image and mask to compute physical scene alignment."""
        w, h = source_image.size
        mask_arr = np.array(mask.convert("L"))

        # Find opaque product pixel coordinates
        opaque_coords = np.argwhere(mask_arr > 128)
        if len(opaque_coords) == 0:
            # Fallback if mask is empty
            bbox = (int(w * 0.25), int(h * 0.2), int(w * 0.75), int(h * 0.85))
            y_min, x_min, y_max, x_max = bbox[1], bbox[0], bbox[3], bbox[2]
        else:
            y_min, x_min = np.min(opaque_coords, axis=0)
            y_max, x_max = np.max(opaque_coords, axis=0)
            bbox = (int(x_min), int(y_min), int(x_max), int(y_max))

        prod_w = max(1, x_max - x_min)
        prod_h = max(1, y_max - y_min)
        center_x = (x_min + x_max) / 2.0
        center_y = (y_min + y_max) / 2.0
        scale = float((prod_w * prod_h) / (w * h))
        aspect = float(prod_w / prod_h)

        bottom_y = int(y_max)
        top_y = int(y_min)

        # Perspective & Horizon calculation:
        # Tall upright bottles/packaging photographed from front elevation need an
        # eye-level standing studio horizon so backgrounds never render overhead tables.
        if aspect < 0.90:
            perspective = "tabletop_eye_level"
            horizon_y = int(np.clip(bottom_y - prod_h * 0.32, h * 0.28, h * 0.56))
        elif bottom_y > h * 0.80:
            horizon_y = int(h * 0.52)
            perspective = "elevated_three_quarter"
        elif bottom_y > h * 0.65:
            horizon_y = int(h * 0.45)
            perspective = "tabletop_eye_level"
        else:
            horizon_y = int(h * 0.38)
            perspective = "slight_downward"

        # Surface plane contact elevation coincides with bottom contact minus 2-4px for contact shadow
        surface_plane_y = min(h - 2, bottom_y)

        neg_top = float(top_y) / h
        neg_bottom = float(h - bottom_y) / h
        neg_sides = float(x_min + (w - x_max)) / w

        return ProductComposition(
            width=w,
            height=h,
            bbox=bbox,
            center=(center_x, center_y),
            scale_relative_to_canvas=scale,
            bottom_contact_y=bottom_y,
            top_y=top_y,
            left_x=int(x_min),
            right_x=int(x_max),
            aspect_ratio=aspect,
            horizon_y=horizon_y,
            negative_space_top=neg_top,
            negative_space_bottom=neg_bottom,
            negative_space_sides=neg_sides,
            perspective_estimate=perspective,
            surface_plane_y=surface_plane_y,
        )

composition_analyzer = CompositionAnalyzer()


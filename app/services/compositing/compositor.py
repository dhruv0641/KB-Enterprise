"""Product-preserving compositing engine."""

from __future__ import annotations
import logging
from typing import Optional, Tuple
import numpy as np
from PIL import Image, ImageFilter

logger = logging.getLogger("studio.compositing")

class Compositor:
    """Composites untouched product foreground over generated background."""

    def __init__(self, strict_mode: bool = True) -> None:
        self.strict_mode = strict_mode

    def resize_and_crop_background(
        self, bg_img: Image.Image, target_size: Tuple[int, int]
    ) -> Image.Image:
        """
        Resize and center-crop background to match target dimensions (width, height)
        preserving aspect ratio.
        """
        target_w, target_h = target_size
        bg_w, bg_h = bg_img.size

        if (bg_w, bg_h) == (target_w, target_h):
            return bg_img.copy()

        aspect_target = target_w / target_h
        aspect_bg = bg_w / bg_h

        if aspect_bg > aspect_target:
            # Background is wider than target: fit height, crop width
            new_h = target_h
            new_w = int(bg_w * (target_h / bg_h))
        else:
            # Background is taller than target: fit width, crop height
            new_w = target_w
            new_h = int(bg_h * (target_w / bg_w))

        resized = bg_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        right = left + target_w
        bottom = top + target_h

        return resized.crop((left, top, right, bottom))

    def generate_contact_shadow(
        self,
        mask: Image.Image,
        offset: Tuple[int, int] = (0, 10),
        blur_radius: int = 15,
        opacity: float = 0.35,
    ) -> Image.Image:
        """
        Generate a soft contact shadow based on the product silhouette.
        Returns a grayscale alpha layer (0..255) for shadow deposition on the background.
        """
        w, h = mask.size
        # Create shadow canvas
        shadow_canvas = Image.new("L", (w, h), 0)
        # Paste shifted mask
        shadow_canvas.paste(mask, offset)
        # Apply Gaussian blur
        blurred_shadow = shadow_canvas.filter(ImageFilter.GaussianBlur(blur_radius))
        
        # Scale by opacity
        shadow_arr = np.array(blurred_shadow, dtype=np.float32) * opacity
        return Image.fromarray(np.clip(shadow_arr, 0, 255).astype(np.uint8), mode="L")

    def generate_grounded_contact_shadow(
        self,
        mask: Image.Image,
        lighting_hint: str = "",
        opacity: float = 0.48,
    ) -> Image.Image:
        """
        Generate a grounded tabletop contact shadow localized beneath the product base.
        Never darkens the upper silhouette against distant walls.
        """
        mask_l = mask.convert("L")
        w, h = mask_l.size
        mask_arr = np.array(mask_l, dtype=np.uint8)
        ys, xs = np.where(mask_arr > 128)
        if ys.size == 0:
            return Image.new("L", (w, h), 0)

        y_min, y_max = int(np.min(ys)), int(np.max(ys))
        prod_h = max(1, y_max - y_min + 1)
        foot_band = max(4, int(round(prod_h * 0.07)))
        foot_mask = (ys >= (y_max - foot_band))
        foot_xs = xs[foot_mask]
        if foot_xs.size == 0:
            foot_xs = xs

        base_left = int(np.min(foot_xs))
        base_right = int(np.max(foot_xs))
        base_w = max(8, base_right - base_left + 1)
        base_cx = 0.5 * (base_left + base_right)
        base_cy = float(min(h - 2, y_max + max(1, int(round(prod_h * 0.01)))))

        light_l = (lighting_hint or "").lower()
        shift_x = 0.0
        if "from left" in light_l or "upper left" in light_l:
            shift_x = base_w * 0.16
        elif "from right" in light_l or "high right" in light_l:
            shift_x = -base_w * 0.16

        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

        # Tight ambient-occlusion crease directly under the base edge
        rx_ao = max(6.0, base_w * 0.54)
        ry_ao = max(3.0, prod_h * 0.025)
        dist_ao = ((xx - base_cx) / rx_ao) ** 2 + ((yy - base_cy) / ry_ao) ** 2
        ao_shadow = np.exp(-dist_ao * 1.45) * opacity

        # Softer directional tabletop falloff ellipse
        rx_cast = max(10.0, base_w * 0.78)
        ry_cast = max(6.0, prod_h * 0.058)
        cast_cy = float(min(h - 2, y_max + max(3, int(round(prod_h * 0.028)))))
        dist_cast = ((xx - (base_cx + shift_x)) / rx_cast) ** 2 + ((yy - cast_cy) / ry_cast) ** 2
        cast_shadow = np.exp(-dist_cast * 1.35) * (opacity * 0.55)

        combined = np.maximum(ao_shadow, cast_shadow) * 255.0
        return Image.fromarray(np.clip(combined, 0, 255).astype(np.uint8), mode="L")

    def composite(
        self,
        foreground: Image.Image,
        mask: Image.Image,
        background: Image.Image,
        apply_shadow: bool = False,
        edge_foreground: Optional[Image.Image] = None,
        lighting_hint: str = "",
    ) -> Image.Image:
        """
        Strictly composite original product foreground over generated background.

        Guarantee:
        At every pixel where mask == 255 (opaque product), the output RGB values
        equal the original foreground RGB values byte-for-byte.
        """
        fg_rgb = foreground.convert("RGB")
        target_size = fg_rgb.size
        mask_l = mask.convert("L")

        if mask_l.size != target_size:
            mask_l = mask_l.resize(target_size, Image.Resampling.BILINEAR)

        # Prepare background
        bg_prepared = self.resize_and_crop_background(background.convert("RGB"), target_size)

        fg_arr = np.array(fg_rgb, dtype=np.uint8)
        edge_fg_arr = fg_arr
        if edge_foreground is not None:
            edge_fg = edge_foreground.convert("RGB")
            if edge_fg.size != target_size:
                edge_fg = edge_fg.resize(target_size, Image.Resampling.LANCZOS)
            edge_fg_arr = np.array(edge_fg, dtype=np.uint8)
        bg_arr = np.array(bg_prepared, dtype=np.uint8)
        mask_arr = np.array(mask_l, dtype=np.uint8)

        # Optional grounded base contact shadow applied strictly to background pixels
        if apply_shadow:
            shadow_mask = self.generate_grounded_contact_shadow(mask_l, lighting_hint=lighting_hint)
            shadow_arr = np.array(shadow_mask, dtype=np.float32) / 255.0
            # Darken background pixels where base contact shadow falls
            for c in range(3):
                bg_arr[:, :, c] = np.clip(
                    bg_arr[:, :, c].astype(np.float32) * (1.0 - shadow_arr), 0, 255
                ).astype(np.uint8)

        # Output canvas
        composite_arr = np.empty_like(fg_arr)

        # 1. Strictly copy opaque foreground pixels directly (byte-for-byte exact equality)
        opaque_mask = (mask_arr == 255)
        composite_arr[opaque_mask] = fg_arr[opaque_mask]

        # 2. Pure background pixels
        bg_mask = (mask_arr == 0)
        composite_arr[bg_mask] = bg_arr[bg_mask]

        # 3. Edge anti-aliasing blending for semi-transparent border pixels (1 <= alpha <= 254)
        edge_mask = (~opaque_mask) & (~bg_mask)
        if np.any(edge_mask):
            alpha_edge = (mask_arr[edge_mask].astype(np.float32) / 255.0)[:, np.newaxis]
            # Use background-decontaminated colors only on soft edge pixels.
            # Fully opaque product pixels remain exact copies of the source RGB.
            fg_edge = edge_fg_arr[edge_mask].astype(np.float32)
            bg_edge = bg_arr[edge_mask].astype(np.float32)
            blended = np.round(fg_edge * alpha_edge + bg_edge * (1.0 - alpha_edge))
            composite_arr[edge_mask] = np.clip(blended, 0, 255).astype(np.uint8)

        return Image.fromarray(composite_arr, mode="RGB")


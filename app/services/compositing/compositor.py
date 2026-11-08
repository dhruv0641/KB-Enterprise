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

    def composite(
        self,
        foreground: Image.Image,
        mask: Image.Image,
        background: Image.Image,
        apply_shadow: bool = False,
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
        bg_arr = np.array(bg_prepared, dtype=np.uint8)
        mask_arr = np.array(mask_l, dtype=np.uint8)

        # Optional contact shadow applied to background only
        if apply_shadow:
            shadow_mask = self.generate_contact_shadow(mask_l)
            shadow_arr = np.array(shadow_mask, dtype=np.float32) / 255.0
            # Darken background pixels where shadow falls (black contact shadow)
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
            fg_edge = fg_arr[edge_mask].astype(np.float32)
            bg_edge = bg_arr[edge_mask].astype(np.float32)
            blended = np.round(fg_edge * alpha_edge + bg_edge * (1.0 - alpha_edge))
            composite_arr[edge_mask] = np.clip(blended, 0, 255).astype(np.uint8)

        return Image.fromarray(composite_arr, mode="RGB")


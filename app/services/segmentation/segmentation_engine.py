"""Segmentation engine for foreground product extraction using rembg / ONNX."""

from __future__ import annotations
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
from PIL import Image

from app.core.exceptions import SegmentationError
from app.services.image_service import save_image_atomically

logger = logging.getLogger("studio.segmentation")

class BaseSegmentationEngine(ABC):
    """Abstract interface for foreground segmentation engines."""

    @abstractmethod
    def generate_mask(self, image: Image.Image) -> Image.Image:
        """Return a single-channel grayscale (L mode) mask where 255 = foreground."""
        pass

class RembgSegmentationEngine(BaseSegmentationEngine):
    """Local foreground segmentation powered by rembg / ONNX."""

    def __init__(self, model_name: str = "u2net") -> None:
        self.model_name = model_name
        self._session = None

    def _get_session(self):
        if self._session is None:
            try:
                import rembg
                self._session = rembg.new_session(self.model_name)
                logger.info("rembg session initialized with model: %s", self.model_name)
            except Exception as e:
                logger.error("Failed to initialize rembg session: %s", e)
                raise SegmentationError(f"Segmentation model initialization failed: {e}") from e
        return self._session

    def generate_mask(self, image: Image.Image) -> Image.Image:
        """
        Generate foreground alpha mask.
        Returns PIL Image in 'L' mode with identical dimensions to input image.
        """
        try:
            import rembg
            session = self._get_session()
            orig_size = image.size

            # rembg with only_mask=True returns a grayscale PIL mask
            mask = rembg.remove(
                image,
                session=session,
                only_mask=True,
                post_process_mask=True,
            )

            # Ensure 'L' mode and exact dimension match
            mask_l = mask.convert("L")
            if mask_l.size != orig_size:
                mask_l = mask_l.resize(orig_size, Image.Resampling.BILINEAR)

            return mask_l

        except Exception as e:
            logger.error("Error generating segmentation mask: %s", e)
            raise SegmentationError(f"Mask generation failed: {str(e)}") from e

class FallbackThresholdEngine(BaseSegmentationEngine):
    """Deterministic fallback segmentation using Otsu thresholding / edge saliency."""

    def generate_mask(self, image: Image.Image) -> Image.Image:
        """Generate high-contrast fallback mask if neural model is unavailable."""
        import cv2
        img_np = np.array(image.convert("RGB"))
        gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)
        # Blur and Otsu thresholding
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Morphological close to fill holes
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        closed = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=2)
        return Image.fromarray(closed, mode="L")

def create_mask_preview(original: Image.Image, mask: Image.Image) -> Image.Image:
    """Create RGBA preview image with transparent background for UI display."""
    rgb = original.convert("RGB")
    mask_l = mask.convert("L").resize(rgb.size)
    rgba = rgb.convert("RGBA")
    rgba.putalpha(mask_l)
    return rgba


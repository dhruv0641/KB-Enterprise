"""Segmentation engine for foreground product extraction using rembg / ONNX."""

from __future__ import annotations
import logging
import threading
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional, Tuple
import numpy as np
from PIL import Image

from app.core.exceptions import SegmentationError
from app.services.image_service import save_image_atomically

logger = logging.getLogger("studio.segmentation")
_SESSION_CACHE = {}
_SESSION_LOCK = threading.Lock()

class BaseSegmentationEngine(ABC):
    """Abstract interface for foreground segmentation engines."""

    @abstractmethod
    def generate_mask(self, image: Image.Image) -> Image.Image:
        """Return a single-channel grayscale (L mode) mask where 255 = foreground."""
        pass

class RembgSegmentationEngine(BaseSegmentationEngine):
    """Local foreground matting powered by rembg / ONNX."""

    def __init__(self, model_name: str = "birefnet-general") -> None:
        self.model_name = model_name
        self._session = None

    def _get_session(self):
        if self._session is not None:
            return self._session
        try:
            with _SESSION_LOCK:
                if self.model_name not in _SESSION_CACHE:
                    import rembg
                    _SESSION_CACHE[self.model_name] = rembg.new_session(self.model_name)
                    logger.info("rembg session initialized with model: %s", self.model_name)
                self._session = _SESSION_CACHE[self.model_name]
        except Exception as e:
            logger.error("Failed to initialize rembg session: %s", e)
            raise SegmentationError(f"Segmentation model initialization failed: {e}") from e
        return self._session

    def generate_cutout(self, image: Image.Image) -> Image.Image:
        """
        Return a soft RGBA cutout with decontaminated edge colors.

        Soft coverage avoids the hard, stair-stepped contour created by mask
        thresholding. Decontamination removes the old background color from
        semi-transparent edge pixels before they are composited onto a new scene.
        """
        try:
            import rembg
            session = self._get_session()
            orig_size = image.size

            work_img = image.convert("RGB")
            max_seg_edge = 1600
            if max(orig_size) > max_seg_edge:
                scale = max_seg_edge / float(max(orig_size))
                work_size = (
                    max(32, int(round(orig_size[0] * scale))),
                    max(32, int(round(orig_size[1] * scale))),
                )
                work_img = work_img.resize(work_size, Image.Resampling.LANCZOS)

            cutout = rembg.remove(
                work_img,
                session=session,
                only_mask=False,
                post_process_mask=False,
                decontaminate=True,
            )
            cutout = cutout.convert("RGBA")
            if cutout.size != orig_size:
                cutout = cutout.resize(orig_size, Image.Resampling.LANCZOS)
            return cutout

        except Exception as e:
            logger.error("Error generating foreground cutout: %s", e)
            raise SegmentationError(f"Foreground matting failed: {str(e)}") from e

    def generate_mask(self, image: Image.Image) -> Image.Image:
        """Generate a soft single-channel foreground alpha mask."""
        return self.generate_cutout(image).getchannel("A")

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


"""Verification engine for strict product foreground preservation."""

from __future__ import annotations
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Tuple
import numpy as np
from PIL import Image

from app.core.exceptions import PreservationVerificationError

logger = logging.getLogger("studio.verification")

@dataclass
class VerificationResult:
    passed: bool
    total_pixels: int
    opaque_pixels: int
    opaque_matched_pixels: int
    opaque_match_percentage: float
    edge_pixels: int
    background_pixels: int
    dimensions_match: bool
    dimensions: Tuple[int, int]
    error_message: str = ""

    def to_dict(self) -> Dict:
        return asdict(self)

class PreservationVerifier:
    """Verifies that the composite image preserves original product foreground RGB values."""

    def __init__(self, strict_tolerance: int = 0) -> None:
        # strict_tolerance = 0 means exact byte equality on R, G, and B
        self.strict_tolerance = strict_tolerance

    def verify(
        self,
        source_image: Image.Image,
        mask_image: Image.Image,
        composite_image: Image.Image,
    ) -> VerificationResult:
        """
        Verify that composite foreground pixels match source foreground pixels exactly
        where mask == 255.
        """
        src_rgb = source_image.convert("RGB")
        comp_rgb = composite_image.convert("RGB")
        mask_l = mask_image.convert("L")

        # 1. Dimension check
        if src_rgb.size != comp_rgb.size:
            msg = f"Dimension mismatch: source is {src_rgb.size}, composite is {comp_rgb.size}"
            return VerificationResult(
                passed=False,
                total_pixels=src_rgb.size[0] * src_rgb.size[1],
                opaque_pixels=0,
                opaque_matched_pixels=0,
                opaque_match_percentage=0.0,
                edge_pixels=0,
                background_pixels=0,
                dimensions_match=False,
                dimensions=comp_rgb.size,
                error_message=msg,
            )

        if mask_l.size != src_rgb.size:
            mask_l = mask_l.resize(src_rgb.size, Image.Resampling.BILINEAR)

        src_arr = np.array(src_rgb, dtype=np.uint8)
        comp_arr = np.array(comp_rgb, dtype=np.uint8)
        mask_arr = np.array(mask_l, dtype=np.uint8)

        total_pixels = src_arr.shape[0] * src_arr.shape[1]
        opaque_mask = (mask_arr == 255)
        edge_mask = (mask_arr > 0) & (mask_arr < 255)
        bg_mask = (mask_arr == 0)

        opaque_count = int(np.sum(opaque_mask))
        edge_count = int(np.sum(edge_mask))
        bg_count = int(np.sum(bg_mask))

        if opaque_count == 0:
            # Mask has no fully opaque pixels (warning condition, but technically 100% matched)
            logger.warning("Mask contains zero fully opaque (255) pixels.")
            return VerificationResult(
                passed=True,
                total_pixels=total_pixels,
                opaque_pixels=0,
                opaque_matched_pixels=0,
                opaque_match_percentage=100.0,
                edge_pixels=edge_count,
                background_pixels=bg_count,
                dimensions_match=True,
                dimensions=comp_rgb.size,
            )

        # Compute pixel differences on opaque foreground
        diff = np.abs(src_arr[opaque_mask].astype(int) - comp_arr[opaque_mask].astype(int))
        max_diff_per_pixel = np.max(diff, axis=1)

        matched_mask = max_diff_per_pixel <= self.strict_tolerance
        matched_count = int(np.sum(matched_mask))
        match_percentage = (matched_count / opaque_count) * 100.0

        passed = (matched_count == opaque_count)
        error_msg = ""
        if not passed:
            mismatched = opaque_count - matched_count
            error_msg = (
                f"Strict verification failed: {mismatched} opaque foreground pixels ({100.0 - match_percentage:.2f}%) "
                f"differed from original product."
            )
            logger.error(error_msg)

        return VerificationResult(
            passed=passed,
            total_pixels=total_pixels,
            opaque_pixels=opaque_count,
            opaque_matched_pixels=matched_count,
            opaque_match_percentage=match_percentage,
            edge_pixels=edge_count,
            background_pixels=bg_count,
            dimensions_match=True,
            dimensions=comp_rgb.size,
            error_message=error_msg,
        )

    def verify_file(
        self,
        source_path: Path,
        mask_path: Path,
        composite_path: Path,
    ) -> VerificationResult:
        with Image.open(source_path) as src, Image.open(mask_path) as msk, Image.open(composite_path) as comp:
            res = self.verify(src, msk, comp)
            if not res.passed:
                raise PreservationVerificationError(res.error_message)
            return res


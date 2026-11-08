"""Image loading, EXIF orientation correction, hashing, and atomic writing."""

from __future__ import annotations
import hashlib
import logging
import os
import shutil
from pathlib import Path
from typing import Tuple
import numpy as np
from PIL import Image, ImageOps

from app.core.exceptions import ImageValidationError

logger = logging.getLogger("studio.image")

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"}

def compute_file_sha256(file_path: Path) -> str:
    """Compute hex SHA-256 hash of a file on disk."""
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def compute_bytes_sha256(data: bytes) -> str:
    """Compute hex SHA-256 hash of raw bytes."""
    return hashlib.sha256(data).hexdigest()

def validate_and_load_image(file_path: Path) -> Tuple[Image.Image, dict]:
    """
    Validate input image, apply EXIF orientation, and return RGBA/RGB PIL Image + metadata.
    Raises ImageValidationError if invalid or corrupt.
    """
    if not file_path.exists():
        raise ImageValidationError(f"File does not exist: {file_path}")

    ext = file_path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ImageValidationError(
            f"Unsupported format '{ext}'. Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    try:
        file_size = file_path.stat().st_size
        sha256_hash = compute_file_sha256(file_path)

        with Image.open(file_path) as raw_img:
            raw_img.verify()

        # Reopen after verify()
        with Image.open(file_path) as img:
            # Apply EXIF orientation if present
            corrected_img = ImageOps.exif_transpose(img)
            if corrected_img is None:
                corrected_img = img.copy()
            else:
                corrected_img = corrected_img.copy()

            width, height = corrected_img.size
            if width < 32 or height < 32:
                raise ImageValidationError(f"Image dimensions too small ({width}x{height}). Minimum 32x32 required.")

            metadata = {
                "source_path": str(file_path.resolve()),
                "filename": file_path.name,
                "file_size_bytes": file_size,
                "sha256": sha256_hash,
                "original_width": width,
                "original_height": height,
                "original_mode": corrected_img.mode,
                "original_format": ext.lstrip(".").upper(),
            }

            return corrected_img, metadata

    except ImageValidationError:
        raise
    except Exception as e:
        raise ImageValidationError(f"Failed to read or decode image {file_path.name}: {str(e)}") from e

def save_image_atomically(img: Image.Image, target_path: Path, format: str = "PNG", **kwargs) -> str:
    """
    Save PIL Image to a temporary file first, flush, verify readability, and atomically rename.
    Returns SHA-256 hash of the written file.
    """
    target_path = target_path.resolve()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = target_path.with_suffix(f".tmp_{os.getpid()}_{target_path.suffix}")

    try:
        # Save to temp
        img.save(temp_path, format=format, **kwargs)

        # Flush / verify written file
        with Image.open(temp_path) as verify_img:
            verify_img.verify()

        # Compute hash
        written_hash = compute_file_sha256(temp_path)

        # Atomic rename / replace
        temp_path.replace(target_path)
        return written_hash

    except Exception as e:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise IOError(f"Failed to atomically write image to {target_path}: {str(e)}") from e


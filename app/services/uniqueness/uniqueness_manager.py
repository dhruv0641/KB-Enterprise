"""Uniqueness manager for duplicate background detection and rejection."""

from __future__ import annotations
import hashlib
import logging
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import numpy as np
from PIL import Image

from app.core.exceptions import DuplicateExhaustionError

logger = logging.getLogger("studio.uniqueness")

def compute_phash_numpy(image: Image.Image, hash_size: int = 8) -> str:
    """
    Compute 64-bit Perceptual Hash (pHash) using discrete cosine transform (DCT) via numpy.
    Pure Python / NumPy implementation ensures zero external library dependencies.
    """
    # 1. Convert to grayscale and resize to 32x32
    img = image.convert("L").resize((32, 32), Image.Resampling.BILINEAR)
    pixels = np.array(img, dtype=np.float32)

    # 2. 2D Discrete Cosine Transform (DCT-II)
    # 1D DCT matrix
    N = 32
    n = np.arange(N)
    k = np.arange(N)[:, np.newaxis]
    dct_matrix = np.cos((np.pi * (2 * n + 1) * k) / (2 * N))
    dct_matrix[0, :] *= 1.0 / np.sqrt(2)
    dct_matrix *= np.sqrt(2.0 / N)

    # 2D DCT = D * pixels * D.T
    dct_2d = np.dot(np.dot(dct_matrix, pixels), dct_matrix.T)

    # 3. Extract top-left 8x8 low frequency coefficients (excluding DC term at [0,0])
    sub_dct = dct_2d[:hash_size, :hash_size]
    median_val = np.median(sub_dct.flatten()[1:])  # exclude DC component

    # 4. Construct 64-bit binary hash
    bit_array = sub_dct > median_val
    # Convert bool array to hex string
    hex_str = "".join(f"{b:02x}" for b in np.packbits(bit_array.flatten()))
    return hex_str

def hamming_distance(hex1: str, hex2: str) -> int:
    """Compute hamming distance between two hex-encoded hashes."""
    try:
        val1 = int(hex1, 16)
        val2 = int(hex2, 16)
        return bin(val1 ^ val2).count("1")
    except ValueError:
        return 64  # Max distance on error

@dataclass
class UniquenessCheckResult:
    is_unique: bool
    rejection_reason: str = ""
    sha256_match: bool = False
    min_phash_distance: int = 64
    closest_sequence: int = -1

class UniquenessManager:
    """Manages background duplicate checking across project generations."""

    def __init__(
        self,
        exact_check: bool = True,
        phash_threshold: int = 6,
        max_retries: int = 5,
    ) -> None:
        self.exact_check = exact_check
        self.phash_threshold = phash_threshold
        self.max_retries = max_retries

        # Memory store of accepted backgrounds for the active project
        # List of tuples: (sequence_number, sha256, phash, prompt_hash)
        self.accepted_records: List[Dict[str, any]] = []
        # Store rejected attempts for audit
        self.rejected_records: List[Dict[str, any]] = []

    def load_existing_records(self, records: List[Dict[str, any]]) -> None:
        """Initialize from existing project database records."""
        self.accepted_records = list(records)

    def check_candidate(
        self,
        candidate_bg: Image.Image,
        candidate_sha256: str,
        prompt_hash: str = "",
    ) -> UniquenessCheckResult:
        """
        Evaluate candidate background against all previously accepted project backgrounds.
        Returns UniquenessCheckResult.
        """
        candidate_phash = compute_phash_numpy(candidate_bg)

        # 1. Check exact SHA-256 match
        if self.exact_check:
            for rec in self.accepted_records:
                if rec.get("background_sha256") == candidate_sha256:
                    return UniquenessCheckResult(
                        is_unique=False,
                        rejection_reason=f"Exact SHA-256 duplicate of output sequence {rec.get('sequence_number', '?')}",
                        sha256_match=True,
                        min_phash_distance=0,
                        closest_sequence=rec.get("sequence_number", -1),
                    )

        # 2. Check perceptual hash (pHash) hamming distance
        min_distance = 64
        closest_seq = -1

        for rec in self.accepted_records:
            ref_phash = rec.get("perceptual_hash")
            if not ref_phash:
                continue

            dist = hamming_distance(candidate_phash, ref_phash)
            if dist < min_distance:
                min_distance = dist
                closest_seq = rec.get("sequence_number", -1)

            if dist <= self.phash_threshold:
                reason = (
                    f"Perceptual similarity too high (distance {dist} <= threshold {self.phash_threshold}) "
                    f"with sequence {closest_seq}"
                )
                return UniquenessCheckResult(
                    is_unique=False,
                    rejection_reason=reason,
                    sha256_match=False,
                    min_phash_distance=dist,
                    closest_sequence=closest_seq,
                )

        return UniquenessCheckResult(
            is_unique=True,
            min_phash_distance=min_distance,
            closest_sequence=closest_seq,
        )

    def record_accepted(
        self, sequence_number: int, sha256: str, phash: str, prompt_hash: str = ""
    ) -> None:
        """Record accepted background into the active pool."""
        self.accepted_records.append({
            "sequence_number": sequence_number,
            "background_sha256": sha256,
            "perceptual_hash": phash,
            "prompt_hash": prompt_hash,
        })

    def record_rejected(
        self, sequence_number: int, reason: str, sha256: str = "", phash: str = ""
    ) -> None:
        """Record rejected attempt for audit logs."""
        self.rejected_records.append({
            "sequence_number": sequence_number,
            "reason": reason,
            "background_sha256": sha256,
            "perceptual_hash": phash,
        })


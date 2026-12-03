"""V2 Background-Only Duplicate Detection and Semantic Uniqueness Manager for RAJA AI Product Studio.
Implements exact SHA-256, 64-bit DCT pHash, dHash, and background-masked similarity checks.
"""

from __future__ import annotations
import hashlib
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image

from app.core.exceptions import DuplicateExhaustionError

logger = logging.getLogger("studio.uniqueness")

def compute_phash_numpy(image: Image.Image, hash_size: int = 8, mask: Optional[Image.Image] = None) -> str:
    """
    Compute 64-bit Perceptual Hash (pHash) using 2D DCT via pure NumPy.
    If a mask is provided, zeroes out foreground pixels so only the background is hashed.
    """
    # 1. Convert to grayscale and resize to 32x32
    img = image.convert("L").resize((32, 32), Image.Resampling.BILINEAR)
    pixels = np.array(img, dtype=np.float32)

    # Background-only masking
    if mask is not None:
        m = mask.convert("L").resize((32, 32), Image.Resampling.NEAREST)
        mask_arr = np.array(m) > 128
        pixels[mask_arr] = 0.0

    # 2. 2D Discrete Cosine Transform (DCT-II)
    N = 32
    n = np.arange(N)
    k = np.arange(N)[:, np.newaxis]
    dct_matrix = np.cos((np.pi * (2 * n + 1) * k) / (2 * N))
    dct_matrix[0, :] *= 1.0 / np.sqrt(2)
    dct_matrix *= np.sqrt(2.0 / N)

    dct_2d = np.dot(np.dot(dct_matrix, pixels), dct_matrix.T)

    # 3. Extract top-left 8x8 low frequency coefficients (excluding DC term)
    sub_dct = dct_2d[:hash_size, :hash_size]
    median_val = np.median(sub_dct.flatten()[1:])

    # 4. Construct 64-bit binary hash
    bit_array = sub_dct > median_val
    hex_str = "".join(f"{b:02x}" for b in np.packbits(bit_array.flatten()))
    return hex_str

def compute_dhash_numpy(image: Image.Image, hash_size: int = 8, mask: Optional[Image.Image] = None) -> str:
    """Compute 64-bit Difference Hash (dHash) tracking horizontal luminance gradients."""
    img = image.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.BILINEAR)
    pixels = np.array(img, dtype=np.float32)

    if mask is not None:
        m = mask.convert("L").resize((hash_size + 1, hash_size), Image.Resampling.NEAREST)
        mask_arr = np.array(m) > 128
        pixels[mask_arr] = 0.0

    diff = pixels[:, 1:] > pixels[:, :-1]
    return "".join(f"{b:02x}" for b in np.packbits(diff.flatten()))

def hamming_distance(hex1: str, hex2: str) -> int:
    """Compute hamming distance between two hex-encoded hashes."""
    try:
        val1 = int(hex1, 16)
        val2 = int(hex2, 16)
        return bin(val1 ^ val2).count("1")
    except ValueError:
        return 64

def compute_color_hist_signature(
    image: Image.Image,
    mask: Optional[Image.Image] = None,
) -> np.ndarray:
    """Compute a normalized 3D HSV color histogram signature (8x4x4 = 128 bins)."""
    hsv = image.convert("HSV").resize((64, 64), Image.Resampling.BILINEAR)
    arr = np.array(hsv, dtype=np.uint8)
    if mask is not None:
        m = mask.convert("L").resize((64, 64), Image.Resampling.NEAREST)
        bg_mask = np.array(m) <= 128
        pixels = arr[bg_mask]
    else:
        pixels = arr.reshape(-1, 3)

    if pixels.size == 0:
        return np.zeros(128, dtype=np.float32)

    h_bin = np.minimum((pixels[:, 0].astype(np.int32) * 8) // 256, 7)
    s_bin = np.minimum((pixels[:, 1].astype(np.int32) * 4) // 256, 3)
    v_bin = np.minimum((pixels[:, 2].astype(np.int32) * 4) // 256, 3)
    flat_idx = h_bin * 16 + s_bin * 4 + v_bin
    hist = np.bincount(flat_idx, minlength=128).astype(np.float32)
    norm = float(np.linalg.norm(hist))
    return hist / norm if norm > 1e-8 else hist

@dataclass
class UniquenessCheckResult:
    is_unique: bool
    rejection_reason: str = ""
    sha256_match: bool = False
    min_phash_distance: int = 64
    min_dhash_distance: int = 64
    closest_sequence: int = -1

class UniquenessManager:
    """Manages background-only duplicate checking across project generations."""

    def __init__(
        self,
        exact_check: bool = True,
        phash_threshold: int = 6,
        dhash_threshold: int = 1,
        max_retries: int = 5,
    ) -> None:
        self.exact_check = exact_check
        self.phash_threshold = phash_threshold
        self.dhash_threshold = dhash_threshold
        self.max_retries = max_retries

        # Memory store of accepted backgrounds for the active project
        self.accepted_records: List[Dict[str, Any]] = []
        # Store rejected attempts for audit
        self.rejected_records: List[Dict[str, Any]] = []

    def load_existing_records(self, records: List[Dict[str, Any]]) -> None:
        """Initialize from existing project database records."""
        self.accepted_records = list(records)

    def get_accepted_phashes(self) -> List[str]:
        """Return list of pHashes from all accepted backgrounds."""
        return [rec["perceptual_hash"] for rec in self.accepted_records if rec.get("perceptual_hash")]

    def has_seen_scene_fingerprint(self, fingerprint: str) -> bool:
        """Check whether this semantic scene blueprint was used in any project."""
        return bool(fingerprint) and any(
            rec.get("scene_fingerprint") == fingerprint for rec in self.accepted_records
        )

    def has_seen_prompt_hash(self, prompt_hash: str) -> bool:
        """Check whether this exact prompt+seed hash was used previously."""
        return bool(prompt_hash) and any(
            rec.get("prompt_hash") == prompt_hash for rec in self.accepted_records
        )

    def check_candidate(
        self,
        candidate_bg: Image.Image,
        candidate_sha256: str,
        prompt_hash: str = "",
        scene_fingerprint: str = "",
        mask: Optional[Image.Image] = None,
    ) -> UniquenessCheckResult:
        """
        Evaluate candidate background against all previously accepted project backgrounds.
        Evaluates background region only to guarantee identical foreground product does not bias checks.
        """
        candidate_phash = compute_phash_numpy(candidate_bg, mask=mask)
        candidate_dhash = compute_dhash_numpy(candidate_bg, mask=mask)
        candidate_csig = compute_color_hist_signature(candidate_bg, mask=mask)

        if self.has_seen_scene_fingerprint(scene_fingerprint):
            return UniquenessCheckResult(
                is_unique=False,
                rejection_reason="Scene blueprint was already accepted in the project history",
            )

        if self.has_seen_prompt_hash(prompt_hash):
            return UniquenessCheckResult(
                is_unique=False,
                rejection_reason="Prompt blueprint hash was already accepted in history",
            )

        # 1. Exact SHA-256 match
        if self.exact_check:
            for rec in self.accepted_records:
                if rec.get("background_sha256") == candidate_sha256:
                    return UniquenessCheckResult(
                        is_unique=False,
                        rejection_reason=f"Exact SHA-256 duplicate of output sequence {rec.get('sequence_number', '?')}",
                        sha256_match=True,
                        min_phash_distance=0,
                        min_dhash_distance=0,
                        closest_sequence=rec.get("sequence_number", -1),
                    )

        # 2. Perceptual Hash (pHash), Difference Hash (dHash), and Color+Layout Similarity
        min_p_dist = 64
        min_d_dist = 64
        closest_seq = -1

        recent_cutoff_idx = max(0, len(self.accepted_records) - 3)
        for idx, rec in enumerate(self.accepted_records):
            is_very_recent = idx >= recent_cutoff_idx
            ref_phash = rec.get("perceptual_hash")
            ref_dhash = rec.get("difference_hash")
            ref_csig = rec.get("color_signature")
            p_dist = 64

            if ref_phash:
                p_dist = hamming_distance(candidate_phash, ref_phash)
                if p_dist < min_p_dist:
                    min_p_dist = p_dist
                    closest_seq = rec.get("sequence_number", -1)

                effective_phash_limit = max(self.phash_threshold, 14) if is_very_recent else self.phash_threshold
                if p_dist <= effective_phash_limit:
                    reason = (
                        f"Perceptual similarity too high (pHash distance {p_dist} <= threshold {effective_phash_limit}) "
                        f"with sequence {closest_seq}"
                    )
                    return UniquenessCheckResult(
                        is_unique=False,
                        rejection_reason=reason,
                        sha256_match=False,
                        min_phash_distance=p_dist,
                        min_dhash_distance=min_d_dist,
                        closest_sequence=closest_seq,
                    )

            if ref_dhash:
                d_dist = hamming_distance(candidate_dhash, ref_dhash)
                if d_dist < min_d_dist:
                    min_d_dist = d_dist

                if d_dist <= self.dhash_threshold:
                    reason = (
                        f"Gradient similarity too high (dHash distance {d_dist} <= threshold {self.dhash_threshold}) "
                        f"with sequence {rec.get('sequence_number', -1)}"
                    )
                    return UniquenessCheckResult(
                        is_unique=False,
                        rejection_reason=reason,
                        sha256_match=False,
                        min_phash_distance=min_p_dist,
                        min_dhash_distance=d_dist,
                        closest_sequence=rec.get("sequence_number", -1),
                    )

            if ref_csig is not None:
                color_sim = float(np.dot(candidate_csig, ref_csig))
                if (is_very_recent and color_sim >= 0.92) or (
                    ref_phash and p_dist <= self.phash_threshold + 6 and color_sim >= 0.96
                ):
                    reason = (
                        f"Combined color and layout similarity too high "
                        f"(pHash {p_dist}, color_sim {color_sim:.3f}) with sequence {rec.get('sequence_number', -1)}"
                    )
                    return UniquenessCheckResult(
                        is_unique=False,
                        rejection_reason=reason,
                        sha256_match=False,
                        min_phash_distance=min_p_dist,
                        min_dhash_distance=min_d_dist,
                        closest_sequence=rec.get("sequence_number", -1),
                    )

        return UniquenessCheckResult(
            is_unique=True,
            min_phash_distance=min_p_dist,
            min_dhash_distance=min_d_dist,
            closest_sequence=closest_seq,
        )

    def record_accepted(
        self,
        sequence_number: int,
        sha256: str,
        phash: str,
        dhash: str = "",
        prompt_hash: str = "",
        scene_fingerprint: str = "",
        candidate_bg: Optional[Image.Image] = None,
    ) -> None:
        """Record accepted background into the active pool."""
        csig = compute_color_hist_signature(candidate_bg) if candidate_bg is not None else None
        self.accepted_records.append({
            "sequence_number": sequence_number,
            "background_sha256": sha256,
            "perceptual_hash": phash,
            "difference_hash": dhash,
            "prompt_hash": prompt_hash,
            "scene_fingerprint": scene_fingerprint,
            "color_signature": csig,
        })

    def record_rejected(
        self,
        sequence_number: int,
        reason: str,
        sha256: str = "",
        phash: str = "",
    ) -> None:
        """Record rejected attempt for audit logs."""
        self.rejected_records.append({
            "sequence_number": sequence_number,
            "reason": reason,
            "background_sha256": sha256,
            "perceptual_hash": phash,
        })

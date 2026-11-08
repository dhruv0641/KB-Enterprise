"""Unit tests for background duplicate detection and perceptual hash comparison."""

import numpy as np
from PIL import Image
import pytest
from app.services.uniqueness.uniqueness_manager import (
    UniquenessManager,
    compute_phash_numpy,
    hamming_distance,
)

def test_phash_computation():
    img1 = Image.new("RGB", (100, 100), color=(255, 255, 255))
    h1 = compute_phash_numpy(img1)
    assert len(h1) == 16  # 64 bits = 16 hex chars

    img2 = Image.new("RGB", (100, 100), color=(0, 0, 0))
    h2 = compute_phash_numpy(img2)
    assert len(h2) == 16

def test_exact_sha256_duplicate_rejection():
    mgr = UniquenessManager(exact_check=True, phash_threshold=6)
    mgr.record_accepted(sequence_number=1, sha256="abc123hash", phash="0000000000000000")

    dummy_img = Image.new("RGB", (64, 64), color=(100, 100, 100))
    result = mgr.check_candidate(dummy_img, candidate_sha256="abc123hash")

    assert result.is_unique is False
    assert result.sha256_match is True
    assert "Exact SHA-256 duplicate" in result.rejection_reason

def test_distinct_images_accepted():
    mgr = UniquenessManager(exact_check=True, phash_threshold=6)

    # Distinct image 1: vertical stripes
    arr1 = np.zeros((64, 64, 3), dtype=np.uint8)
    arr1[:, ::4] = 255
    img1 = Image.fromarray(arr1)
    h1 = compute_phash_numpy(img1)
    mgr.record_accepted(sequence_number=1, sha256="hash1", phash=h1)

    # Distinct image 2: horizontal stripes
    arr2 = np.zeros((64, 64, 3), dtype=np.uint8)
    arr2[::4, :] = 255
    img2 = Image.fromarray(arr2)

    result = mgr.check_candidate(img2, candidate_sha256="hash2")
    assert result.is_unique is True


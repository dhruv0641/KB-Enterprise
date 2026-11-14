"""Test suite for V2 Multi-Candidate Background Generation and Ranking."""

import numpy as np
from PIL import Image
import pytest

from app.services.generation.studio_renderer import studio_renderer
from app.services.verification.quality_evaluator import BackgroundQualityEvaluator
from app.services.uniqueness.uniqueness_manager import UniquenessManager

def test_multi_candidate_ranking():
    """Verify that candidate ranking selects the highest-scoring candidate."""
    evaluator = BackgroundQualityEvaluator()

    # Generate 3 candidates with different seeds and materials
    candidates = []
    for seed, mat in [(101, "marble"), (102, "travertine"), (103, "concrete")]:
        img, _ = studio_renderer.render_scene(mat, "spa", "softbox", ["beige", "sand"], seed, 512, 512)
        assessment = evaluator.evaluate_candidate(img, 512, 512)
        candidates.append({
            "image": img,
            "seed": seed,
            "score": assessment.overall_score,
            "assessment": assessment,
        })

    # Sort descending by quality score
    ranked = sorted(candidates, key=lambda c: c["score"], reverse=True)

    assert ranked[0]["score"] >= ranked[1]["score"]
    assert ranked[1]["score"] >= ranked[2]["score"]
    # Best candidate is selected
    selected = ranked[0]
    assert selected["score"] >= 80.0
    assert selected["assessment"].passed is True

def test_duplicate_candidate_rejection():
    """Verify that a candidate identical to an accepted background is rejected."""
    uniq = UniquenessManager(exact_check=True, phash_threshold=6)
    img1, _ = studio_renderer.render_scene("marble", "spa", "softbox", ["ivory"], 42, 512, 512)
    sha1 = "dummy_sha_001"

    # Accept first background
    uniq.record_accepted(1, sha1, "0011223344556677")

    # Check identical candidate
    res = uniq.check_candidate(img1, candidate_sha256=sha1)
    assert res.is_unique is False
    assert res.sha256_match is True
    assert "Exact SHA-256 duplicate" in res.rejection_reason


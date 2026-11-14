"""Test suite for V2 AI Background Quality Evaluator."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
import pytest

from app.services.generation.studio_renderer import studio_renderer
from app.services.verification.quality_evaluator import BackgroundQualityEvaluator

@pytest.fixture
def evaluator():
    return BackgroundQualityEvaluator(min_quality_score=80.0, min_artifact_score=85.0, reject_gradients=True)

def test_evaluator_passes_photorealistic_studio_scene(evaluator):
    """Verify that an authentic photorealistic studio background passes the quality gate."""
    img, _ = studio_renderer.render_scene(
        surface_type="travertine",
        environment_type="botanical_spa",
        lighting_style="softbox",
        palette_colors=["warm travertine", "ivory", "pale sand"],
        seed=12345,
        width=512,
        height=512,
    )
    assessment = evaluator.evaluate_candidate(img, expected_width=512, expected_height=512)

    assert assessment.passed is True
    assert assessment.overall_score >= 80.0
    assert assessment.artifact_score >= 85.0
    assert assessment.is_gradient_only is False
    assert assessment.has_text_or_watermark is False
    assert len(assessment.rejection_reasons) == 0

def test_evaluator_rejects_flat_gradient(evaluator):
    """Verify that a plain mathematical 2-color gradient is strictly rejected."""
    w, h = 512, 512
    y_coords = np.linspace(0, 1, h)[:, np.newaxis]
    c1 = np.array([240, 240, 240], dtype=np.float32)
    c2 = np.array([160, 160, 160], dtype=np.float32)
    grad = np.zeros((h, w, 3), dtype=np.uint8)
    for i in range(3):
        grad[:, :, i] = (c1[i] * (1.0 - y_coords) + c2[i] * y_coords).astype(np.uint8)

    grad_im = Image.fromarray(grad)
    assessment = evaluator.evaluate_candidate(grad_im, expected_width=512, expected_height=512)

    assert assessment.passed is False
    assert assessment.is_gradient_only is True
    assert any("gradient" in r.lower() for r in assessment.rejection_reasons)

def test_evaluator_rejects_excessively_blurred_image(evaluator):
    """Verify that heavily blurred images lacking texture fail the sharpness gate."""
    w, h = 512, 512
    arr = np.random.RandomState(42).randint(100, 180, size=(h, w, 3), dtype=np.uint8)
    img = Image.fromarray(arr).filter(ImageFilter.GaussianBlur(radius=25))

    assessment = evaluator.evaluate_candidate(img, expected_width=512, expected_height=512)
    assert assessment.passed is False
    assert assessment.sharpness_score < 80.0

def test_evaluator_rejects_dimension_mismatch(evaluator):
    """Verify that invalid dimensions cause immediate rejection."""
    img = Image.new("RGB", (400, 400), color=(200, 200, 200))
    assessment = evaluator.evaluate_candidate(img, expected_width=512, expected_height=512)
    assert assessment.passed is False
    assert assessment.dimensions_valid is False
    assert any("dimension mismatch" in r.lower() for r in assessment.rejection_reasons)


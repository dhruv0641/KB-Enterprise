"""Unit tests for QualityGateEngine enforcing 5 independent hard gates."""

import numpy as np
from PIL import Image
from app.services.verification.quality_gate_engine import QualityGateEngine
from app.services.generation.studio_renderer import studio_renderer

def test_gate_engine_accepts_photorealistic_studio():
    engine = QualityGateEngine(min_overall_score=88.0, min_artifact_score=90.0)
    img, _ = studio_renderer.render_scene(
        surface_type="carrara marble",
        environment_type="botanical spa",
        lighting_style="softbox",
        palette_colors=["pale sand", "white"],
        seed=42,
        width=400,
        height=400,
    )

    report = engine.evaluate_candidate(img, expected_width=400, expected_height=400)
    assert report.passed, f"Failed with reasons: {report.all_rejection_reasons}"
    assert report.overall_score >= 88.0
    assert report.gate_a_technical.passed
    assert report.gate_b_photographic.passed
    assert report.gate_c_suitability.passed
    assert report.gate_d_uniqueness.passed

def test_gate_engine_rejects_flat_gradient():
    engine = QualityGateEngine()
    # Mathematical linear vertical gradient
    arr = np.linspace(50, 200, 200, dtype=np.uint8)[:, np.newaxis]
    gradient_arr = np.repeat(arr, 200, axis=1)
    gradient_rgb = np.stack([gradient_arr, gradient_arr, gradient_arr], axis=-1)
    grad_img = Image.fromarray(gradient_rgb)

    report = engine.evaluate_candidate(grad_img, expected_width=200, expected_height=200)
    assert not report.passed
    assert not report.gate_b_photographic.passed
    assert any("gradient" in r.lower() for r in report.all_rejection_reasons)

def test_gate_engine_rejects_dimension_mismatch():
    engine = QualityGateEngine()
    img = Image.new("RGB", (100, 100), color=(120, 120, 120))
    report = engine.evaluate_candidate(img, expected_width=200, expected_height=200)

    assert not report.passed
    assert not report.gate_a_technical.passed
    assert any("dimension" in r.lower() for r in report.all_rejection_reasons)

def test_gate_engine_rejects_duplicate():
    engine = QualityGateEngine()
    img, _ = studio_renderer.render_scene(
        surface_type="carrara marble",
        environment_type="botanical spa",
        lighting_style="softbox",
        palette_colors=["pale sand", "white"],
        seed=42,
        width=200,
        height=200,
    )
    from app.services.uniqueness.uniqueness_manager import compute_phash_numpy
    phash = compute_phash_numpy(img)

    # Pass the same phash as existing accepted hash
    report = engine.evaluate_candidate(
        img,
        expected_width=200,
        expected_height=200,
        candidate_phash=phash,
        existing_phashes=[phash],
    )

    assert not report.passed
    assert not report.gate_d_uniqueness.passed
    assert any("duplicate" in r.lower() for r in report.all_rejection_reasons)

def test_gate_engine_accepts_v4_photographic_scenes():
    from app.services.generation.photographic_synthesizer import photographic_synthesizer, SCENE_FAMILIES
    engine = QualityGateEngine(min_overall_score=88.0, min_artifact_score=90.0)

    for sf in SCENE_FAMILIES[:5]:
        img, _ = photographic_synthesizer.render_photographic_scene(
            scene_family=sf,
            surface_material="carrara marble",
            lighting_style="commercial softbox",
            seed=101,
            width=400,
            height=400,
        )
        report = engine.evaluate_candidate(img, expected_width=400, expected_height=400)
        assert report.passed, f"Scene family {sf} failed quality gate: {report.all_rejection_reasons}"
        assert report.overall_score >= 88.0



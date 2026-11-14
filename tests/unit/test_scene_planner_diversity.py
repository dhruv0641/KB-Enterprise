"""Test suite for V2 500-scene semantic diversity and collision-free fingerprints."""

import pytest
from app.services.gemini.prompt_planner import ScenePlanningEngine

def test_scene_planner_500_distinct_fingerprints():
    """Verify that a 500-output plan contains 500 completely unique structured fingerprints."""
    planner = ScenePlanningEngine(base_seed=42)
    plans = planner.plan_batch(
        project_id="test_batch_500",
        total_quantity=500,
        category="commercial_product",
        style_preset="automatic",
    )

    assert len(plans) == 500

    fingerprints = [p.fingerprint for p in plans]
    unique_fingerprints = set(fingerprints)

    # 100% collision-free guarantee
    assert len(unique_fingerprints) == 500, (
        f"Fingerprint collision detected! {len(unique_fingerprints)} unique out of 500."
    )

    # Verify scene IDs and sequence numbers
    for i, p in enumerate(plans, 1):
        assert p.sequence_number == i
        assert len(p.scene_id) > 0
        assert p.seed > 0
        assert len(p.palette) >= 3
        # Strict negative prompt contract
        assert "product" in p.negative_prompt
        assert "watermark" in p.negative_prompt
        assert "logo" in p.negative_prompt
        # Positive prompt contains empty stage requirement
        assert "empty" in p.positive_prompt.lower()

def test_scene_planner_custom_prompt():
    """Verify custom prompt injection into commercial stage specification."""
    planner = ScenePlanningEngine()
    concept = planner.generate_scene_concept(
        project_id="test_custom",
        sequence_number=1,
        custom_prompt="frosted glass shelf with morning sunlight",
    )
    assert "frosted glass shelf with morning sunlight" in concept.positive_prompt
    assert len(concept.fingerprint) > 0


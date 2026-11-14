"""Unit tests for QualityPolicy persistence and anti-silent-downgrade audit tracking."""

from pathlib import Path
from app.core.quality_policy import QualityPolicy

def test_quality_policy_defaults(tmp_path: Path):
    policy = QualityPolicy()
    assert policy.processing_mode == "maximum_quality"
    assert policy.candidate_count >= 4
    assert policy.min_overall_score >= 88.0
    assert "GateA_TechnicalIntegrity" in policy.mandatory_gates

    # Test persistence and reload
    save_path = policy.save_to_project(tmp_path)
    assert save_path.exists()

    loaded = QualityPolicy.load_from_project(tmp_path)
    assert loaded is not None
    assert loaded.candidate_count == policy.candidate_count
    assert loaded.min_overall_score == policy.min_overall_score

def test_quality_policy_records_audit_events():
    policy = QualityPolicy()
    assert len(policy.audit_events) == 0

    policy.record_change(
        field_name="min_overall_score",
        old_val=88.0,
        new_val=85.0,
        reason="Testing audit tracking",
    )

    assert len(policy.audit_events) == 1
    ev = policy.audit_events[0]
    assert ev["field"] == "min_overall_score"
    assert ev["old_value"] == 88.0
    assert ev["new_value"] == 85.0
    assert "Testing" in ev["reason"]


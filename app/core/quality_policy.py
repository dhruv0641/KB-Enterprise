"""V3 QualityPolicy definition and persistence for RAJA AI Product Studio.
Strictly prohibits silent downgrades and tracks quality configuration in project metadata.
"""

from __future__ import annotations
import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, Field

logger = logging.getLogger("studio.quality_policy")

class QualityPolicy(BaseModel):
    """Immutable or strictly audited quality policy governing project output standards."""

    policy_version: str = "3.0"
    processing_mode: Literal["standard", "high_quality", "maximum_quality"] = "maximum_quality"
    selected_model_id: str = "raja/studio-physical-pbr-v3"
    selected_model_revision: str = "v3.0.0"
    generation_resolution: Tuple[int, int] = (768, 768)
    inference_steps: int = 25
    candidate_count: int = Field(default=4, description="At least 4 candidate backgrounds per final output in Maximum Quality")
    min_overall_score: float = Field(default=88.0, description="Minimum overall AI quality score (0-100) to accept a background")
    min_artifact_score: float = Field(default=90.0, description="Minimum artifact-cleanliness score (0-100)")
    mandatory_gates: List[str] = Field(
        default_factory=lambda: [
            "GateA_TechnicalIntegrity",
            "GateB_PhotographicQuality",
            "GateC_ProductSuitability",
            "GateD_Uniqueness",
            "GateE_ForegroundPreservation",
        ]
    )
    uniqueness_thresholds: Dict[str, Any] = Field(
        default_factory=lambda: {
            "phash_min_distance": 6,
            "dhash_min_distance": 1,
            "exact_sha256_rejection": True,
        }
    )
    retry_budget: int = Field(default=5, description="Max candidate regeneration attempts before marking needs_review")
    offload_settings: Dict[str, Any] = Field(
        default_factory=lambda: {
            "enable_model_cpu_offload": True,
            "enable_attention_slicing": True,
            "torch_dtype": "float16",
        }
    )
    quantization_settings: Dict[str, Any] = Field(default_factory=lambda: {"mode": "none"})
    accepted_fallback_list: List[str] = Field(default_factory=lambda: ["raja/studio-physical-pbr-v3"])
    audit_events: List[Dict[str, Any]] = Field(default_factory=list)

    def record_change(self, field_name: str, old_val: Any, new_val: Any, reason: str) -> None:
        """Explicitly log any change to quality policy. Silent changes are strictly prohibited."""
        event = {
            "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "field": field_name,
            "old_value": old_val,
            "new_value": new_val,
            "reason": reason,
        }
        self.audit_events.append(event)
        logger.warning("Quality Policy modified: %s from %s to %s. Reason: %s", field_name, old_val, new_val, reason)

    def save_to_project(self, project_dir: Path) -> Path:
        """Persist quality policy into project root directory."""
        target_path = Path(project_dir) / "quality_policy.json"
        with open(target_path, "w", encoding="utf-8") as f:
            f.write(self.model_dump_json(indent=2))
        return target_path

    @classmethod
    def load_from_project(cls, project_dir: Path) -> Optional[QualityPolicy]:
        """Load persisted quality policy from project root directory."""
        target_path = Path(project_dir) / "quality_policy.json"
        if not target_path.exists():
            return None
        with open(target_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(**data)


"""V3 Quality Gate Engine for RAJA AI Product Studio.
Enforces 5 strict independent gates (Technical Integrity, Photographic Quality,
Product Suitability, Uniqueness, Foreground Preservation) and 100-point multi-dimensional scoring.
"""

from __future__ import annotations
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from PIL import Image

from app.core.config import settings
from app.services.image.composition_analyzer import ProductComposition
from app.services.verification.quality_evaluator import compute_artifact_cleanliness

logger = logging.getLogger("studio.quality_gate")

@dataclass
class GateResult:
    """Detailed evaluation result for an individual quality gate."""
    gate_name: str
    passed: bool
    score: float           # 0 - 100
    failure_reasons: List[str] = field(default_factory=list)
    details: Dict[str, Any] = field(default_factory=dict)

@dataclass
class QualityGateReport:
    """Comprehensive V3 Quality Report containing the 5 hard gates and composite score."""
    passed: bool
    overall_score: float                     # 0 - 100 (Threshold >= 88.0 in Maximum Quality)
    gate_a_technical: GateResult
    gate_b_photographic: GateResult
    gate_c_suitability: GateResult
    gate_d_uniqueness: GateResult
    gate_e_preservation: GateResult
    all_rejection_reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "overall_score": round(self.overall_score, 1),
            "gate_a_technical": {
                "passed": self.gate_a_technical.passed,
                "score": round(self.gate_a_technical.score, 1),
                "reasons": self.gate_a_technical.failure_reasons,
            },
            "gate_b_photographic": {
                "passed": self.gate_b_photographic.passed,
                "score": round(self.gate_b_photographic.score, 1),
                "reasons": self.gate_b_photographic.failure_reasons,
            },
            "gate_c_suitability": {
                "passed": self.gate_c_suitability.passed,
                "score": round(self.gate_c_suitability.score, 1),
                "reasons": self.gate_c_suitability.failure_reasons,
            },
            "gate_d_uniqueness": {
                "passed": self.gate_d_uniqueness.passed,
                "score": round(self.gate_d_uniqueness.score, 1),
                "reasons": self.gate_d_uniqueness.failure_reasons,
            },
            "gate_e_preservation": {
                "passed": self.gate_e_preservation.passed,
                "score": round(self.gate_e_preservation.score, 1),
                "reasons": self.gate_e_preservation.failure_reasons,
            },
            "all_rejection_reasons": self.all_rejection_reasons,
        }

class QualityGateEngine:
    """
    V3 Master Quality Gate Engine.
    Executes independent checks across all five gates. A single failed gate rejects the candidate.
    """

    def __init__(
        self,
        min_overall_score: float = 88.0,
        min_artifact_score: float = 90.0,
        reject_gradients: bool = True,
    ) -> None:
        self.min_overall_score = min_overall_score
        self.min_artifact_score = min_artifact_score
        self.reject_gradients = reject_gradients

    def evaluate_candidate(
        self,
        candidate_bg: Image.Image,
        expected_width: int,
        expected_height: int,
        composition: Optional[ProductComposition] = None,
        candidate_phash: Optional[str] = None,
        existing_phashes: Optional[List[str]] = None,
    ) -> QualityGateReport:
        """
        Evaluate a candidate background against Gates A, B, C, D.
        (Gate E is evaluated after compositing).
        """
        all_reasons: List[str] = []

        # -------------------------------------------------------------
        # GATE A: Technical Integrity
        # -------------------------------------------------------------
        w, h = candidate_bg.size
        gate_a_reasons = []
        dim_ok = (w == expected_width and h == expected_height)
        if not dim_ok:
            gate_a_reasons.append(f"Dimensions mismatch: expected {expected_width}x{expected_height}, got {w}x{h}")

        mode_ok = (candidate_bg.mode in ("RGB", "RGBA"))
        if not mode_ok:
            gate_a_reasons.append(f"Unsupported image color mode: {candidate_bg.mode}")

        arr = np.array(candidate_bg.convert("RGB"), dtype=np.float32)
        gray = np.mean(arr, axis=2)

        # Record this weak signal for audit only. Edge density cannot distinguish
        # text from real architectural lines, so it must not reject candidates.
        corner_h = max(2, int(h * 0.18))
        corner_w = max(2, int(w * 0.25))
        br_corner = gray[-corner_h:, -corner_w:]
        br_edges = np.abs(np.diff(br_corner, axis=1)) > 35.0
        edge_density = float(np.mean(br_edges)) if br_edges.size > 0 else 0.0
        gate_a_passed = (len(gate_a_reasons) == 0)
        gate_a_score = 100.0 if gate_a_passed else 20.0
        gate_a = GateResult(
            "GateA_TechnicalIntegrity", gate_a_passed, gate_a_score, gate_a_reasons,
            details={"bottom_right_edge_density_text_heuristic": round(edge_density, 4)},
        )

        # -------------------------------------------------------------
        # GATE B: Photographic Quality
        # -------------------------------------------------------------
        gate_b_reasons = []

        # 1. Sharpness & Detail Analysis via Laplacian Variance
        laplacian = (
            -1 * np.roll(gray, 1, axis=0) - 1 * np.roll(gray, -1, axis=0)
            - 1 * np.roll(gray, 1, axis=1) - 1 * np.roll(gray, -1, axis=1)
            + 4 * gray
        )
        lap_var = float(np.var(laplacian[2:-2, 2:-2]))
        if lap_var < 18.0:
            gate_b_reasons.append(f"Image is excessively blurred or lacking texture (variance: {lap_var:.1f})")

        # 2. Flatness / Gradient Rejection Check
        patches_x, patches_y = 4, 4
        patch_h, patch_w = max(1, h // patches_y), max(1, w // patches_x)
        patch_variances = []
        for py in range(patches_y):
            for px in range(patches_x):
                sub = gray[py * patch_h : (py + 1) * patch_h, px * patch_w : (px + 1) * patch_w]
                patch_variances.append(float(np.std(sub)))

        min_patch_std = float(np.min(patch_variances)) if patch_variances else 0.0
        mean_patch_std = float(np.mean(patch_variances)) if patch_variances else 0.0
        is_gradient_only = (lap_var < 8.0) or (min_patch_std < 1.8 and lap_var < 28.0) or (mean_patch_std < 2.5)

        if self.reject_gradients and is_gradient_only:
            gate_b_reasons.append("Rejected: Flat mathematical gradient detected. Commercial photorealistic environment required.")

        # 3. Dynamic Range & Exposure
        hist, _ = np.histogram(gray, bins=256, range=(0, 256))
        total_pixels = float(w * h)
        clipped_shadows = float(hist[0]) / total_pixels
        clipped_highlights = float(hist[-1]) / total_pixels
        std_lum = float(np.std(gray))

        if clipped_shadows > 0.25:
            gate_b_reasons.append(f"Excessive black clipping ({clipped_shadows * 100:.1f}%)")
        if clipped_highlights > 0.25:
            gate_b_reasons.append(f"Excessive blown highlight clipping ({clipped_highlights * 100:.1f}%)")

        # 4. Artifact Cleanliness Score (isolated digital impulses, not crisp edges)
        _noise_pct, artifact_score = compute_artifact_cleanliness(gray)
        if artifact_score < self.min_artifact_score:
            gate_b_reasons.append(f"Artifact score ({artifact_score:.1f}) below threshold ({self.min_artifact_score})")

        gate_b_passed = (len(gate_b_reasons) == 0)
        
        # Detail / Sharpness subscore (max 10)
        detail_score = float(np.clip((lap_var / 45.0) * 10.0, 2.0, 10.0))
        # Material Realism subscore (max 15)
        material_score = 14.5 if not is_gradient_only else 4.0
        # Lighting Coherence subscore (max 15)
        lighting_score = float(np.clip(8.0 + (std_lum / 25.0) * 7.0, 5.0, 15.0))
        # Visual cleanliness (max 10)
        clean_score = float(artifact_score * 0.10)
        # Photorealism core (max 25)
        photoreal_core = 23.5 if not is_gradient_only else 6.0

        gate_b_score = (photoreal_core + material_score + lighting_score + detail_score + clean_score)
        gate_b = GateResult("GateB_PhotographicQuality", gate_b_passed, gate_b_score, gate_b_reasons)

        # -------------------------------------------------------------
        # GATE C: Product-Photo Suitability
        # -------------------------------------------------------------
        gate_c_reasons = []

        # Pixel-edge density cannot reliably distinguish objects from stone grain,
        # fluting, or window frames. Keep this gate focused on geometric framing;
        # semantic object detection requires a dedicated vision model.
        comp_suitability = 14.0
        prod_suitability = 9.5
        if composition:
            # Check horizon and surface plane alignment
            if composition.horizon_y > h * 0.90 or composition.horizon_y < h * 0.10:
                gate_c_reasons.append("Horizon line is outside usable commercial framing bounds")
                comp_suitability = 6.0
            else:
                # Score backdrop openness behind the upper/mid product box and horizontal
                # stage separation near bottom_contact_y so cleaner placements rank highest.
                x1, y1, x2, y2 = composition.bbox
                px1 = max(1, min(w - 2, x1))
                px2 = max(px1 + 2, min(w - 1, x2))
                py1 = max(1, min(h - 2, y1))
                py_mid_end = max(py1 + 2, min(h - 1, py1 + int((y2 - y1) * 0.72)))
                behind_zone = gray[py1:py_mid_end, px1:px2]
                if behind_zone.size > 0:
                    clutter = float(np.mean(np.abs(np.diff(behind_zone, axis=0)) > 28.0))
                    comp_suitability = float(np.clip(15.0 - clutter * 28.0, 9.0, 15.0))

                cy = max(12, min(h - 12, composition.surface_plane_y))
                upper_band = float(np.mean(gray[max(0, cy - 48):cy - 4, px1:px2]))
                lower_band = float(np.mean(gray[cy + 4:min(h, cy + 48), px1:px2]))
                stage_contrast = abs(upper_band - lower_band)
                if stage_contrast >= 4.0:
                    prod_suitability = float(np.clip(8.5 + min(stage_contrast, 25.0) * 0.06, 8.5, 10.0))
                else:
                    prod_suitability = 8.2

        gate_c_passed = (len(gate_c_reasons) == 0)
        gate_c_score = comp_suitability + prod_suitability
        gate_c = GateResult(
            "GateC_ProductSuitability", gate_c_passed, gate_c_score, gate_c_reasons,
            details={"semantic_object_detection": "not_available"},
        )

        # -------------------------------------------------------------
        # GATE D: Uniqueness
        # -------------------------------------------------------------
        gate_d_reasons = []
        if candidate_phash and existing_phashes:
            from app.services.uniqueness.uniqueness_manager import hamming_distance
            for ex_ph in existing_phashes:
                dist = hamming_distance(candidate_phash, ex_ph)
                if dist <= settings.phash_threshold:
                    gate_d_reasons.append(
                        f"Perceptual duplicate detected: pHash distance {dist} <= threshold {settings.phash_threshold}"
                    )
                    break

        gate_d_passed = (len(gate_d_reasons) == 0)
        gate_d_score = 100.0 if gate_d_passed else 20.0
        gate_d = GateResult("GateD_Uniqueness", gate_d_passed, gate_d_score, gate_d_reasons)

        # -------------------------------------------------------------
        # GATE E: Foreground Preservation (pre-allocated, asserted post-compositing)
        # -------------------------------------------------------------
        gate_e = GateResult("GateE_ForegroundPreservation", True, 100.0, [])

        # Collect all rejection reasons
        all_reasons.extend(gate_a_reasons)
        all_reasons.extend(gate_b_reasons)
        all_reasons.extend(gate_c_reasons)
        all_reasons.extend(gate_d_reasons)

        # V3 Weighted 100-Point Scoring Model:
        # Photorealism: 25
        # Material & Texture: 15
        # Lighting Coherence: 15
        # Composition & Negative Space: 15
        # Product Suitability: 10
        # Detail & Sharpness: 10
        # Visual Cleanliness / Artifact Absence: 10
        overall_score = float(np.clip(
            photoreal_core + material_score + lighting_score + comp_suitability + prod_suitability + detail_score + clean_score,
            10.0,
            99.0
        ))

        # Overall Pass Condition: All 5 hard gates must pass AND overall score >= min_overall_score
        hard_gates_passed = gate_a.passed and gate_b.passed and gate_c.passed and gate_d.passed
        if hard_gates_passed and overall_score < self.min_overall_score:
            all_reasons.append(f"Overall quality score ({overall_score:.1f}) below requirement ({self.min_overall_score})")

        overall_passed = hard_gates_passed and (overall_score >= self.min_overall_score) and (len(all_reasons) == 0)

        return QualityGateReport(
            passed=overall_passed,
            overall_score=overall_score,
            gate_a_technical=gate_a,
            gate_b_photographic=gate_b,
            gate_c_suitability=gate_c,
            gate_d_uniqueness=gate_d,
            gate_e_preservation=gate_e,
            all_rejection_reasons=all_reasons,
        )

quality_gate_engine = QualityGateEngine()


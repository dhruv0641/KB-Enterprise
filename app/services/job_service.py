"""Quality-first batch job execution engine for RAJA AI Product Studio.
Orchestrates multi-candidate background generation, computer-vision image checks,
background-only uniqueness filtering, and strict 100% original product RGB preservation.
"""

from __future__ import annotations
import gc
import json
import logging
import os
import secrets
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from PIL import Image

from app.core.config import settings
from app.core.events import StudioEvent, event_bus
from app.core.exceptions import (
    CudaOOMError,
    DiskSpaceError,
    DuplicateExhaustionError,
    PreservationVerificationError,
    ProjectNotFoundError,
)
from app.core.paths import default_paths
from app.core.quality_policy import QualityPolicy
from app.services.compositing.compositor import Compositor
from app.services.gemini.prompt_planner import SceneConcept, ScenePlanningEngine
from app.services.generation.diffusion_generator import (
    BackgroundGenerator,
    LocalDiffusersGenerator,
)
from app.services.image.composition_analyzer import CompositionAnalyzer, composition_analyzer
from app.services.image_service import compute_file_sha256, save_image_atomically
from app.services.project_service import Project, project_service
from app.services.uniqueness.uniqueness_manager import (
    UniquenessManager,
    compute_dhash_numpy,
    compute_phash_numpy,
)
from app.services.verification.preservation_verifier import PreservationVerifier
from app.services.enhancement.super_resolution_engine import super_resolution_engine
from app.services.verification.quality_evaluator import (
    BackgroundQualityEvaluator,
    QualityAssessment,
    quality_evaluator,
)
from app.services.verification.quality_gate_engine import (
    QualityGateEngine,
    QualityGateReport,
    quality_gate_engine,
)
from app.storage.database import db

logger = logging.getLogger("studio.jobs")

def check_free_disk_space(path: Path, min_gb: float = 5.0) -> float:
    """Return free disk space in GB; raise DiskSpaceError if below min_gb."""
    usage = shutil.disk_usage(path)
    free_gb = usage.free / (1024**3)
    if free_gb < min_gb:
        raise DiskSpaceError(
            f"Insufficient disk space on {path.drive}: {free_gb:.2f} GB free, minimum required is {min_gb:.2f} GB."
        )
    return free_gb

class JobEngine:
    """
    Quality-first Job Engine.
    Orchestrates batch generation tasks with multi-candidate generation,
    automated image checks, background-only uniqueness, and checkpoint recovery.
    """

    def __init__(
        self,
        generator: Optional[BackgroundGenerator] = None,
        evaluator: Optional[BackgroundQualityEvaluator] = None,
        gate_engine: Optional[QualityGateEngine] = None,
    ) -> None:
        # Use the configured image model for real scene generation. The procedural
        # renderer is retained only as an explicitly injectable offline fallback;
        # it tends to look synthetic and should not silently define normal output.
        self.generator = generator or LocalDiffusersGenerator(
            model_id=settings.diffusion_model_id,
            low_vram=settings.low_vram_mode,
        )
        self.evaluator = evaluator or quality_evaluator
        self.gate_engine = gate_engine or quality_gate_engine
        self.compositor = Compositor(strict_mode=settings.strict_product_preservation)
        self.verifier = PreservationVerifier(strict_tolerance=0)
        self.planner = ScenePlanningEngine()
        self.uniqueness = UniquenessManager(
            exact_check=settings.exact_duplicate_rejection,
            phash_threshold=settings.phash_threshold,
            dhash_threshold=settings.dhash_threshold,
            max_retries=settings.max_duplicate_retries,
        )

        self._pause_requested = False
        self._cancel_requested = False
        self.active_job_id: Optional[str] = None

    def request_pause(self) -> None:
        self._pause_requested = True

    def request_cancel(self) -> None:
        self._cancel_requested = True

    def _emit_stage(self, project_id: str, job_id: str, message: str) -> None:
        event_bus.publish(
            StudioEvent(
                event_type="stage_update",
                project_id=project_id,
                job_id=job_id,
                message=message,
            )
        )

    def run_job(
        self,
        project_id: str,
        job_id: Optional[str] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """Execute a batch job in V2 Quality-First mode."""
        self._pause_requested = False
        self._cancel_requested = False
        job_id = job_id or str(uuid.uuid4())[:8]
        self.active_job_id = job_id

        project = project_service.get_project(project_id)
        if not project.source_image_path.exists() or not project.mask_path.exists():
            raise ProjectNotFoundError(f"Project assets missing for {project_id}")

        source_img = Image.open(project.source_image_path).convert("RGB")
        mask_img = Image.open(project.mask_path).convert("L")
        edge_foreground = None
        if project.foreground_rgba_path.exists():
            edge_foreground = Image.open(project.foreground_rgba_path).convert("RGBA")
        source_sha = compute_file_sha256(project.source_image_path)
        mask_sha = compute_file_sha256(project.mask_path)

        # V3 Geometric & Perspective Composition Analysis
        self._emit_stage(project_id, job_id, "Analyzing product framing & perspective...")
        composition = composition_analyzer.analyze(source_img, mask_img)
        comp_path = project.root_dir / "composition.json"
        with open(comp_path, "w", encoding="utf-8") as f:
            json.dump(composition.to_dict(), f, indent=2)

        # Resolve the actual runtime generation policy once so the audit record
        # matches the model and effort used for this job.
        if settings.quality_mode == "maximum_quality":
            candidates_k = max(3, settings.candidates_per_output)
        elif settings.quality_mode == "high_quality":
            candidates_k = min(2, max(2, settings.candidates_per_output))
        else:
            candidates_k = 1

        # Quality policy initialization & persistence
        policy = QualityPolicy.load_from_project(project.root_dir) or QualityPolicy(
            processing_mode=settings.quality_mode,
            candidate_count=candidates_k,
            min_overall_score=settings.min_quality_score,
            min_artifact_score=settings.min_artifact_score,
        )
        policy.processing_mode = settings.quality_mode
        policy.selected_model_id = settings.diffusion_model_id
        policy.selected_model_revision = "configured"
        policy.inference_steps = settings.diffusion_steps
        policy.candidate_count = candidates_k
        policy.min_overall_score = settings.min_quality_score
        policy.min_artifact_score = settings.min_artifact_score
        policy.uniqueness_thresholds = {
            "phash_min_distance": settings.phash_threshold,
            "dhash_min_distance": settings.dhash_threshold,
            "exact_sha256_rejection": settings.exact_duplicate_rejection,
        }
        policy.save_to_project(project.root_dir)

        existing_outputs = db.list_outputs_for_project(project_id)
        completed_seqs = {o["sequence_number"] for o in existing_outputs if o["status"] == "completed"}
        # A new project must not repeat scenes already produced for another source
        # photo. Include every completed project output in both uniqueness and planner history.
        existing_history = db.get_all_output_hashes()
        self.uniqueness.load_existing_records(existing_history)
        self.planner.load_used_history(existing_history)

        total_qty = project.data["requested_quantity"]
        last_seq = max(completed_seqs) if completed_seqs else 0

        now_utc = datetime.now(timezone.utc).isoformat()
        job_record = db.get_job(job_id)
        if not job_record:
            db.create_job({
                "id": job_id,
                "project_id": project_id,
                "created_at_utc": now_utc,
                "started_at_utc": now_utc,
                "finished_at_utc": None,
                "requested_quantity": total_qty,
                "completed_count": len(completed_seqs),
                "failed_count": 0,
                "duplicate_rejected_count": 0,
                "status": "running",
                "last_completed_sequence": last_seq,
                "resume_state_json": json.dumps({"resumed_from": last_seq, "mode": settings.quality_mode}),
            })
        else:
            db.update_job_status(job_id, "running")

        logger.info(
            "Starting V2 Quality-First batch job %s for project %s: target=%d, candidates_per_output=%d",
            job_id, project_id, total_qty, settings.candidates_per_output,
        )

        # Pre-plan all distinct scene concepts before generation begins.
        # Project settings are stored in SQLite as JSON under `settings_json`
        # (with `custom_settings` supported as a direct-dict fallback).
        raw_settings = project.data.get("settings_json")
        project_settings: Dict[str, Any] = {}
        if isinstance(raw_settings, dict):
            project_settings = raw_settings
        elif isinstance(raw_settings, str) and raw_settings.strip():
            try:
                parsed = json.loads(raw_settings)
                if isinstance(parsed, dict):
                    project_settings = parsed
            except json.JSONDecodeError:
                logger.warning("Invalid settings_json for project %s; using defaults.", project_id)
        if not project_settings and isinstance(project.data.get("custom_settings"), dict):
            project_settings = project.data["custom_settings"]

        style_preset = project_settings.get("style_preset", "automatic")
        custom_prompt = project_settings.get("custom_prompt", "")
        self._emit_stage(project_id, job_id, f"Planning {total_qty} distinct studio scene concepts...")
        scene_plan_pool = self.planner.plan_batch(
            project_id=project_id,
            total_quantity=total_qty,
            category=style_preset,
            style_preset=style_preset,
            custom_prompt=custom_prompt,
            product_label=project.data.get("name", ""),
            composition=composition,
        )

        completed_count = len(completed_seqs)
        failed_count = 0
        duplicate_rejected_count = 0
        quality_rejected_count = 0
        t_start = time.time()

        for seq in range(1, total_qty + 1):
            if seq in completed_seqs:
                continue

            if self._pause_requested:
                db.update_job_progress(
                    job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "paused"
                )
                db.update_project_progress(project_id, completed_count, "paused")
                event_bus.publish(StudioEvent("job_paused", project_id, job_id, message="Job paused by user."))
                return {"status": "paused", "completed": completed_count, "total": total_qty}

            if self._cancel_requested:
                db.update_job_progress(
                    job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "cancelled"
                )
                db.update_project_progress(project_id, completed_count, "cancelled")
                event_bus.publish(StudioEvent("job_cancelled", project_id, job_id, message="Job cancelled by user."))
                return {"status": "cancelled", "completed": completed_count, "total": total_qty}

            check_free_disk_space(project.root_dir, min_gb=settings.min_free_disk_gb)

            concept = scene_plan_pool[seq - 1] if (seq - 1) < len(scene_plan_pool) else None
            if not concept:
                concept = self.planner.generate_scene_concept(
                    project_id=project_id,
                    sequence_number=seq,
                    category=style_preset,
                    style_preset=style_preset,
                    custom_prompt=custom_prompt,
                    product_label=project.data.get("name", ""),
                    composition=composition,
                )

            # Multi-Candidate Generation and V3 Strict Quality Gate Evaluation
            best_candidate_img = None
            best_candidate_meta = None
            best_candidate_sha = ""
            best_candidate_gate_report = None
            viable_candidates = []
            candidate_audit_log = []

            attempt = 0
            retry_limit = max(settings.max_duplicate_retries, 8)
            active_concept = concept
            while attempt <= retry_limit and not viable_candidates:
                attempt += 1
                if attempt > 1:
                    # Generate a genuinely fresh randomized scene concept on retry
                    active_concept = self.planner.generate_scene_concept(
                        project_id=project_id,
                        sequence_number=seq,
                        category=style_preset,
                        style_preset=style_preset,
                        custom_prompt=custom_prompt,
                        product_label=project.data.get("name", ""),
                        composition=composition,
                    )

                if self.uniqueness.has_seen_scene_fingerprint(active_concept.fingerprint):
                    duplicate_rejected_count += 1
                    candidate_audit_log.append({
                        "attempt": attempt,
                        "scene_fingerprint": active_concept.fingerprint,
                        "passed_quality": False,
                        "is_unique": False,
                        "rejection_reasons": ["Scene blueprint already exists in global history"],
                    })
                    logger.info("Skipping previously used scene blueprint for sequence %d", seq)
                    continue

                for c_idx in range(1, candidates_k + 1):
                    # Use OS entropy for diffusion/synthesizer seeds in production so no
                    # candidate repeats across retries or projects.
                    if self.planner.base_seed is None:
                        candidate_seed = secrets.randbelow(2_147_483_647 - 100_000) + 100_000
                    else:
                        candidate_seed = active_concept.seed + (attempt - 1) * 10007 + c_idx * 31337

                    if hasattr(self.generator, "pipe") and getattr(self.generator, "pipe", None) is None:
                        self._emit_stage(
                            project_id,
                            job_id,
                            f"Loading AI diffusion model ({settings.diffusion_model_id}); first launch downloads ~4 GB...",
                        )
                    self._emit_stage(
                        project_id,
                        job_id,
                        f"Photo {seq}/{total_qty}: generating background candidate {c_idx}/{candidates_k}...",
                    )
                    bg_cand, meta = self.generator.generate_background(
                        prompt=active_concept.positive_prompt,
                        negative_prompt=active_concept.negative_prompt,
                        seed=candidate_seed,
                        width=source_img.width,
                        height=source_img.height,
                        num_inference_steps=settings.diffusion_steps,
                        guidance_scale=settings.guidance_scale,
                        concept=active_concept,
                        composition=composition,
                    )

                    # Compute candidate hashes
                    cand_sha = compute_file_sha256_bytes(bg_cand.tobytes())
                    cand_phash = compute_phash_numpy(bg_cand)

                    # The gate engine checks hard failures; this independent image
                    # assessment adds a candidate-to-candidate ranking signal.
                    # It is a CV heuristic, not a human or vision-language review.
                    image_assessment: QualityAssessment = self.evaluator.evaluate_candidate(
                        image=bg_cand,
                        expected_width=source_img.width,
                        expected_height=source_img.height,
                        candidate_index=c_idx,
                    )

                    # V3 Strict Independent Quality Gate Evaluation (Gates A, B, C, D)
                    gate_report: QualityGateReport = self.gate_engine.evaluate_candidate(
                        candidate_bg=bg_cand,
                        expected_width=source_img.width,
                        expected_height=source_img.height,
                        composition=composition,
                        candidate_phash=cand_phash,
                        existing_phashes=self.uniqueness.get_accepted_phashes(),
                    )

                    # Background-Only Uniqueness Evaluation (evaluated on empty background canvas)
                    uniq_result = self.uniqueness.check_candidate(
                        candidate_bg=bg_cand,
                        candidate_sha256=cand_sha,
                        prompt_hash=active_concept.prompt_hash,
                        scene_fingerprint=active_concept.fingerprint,
                    )

                    is_unique = uniq_result.is_unique and gate_report.gate_d_uniqueness.passed
                    is_passed = gate_report.passed and is_unique

                    candidate_info = {
                        "candidate_index": c_idx,
                        "attempt": attempt,
                        "seed": candidate_seed,
                        "sha256": cand_sha,
                        "quality_score": gate_report.overall_score,
                        "image_quality_estimate": image_assessment.overall_score,
                        "selection_score": round(
                            image_assessment.overall_score * 0.65 + gate_report.overall_score * 0.35, 1
                        ),
                        "photorealism_score": gate_report.gate_b_photographic.score,
                        "passed_quality": is_passed,
                        "is_unique": is_unique,
                        "gates": {
                            "gate_a_technical": gate_report.gate_a_technical.passed,
                            "gate_b_photographic": gate_report.gate_b_photographic.passed,
                            "gate_c_suitability": gate_report.gate_c_suitability.passed,
                            "gate_d_uniqueness": is_unique,
                        },
                        "rejection_reasons": gate_report.all_rejection_reasons + ([uniq_result.rejection_reason] if not uniq_result.is_unique else []),
                        "image_quality_checks": image_assessment.to_dict(),
                    }
                    candidate_audit_log.append(candidate_info)

                    if not is_passed:
                        if not is_unique:
                            duplicate_rejected_count += 1
                            rej_r = uniq_result.rejection_reason or "; ".join(gate_report.gate_d_uniqueness.failure_reasons)
                            self.uniqueness.record_rejected(
                                sequence_number=seq,
                                reason=rej_r,
                                sha256=cand_sha,
                            )
                            logger.warning("Candidate %d (seq %d) duplicate: %s", c_idx, seq, rej_r)
                        else:
                            quality_rejected_count += 1
                            logger.warning(
                                "Candidate %d (seq %d) failed quality: %s",
                                c_idx, seq, "; ".join(gate_report.all_rejection_reasons),
                            )
                    else:
                        # Candidate passed all independent gates!
                        viable_candidates.append({
                            "image": bg_cand,
                            "meta": meta,
                            "sha256": cand_sha,
                            "gate_report": gate_report,
                            "image_assessment": image_assessment,
                            # Prefer the measured image heuristics for ranking while
                            # retaining the hard-gate score as a secondary signal.
                            "score": (image_assessment.overall_score * 0.65)
                                + (gate_report.overall_score * 0.35),
                        })
                        if candidates_k >= 3 and len(viable_candidates) >= 2:
                            break

                if not viable_candidates:
                    logger.info(
                        "No candidate passed gates for seq %d on attempt %d; regenerating with evolved prompt...",
                        seq, attempt,
                    )

            if not viable_candidates:
                failed_count += 1
                logger.error("All candidates exhausted for sequence %d. Marked as needs_review.", seq)
                continue

            # Candidate Ranking: Select highest scoring candidate among all passing candidates
            viable_candidates.sort(key=lambda x: x["score"], reverse=True)
            best_candidate = viable_candidates[0]

            best_candidate_img = best_candidate["image"]
            best_candidate_meta = best_candidate["meta"]
            best_candidate_sha = best_candidate["sha256"]
            best_candidate_gate_report = best_candidate["gate_report"]
            self._emit_stage(
                project_id,
                job_id,
                f"Photo {seq}/{total_qty}: compositing & verifying 100% original product pixels...",
            )

            logger.info(
                "Sequence %d: Selected Candidate (selection estimate: %.1f/100, image check: %.1f) from %d candidates.",
                seq,
                best_candidate["score"],
                best_candidate_gate_report.gate_b_photographic.score,
                len(candidate_audit_log),
            )

            # Stage G: Product-preserving compositing with grounded base contact shadow
            composite_img = self.compositor.composite(
                foreground=source_img,
                mask=mask_img,
                background=best_candidate_img,
                apply_shadow=True,
                edge_foreground=edge_foreground,
                lighting_hint=active_concept.lighting if active_concept else "",
            )

            # Stage H: Strict Preservation Verification (100.0% Exact Match on mask == 255)
            verif_result = self.verifier.verify(source_img, mask_img, composite_img)
            if not verif_result.passed:
                failed_count += 1
                logger.error("Preservation verification FAILED for sequence %d: %s", seq, verif_result.error_message)
                continue

            # Assert Gate E in gate report
            best_candidate_gate_report.gate_e_preservation.passed = True
            best_candidate_gate_report.gate_e_preservation.score = 100.0

            # Stage I: Save master output PNG and portable JSON sidecar
            seq_str = f"{seq:06d}"
            out_filename = f"product_{seq_str}.png"
            sidecar_filename = f"product_{seq_str}.json"
            out_path = project.outputs_dir / out_filename
            sidecar_path = project.outputs_dir / sidecar_filename

            out_sha256 = save_image_atomically(composite_img, out_path, format="PNG")

            bg_path_str = ""
            if settings.retain_raw_backgrounds:
                bg_filename = f"bg_{seq_str}.png"
                bg_path = project.backgrounds_dir / bg_filename
                save_image_atomically(best_candidate_img, bg_path, format="PNG")
                bg_path_str = str(bg_path.resolve())

            # Compute pHash & dHash on background
            bg_phash = compute_phash_numpy(best_candidate_img)
            bg_dhash = compute_dhash_numpy(best_candidate_img)

            # Rich V3 Sidecar Traceability
            sidecar_data = {
                "project_id": project_id,
                "sequence_number": seq,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "quality_mode": settings.quality_mode,
                "quality_policy": policy.model_dump(),
                "product_composition": composition.to_dict(),
                "source_image": {
                    "filename": project.source_image_path.name,
                    "sha256": source_sha,
                    "dimensions": [source_img.width, source_img.height],
                },
                "mask": {
                    "filename": project.mask_path.name,
                    "sha256": mask_sha,
                },
                "scene_plan": active_concept.to_dict() if active_concept else {},
                "quality_gate_evaluation": best_candidate_gate_report.to_dict(),
                "image_quality_checks": best_candidate["image_assessment"].to_dict(),
                "candidate_selection": {
                    "total_candidates_generated": len(candidate_audit_log),
                    "viable_candidates_passed": len(viable_candidates),
                    "selected_overall_score": round(best_candidate["score"], 1),
                    "all_candidates": candidate_audit_log,
                },
                "background_generation": best_candidate_meta,
                "background_fingerprints": {
                    "sha256": best_candidate_sha,
                    "perceptual_hash": bg_phash,
                    "difference_hash": bg_dhash,
                },
                "verification": verif_result.to_dict(),
                "output": {
                    "filename": out_filename,
                    "sha256": out_sha256,
                    "format": "PNG",
                },
                "status": "completed",
            }

            # Stage J (V5): Optional 2K / 4K Super-Resolution Enhancement
            if getattr(settings, "enable_enhancement", False):
                target_w, target_h = super_resolution_engine.calculate_target_dimensions(
                    width=source_img.width,
                    height=source_img.height,
                    target=settings.enhancement_target,
                    custom_dimension=settings.custom_enhancement_dimension,
                )
                if getattr(settings, "full_image_ai_enhancement", False):
                    # Path B: Full-image AI enhancement
                    enhanced_comp, enh_meta = super_resolution_engine.enhance_path_b_full_ai(
                        composite_image=composite_img,
                        target_w=target_w,
                        target_h=target_h,
                        strength=settings.enhancement_strength,
                    )
                    enhanced_out_path = project.outputs_dir / f"product_{seq_str}_enhanced_{settings.enhancement_target}.png"
                    save_image_atomically(enhanced_comp, enhanced_out_path, format="PNG")
                else:
                    # Path A: Strict Background-Only enhancement
                    enhanced_comp, enhanced_bg, enh_meta = super_resolution_engine.enhance_path_a_strict(
                        composite_image=composite_img,
                        background_image=best_candidate_img,
                        mask_image=mask_img,
                        source_image=source_img,
                        target_w=target_w,
                        target_h=target_h,
                        strength=settings.enhancement_strength,
                    )
                    enhanced_out_path = project.outputs_dir / f"product_{seq_str}_enhanced_{settings.enhancement_target}.png"
                    save_image_atomically(enhanced_comp, enhanced_out_path, format="PNG")
                    if settings.retain_raw_backgrounds:
                        enhanced_bg_path = project.backgrounds_dir / f"bg_{seq_str}_enhanced_{settings.enhancement_target}.png"
                        save_image_atomically(enhanced_bg, enhanced_bg_path, format="PNG")

                sidecar_data["enhancement"] = enh_meta
                sidecar_data["enhanced_output"] = {
                    "filename": enhanced_out_path.name,
                    "dimensions": [target_w, target_h],
                    "format": "PNG",
                }

            with open(sidecar_path, "w", encoding="utf-8") as f:
                json.dump(sidecar_data, f, indent=2)

            # SQLite persistence
            output_id = str(uuid.uuid4())[:8]
            db.create_output({
                "id": output_id,
                "project_id": project_id,
                "sequence_number": seq,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "output_path": str(out_path.resolve()),
                "output_sha256": out_sha256,
                "background_path": bg_path_str,
                "background_sha256": best_candidate_sha,
                "perceptual_hash": bg_phash,
                "difference_hash": bg_dhash,
                "scene_fingerprint": active_concept.fingerprint if active_concept else "",
                "prompt_hash": active_concept.prompt_hash if active_concept else "",
                "seed": active_concept.seed if active_concept else 0,
                "verification_status": "passed",
                "duplicate_status": "accepted",
                "processing_seconds": best_candidate_meta.get("render_seconds", best_candidate_meta.get("generation_seconds", 0.0)),
                "status": "completed",
                "error_message": "",
            })

            # Record into uniqueness manager
            self.uniqueness.record_accepted(
                seq,
                best_candidate_sha,
                bg_phash,
                dhash=bg_dhash,
                prompt_hash=active_concept.prompt_hash if active_concept else "",
                scene_fingerprint=active_concept.fingerprint if active_concept else "",
                candidate_bg=best_candidate_img,
            )

            completed_count += 1
            last_seq = seq
            db.update_project_progress(project_id, completed_count, "in_progress")
            db.update_job_progress(
                job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "running"
            )

            pct = int((completed_count / total_qty) * 100)
            elapsed = time.time() - t_start
            items_left = total_qty - completed_count
            rate = completed_count / elapsed if elapsed > 0 else 0
            eta_sec = int(items_left / rate) if rate > 0 else 0

            info = {
                "project_id": project_id,
                "job_id": job_id,
                "sequence": seq,
                "completed": completed_count,
                "total": total_qty,
                "percentage": pct,
                "eta_seconds": eta_sec,
                "quality_score": best_candidate_gate_report.overall_score,
                "photorealism_score": best_candidate_gate_report.gate_b_photographic.score,
                "output_path": str(out_path),
            }
            if progress_callback:
                progress_callback(info)

            event_bus.publish(
                StudioEvent(
                    event_type="output_completed",
                    project_id=project_id,
                    job_id=job_id,
                    output_id=output_id,
                    message=f"Sequence {seq}/{total_qty}: Quality {best_candidate_gate_report.overall_score:.1f}/100, 100% RGB preserved",
                    details=info,
                )
            )

        if completed_count >= total_qty:
            final_status = "completed"
        elif completed_count == 0 and failed_count > 0:
            final_status = "failed"
        else:
            final_status = "partially_completed"
        db.update_job_status(job_id, final_status)
        db.update_project_progress(project_id, completed_count, final_status)

        result_payload = {
            "status": final_status,
            "completed": completed_count,
            "total": total_qty,
            "failed": failed_count,
            "duplicate_rejected": duplicate_rejected_count,
            "quality_rejected": quality_rejected_count,
        }
        if final_status == "failed":
            result_payload["error"] = "No generated studio background passed quality and uniqueness checks."
        return result_payload

def compute_file_sha256_bytes(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()

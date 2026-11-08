"""Batch job execution engine: state machine, pause/resume, checkpointing, and verification loop."""

from __future__ import annotations
import gc
import json
import logging
import os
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
from app.services.compositing.compositor import Compositor
from app.services.gemini.prompt_planner import ScenePlanner
from app.services.generation.diffusion_generator import (
    BackgroundGenerator,
    LocalDiffusersGenerator,
    ProceduralBackgroundGenerator,
)
from app.services.image_service import compute_file_sha256, save_image_atomically
from app.services.project_service import Project, project_service
from app.services.uniqueness.uniqueness_manager import UniquenessManager
from app.services.verification.preservation_verifier import PreservationVerifier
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
    """Orchestrates batch generation tasks with checkpoint recovery and pause/resume."""

    def __init__(self, generator: Optional[BackgroundGenerator] = None) -> None:
        self.generator = generator or ProceduralBackgroundGenerator()
        self.compositor = Compositor(strict_mode=settings.strict_product_preservation)
        self.verifier = PreservationVerifier(strict_tolerance=0)
        self.planner = ScenePlanner()
        self.uniqueness = UniquenessManager(
            exact_check=settings.exact_duplicate_rejection,
            phash_threshold=settings.phash_threshold,
            max_retries=settings.max_duplicate_retries,
        )

        self._pause_requested = False
        self._cancel_requested = False
        self.active_job_id: Optional[str] = None

    def request_pause(self) -> None:
        self._pause_requested = True
        logger.info("Pause requested for job %s", self.active_job_id)

    def request_cancel(self) -> None:
        self._cancel_requested = True
        logger.info("Cancel requested for job %s", self.active_job_id)

    def run_job(
        self,
        project_id: str,
        job_id: Optional[str] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """
        Execute or resume a batch job for the given project.
        Survives restarts and skips already completed sequences.
        """
        self._pause_requested = False
        self._cancel_requested = False

        project = project_service.get_project(project_id)
        job_id = job_id or str(uuid.uuid4())[:8]
        self.active_job_id = job_id

        # Verify free disk space before beginning
        check_free_disk_space(project.root_dir, min_gb=settings.min_free_disk_gb)

        # Ingest source image and confirmed mask
        source_img = Image.open(project.source_image_path).convert("RGB")
        mask_img = Image.open(project.mask_path).convert("L")
        source_sha = compute_file_sha256(project.source_image_path)
        mask_sha = compute_file_sha256(project.mask_path)

        # Check existing database records for checkpoint recovery
        existing_outputs = db.list_outputs_for_project(project_id)
        completed_seqs = {o["sequence_number"] for o in existing_outputs if o["status"] == "completed"}
        self.uniqueness.load_existing_records(db.get_output_hashes(project_id))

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
                "resume_state_json": json.dumps({"resumed_from": last_seq}),
            })
        else:
            db.update_job_status(job_id, "running")

        logger.info(
            "Starting batch job %s for project %s: target=%d, already_completed=%d",
            job_id, project_id, total_qty, len(completed_seqs),
        )

        completed_count = len(completed_seqs)
        failed_count = 0
        duplicate_rejected_count = 0
        t_start = time.time()

        for seq in range(1, total_qty + 1):
            # Checkpoint: skip already completed sequences
            if seq in completed_seqs:
                continue

            # Check pause / cancel requests
            if self._pause_requested:
                db.update_job_progress(
                    job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "paused"
                )
                event_bus.publish(StudioEvent("job_paused", project_id, job_id, message="Job paused by user."))
                return {"status": "paused", "completed": completed_count, "total": total_qty}

            if self._cancel_requested:
                db.update_job_progress(
                    job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "cancelled"
                )
                event_bus.publish(StudioEvent("job_cancelled", project_id, job_id, message="Job cancelled by user."))
                return {"status": "cancelled", "completed": completed_count, "total": total_qty}

            # Pre-flight disk space check per iteration
            check_free_disk_space(project.root_dir, min_gb=settings.min_free_disk_gb)

            # Generate unique background with retry budget
            unique_bg = None
            bg_meta = None
            attempt = 0
            candidate_sha = ""
            concept = None

            while attempt <= settings.max_duplicate_retries:
                attempt += 1
                concept = self.planner.generate_local_plan(
                    project_id=project_id,
                    sequence_number=seq + (attempt - 1) * 1000,
                    style_preset="automatic",
                )

                # Stage E: Generate background only
                bg_candidate, meta = self.generator.generate_background(
                    prompt=concept.positive_prompt,
                    negative_prompt=concept.negative_prompt,
                    seed=concept.seed,
                    width=source_img.width,
                    height=source_img.height,
                    num_inference_steps=settings.diffusion_steps,
                    guidance_scale=settings.guidance_scale,
                )

                # Stage F: Background quality and uniqueness check
                candidate_bytes = bg_candidate.tobytes()
                candidate_sha = compute_file_sha256_bytes(candidate_bytes)
                check_result = self.uniqueness.check_candidate(
                    candidate_bg=bg_candidate,
                    candidate_sha256=candidate_sha,
                    prompt_hash=concept.prompt_hash,
                )

                if check_result.is_unique:
                    unique_bg = bg_candidate
                    bg_meta = meta
                    break
                else:
                    duplicate_rejected_count += 1
                    self.uniqueness.record_rejected(
                        sequence_number=seq,
                        reason=check_result.rejection_reason,
                        sha256=candidate_sha,
                    )
                    logger.warning("Duplicate rejected for seq %d: %s", seq, check_result.rejection_reason)

            if unique_bg is None:
                # Retries exhausted
                failed_count += 1
                logger.error("Exhausted uniqueness retries for sequence %d", seq)
                continue

            # Stage G: Product-preserving compositing
            # Strict mode: untouched foreground RGB copied directly onto background
            composite_img = self.compositor.composite(
                foreground=source_img,
                mask=mask_img,
                background=unique_bg,
                apply_shadow=False,
            )

            # Stage H: Preservation verification
            # Asserts 100% exact equality on opaque foreground pixels
            verif_result = self.verifier.verify(source_img, mask_img, composite_img)
            if not verif_result.passed:
                failed_count += 1
                logger.error("Preservation verification FAILED for sequence %d: %s", seq, verif_result.error_message)
                continue

            # Stage I: Save and commit output atomically
            seq_str = f"{seq:06d}"
            out_filename = f"product_{seq_str}.png"
            sidecar_filename = f"product_{seq_str}.json"
            out_path = project.outputs_dir / out_filename
            sidecar_path = project.outputs_dir / sidecar_filename

            # Save lossless PNG master
            out_sha256 = save_image_atomically(composite_img, out_path, format="PNG")

            # Save raw background if enabled
            bg_path_str = ""
            if settings.retain_raw_backgrounds:
                bg_filename = f"bg_{seq_str}.png"
                bg_path = project.backgrounds_dir / bg_filename
                save_image_atomically(unique_bg, bg_path, format="PNG")
                bg_path_str = str(bg_path.resolve())

            # Construct JSON sidecar metadata
            sidecar_data = {
                "project_id": project_id,
                "sequence_number": seq,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "source_image": {
                    "filename": project.source_image_path.name,
                    "sha256": source_sha,
                    "dimensions": [source_img.width, source_img.height],
                },
                "mask": {
                    "filename": project.mask_path.name,
                    "sha256": mask_sha,
                },
                "scene_plan": concept.to_dict() if concept else {},
                "background_generation": bg_meta,
                "verification": verif_result.to_dict(),
                "output": {
                    "filename": out_filename,
                    "sha256": out_sha256,
                    "format": "PNG",
                },
                "status": "completed",
            }
            with open(sidecar_path, "w", encoding="utf-8") as f:
                json.dump(sidecar_data, f, indent=2)

            # Record in SQLite outputs table
            output_id = str(uuid.uuid4())[:8]
            db.create_output({
                "id": output_id,
                "project_id": project_id,
                "sequence_number": seq,
                "created_at_utc": datetime.now(timezone.utc).isoformat(),
                "output_path": str(out_path.resolve()),
                "output_sha256": out_sha256,
                "background_path": bg_path_str,
                "background_sha256": candidate_sha,
                "perceptual_hash": bg_meta.get("phash", ""),
                "prompt_hash": concept.prompt_hash if concept else "",
                "seed": concept.seed if concept else 0,
                "verification_status": "passed",
                "duplicate_status": "accepted",
                "processing_seconds": bg_meta.get("generation_seconds", 0.0),
                "status": "completed",
                "error_message": "",
            })

            # Record in uniqueness pool
            self.uniqueness.record_accepted(seq, candidate_sha, bg_meta.get("phash", ""))

            completed_count += 1
            last_seq = seq
            db.update_project_progress(project_id, completed_count, "in_progress")
            db.update_job_progress(
                job_id, completed_count, failed_count, duplicate_rejected_count, last_seq, "running"
            )

            # Progress event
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
                    message=f"Completed sequence {seq}/{total_qty}",
                    details=info,
                )
            )

        # Finalize job status
        final_status = "completed" if completed_count >= total_qty else "partially_completed"
        db.update_job_status(job_id, final_status)
        db.update_project_progress(project_id, completed_count, final_status)

        return {
            "status": final_status,
            "completed": completed_count,
            "total": total_qty,
            "failed": failed_count,
            "duplicate_rejected": duplicate_rejected_count,
        }

def compute_file_sha256_bytes(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


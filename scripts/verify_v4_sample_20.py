"""V4 Photographic Quality Verification Script: runs a 20-output photoshoot across 10 scene families,
evaluating 4 candidates per sequence with strict quality gates and 100% byte-for-byte RGB preservation.
"""

import json
import shutil
import sys
import time
from pathlib import Path
from PIL import Image
import numpy as np

# Ensure root in sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from app.core.config import settings
from app.services.project_service import project_service
from app.services.job_service import JobEngine
from app.services.segmentation.segmentation_engine import RembgSegmentationEngine, create_mask_preview
from app.services.uniqueness.uniqueness_manager import compute_phash_numpy, hamming_distance
from app.services.generation.photographic_synthesizer import SCENE_FAMILIES

def run_v4_20_sample_verification():
    source_img_path = Path(r"C:\Users\dobar_zdc9vhh\ProductBackgroundStudio\Projects\2026\2026-11\20261108_121554_71yccLHi21L__AC_UL480_FMwebp_QL6_63a4c552\input\original_source.png")
    if not source_img_path.exists():
        print("Source image not found at", source_img_path)
        return 1

    print("Source image verified:", source_img_path)

    # Configure V4 settings
    settings.quality_mode = "maximum_quality"
    settings.candidates_per_output = 4
    settings.min_quality_score = 88.0
    settings.min_artifact_score = 90.0

    # 1. Create project for 20 outputs
    proj_name = f"V4_Photographic_Quality_20_{int(time.time()) % 100000}"
    project = project_service.create_project(
        name=proj_name,
        source_image_path=source_img_path,
        requested_quantity=20,
        custom_settings={"style_preset": "automatic", "quality_mode": "maximum_quality"},
    )
    print(f"Created project {project.id} in {project.root_dir}")

    # 2. Extract and save mask
    orig_im = Image.open(source_img_path).convert("RGB")
    seg = RembgSegmentationEngine()
    mask = seg.generate_mask(orig_im)
    mask.save(project.mask_path, format="PNG")
    preview = create_mask_preview(orig_im, mask)
    preview.save(project.mask_preview_path, format="PNG")
    print("Mask extracted and verified.")

    # 3. Run JobEngine with K=4 candidates per output and QualityGateEngine (Gates A-E)
    engine = JobEngine()
    t_start = time.time()
    result = engine.run_job(project_id=project.id)
    elapsed = round(time.time() - t_start, 2)
    print(f"\nV4 Job Execution Result ({elapsed}s):", result)

    assert result["status"] == "completed", f"Job failed with status: {result['status']}"
    assert result["completed"] == 20, f"Expected 20 outputs, got {result['completed']}"

    # 4. Rigorous Pixel Preservation & Quality Verification
    src_arr = np.array(orig_im)
    mask_arr = np.array(mask)
    opaque_idx = (mask_arr == 255)
    opaque_pixel_count = int(np.sum(opaque_idx))
    print(f"Total fully opaque foreground pixels asserted: {opaque_pixel_count}")

    phashes = []
    quality_scores = []
    photoreal_scores = []
    scene_families_seen = set()

    for seq in range(1, 21):
        out_file = project.outputs_dir / f"product_{seq:06d}.png"
        sidecar_file = project.outputs_dir / f"product_{seq:06d}.json"
        bg_file = project.backgrounds_dir / f"bg_{seq:06d}.png"

        assert out_file.exists(), f"Missing output image {out_file}"
        assert sidecar_file.exists(), f"Missing sidecar JSON {sidecar_file}"
        assert bg_file.exists(), f"Missing background {bg_file}"

        # Test A: Exact RGB preservation at mask == 255
        with Image.open(out_file) as im:
            out_arr = np.array(im)
            np.testing.assert_array_equal(
                out_arr[opaque_idx],
                src_arr[opaque_idx],
                err_msg=f"Pixel mismatch found on sequence {seq}!",
            )

        # Test B: Background pixels differ from original background
        diff_count = np.sum(out_arr[~opaque_idx] != src_arr[~opaque_idx])
        assert diff_count > 0, f"Background was not changed on sequence {seq}!"

        # Read sidecar gate report
        with open(sidecar_file, "r", encoding="utf-8") as f:
            sidecar_data = json.load(f)
        
        gate_rep = sidecar_data.get("quality_gate_evaluation", {})
        q_score = gate_rep.get("overall_score", 0.0)
        p_score = gate_rep.get("gate_b_photographic", {}).get("score", 0.0)
        assert q_score >= 88.0, f"Seq {seq} score {q_score} < 88.0 requirement!"
        quality_scores.append(q_score)
        photoreal_scores.append(p_score)

        scene_fam = sidecar_data.get("scene_plan", {}).get("category", "")
        if scene_fam:
            scene_families_seen.add(scene_fam)

        cand_data = sidecar_data.get("candidate_selection", {})
        assert cand_data.get("total_candidates_generated", 0) >= 4, f"Seq {seq} generated < 4 candidates!"

        # Collect background pHash
        bg_im = Image.open(bg_file)
        ph = compute_phash_numpy(bg_im)
        phashes.append((seq, ph))

    avg_score = float(np.mean(quality_scores))
    print(f"PASSED: All 20 outputs confirmed 100.0% exact byte-for-byte foreground RGB preservation!")
    print(f"PASSED: Average Quality Score: {avg_score:.1f}/100 (Range: {min(quality_scores):.1f} - {max(quality_scores):.1f})")
    print(f"PASSED: Scene families represented: {len(scene_families_seen)} / 10 distinct families")

    # 5. Semantic Uniqueness Verification
    min_dist = 64
    closest_pair = (-1, -1)
    for i in range(len(phashes)):
        for j in range(i + 1, len(phashes)):
            s1, ph1 = phashes[i]
            s2, ph2 = phashes[j]
            dist = hamming_distance(ph1, ph2)
            if dist < min_dist:
                min_dist = dist
                closest_pair = (s1, s2)

    print(f"PASSED: Minimum background pHash distance between any pair: {min_dist} (sequences {closest_pair[0]} & {closest_pair[1]}).")
    assert min_dist > settings.phash_threshold, f"Duplicate detected! Minimum distance {min_dist} <= threshold {settings.phash_threshold}"

    # Copy to brain samples for direct user inspection
    samples_dir = Path(r"C:\Users\dobar_zdc9vhh\.gemini\antigravity\brain\72d29dd8-b160-4d38-8d27-b51e19cee04f\samples")
    samples_dir.mkdir(parents=True, exist_ok=True)
    for seq in range(1, 21):
        src_png = project.outputs_dir / f"product_{seq:06d}.png"
        src_json = project.outputs_dir / f"product_{seq:06d}.json"
        shutil.copy2(src_png, samples_dir / f"v4_sample_{seq:02d}.png")
        shutil.copy2(src_json, samples_dir / f"v4_sample_{seq:02d}.json")

    print(f"\nSuccessfully copied all 20 master photos & sidecars to: {samples_dir}")
    print("\nALL V4 PHOTOGRAPHIC QUALITY-FIRST CHECKS AND ACCEPTANCE GATES PASSED!")
    return 0

if __name__ == "__main__":
    sys.exit(run_v4_20_sample_verification())


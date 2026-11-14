"""V3 Maximum Quality Verification script: runs a real 10-output photoshoot in Maximum Quality mode
with 4 candidates per sequence, 5 strict quality gates, composition analysis, and 100% RGB preservation.
"""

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
from app.core.quality_policy import QualityPolicy
from app.services.project_service import project_service
from app.services.job_service import JobEngine
from app.services.segmentation.segmentation_engine import RembgSegmentationEngine, create_mask_preview
from app.services.uniqueness.uniqueness_manager import compute_phash_numpy, hamming_distance

def run_v3_verification():
    source_img_path = Path(r"C:\Users\dobar_zdc9vhh\ProductBackgroundStudio\Projects\2026\2026-11\20261108_121554_71yccLHi21L__AC_UL480_FMwebp_QL6_63a4c552\input\original_source.png")
    if not source_img_path.exists():
        print("Source image not found at", source_img_path)
        return 1

    print("Source image verified:", source_img_path)

    # Configure V3 settings
    settings.quality_mode = "maximum_quality"
    settings.candidates_per_output = 4
    settings.min_quality_score = 88.0
    settings.min_artifact_score = 90.0

    # 1. Create project
    proj_name = f"V3_Maximum_Quality_Verification_10_{int(time.time()) % 100000}"
    project = project_service.create_project(
        name=proj_name,
        source_image_path=source_img_path,
        requested_quantity=10,
        custom_settings={"style_preset": "commercial_luxury", "quality_mode": "maximum_quality"},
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
    result = engine.run_job(project_id=project.id)
    print("\nV3 Job Execution Result:", result)

    assert result["status"] == "completed", f"Job failed with status: {result['status']}"
    assert result["completed"] == 10, f"Expected 10 outputs, got {result['completed']}"

    # 4. Rigorous Pixel Preservation & Quality Verification
    src_arr = np.array(orig_im)
    mask_arr = np.array(mask)
    opaque_idx = (mask_arr == 255)
    opaque_pixel_count = int(np.sum(opaque_idx))
    print(f"Total fully opaque foreground pixels asserted: {opaque_pixel_count}")

    phashes = []
    quality_scores = []

    for seq in range(1, 11):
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
        import json
        with open(sidecar_file, "r", encoding="utf-8") as f:
            sidecar_data = json.load(f)
        
        gate_rep = sidecar_data.get("quality_gate_evaluation", {})
        q_score = gate_rep.get("overall_score", 0.0)
        assert q_score >= 88.0, f"Seq {seq} score {q_score} < 88.0 requirement!"
        quality_scores.append(q_score)

        cand_data = sidecar_data.get("candidate_selection", {})
        assert cand_data.get("total_candidates_generated", 0) >= 4, f"Seq {seq} generated < 4 candidates!"

        # Collect background pHash
        bg_im = Image.open(bg_file)
        ph = compute_phash_numpy(bg_im)
        phashes.append((seq, ph))

    avg_score = float(np.mean(quality_scores))
    print(f"PASSED: All 10 outputs confirmed 100.0% exact byte-for-byte foreground RGB preservation!")
    print(f"PASSED: Average Quality Score: {avg_score:.1f}/100 (Range: {min(quality_scores):.1f} - {max(quality_scores):.1f})")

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
    import shutil
    for seq in range(1, 11):
        src_png = project.outputs_dir / f"product_{seq:06d}.png"
        src_json = project.outputs_dir / f"product_{seq:06d}.json"
        shutil.copy2(src_png, samples_dir / f"v3_sample_{seq:02d}.png")
        shutil.copy2(src_json, samples_dir / f"v3_sample_{seq:02d}.json")

    print("\nALL V3 MAXIMUM QUALITY-FIRST CHECKS AND ACCEPTANCE GATES PASSED!")
    return 0

if __name__ == "__main__":
    sys.exit(run_v3_verification())


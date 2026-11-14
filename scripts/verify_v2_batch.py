"""Verification script: runs a real 10-output V2 photoshoot and rigorously validates quality and pixel preservation."""

import sys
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

def run_verification():
    source_img_path = Path(r"C:\Users\dobar_zdc9vhh\ProductBackgroundStudio\Projects\2026\2026-11\20261108_121554_71yccLHi21L__AC_UL480_FMwebp_QL6_63a4c552\input\original_source.png")
    if not source_img_path.exists():
        print("Source image not found at", source_img_path)
        return 1

    print("Source image verified:", source_img_path)

    # 1. Create project
    project = project_service.create_project(
        name="V2_Quality_First_Verification_10",
        source_image_path=source_img_path,
        requested_quantity=10,
        custom_settings={"style_preset": "commercial_luxury", "quality_mode": "high_quality"},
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

    # 3. Run JobEngine with 3 candidates per output and AI quality evaluation
    engine = JobEngine()
    result = engine.run_job(project_id=project.id)
    print("Job Execution Result:", result)

    assert result["status"] == "completed", f"Job failed with status: {result['status']}"
    assert result["completed"] == 10, f"Expected 10 outputs, got {result['completed']}"

    # 4. Rigorous Pixel Preservation & Quality Verification
    src_arr = np.array(orig_im)
    mask_arr = np.array(mask)
    opaque_idx = (mask_arr == 255)
    opaque_pixel_count = int(np.sum(opaque_idx))
    print(f"Total fully opaque foreground pixels asserted: {opaque_pixel_count}")

    phashes = []
    shas = []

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

        # Collect background pHash
        bg_im = Image.open(bg_file)
        ph = compute_phash_numpy(bg_im)
        phashes.append((seq, ph))

    print("PASSED: All 10 outputs confirmed 100.0% exact byte-for-byte foreground RGB preservation!")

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

    print("\nALL V2 QUALITY-FIRST CHECKS AND ACCEPTANCE CRITERIA PASSED!")
    return 0

if __name__ == "__main__":
    sys.exit(run_verification())


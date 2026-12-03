"""Integration test executing end-to-end batch generation and checkpoint recovery."""

from pathlib import Path
import numpy as np
from PIL import Image
import pytest

from app.core.paths import PathManager
from app.services.image_service import save_image_atomically
from app.services.job_service import JobEngine
from app.services.project_service import ProjectService
from app.services.generation.diffusion_generator import ProceduralBackgroundGenerator
from app.storage.database import Database

def test_end_to_end_batch_and_checkpoint_recovery(tmp_path: Path, monkeypatch):
    # Setup isolated test paths and wire module singletons to the temp sandbox
    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)

    # 1. Create a synthetic test product image
    w, h = 120, 120
    src_arr = np.zeros((h, w, 3), dtype=np.uint8)
    src_arr[30:90, 30:90] = [220, 80, 40]  # Orange product square
    src_img = Image.fromarray(src_arr)
    input_file = tmp_path / "test_product.png"
    src_img.save(input_file)

    # 2. Create project inside isolated sandbox
    proj_svc = ProjectService(path_manager=test_paths)
    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)

    project = proj_svc.create_project(
        name="E2E_Test",
        source_image_path=input_file,
        requested_quantity=3,
    )

    # 3. Create known mask where product is (opaque at 30:90, 30:90)
    mask_arr = np.zeros((h, w), dtype=np.uint8)
    mask_arr[30:90, 30:90] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")
    mask_img.save(project.mask_path)

    # 4. Run JobEngine with deterministic generator
    engine = JobEngine(generator=ProceduralBackgroundGenerator())
    result = engine.run_job(project_id=project.id)

    assert result["status"] == "completed"
    assert result["completed"] == 3
    assert result["failed"] == 0

    # 5. Verify outputs on disk
    for seq in range(1, 4):
        seq_str = f"{seq:06d}"
        out_png = project.outputs_dir / f"product_{seq_str}.png"
        out_json = project.outputs_dir / f"product_{seq_str}.json"

        assert out_png.exists()
        assert out_json.exists()

        # Reopen image and verify opaque pixels match source
        with Image.open(out_png) as out_im:
            out_arr = np.array(out_im)
            np.testing.assert_array_equal(out_arr[30:90, 30:90], src_arr[30:90, 30:90])

    # 6. Test Checkpoint Recovery: running job again must skip all 3 completed
    resume_result = engine.run_job(project_id=project.id)
    assert resume_result["status"] == "completed"
    assert resume_result["completed"] == 3


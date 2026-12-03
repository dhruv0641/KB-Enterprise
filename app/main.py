"""Application bootstrap and main GUI entry point for RAJA — AI Product Studio."""

from __future__ import annotations
import os
import sys
from pathlib import Path

# Safe streams for windowed (pythonw.exe) execution with zero terminal
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

# Add project root to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

# Keep --smoke-test isolated from the user's production studio database and Projects folder.
_SMOKE_TMP_DIR = None
if "--smoke-test" in sys.argv and not os.environ.get("PBS_DATA_ROOT"):
    import tempfile
    _SMOKE_TMP_DIR = tempfile.TemporaryDirectory(prefix="raja_smoke_", ignore_cleanup_errors=True)
    os.environ["PBS_DATA_ROOT"] = _SMOKE_TMP_DIR.name

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication
from app.core.config import settings
from app.core.logging_config import setup_logging
from app.core.paths import default_paths
from app.storage.database import db
from app.ui.main_window import MainWindow

def run_smoke_test() -> int:
    import tempfile
    import numpy as np
    from PIL import Image
    from app.services.project_service import project_service
    from app.services.job_service import JobEngine
    from app.services.generation.diffusion_generator import ProceduralBackgroundGenerator

    print("[SMOKE TEST] Initializing synthetic verification test...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        # Create synthetic product image
        w, h = 100, 100
        arr = np.zeros((h, w, 3), dtype=np.uint8)
        arr[25:75, 25:75] = [240, 120, 60]  # Opaque product rectangle
        img = Image.fromarray(arr)
        img_path = tmp_path / "smoke_product.png"
        img.save(img_path)

        project = project_service.create_project("Smoke_Test_Run", img_path, requested_quantity=1)
        # Create mask
        mask_arr = np.zeros((h, w), dtype=np.uint8)
        mask_arr[25:75, 25:75] = 255
        mask_img = Image.fromarray(mask_arr, mode="L")
        mask_img.save(project.mask_path)

        engine = JobEngine(generator=ProceduralBackgroundGenerator())
        result = engine.run_job(project_id=project.id)

        if result.get("status") == "completed" and result.get("completed") == 1:
            out_file = project.outputs_dir / "product_000001.png"
            with Image.open(out_file) as out_im:
                out_arr = np.array(out_im)
                np.testing.assert_array_equal(out_arr[25:75, 25:75], arr[25:75, 25:75])
            print("[SMOKE_TEST_PASSED] Strict RGB Preservation Verified: 100.0% Exact Match.")
            return 0
        else:
            print(f"[SMOKE_TEST_FAILED] Batch run failed: {result}")
            return 1

def main() -> int:
    try:
        # CLI version fast-path without touching database
        if "--version" in sys.argv:
            print("RAJA — AI Product Studio v1.0.0")
            return 0

        # 1. Initialize directory structures
        default_paths.ensure_directories()

        # 2. Configure logging
        setup_logging(default_paths.logs_dir)

        # 3. Initialize SQLite persistence
        db.init_db()

        if "--smoke-test" in sys.argv:
            return run_smoke_test()

        # 4. Start Qt Application
        app = QApplication(sys.argv)
        app.setApplicationName("RAJA")
        app.setApplicationDisplayName("RAJA — AI Product Studio")
        app.setOrganizationName("RAJA")

        # Clean default application font to prevent setPointSize warnings
        app_font = QFont("Segoe UI", 10)
        app.setFont(app_font)

        # Set Application Icon
        icon_path = root_dir / "app" / "resources" / "raja_icon.ico"
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))

        window = MainWindow()
        window.show()

        return app.exec()
    finally:
        if _SMOKE_TMP_DIR is not None:
            import logging
            logging.shutdown()
            _SMOKE_TMP_DIR.cleanup()

if __name__ == "__main__":
    sys.exit(main())

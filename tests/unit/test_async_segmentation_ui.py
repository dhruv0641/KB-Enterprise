"""Unit tests ensuring image upload segmentation is non-blocking and respects config."""

from __future__ import annotations
import json
import os
import time
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image

from app.core.config import StudioSettings
from app.services.segmentation.segmentation_engine import RembgSegmentationEngine


def test_load_from_file_preserves_selected_segmentation_engine(tmp_path: Path):
    cfg_file = tmp_path / "settings.json"
    cfg_file.write_text(json.dumps({"segmentation_engine": "rembg-u2net"}), encoding="utf-8")

    loaded = StudioSettings.load_from_file(cfg_file)
    assert loaded.segmentation_engine == "rembg-u2net"


def test_rembg_cutout_preserves_original_dimensions_for_large_images():
    eng = RembgSegmentationEngine(model_name="u2net")
    large = Image.fromarray(np.full((1800, 1200, 3), 220, dtype=np.uint8))

    with patch.object(eng, "_get_session", return_value=object()), patch("rembg.remove") as mock_remove:
        mock_remove.side_effect = lambda im, **kwargs: Image.new("RGBA", im.size, (200, 100, 50, 255))
        cutout = eng.generate_cutout(large)

    assert cutout.size == (1200, 1800)
    # Work image sent to rembg.remove should be capped at <= 1600px on longest edge
    passed_img = mock_remove.call_args.args[0]
    assert max(passed_img.size) <= 1600


def test_new_project_page_upload_does_not_block_ui_thread(tmp_path: Path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from app.ui.pages.new_project_page import NewProjectPage

    qt_app = QApplication.instance() or QApplication([])
    page = NewProjectPage()

    img_path = tmp_path / "sample.png"
    arr = np.full((160, 160, 3), 240, dtype=np.uint8)
    arr[40:120, 40:120] = [180, 60, 40]
    Image.fromarray(arr).save(img_path)

    def slow_cutout(self, image):
        time.sleep(0.25)
        rgba = image.convert("RGBA")
        alpha = Image.new("L", image.size, 255)
        rgba.putalpha(alpha)
        return rgba

    with patch("app.ui.pages.new_project_page.RembgSegmentationEngine.generate_cutout", slow_cutout):
        t0 = time.perf_counter()
        page._handle_file_selected(str(img_path))
        elapsed_ui = time.perf_counter() - t0

        assert elapsed_ui < 0.15
        assert page.start_btn.isEnabled() is False

        deadline = time.time() + 5.0
        while (page.current_mask is None or page._mask_threads) and time.time() < deadline:
            qt_app.processEvents()
            time.sleep(0.02)
        qt_app.processEvents()

    assert page.current_mask is not None
    assert page.current_mask.size == (160, 160)
    assert page.start_btn.isEnabled() is True
    assert page.edit_mask_btn.isEnabled() is True
    page.shutdown()
    page.deleteLater()
    qt_app.processEvents()

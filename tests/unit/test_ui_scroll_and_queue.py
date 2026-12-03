"""Offscreen UI tests for wheel-scroll protection, pinned Generate button, and Queue feedback."""

from __future__ import annotations
import os
import time
from pathlib import Path
import numpy as np
from PIL import Image
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication

from app.core.paths import PathManager
from app.services.generation.diffusion_generator import ProceduralBackgroundGenerator
from app.services.job_service import JobEngine
from app.services.project_service import ProjectService
from app.storage.database import Database


def _get_app() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    return QApplication.instance() or QApplication([])


def _wheel_down(target) -> None:
    event = QWheelEvent(
        QPointF(10, 10),
        QPointF(10, 10),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(target, event)


def test_new_project_page_scroll_guard_and_pinned_generate_button():
    from app.ui.pages.new_project_page import NewProjectPage

    qt_app = _get_app()
    page = NewProjectPage()
    page.resize(1040, 620)
    page.show()
    qt_app.processEvents()

    # Pinned controls sit directly inside the right column outside the scroll area
    assert page.start_btn.parentWidget() is page
    assert page.safety_badge.parentWidget() is page
    assert page.start_btn.y() > 0
    assert page.start_btn.geometry().bottom() <= page.height()

    # Scroll area must actually need vertical scrolling at 620px window height
    assert page.right_scroll.verticalScrollBar().maximum() > 0
    page.custom_qty_spin.setEnabled(True)

    initial_state = (
        page.qty_preset.currentIndex(),
        page.custom_qty_spin.value(),
        page.style_combo.currentIndex(),
        page.quality_mode_combo.currentIndex(),
        page.target_res_combo.currentIndex(),
        page.enh_mode_combo.currentIndex(),
    )

    for widget in (
        page.qty_preset,
        page.custom_qty_spin,
        page.style_combo,
        page.quality_mode_combo,
        page.target_res_combo,
        page.enh_mode_combo,
        page.custom_prompt_edit.viewport(),
    ):
        _wheel_down(widget)
        qt_app.processEvents()

    after_state = (
        page.qty_preset.currentIndex(),
        page.custom_qty_spin.value(),
        page.style_combo.currentIndex(),
        page.quality_mode_combo.currentIndex(),
        page.target_res_combo.currentIndex(),
        page.enh_mode_combo.currentIndex(),
    )

    assert after_state == initial_state
    assert page.right_scroll.verticalScrollBar().value() > 0


def test_settings_and_gallery_scroll_guards():
    from app.ui.pages.gallery_page import GalleryPage
    from app.ui.pages.settings_page import SettingsPage

    qt_app = _get_app()

    settings_page = SettingsPage()
    settings_page.resize(900, 420)
    settings_page.show()
    qt_app.processEvents()

    assert settings_page.scroll.verticalScrollBar().maximum() > 0
    before_combo = settings_page.segmentation_model_combo.currentIndex()
    before_steps = settings_page.diffusion_steps_spin.value()

    _wheel_down(settings_page.segmentation_model_combo)
    _wheel_down(settings_page.diffusion_steps_spin)
    qt_app.processEvents()

    assert settings_page.segmentation_model_combo.currentIndex() == before_combo
    assert settings_page.diffusion_steps_spin.value() == before_steps
    assert settings_page.scroll.verticalScrollBar().value() > 0

    gallery_page = GalleryPage()
    gallery_page.project_combo.addItem("Project A", "a")
    gallery_page.project_combo.addItem("Project B", "b")
    gallery_page.project_combo.setCurrentIndex(0)
    gallery_page.show()
    qt_app.processEvents()

    _wheel_down(gallery_page.project_combo)
    qt_app.processEvents()
    assert gallery_page.project_combo.currentIndex() == 0


def test_queue_page_stage_progress_and_failure_display(tmp_path: Path, monkeypatch):
    import app.services.job_service as job_mod
    import app.services.project_service as proj_mod
    import app.ui.pages.queue_page as queue_mod
    from app.core.config import settings
    from app.ui.pages.queue_page import QueuePage

    test_paths = PathManager(data_root=tmp_path)
    test_paths.ensure_directories()
    test_db = Database(test_paths.db_path)
    proj_svc = ProjectService(path_manager=test_paths)

    monkeypatch.setattr(proj_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "db", test_db)
    monkeypatch.setattr(job_mod, "project_service", proj_svc)
    monkeypatch.setattr(queue_mod, "project_service", proj_svc)
    monkeypatch.setattr(settings, "quality_mode", "standard")
    monkeypatch.setattr(settings, "candidates_per_output", 2)
    monkeypatch.setattr(settings, "enable_enhancement", False)

    w, h = 140, 140
    src_arr = np.full((h, w, 3), 235, dtype=np.uint8)
    src_arr[35:105, 45:95] = [195, 70, 45]
    src_path = tmp_path / "product.png"
    Image.fromarray(src_arr).save(src_path)

    mask_arr = np.zeros((h, w), dtype=np.uint8)
    mask_arr[35:105, 45:95] = 255
    mask_img = Image.fromarray(mask_arr, mode="L")

    project = proj_svc.create_project(
        name="Queue_UI_Test",
        source_image_path=src_path,
        requested_quantity=2,
        custom_settings={"style_preset": "automatic"},
    )
    mask_img.save(project.mask_path)

    qt_app = _get_app()
    page = QueuePage()
    page.engine = JobEngine(generator=ProceduralBackgroundGenerator())
    page.show()
    qt_app.processEvents()

    page.start_batch(project.id)

    deadline = time.time() + 15.0
    while page.worker_thread is not None and time.time() < deadline:
        qt_app.processEvents()
        time.sleep(0.02)
    qt_app.processEvents()

    assert page.worker_thread is None
    assert page.cancel_btn.isEnabled() is False
    assert page.pause_btn.isEnabled() is False
    assert page.resume_btn.isEnabled() is False
    assert ":disabled" in page.cancel_btn.styleSheet()
    assert page.completed_lbl.text() == "Photos: 2 / 2 Ready"
    assert "All photos finished" in page.phase_lbl.text()
    assert "Planning 2 distinct studio scene concepts" in page.log_terminal.toPlainText()
    assert "Photoshoot completed successfully" in page.log_terminal.toPlainText()

    # Error reporting check
    page._on_worker_finished({"status": "failed", "error": "CUDA Out of Memory on RTX 3050"})
    assert "CUDA Out of Memory" in page.phase_lbl.text()
    assert "CUDA Out of Memory on RTX 3050" in page.log_terminal.toPlainText()

"""New Project creation page for RAJA AI Product Studio with clean UI and simple language."""

from __future__ import annotations
import logging
from pathlib import Path
from typing import Optional
import numpy as np
from PIL import Image
from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings
from app.services.image_service import validate_and_load_image
from app.services.project_service import project_service
from app.services.segmentation.segmentation_engine import (
    FallbackThresholdEngine,
    RembgSegmentationEngine,
    create_mask_preview,
)
from app.ui.dialogs.mask_editor_dialog import MaskEditorDialog
from app.ui.theme import install_scroll_wheel_guard

logger = logging.getLogger("studio.ui.new_project")

class DropZone(QFrame):
    """Modern drag-and-drop file upload zone."""

    file_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("DropZone")
        self.setMinimumHeight(140)
        self.setMaximumHeight(175)
        self.setStyleSheet(
            "QFrame#DropZone { border: 2px dashed #6366F1; border-radius: 12px; background-color: #121520; }"
            "QFrame#DropZone:hover { background-color: #161A28; border-color: #818CF8; }"
        )
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        upload_icon = QLabel("📸")
        upload_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        upload_icon.setStyleSheet("font-size: 28px; background: transparent; border: none;")

        self.label = QLabel("Drag & drop product photo here\nor choose a file from your computer")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #94A3B8; font-size: 13px; font-weight: 500; background: transparent; border: none;")

        self.browse_btn = QPushButton("Browse Image...")
        self.browse_btn.setMinimumHeight(34)
        self.browse_btn.setStyleSheet(
            "background-color: #1E2436; color: #FFFFFF; padding: 6px 20px; border-radius: 8px; border: 1px solid #374151; font-weight: 600;"
        )
        self.browse_btn.clicked.connect(self._browse)

        layout.addWidget(upload_icon)
        layout.addWidget(self.label)
        layout.addWidget(self.browse_btn, alignment=Qt.AlignmentFlag.AlignCenter)

    def _browse(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Product Photograph",
            "",
            "Images (*.png *.jpg *.jpeg *.webp *.bmp *.tiff);;All Files (*.*)",
        )
        if file_path:
            self.file_dropped.emit(file_path)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if path:
                self.file_dropped.emit(path)

class MaskWorker(QObject):
    """Runs product segmentation off the Qt main thread so the UI never freezes."""

    finished = Signal(int, object, object, object, str)
    failed = Signal(int, object, object, str)

    def __init__(self, request_id: int, original_image: Image.Image, segmentation_engine: str):
        super().__init__()
        self.request_id = request_id
        self.original_image = original_image.copy()
        self.segmentation_engine = segmentation_engine

    def run(self) -> None:
        model_name = {
            "rembg-birefnet": "birefnet-general",
            "rembg-isnet": "isnet-general-use",
            "rembg-u2net": "u2net",
        }.get(self.segmentation_engine, "birefnet-general")

        try:
            engine = RembgSegmentationEngine(model_name=model_name)
            foreground_rgba = engine.generate_cutout(self.original_image)
            mask = foreground_rgba.getchannel("A")
            preview = create_mask_preview(self.original_image, mask)
            status = f"{model_name} matting ready • soft alpha and edge color cleanup applied"
            self.finished.emit(self.request_id, foreground_rgba, mask, preview, status)
            return
        except Exception as primary_exc:
            logger.exception("Primary segmentation (%s) failed", model_name)
            if model_name != "u2net":
                try:
                    fallback_rembg = RembgSegmentationEngine(model_name="u2net")
                    foreground_rgba = fallback_rembg.generate_cutout(self.original_image)
                    mask = foreground_rgba.getchannel("A")
                    preview = create_mask_preview(self.original_image, mask)
                    status = f"u2net fallback matting ready ({model_name} unavailable: {primary_exc})"
                    self.finished.emit(self.request_id, foreground_rgba, mask, preview, status)
                    return
                except Exception as u2_exc:
                    logger.exception("u2net fallback segmentation failed: %s", u2_exc)

            engine = FallbackThresholdEngine()
            mask = engine.generate_mask(self.original_image)
            preview = create_mask_preview(self.original_image, mask)
            status = f"Advanced matting unavailable; threshold fallback used. Review mask before generating. ({primary_exc})"
            self.failed.emit(self.request_id, mask, preview, status)

class NewProjectPage(QWidget):
    """Create Studio Photos page with 2-step setup."""

    project_created = Signal(str, int)  # Emits (project_id, quantity) on success

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_image_path: Optional[Path] = None
        self.original_image: Optional[Image.Image] = None
        self.current_mask: Optional[Image.Image] = None
        self.current_foreground_rgba: Optional[Image.Image] = None
        self._mask_request_id: int = 0
        self._mask_threads: list[tuple[QThread, MaskWorker]] = []
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(24, 18, 24, 18)
        main_layout.setSpacing(14)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        
        h1 = QLabel("Create Studio Photos")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Upload your product, pick your studio aesthetic, and create commercial-ready shots.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        main_layout.addLayout(header_box)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(24)

        # Left Column: Upload & Visual Previews
        left_box = QVBoxLayout()
        left_box.setSpacing(14)

        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._handle_file_selected)
        left_box.addWidget(self.drop_zone)

        # Previews Frame
        preview_layout = QHBoxLayout()
        preview_layout.setSpacing(14)

        # Original preview frame
        orig_frame = QFrame()
        orig_frame.setObjectName("PreviewCard")
        orig_frame.setStyleSheet("QFrame#PreviewCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; }")
        orig_vbox = QVBoxLayout(orig_frame)
        orig_vbox.setContentsMargins(12, 12, 12, 12)
        orig_vbox.setSpacing(8)
        orig_title = QLabel("Original Product")
        orig_title.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700; text-transform: uppercase;")
        self.orig_preview_lbl = QLabel("No image loaded")
        self.orig_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orig_preview_lbl.setMinimumSize(150, 150)
        self.orig_preview_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        orig_vbox.addWidget(orig_title)
        orig_vbox.addWidget(self.orig_preview_lbl, 1)

        # Mask preview frame
        mask_frame = QFrame()
        mask_frame.setObjectName("PreviewCard")
        mask_frame.setStyleSheet("QFrame#PreviewCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; }")
        mask_vbox = QVBoxLayout(mask_frame)
        mask_vbox.setContentsMargins(12, 12, 12, 12)
        mask_vbox.setSpacing(8)
        mask_title = QLabel("AI Cutout (Isolated Product)")
        mask_title.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700; text-transform: uppercase;")
        self.mask_preview_lbl = QLabel("No cutout generated")
        self.mask_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mask_preview_lbl.setMinimumSize(150, 150)
        self.mask_preview_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        mask_vbox.addWidget(mask_title)
        mask_vbox.addWidget(self.mask_preview_lbl, 1)
        self.mask_status_lbl = QLabel("Advanced soft-edge matting will run when you choose a photo.")
        self.mask_status_lbl.setWordWrap(True)
        self.mask_status_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        mask_vbox.addWidget(self.mask_status_lbl)

        preview_layout.addWidget(orig_frame)
        preview_layout.addWidget(mask_frame)
        left_box.addLayout(preview_layout)

        # Refine Mask Button
        self.edit_mask_btn = QPushButton("🖌️  Refine Cutout Brush (Optional)...")
        self.edit_mask_btn.setEnabled(False)
        self.edit_mask_btn.setMinimumHeight(36)
        self.edit_mask_btn.setStyleSheet(
            "background-color: #181D29; color: #CBD5E1; border: 1px solid #283347; border-radius: 8px; padding: 8px;"
        )
        self.edit_mask_btn.clicked.connect(self._open_mask_editor)
        left_box.addWidget(self.edit_mask_btn)

        content_layout.addLayout(left_box, 10)

        # Right Column: Scrollable settings on top, pinned safety guarantee & Generate button below
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(10)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_container = QWidget()
        right_container.setStyleSheet("background: transparent;")
        right_box = QVBoxLayout(right_container)
        right_box.setContentsMargins(0, 0, 12, 4)
        right_box.setSpacing(10)

        # Project Name
        name_group = QGroupBox("Photo Shoot Name")
        name_layout = QVBoxLayout(name_group)
        self.name_edit = QLineEdit("My_Product_Studio")
        self.name_edit.setMinimumHeight(34)
        name_layout.addWidget(self.name_edit)
        right_box.addWidget(name_group)

        # Output Quantity
        qty_group = QGroupBox("Number of Photos")
        qty_layout = QHBoxLayout(qty_group)
        self.qty_preset = QComboBox()
        self.qty_preset.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.qty_preset.setMinimumContentsLength(6)
        self.qty_preset.addItems(["1 (Test Single Shot)", "5 Photos", "10 Photos (Recommended)", "20 Photos", "Custom"])
        self.qty_preset.setCurrentIndex(2)  # 10 Photos
        self.qty_preset.setMinimumHeight(34)
        self.qty_preset.currentTextChanged.connect(self._on_qty_preset_changed)

        self.custom_qty_spin = QSpinBox()
        self.custom_qty_spin.setRange(1, 1000)
        self.custom_qty_spin.setValue(10)
        self.custom_qty_spin.setMinimumHeight(34)
        self.custom_qty_spin.setEnabled(False)

        qty_layout.addWidget(self.qty_preset, 2)
        qty_layout.addWidget(self.custom_qty_spin, 1)
        right_box.addWidget(qty_group)

        # Studio Style
        style_group = QGroupBox("Select Studio Style")
        style_layout = QVBoxLayout(style_group)
        style_layout.setSpacing(8)
        self.style_combo = QComboBox()
        self.style_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.style_combo.setMinimumContentsLength(6)
        self.style_combo.setMinimumHeight(34)
        self.style_combo.addItems([
            "✨ Automatic Variety (High-Diversity Mix)",
            "🏛️ Luxury Marble Podium (Clean Commercial)",
            "🏢 Modern Minimalist Studio",
            "🌿 Warm Sunlit Interior (Lifestyle)",
            "🌾 Organic Earth & Warm Ceramic",
            "🏙️ Sleek Architectural Geometry",
            "🌅 Golden Hour Warm Sunset Glow",
            "🎨 Custom Prompt (Describe your own background)",
        ])
        style_layout.addWidget(self.style_combo)

        self.custom_prompt_edit = QTextEdit()
        self.custom_prompt_edit.setPlaceholderText("Optional: Describe your custom background stage (e.g. frosted glass shelf with soft morning daylight)...")
        self.custom_prompt_edit.setMinimumHeight(48)
        self.custom_prompt_edit.setMaximumHeight(64)
        style_layout.addWidget(self.custom_prompt_edit)
        right_box.addWidget(style_group)

        # V3 Quality Mode Selection
        quality_group = QGroupBox("Quality Mode")
        quality_layout = QVBoxLayout(quality_group)
        self.quality_mode_combo = QComboBox()
        self.quality_mode_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.quality_mode_combo.setMinimumContentsLength(6)
        self.quality_mode_combo.setMinimumHeight(34)
        self.quality_mode_combo.addItems([
            "👑 Maximum Quality (Up to 3 Candidates • Technical & Image Checks)",
            "⚡ Fast Quality Studio (2 Candidates Checked - Recommended)",
            "🚀 Express Single Shot (1 Candidate - Fastest)",
        ])
        self.quality_mode_combo.setCurrentIndex(0)
        quality_layout.addWidget(self.quality_mode_combo)
        right_box.addWidget(quality_group)

        # V5 4K Enhancement Group
        enhancement_group = QGroupBox("4K Enhancement (Optional)")
        enh_layout = QVBoxLayout(enhancement_group)
        enh_layout.setSpacing(8)

        self.enhancement_chk = QCheckBox("✨ Enable 4K / 2K Upscaling")
        self.enhancement_chk.setChecked(settings.enable_enhancement)
        self.enhancement_chk.setMinimumHeight(24)
        self.enhancement_chk.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        enh_layout.addWidget(self.enhancement_chk)

        enh_grid = QGridLayout()
        enh_grid.setHorizontalSpacing(10)
        enh_grid.setVerticalSpacing(8)
        self.target_res_combo = QComboBox()
        self.target_res_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.target_res_combo.setMinimumContentsLength(6)
        self.target_res_combo.setMinimumHeight(34)
        self.target_res_combo.addItems([
            "4K Cinema (3840px Long Edge - Recommended)",
            "2K Ultra HD (2048px Long Edge)",
            "Original Native Resolution",
        ])
        enh_grid.addWidget(QLabel("Target:"), 0, 0)
        enh_grid.addWidget(self.target_res_combo, 0, 1)

        self.enh_mode_combo = QComboBox()
        self.enh_mode_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.enh_mode_combo.setMinimumContentsLength(6)
        self.enh_mode_combo.setMinimumHeight(34)
        self.enh_mode_combo.addItems([
            "🛡️ Strict Product Protection (Enhance Background Only)",
            "✨ Full-Image AI Super-Resolution (Opt-In)",
        ])
        enh_grid.addWidget(QLabel("Mode:"), 1, 0)
        enh_grid.addWidget(self.enh_mode_combo, 1, 1)
        enh_grid.setColumnStretch(1, 1)
        enh_layout.addLayout(enh_grid)
        right_box.addWidget(enhancement_group)
        right_box.addStretch()

        right_scroll.setWidget(right_container)
        self.right_scroll = right_scroll
        self.right_container = right_container
        right_col.addWidget(right_scroll, 1)

        # Product Safety Guarantee Card (pinned above Generate button so it stays visible)
        badge = QFrame()
        badge.setObjectName("SafetyBadge")
        badge.setStyleSheet("QFrame#SafetyBadge { background-color: #064E3B; border: 1px solid #059669; border-radius: 8px; }")
        b_layout = QVBoxLayout(badge)
        b_layout.setContentsMargins(12, 8, 12, 8)
        b_layout.setSpacing(2)
        b_title = QLabel("🛡️  100% ORIGINAL PRODUCT PROTECTION ACTIVE")
        b_title.setWordWrap(True)
        b_title.setStyleSheet("color: #34D399; font-weight: 700; font-size: 11px; letter-spacing: 0.5px; background: transparent; border: none;")
        b_desc = QLabel("Your original product photo is protected down to the exact pixel. Only the background is generated and lit.")
        b_desc.setWordWrap(True)
        b_desc.setStyleSheet("color: #D1FAE5; font-size: 11px; background: transparent; border: none;")
        b_layout.addWidget(b_title)
        b_layout.addWidget(b_desc)
        self.safety_badge = badge
        right_col.addWidget(badge)

        # Action Button (pinned at bottom of right column so it is always visible and clickable)
        self.start_btn = QPushButton("✨  Generate Studio Photos")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setMinimumHeight(44)
        self.start_btn.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.start_btn.setStyleSheet(
            "background-color: #6366F1; color: white; padding: 10px 14px; font-weight: 700; font-size: 14px; border-radius: 8px;"
        )
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._create_and_start_project)
        right_col.addWidget(self.start_btn)

        self._wheel_guard = install_scroll_wheel_guard(
            self.right_scroll,
            self.qty_preset,
            self.custom_qty_spin,
            self.style_combo,
            self.custom_prompt_edit,
            self.quality_mode_combo,
            self.target_res_combo,
            self.enh_mode_combo,
            parent=self,
        )

        content_layout.addLayout(right_col, 11)
        main_layout.addLayout(content_layout, 1)

    def _on_qty_preset_changed(self, text: str) -> None:
        if "Custom" in text:
            self.custom_qty_spin.setEnabled(True)
        else:
            self.custom_qty_spin.setEnabled(False)
            qty = 10
            if "1 (" in text:
                qty = 1
            elif "5 " in text:
                qty = 5
            elif "10 " in text:
                qty = 10
            elif "20 " in text:
                qty = 20
            self.custom_qty_spin.setValue(qty)

    def _handle_file_selected(self, file_path_str: str) -> None:
        file_path = Path(file_path_str)
        try:
            img, meta = validate_and_load_image(file_path)
            self.current_image_path = file_path
            self.original_image = img

            # Set suggested project name from filename
            safe_name = file_path.stem.replace(" ", "_")
            if len(safe_name) > 30:
                safe_name = safe_name[:28]
            self.name_edit.setText(safe_name)

            # Display original preview immediately, then run cutout off the UI thread
            self._display_pil_image(self.orig_preview_lbl, img)
            self._start_mask_generation()

        except Exception as e:
            QMessageBox.critical(self, "Invalid Image", f"Could not load image: {str(e)}")

    def _start_mask_generation(self) -> None:
        """Run segmentation in a background QThread so Windows never marks the UI unresponsive."""
        if self.original_image is None:
            return

        self._mask_request_id += 1
        req_id = self._mask_request_id
        self.current_foreground_rgba = None
        self.current_mask = None
        self.start_btn.setEnabled(False)
        self.edit_mask_btn.setEnabled(False)
        self.mask_preview_lbl.clear()
        self.mask_preview_lbl.setText("Isolating product...")
        self.mask_status_lbl.setText(
            f"Running {settings.segmentation_engine} cutout in background (first load may download model)..."
        )

        thread = QThread(self)
        worker = MaskWorker(req_id, self.original_image, settings.segmentation_engine)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.finished.connect(self._on_mask_finished)
        worker.failed.connect(self._on_mask_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(lambda t=thread, w=worker: self._cleanup_mask_worker(t, w))

        self._mask_threads.append((thread, worker))
        thread.start()

    def _cleanup_mask_worker(self, thread: QThread, worker: MaskWorker) -> None:
        self._mask_threads = [(t, w) for (t, w) in self._mask_threads if t is not thread]
        worker.deleteLater()
        thread.deleteLater()

    def shutdown(self) -> None:
        """Wait for any running mask extraction threads before widget teardown."""
        for thread, _worker in list(self._mask_threads):
            if thread.isRunning():
                thread.quit()
                thread.wait(5000)

    def closeEvent(self, event) -> None:
        self.shutdown()
        super().closeEvent(event)

    def _on_mask_finished(
        self,
        req_id: int,
        foreground_rgba: Image.Image,
        mask: Image.Image,
        preview: Image.Image,
        status_text: str,
    ) -> None:
        if req_id != self._mask_request_id:
            return
        self.current_foreground_rgba = foreground_rgba
        self.current_mask = mask
        self.mask_status_lbl.setText(status_text)
        self._display_pil_image(self.mask_preview_lbl, preview)
        self.start_btn.setEnabled(True)
        self.edit_mask_btn.setEnabled(True)

    def _on_mask_failed(
        self,
        req_id: int,
        mask: Image.Image,
        preview: Image.Image,
        status_text: str,
    ) -> None:
        if req_id != self._mask_request_id:
            return
        self.current_foreground_rgba = None
        self.current_mask = mask
        self.mask_status_lbl.setText(status_text)
        self._display_pil_image(self.mask_preview_lbl, preview)
        self.start_btn.setEnabled(True)
        self.edit_mask_btn.setEnabled(True)

    def _display_pil_image(self, target_lbl: QLabel, pil_img: Image.Image) -> None:
        w, h = pil_img.size
        scale = min(220 / w, 220 / h)
        pw, ph = int(w * scale), int(h * scale)
        resized = pil_img.resize((pw, ph), Image.Resampling.BILINEAR)

        if resized.mode == "RGBA":
            data = resized.tobytes("raw", "RGBA")
            qimg = QImage(data, pw, ph, 4 * pw, QImage.Format.Format_RGBA8888)
        else:
            rgb = resized.convert("RGB")
            data = rgb.tobytes("raw", "RGB")
            qimg = QImage(data, pw, ph, 3 * pw, QImage.Format.Format_RGB888)

        target_lbl.setPixmap(QPixmap.fromImage(qimg))

    def _open_mask_editor(self) -> None:
        if not self.original_image or not self.current_mask:
            return
        dlg = MaskEditorDialog(self.original_image, self.current_mask, self)
        if dlg.exec():
            self.current_mask = dlg.get_mask()
            preview = create_mask_preview(self.original_image, self.current_mask)
            self._display_pil_image(self.mask_preview_lbl, preview)

    def _create_and_start_project(self) -> None:
        if not self.current_image_path or not self.original_image or not self.current_mask:
            return

        name = self.name_edit.text().strip() or "Product_Studio_Project"
        qty = self.custom_qty_spin.value()
        style = self.style_combo.currentText()
        custom_prompt = self.custom_prompt_edit.toPlainText().strip()
        
        mode_idx = self.quality_mode_combo.currentIndex()
        quality_mode = "maximum_quality" if mode_idx == 0 else ("high_quality" if mode_idx == 1 else "standard")
        settings.quality_mode = quality_mode

        # V5 Enhancement settings
        enable_enh = self.enhancement_chk.isChecked()
        res_text = self.target_res_combo.currentText()
        enh_target = "4k" if "4K" in res_text else ("2k" if "2K" in res_text else "original")
        full_ai = "Full-Image" in self.enh_mode_combo.currentText()

        settings.enable_enhancement = enable_enh
        settings.enhancement_target = enh_target
        settings.full_image_ai_enhancement = full_ai
        settings.enhance_background_only = not full_ai

        try:
            # Create project directory structure & DB entry
            project = project_service.create_project(
                name=name,
                source_image_path=self.current_image_path,
                requested_quantity=qty,
                custom_settings={
                    "style_preset": style,
                    "custom_prompt": custom_prompt,
                    "quality_mode": quality_mode,
                    "enable_enhancement": enable_enh,
                    "enhancement_target": enh_target,
                    "full_image_ai_enhancement": full_ai,
                },
            )

            # Save confirmed mask to project masks folder
            self.current_mask.save(project.mask_path, format="PNG")
            if self.current_foreground_rgba is not None:
                self.current_foreground_rgba.save(project.foreground_rgba_path, format="PNG")
            preview = create_mask_preview(self.original_image, self.current_mask)
            preview.save(project.mask_preview_path, format="PNG")

            # Emit signal to navigate to queue and start processing
            self.project_created.emit(project.id, qty)

        except Exception as e:
            QMessageBox.critical(self, "Project Creation Error", f"Failed to create project: {str(e)}")

"""New Project creation page: image import, mask preview, styling, and batch configuration."""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QImage, QPixmap
from PySide6.QtWidgets import (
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

class DropZone(QFrame):
    """Drag-and-drop file upload target widget."""

    file_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setStyleSheet(
            "QFrame { border: 2px dashed #3B82F6; border-radius: 8px; background-color: #161A20; min-height: 180px; }"
            "QFrame:hover { background-color: #1E232B; border-color: #60A5FA; }"
        )
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.label = QLabel("Drag & drop product photograph here\nor click Browse")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #9CA3AF; font-size: 14px; font-weight: 500;")

        self.browse_btn = QPushButton("Browse Image")
        self.browse_btn.setStyleSheet("background-color: #2563EB; color: white; padding: 6px 16px; border-radius: 4px;")
        self.browse_btn.clicked.connect(self._browse)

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

class NewProjectPage(QWidget):
    """New project creation page."""

    project_created = Signal(str, int)  # Emits (project_id, quantity) on success

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_image_path: Optional[Path] = None
        self.original_image: Optional[Image.Image] = None
        self.current_mask: Optional[Image.Image] = None
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(28, 20, 28, 20)
        main_layout.setSpacing(16)

        # Header
        h1 = QLabel("Create New Background Replacement Project")
        h1.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        main_layout.addWidget(h1)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)

        # Left Column: Upload & Previews
        left_box = QVBoxLayout()
        left_box.setSpacing(12)

        self.drop_zone = DropZone()
        self.drop_zone.file_dropped.connect(self._handle_file_selected)
        left_box.addWidget(self.drop_zone)

        # Previews
        preview_layout = QHBoxLayout()
        preview_layout.setSpacing(12)

        # Original preview frame
        orig_frame = QFrame()
        orig_frame.setStyleSheet("background-color: #181B20; border: 1px solid #282D35; border-radius: 6px; padding: 6px;")
        orig_vbox = QVBoxLayout(orig_frame)
        orig_title = QLabel("Original Product")
        orig_title.setStyleSheet("color: #9CA3AF; font-size: 11px; font-weight: 600;")
        self.orig_preview_lbl = QLabel("No image loaded")
        self.orig_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orig_preview_lbl.setMinimumSize(180, 180)
        self.orig_preview_lbl.setStyleSheet("color: #6B7280; font-size: 12px;")
        orig_vbox.addWidget(orig_title)
        orig_vbox.addWidget(self.orig_preview_lbl, 1)

        # Mask preview frame
        mask_frame = QFrame()
        mask_frame.setStyleSheet("background-color: #181B20; border: 1px solid #282D35; border-radius: 6px; padding: 6px;")
        mask_vbox = QVBoxLayout(mask_frame)
        mask_title = QLabel("Foreground Mask (Cutout)")
        mask_title.setStyleSheet("color: #9CA3AF; font-size: 11px; font-weight: 600;")
        self.mask_preview_lbl = QLabel("No mask generated")
        self.mask_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mask_preview_lbl.setMinimumSize(180, 180)
        self.mask_preview_lbl.setStyleSheet("color: #6B7280; font-size: 12px;")
        mask_vbox.addWidget(mask_title)
        mask_vbox.addWidget(self.mask_preview_lbl, 1)

        preview_layout.addWidget(orig_frame)
        preview_layout.addWidget(mask_frame)
        left_box.addLayout(preview_layout)

        # Edit Mask Button
        self.edit_mask_btn = QPushButton("Refine Mask (Brush Editor)...")
        self.edit_mask_btn.setEnabled(False)
        self.edit_mask_btn.clicked.connect(self._open_mask_editor)
        left_box.addWidget(self.edit_mask_btn)

        content_layout.addLayout(left_box, 1)

        # Right Column: Project Settings & Generation Configuration
        right_box = QVBoxLayout()
        right_box.setSpacing(14)

        # Project Name
        name_group = QGroupBox("Project Name")
        name_layout = QVBoxLayout(name_group)
        self.name_edit = QLineEdit("Product_001")
        name_layout.addWidget(self.name_edit)
        right_box.addWidget(name_group)

        # Output Quantity
        qty_group = QGroupBox("Requested Output Quantity")
        qty_layout = QHBoxLayout(qty_group)
        self.qty_preset = QComboBox()
        self.qty_preset.addItems(["1", "10", "50", "100", "500", "Custom"])
        self.qty_preset.setCurrentText("10")
        self.qty_preset.currentTextChanged.connect(self._on_qty_preset_changed)

        self.custom_qty_spin = QSpinBox()
        self.custom_qty_spin.setRange(1, 5000)
        self.custom_qty_spin.setValue(10)
        self.custom_qty_spin.setEnabled(False)

        qty_layout.addWidget(QLabel("Quantity:"))
        qty_layout.addWidget(self.qty_preset)
        qty_layout.addWidget(self.custom_qty_spin)
        right_box.addWidget(qty_group)

        # Background Style
        style_group = QGroupBox("Background Style")
        style_layout = QVBoxLayout(style_group)
        self.style_combo = QComboBox()
        self.style_combo.addItems([
            "Automatic Variety (High Diversity)",
            "Premium Studio (Clean Commercial)",
            "Minimal / Architectural",
            "Lifestyle Interior",
            "Luxury Podium & Marble",
            "Natural / Outdoor Elements",
            "Seasonal Atmosphere",
            "Custom Prompt",
        ])
        style_layout.addWidget(self.style_combo)

        self.custom_prompt_edit = QTextEdit()
        self.custom_prompt_edit.setPlaceholderText("Enter custom background scene details (e.g., modern bathroom stone shelf with soft shadows)...")
        self.custom_prompt_edit.setMaximumHeight(65)
        style_layout.addWidget(self.custom_prompt_edit)
        right_box.addWidget(style_group)

        # Strict Guarantee Badge
        badge = QFrame()
        badge.setStyleSheet("background-color: #064E3B; border: 1px solid #059669; border-radius: 6px; padding: 10px;")
        b_layout = QVBoxLayout(badge)
        b_title = QLabel("STRICT PRODUCT PRESERVATION ACTIVE")
        b_title.setStyleSheet("color: #34D399; font-weight: 700; font-size: 11px;")
        b_desc = QLabel("Original product RGB pixels will be preserved 100% byte-for-byte. The diffusion model generates empty backgrounds only.")
        b_desc.setWordWrap(True)
        b_desc.setStyleSheet("color: #D1FAE5; font-size: 11px;")
        b_layout.addWidget(b_title)
        b_layout.addWidget(b_desc)
        right_box.addWidget(badge)

        # Estimated Storage Label
        self.est_storage_lbl = QLabel("Estimated Disk Space: ~40 MB")
        self.est_storage_lbl.setStyleSheet("color: #9CA3AF; font-size: 12px;")
        right_box.addWidget(self.est_storage_lbl)

        # Action Buttons
        self.start_btn = QPushButton("Start Batch Background Generation")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setStyleSheet(
            "background-color: #2563EB; color: white; padding: 12px; font-weight: 700; font-size: 14px; border-radius: 6px;"
        )
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._create_and_start_project)
        right_box.addWidget(self.start_btn)

        content_layout.addLayout(right_box, 1)
        main_layout.addLayout(content_layout)

    def _on_qty_preset_changed(self, text: str) -> None:
        if text == "Custom":
            self.custom_qty_spin.setEnabled(True)
        else:
            self.custom_qty_spin.setEnabled(False)
            qty = int(text)
            self.custom_qty_spin.setValue(qty)
            est_mb = qty * 4
            self.est_storage_lbl.setText(f"Estimated Disk Space: ~{est_mb} MB")

    def _handle_file_selected(self, file_path_str: str) -> None:
        file_path = Path(file_path_str)
        try:
            img, meta = validate_and_load_image(file_path)
            self.current_image_path = file_path
            self.original_image = img

            # Set suggested project name from filename
            safe_name = file_path.stem.replace(" ", "_")
            self.name_edit.setText(safe_name)

            # Display original preview
            self._display_pil_image(self.orig_preview_lbl, img)

            # Generate segmentation mask
            self._generate_mask()

            self.start_btn.setEnabled(True)
            self.edit_mask_btn.setEnabled(True)

        except Exception as e:
            QMessageBox.critical(self, "Invalid Image", f"Could not load image: {str(e)}")

    def _generate_mask(self) -> None:
        """Run segmentation engine to extract foreground."""
        try:
            engine = RembgSegmentationEngine(model_name="u2net")
            self.current_mask = engine.generate_mask(self.original_image)
        except Exception:
            # Fallback to thresholding if rembg/ONNX fails
            engine = FallbackThresholdEngine()
            self.current_mask = engine.generate_mask(self.original_image)

        preview = create_mask_preview(self.original_image, self.current_mask)
        self._display_pil_image(self.mask_preview_lbl, preview)

    def _display_pil_image(self, target_lbl: QLabel, pil_img: Image.Image) -> None:
        w, h = pil_img.size
        # Limit preview dimensions for responsive UI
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

        name = self.name_edit.text().strip() or "Product_Project"
        qty = self.custom_qty_spin.value()
        style = self.style_combo.currentText()
        custom_prompt = self.custom_prompt_edit.toPlainText().strip()

        try:
            # Create project directory structure & DB entry
            project = project_service.create_project(
                name=name,
                source_image_path=self.current_image_path,
                requested_quantity=qty,
                custom_settings={
                    "style_preset": style,
                    "custom_prompt": custom_prompt,
                },
            )

            # Save confirmed mask to project masks folder
            self.current_mask.save(project.mask_path, format="PNG")
            preview = create_mask_preview(self.original_image, self.current_mask)
            preview.save(project.mask_preview_path, format="PNG")

            # Emit signal to navigate to queue and start processing
            self.project_created.emit(project.id, qty)

        except Exception as e:
            QMessageBox.critical(self, "Project Creation Error", f"Failed to create project: {str(e)}")


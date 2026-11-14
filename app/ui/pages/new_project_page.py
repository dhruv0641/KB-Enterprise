"""New Project creation page for RAJA AI Product Studio with clean UI and simple language."""

from __future__ import annotations
from pathlib import Path
from typing import Optional
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt, Signal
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
    """Modern drag-and-drop file upload zone."""

    file_dropped = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setStyleSheet(
            "QFrame { border: 2px dashed #6366F1; border-radius: 12px; background-color: #121520; min-height: 180px; }"
            "QFrame:hover { background-color: #161A28; border-color: #818CF8; }"
        )
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(10)

        upload_icon = QLabel("📸")
        upload_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        upload_icon.setStyleSheet("font-size: 32px;")

        self.label = QLabel("Drag & drop product photo here\nor choose a file from your computer")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #94A3B8; font-size: 13px; font-weight: 500;")

        self.browse_btn = QPushButton("Browse Image...")
        self.browse_btn.setStyleSheet(
            "background-color: #1E2436; color: #FFFFFF; padding: 8px 20px; border-radius: 8px; border: 1px solid #374151; font-weight: 600;"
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

class NewProjectPage(QWidget):
    """Create Studio Photos page with 2-step setup."""

    project_created = Signal(str, int)  # Emits (project_id, quantity) on success

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_image_path: Optional[Path] = None
        self.original_image: Optional[Image.Image] = None
        self.current_mask: Optional[Image.Image] = None
        self._init_ui()

    def _init_ui(self) -> None:
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(18)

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
        orig_frame.setStyleSheet("background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; padding: 10px;")
        orig_vbox = QVBoxLayout(orig_frame)
        orig_title = QLabel("Original Product")
        orig_title.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700; text-transform: uppercase;")
        self.orig_preview_lbl = QLabel("No image loaded")
        self.orig_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.orig_preview_lbl.setMinimumSize(180, 180)
        self.orig_preview_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        orig_vbox.addWidget(orig_title)
        orig_vbox.addWidget(self.orig_preview_lbl, 1)

        # Mask preview frame
        mask_frame = QFrame()
        mask_frame.setStyleSheet("background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; padding: 10px;")
        mask_vbox = QVBoxLayout(mask_frame)
        mask_title = QLabel("AI Cutout (Isolated Product)")
        mask_title.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700; text-transform: uppercase;")
        self.mask_preview_lbl = QLabel("No cutout generated")
        self.mask_preview_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.mask_preview_lbl.setMinimumSize(180, 180)
        self.mask_preview_lbl.setStyleSheet("color: #64748B; font-size: 12px;")
        mask_vbox.addWidget(mask_title)
        mask_vbox.addWidget(self.mask_preview_lbl, 1)

        preview_layout.addWidget(orig_frame)
        preview_layout.addWidget(mask_frame)
        left_box.addLayout(preview_layout)

        # Refine Mask Button
        self.edit_mask_btn = QPushButton("🖌️  Refine Cutout Brush (Optional)...")
        self.edit_mask_btn.setEnabled(False)
        self.edit_mask_btn.setStyleSheet(
            "background-color: #181D29; color: #CBD5E1; border: 1px solid #283347; border-radius: 8px; padding: 8px;"
        )
        self.edit_mask_btn.clicked.connect(self._open_mask_editor)
        left_box.addWidget(self.edit_mask_btn)

        content_layout.addLayout(left_box, 1)

        # Right Column: Project Settings & Controls
        right_box = QVBoxLayout()
        right_box.setSpacing(16)

        # Project Name
        name_group = QGroupBox("Photo Shoot Name")
        name_layout = QVBoxLayout(name_group)
        self.name_edit = QLineEdit("My_Product_Studio")
        name_layout.addWidget(self.name_edit)
        right_box.addWidget(name_group)

        # Output Quantity
        qty_group = QGroupBox("How Many Photos Do You Need?")
        qty_layout = QHBoxLayout(qty_group)
        self.qty_preset = QComboBox()
        self.qty_preset.addItems(["1 (Test Single Shot)", "5 Photos", "10 Photos (Recommended)", "20 Photos", "Custom"])
        self.qty_preset.setCurrentIndex(2)  # 10 Photos
        self.qty_preset.currentTextChanged.connect(self._on_qty_preset_changed)

        self.custom_qty_spin = QSpinBox()
        self.custom_qty_spin.setRange(1, 1000)
        self.custom_qty_spin.setValue(10)
        self.custom_qty_spin.setEnabled(False)

        qty_layout.addWidget(self.qty_preset, 2)
        qty_layout.addWidget(self.custom_qty_spin, 1)
        right_box.addWidget(qty_group)

        # Studio Style
        style_group = QGroupBox("Select Studio Style")
        style_layout = QVBoxLayout(style_group)
        self.style_combo = QComboBox()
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
        self.custom_prompt_edit.setMaximumHeight(65)
        style_layout.addWidget(self.custom_prompt_edit)
        right_box.addWidget(style_group)

        # V3 Quality Mode Selection
        quality_group = QGroupBox("Quality-First Generation Mode")
        quality_layout = QVBoxLayout(quality_group)
        self.quality_mode_combo = QComboBox()
        self.quality_mode_combo.addItems([
            "👑 Maximum Quality (4+ Candidates per Photo + 5 Hard Quality Gates - V3 Recommended)",
            "✨ High Quality (3 Candidates per Photo + AI Quality Gate)",
            "⚡ Standard Quality (1 Candidate per Photo - Faster)",
        ])
        self.quality_mode_combo.setCurrentIndex(0)
        quality_layout.addWidget(self.quality_mode_combo)
        right_box.addWidget(quality_group)

        # V5 4K Enhancement Group
        enhancement_group = QGroupBox("Ultra-HD 4K Enhancement (Optional)")
        enh_layout = QVBoxLayout(enhancement_group)
        enh_layout.setSpacing(8)

        self.enhancement_chk = QCheckBox("✨ Enable 4K Cinema / 2K Ultra-HD Upscaling")
        self.enhancement_chk.setChecked(settings.enable_enhancement)
        enh_layout.addWidget(self.enhancement_chk)

        enh_row = QHBoxLayout()
        self.target_res_combo = QComboBox()
        self.target_res_combo.addItems([
            "4K Cinema (3840px Long Edge - Recommended)",
            "2K Ultra HD (2048px Long Edge)",
            "Original Native Resolution",
        ])
        enh_row.addWidget(QLabel("Target:"))
        enh_row.addWidget(self.target_res_combo)

        self.enh_mode_combo = QComboBox()
        self.enh_mode_combo.addItems([
            "🛡️ Strict Product Protection (Enhance Background Only)",
            "✨ Full-Image AI Super-Resolution (Opt-In)",
        ])
        enh_row.addWidget(QLabel("Mode:"))
        enh_row.addWidget(self.enh_mode_combo)
        enh_layout.addLayout(enh_row)
        right_box.addWidget(enhancement_group)

        # Product Safety Guarantee Card
        badge = QFrame()
        badge.setStyleSheet("background-color: #064E3B; border: 1px solid #059669; border-radius: 8px; padding: 12px;")
        b_layout = QVBoxLayout(badge)
        b_layout.setSpacing(4)
        b_title = QLabel("🛡️  100% ORIGINAL PRODUCT PROTECTION ACTIVE")
        b_title.setStyleSheet("color: #34D399; font-weight: 700; font-size: 11px; letter-spacing: 0.5px;")
        b_desc = QLabel("Your original product photo is protected down to the exact pixel. Only the background is generated and lit.")
        b_desc.setWordWrap(True)
        b_desc.setStyleSheet("color: #D1FAE5; font-size: 11px;")
        b_layout.addWidget(b_title)
        b_layout.addWidget(b_desc)
        right_box.addWidget(badge)

        # Action Button
        self.start_btn = QPushButton("✨  Generate Studio Photos Now")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setStyleSheet(
            "background-color: #6366F1; color: white; padding: 14px; font-weight: 700; font-size: 14px; border-radius: 8px;"
        )
        self.start_btn.setEnabled(False)
        self.start_btn.clicked.connect(self._create_and_start_project)
        right_box.addWidget(self.start_btn)

        content_layout.addLayout(right_box, 1)
        main_layout.addLayout(content_layout)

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
            preview = create_mask_preview(self.original_image, self.current_mask)
            preview.save(project.mask_preview_path, format="PNG")

            # Emit signal to navigate to queue and start processing
            self.project_created.emit(project.id, qty)

        except Exception as e:
            QMessageBox.critical(self, "Project Creation Error", f"Failed to create project: {str(e)}")

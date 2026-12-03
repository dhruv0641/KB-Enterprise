"""AI Models and Hardware status page for RAJA AI Product Studio."""

from __future__ import annotations
import torch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings

class ModelPage(QWidget):
    """AI Models and hardware acceleration status."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        # Header
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        
        h1 = QLabel("AI Models & Hardware")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Overview of local neural models and graphics card acceleration.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        layout.addLayout(header_box)

        # Hardware Info Group
        hw_group = QGroupBox("Graphics Card & Speed Profile")
        hw_layout = QGridLayout(hw_group)
        hw_layout.setSpacing(14)

        cuda_ok = torch.cuda.is_available()
        dev_name = torch.cuda.get_device_name(0) if cuda_ok else "CPU Processing"
        vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2) if cuda_ok else 0.0

        hw_layout.addWidget(QLabel("Primary Graphics Hardware:"), 0, 0)
        lbl_dev = QLabel(dev_name)
        lbl_dev.setStyleSheet("font-weight: 700; color: #818CF8; font-size: 13px;")
        hw_layout.addWidget(lbl_dev, 0, 1)

        hw_layout.addWidget(QLabel("Dedicated Graphics Memory:"), 1, 0)
        lbl_vram = QLabel(f"{vram_gb} GB VRAM")
        lbl_vram.setStyleSheet("font-weight: 700; color: #34D399; font-size: 13px;")
        hw_layout.addWidget(lbl_vram, 1, 1)

        hw_layout.addWidget(QLabel("Memory Optimization:"), 2, 0)
        lbl_mode = QLabel("Low-VRAM Turbo Mode Active (Optimized for RTX 3050)")
        lbl_mode.setStyleSheet("color: #FCD34D; font-weight: 600;")
        hw_layout.addWidget(lbl_mode, 2, 1)

        layout.addWidget(hw_group)

        # Installed Local Models Group
        models_group = QGroupBox("Installed AI Models")
        models_vbox = QVBoxLayout(models_group)
        models_vbox.setSpacing(12)

        # Segmentation Model
        seg_card = QFrame()
        seg_card.setObjectName("ModelCard")
        seg_card.setStyleSheet(
            "QFrame#ModelCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; }"
        )
        seg_layout = QHBoxLayout(seg_card)
        seg_layout.setContentsMargins(14, 12, 14, 12)
        seg_info = QVBoxLayout()
        seg_model_names = {
            "rembg-birefnet": "BiRefNet General soft matting",
            "rembg-isnet": "IS-Net General soft matting",
            "rembg-u2net": "U²-Net legacy cutout",
        }
        seg_t = QLabel(f"Product Cutout Engine ({seg_model_names.get(settings.segmentation_engine, 'BiRefNet')})")
        seg_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        seg_d = QLabel("Configured for soft alpha edges and background-color decontamination; model weights load on first cutout.")
        seg_d.setWordWrap(True)
        seg_d.setStyleSheet("color: #94A3B8; font-size: 12px;")
        seg_info.addWidget(seg_t)
        seg_info.addWidget(seg_d)
        seg_layout.addLayout(seg_info, 1)
        seg_badge = QLabel("CONFIGURED")
        seg_badge.setFixedHeight(26)
        seg_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        seg_badge.setStyleSheet(
            "color: #FCD34D; font-weight: 700; padding: 4px 10px; background-color: #422006; "
            "border: 1px solid #B45309; border-radius: 6px; font-size: 11px;"
        )
        seg_layout.addWidget(seg_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        models_vbox.addWidget(seg_card)

        # Diffusion Model
        diff_card = QFrame()
        diff_card.setObjectName("ModelCard")
        diff_card.setStyleSheet(
            "QFrame#ModelCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; }"
        )
        diff_layout = QHBoxLayout(diff_card)
        diff_layout.setContentsMargins(14, 12, 14, 12)
        diff_info = QVBoxLayout()
        diff_t = QLabel("Local Diffusion Background Generator")
        diff_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        diff_d = QLabel(f"Configured model: {settings.diffusion_model_id}. Weights load on first generation and may need an initial download.")
        diff_d.setWordWrap(True)
        diff_d.setStyleSheet("color: #94A3B8; font-size: 12px;")
        diff_info.addWidget(diff_t)
        diff_info.addWidget(diff_d)
        diff_layout.addLayout(diff_info, 1)
        diff_badge = QLabel("CONFIGURED")
        diff_badge.setFixedHeight(26)
        diff_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        diff_badge.setStyleSheet(
            "color: #FCD34D; font-weight: 700; padding: 4px 10px; background-color: #422006; "
            "border: 1px solid #B45309; border-radius: 6px; font-size: 11px;"
        )
        diff_layout.addWidget(diff_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        models_vbox.addWidget(diff_card)

        # Uniqueness Model
        uniq_card = QFrame()
        uniq_card.setObjectName("ModelCard")
        uniq_card.setStyleSheet(
            "QFrame#ModelCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 8px; }"
        )
        uniq_layout = QHBoxLayout(uniq_card)
        uniq_layout.setContentsMargins(14, 12, 14, 12)
        uniq_info = QVBoxLayout()
        uniq_t = QLabel("Perceptual Diversity & Duplicate Detector")
        uniq_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        uniq_d = QLabel("Ensures every single generated photo in a batch looks distinctly unique and varied")
        uniq_d.setStyleSheet("color: #94A3B8; font-size: 12px;")
        uniq_info.addWidget(uniq_t)
        uniq_info.addWidget(uniq_d)
        uniq_layout.addLayout(uniq_info, 1)
        uniq_badge = QLabel("BUILT-IN")
        uniq_badge.setFixedHeight(26)
        uniq_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        uniq_badge.setStyleSheet(
            "color: #818CF8; font-weight: 700; padding: 4px 10px; background-color: #1E1B4B; "
            "border: 1px solid #4338CA; border-radius: 6px; font-size: 11px;"
        )
        uniq_layout.addWidget(uniq_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        models_vbox.addWidget(uniq_card)

        layout.addWidget(models_group)
        layout.addStretch()

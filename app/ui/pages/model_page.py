"""Model Manager page showing local model checkpoints, hardware allocation, and benchmarks."""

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
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings

class ModelPage(QWidget):
    """Model Manager and hardware capability monitor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(16)

        # Header
        h1 = QLabel("Model Manager & Hardware Diagnostics")
        h1.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        layout.addWidget(h1)

        # Hardware Info Group
        hw_group = QGroupBox("Detected Hardware & Acceleration Profile")
        hw_layout = QGridLayout(hw_group)
        hw_layout.setSpacing(12)

        cuda_ok = torch.cuda.is_available()
        dev_name = torch.cuda.get_device_name(0) if cuda_ok else "CPU Only"
        vram_gb = round(torch.cuda.get_device_properties(0).total_memory / (1024**3), 2) if cuda_ok else 0.0

        hw_layout.addWidget(QLabel("Primary Compute Device:"), 0, 0)
        lbl_dev = QLabel(dev_name)
        lbl_dev.setStyleSheet("font-weight: 600; color: #60A5FA;")
        hw_layout.addWidget(lbl_dev, 0, 1)

        hw_layout.addWidget(QLabel("Dedicated VRAM:"), 1, 0)
        lbl_vram = QLabel(f"{vram_gb} GB GDDR6")
        lbl_vram.setStyleSheet("font-weight: 600; color: #34D399;")
        hw_layout.addWidget(lbl_vram, 1, 1)

        hw_layout.addWidget(QLabel("Memory Strategy:"), 2, 0)
        lbl_mode = QLabel("Low-VRAM Sequential CPU Offload + Attention Slicing (Active)")
        lbl_mode.setStyleSheet("color: #FCD34D;")
        hw_layout.addWidget(lbl_mode, 2, 1)

        layout.addWidget(hw_group)

        # Installed Local Models Group
        models_group = QGroupBox("Registered Local Processing Models")
        models_vbox = QVBoxLayout(models_group)
        models_vbox.setSpacing(10)

        # Segmentation Model
        seg_card = QFrame()
        seg_card.setStyleSheet("background-color: #161A20; border: 1px solid #282D35; border-radius: 6px; padding: 10px;")
        seg_layout = QHBoxLayout(seg_card)
        seg_info = QVBoxLayout()
        seg_t = QLabel("Foreground Segmentation Engine (rembg / U²-Net)")
        seg_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        seg_d = QLabel("Provider: ONNX Runtime | Weights: u2net.onnx | Mode: Alpha isolation")
        seg_d.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        seg_info.addWidget(seg_t)
        seg_info.addWidget(seg_d)
        seg_layout.addLayout(seg_info)
        seg_badge = QLabel("INSTALLED")
        seg_badge.setStyleSheet("color: #34D399; font-weight: 700; padding: 4px 8px; border: 1px solid #059669; border-radius: 4px;")
        seg_layout.addWidget(seg_badge)
        models_vbox.addWidget(seg_card)

        # Diffusion Model
        diff_card = QFrame()
        diff_card.setStyleSheet("background-color: #161A20; border: 1px solid #282D35; border-radius: 6px; padding: 10px;")
        diff_layout = QHBoxLayout(diff_card)
        diff_info = QVBoxLayout()
        diff_t = QLabel("Background Diffusion Generator (Stable Diffusion 1.5)")
        diff_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        diff_d = QLabel("Provider: Hugging Face Diffusers | Precision: float16 | Scheduler: DPM-Solver++")
        diff_d.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        diff_info.addWidget(diff_t)
        diff_info.addWidget(diff_d)
        diff_layout.addLayout(diff_info)
        diff_badge = QLabel("READY")
        diff_badge.setStyleSheet("color: #34D399; font-weight: 700; padding: 4px 8px; border: 1px solid #059669; border-radius: 4px;")
        diff_layout.addWidget(diff_badge)
        models_vbox.addWidget(diff_card)

        # Uniqueness Model
        uniq_card = QFrame()
        uniq_card.setStyleSheet("background-color: #161A20; border: 1px solid #282D35; border-radius: 6px; padding: 10px;")
        uniq_layout = QHBoxLayout(uniq_card)
        uniq_info = QVBoxLayout()
        uniq_t = QLabel("Perceptual Uniqueness Engine (pHash + Exact SHA-256)")
        uniq_t.setStyleSheet("font-weight: 700; color: #FFFFFF;")
        uniq_d = QLabel("Provider: Pure 2D Discrete Cosine Transform (DCT) | 64-bit Hamming Hash")
        uniq_d.setStyleSheet("color: #9CA3AF; font-size: 11px;")
        uniq_info.addWidget(uniq_t)
        uniq_info.addWidget(uniq_d)
        uniq_layout.addLayout(uniq_info)
        uniq_badge = QLabel("BUILT-IN")
        uniq_badge.setStyleSheet("color: #60A5FA; font-weight: 700; padding: 4px 8px; border: 1px solid #2563EB; border-radius: 4px;")
        uniq_layout.addWidget(uniq_badge)
        models_vbox.addWidget(uniq_card)

        layout.addWidget(models_group)
        layout.addStretch()


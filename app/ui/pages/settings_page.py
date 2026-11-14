"""Application settings page with DPAPI-encrypted Gemini API key management for RAJA."""

from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.core.config import settings
from app.services.gemini.secret_storage import secret_manager

class SettingsPage(QWidget):
    """Settings page."""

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
        
        h1 = QLabel("Settings & Preferences")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Configure photo shoot storage, optional Gemini intelligence, and speed optimizations.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        layout.addLayout(header_box)

        # Storage & Paths Group
        paths_group = QGroupBox("Photo Storage & Project Folder")
        paths_form = QFormLayout(paths_group)
        paths_form.setSpacing(12)

        path_row = QHBoxLayout()
        self.data_root_edit = QLineEdit(settings.data_root)
        self.browse_root_btn = QPushButton("Browse...")
        self.browse_root_btn.setStyleSheet(
            "background-color: #1A1F2C; color: #F1F5F9; border: 1px solid #283042; border-radius: 6px; padding: 6px 14px;"
        )
        self.browse_root_btn.clicked.connect(self._browse_data_root)
        path_row.addWidget(self.data_root_edit)
        path_row.addWidget(self.browse_root_btn)
        paths_form.addRow("Projects Directory:", path_row)

        self.min_disk_spin = QSpinBox()
        self.min_disk_spin.setRange(1, 100)
        self.min_disk_spin.setValue(int(settings.min_free_disk_gb))
        self.min_disk_spin.setSuffix(" GB")
        paths_form.addRow("Safety Disk Space Margin:", self.min_disk_spin)

        layout.addWidget(paths_group)

        # Gemini API Intelligence Group
        gemini_group = QGroupBox("Gemini AI (Optional Scene Planning Intelligence)")
        gemini_vbox = QVBoxLayout(gemini_group)
        gemini_vbox.setSpacing(12)

        gemini_info = QLabel(
            "Gemini provides automated product understanding and creative scene planning. "
            "It never alters or distorts your product image. Your API key is encrypted locally via Windows DPAPI."
        )
        gemini_info.setWordWrap(True)
        gemini_info.setStyleSheet("color: #94A3B8; font-size: 12px; line-height: 1.4;")
        gemini_vbox.addWidget(gemini_info)

        gemini_form = QFormLayout()
        self.gemini_enabled_chk = QCheckBox("Enable Gemini Scene Planning")
        self.gemini_enabled_chk.setChecked(settings.gemini_enabled)
        gemini_form.addRow(self.gemini_enabled_chk)

        self.gemini_model_edit = QLineEdit(settings.gemini_model_id)
        gemini_form.addRow("Gemini Model ID:", self.gemini_model_edit)

        key_row = QHBoxLayout()
        self.gemini_key_edit = QLineEdit()
        self.gemini_key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.gemini_key_edit.setPlaceholderText("Paste your Gemini API key (AIzaSy...)")
        
        # Check if key is already saved in DPAPI
        existing_key = secret_manager.get_gemini_api_key()
        if existing_key:
            self.gemini_key_edit.setText("••••••••••••••••••••••••••••••••")
            self.gemini_key_edit.setReadOnly(True)

        self.save_key_btn = QPushButton("Save Key")
        self.save_key_btn.setStyleSheet(
            "background-color: #6366F1; color: white; border-radius: 6px; padding: 6px 14px; font-weight: 600;"
        )
        self.save_key_btn.clicked.connect(self._save_gemini_key)
        
        self.clear_key_btn = QPushButton("Clear Key")
        self.clear_key_btn.setStyleSheet(
            "background-color: #1A1F2C; color: #F87171; border: 1px solid #374151; border-radius: 6px; padding: 6px 14px;"
        )
        self.clear_key_btn.clicked.connect(self._clear_gemini_key)

        key_row.addWidget(self.gemini_key_edit)
        key_row.addWidget(self.save_key_btn)
        key_row.addWidget(self.clear_key_btn)
        gemini_form.addRow("API Key:", key_row)

        gemini_vbox.addLayout(gemini_form)
        layout.addWidget(gemini_group)

        # Hardware & Preservation Group
        hw_group = QGroupBox("Speed & Quality Safeguards")
        hw_form = QFormLayout(hw_group)
        hw_form.setSpacing(12)

        self.low_vram_chk = QCheckBox("Low-VRAM Turbo Mode (Recommended for 4GB RTX 3050)")
        self.low_vram_chk.setChecked(settings.low_vram_mode)
        hw_form.addRow(self.low_vram_chk)

        self.strict_pres_chk = QCheckBox("100% Strict Product Quality Protection (Preserve every foreground pixel)")
        self.strict_pres_chk.setChecked(settings.strict_product_preservation)
        hw_form.addRow(self.strict_pres_chk)

        self.phash_spin = QSpinBox()
        self.phash_spin.setRange(1, 20)
        self.phash_spin.setValue(settings.phash_threshold)
        hw_form.addRow("Background Variety Strictness:", self.phash_spin)

        layout.addWidget(hw_group)

        # Save Settings Button
        self.save_btn = QPushButton("Save Settings")
        self.save_btn.setObjectName("Primary")
        self.save_btn.setStyleSheet(
            "background-color: #6366F1; color: white; padding: 12px 24px; font-weight: 700; border-radius: 8px; font-size: 13px;"
        )
        self.save_btn.clicked.connect(self._save_settings)
        layout.addWidget(self.save_btn)

        layout.addStretch()

    def _browse_data_root(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Select Data Root Directory", self.data_root_edit.text())
        if selected:
            self.data_root_edit.setText(selected)

    def _save_gemini_key(self) -> None:
        key = self.gemini_key_edit.text().strip()
        if not key or key.startswith("•"):
            return
        secret_manager.store_gemini_api_key(key)
        self.gemini_key_edit.setText("••••••••••••••••••••••••••••••••")
        self.gemini_key_edit.setReadOnly(True)
        QMessageBox.information(self, "Key Saved", "Gemini API key has been encrypted and stored securely.")

    def _clear_gemini_key(self) -> None:
        secret_manager.delete_gemini_api_key()
        self.gemini_key_edit.clear()
        self.gemini_key_edit.setReadOnly(False)
        QMessageBox.information(self, "Key Removed", "Stored Gemini API key has been removed.")

    def _save_settings(self) -> None:
        settings.data_root = self.data_root_edit.text().strip()
        settings.min_free_disk_gb = float(self.min_disk_spin.value())
        settings.gemini_enabled = self.gemini_enabled_chk.isChecked()
        settings.gemini_model_id = self.gemini_model_edit.text().strip()
        settings.low_vram_mode = self.low_vram_chk.isChecked()
        settings.strict_product_preservation = self.strict_pres_chk.isChecked()
        settings.phash_threshold = self.phash_spin.value()
        settings.save_to_file()
        QMessageBox.information(self, "Settings Saved", "Your settings have been saved successfully.")

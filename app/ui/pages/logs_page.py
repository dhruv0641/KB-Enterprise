"""Activity and Diagnostic logs page for RAJA AI Product Studio."""

from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.core.paths import default_paths

class LogsPage(QWidget):
    """System activity and diagnostic log viewer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(16)

        # Header
        header = QHBoxLayout()
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        
        h1 = QLabel("Activity & Diagnostics")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Inspect detailed background generation events and system diagnostics.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        header.addLayout(header_box)
        header.addStretch()

        self.log_type_combo = QComboBox()
        self.log_type_combo.addItems(["Studio Activity", "Image Generation"])
        self.log_type_combo.currentIndexChanged.connect(self.reload_logs)

        self.severity_combo = QComboBox()
        self.severity_combo.addItems(["All Levels", "INFO", "WARNING", "ERROR"])
        self.severity_combo.currentIndexChanged.connect(self.reload_logs)

        self.refresh_btn = QPushButton("🔄 Refresh")
        self.refresh_btn.setStyleSheet(
            "background-color: #1A1F2C; color: #F1F5F9; border: 1px solid #2B3346; border-radius: 8px; padding: 8px 14px;"
        )
        self.refresh_btn.clicked.connect(self.reload_logs)

        header.addWidget(QLabel("Log View:"))
        header.addWidget(self.log_type_combo)
        header.addWidget(QLabel("Filter:"))
        header.addWidget(self.severity_combo)
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        # Log viewer container
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(
            "background-color: #0E1119; color: #E2E8F0; font-family: 'Consolas', 'Courier New', monospace; "
            "font-size: 12px; border: 1px solid #1E2332; border-radius: 8px; padding: 12px;"
        )
        layout.addWidget(self.log_text, 1)

    def reload_logs(self) -> None:
        is_gen = (self.log_type_combo.currentIndex() == 1)
        log_file = default_paths.gen_log_file if is_gen else default_paths.app_log_file

        if not log_file.exists():
            self.log_text.setPlainText(f"Log file not yet created: {log_file}")
            return

        filter_level = self.severity_combo.currentText()

        try:
            with open(log_file, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()

            filtered = []
            for line in lines[-1000:]:
                if filter_level == "All Levels" or f"[{filter_level}]" in line:
                    filtered.append(line)

            self.log_text.setPlainText("".join(filtered))
            self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())
        except Exception as e:
            self.log_text.setPlainText(f"Failed to read log file: {e}")

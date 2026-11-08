"""Application logs viewer with severity filtering and live reload."""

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
    """Log viewer page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(14)

        # Header
        header = QHBoxLayout()
        h1 = QLabel("System & Diagnostic Logs")
        h1.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")

        self.log_type_combo = QComboBox()
        self.log_type_combo.addItems(["Application Log", "Generation Log"])
        self.log_type_combo.currentIndexChanged.connect(self.reload_logs)

        self.severity_combo = QComboBox()
        self.severity_combo.addItems(["All Levels", "INFO", "WARNING", "ERROR"])
        self.severity_combo.currentIndexChanged.connect(self.reload_logs)

        self.refresh_btn = QPushButton("Refresh Logs")
        self.refresh_btn.clicked.connect(self.reload_logs)

        header.addWidget(h1)
        header.addStretch()
        header.addWidget(QLabel("Log File:"))
        header.addWidget(self.log_type_combo)
        header.addWidget(QLabel("Filter:"))
        header.addWidget(self.severity_combo)
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        # Terminal
        self.log_text = QPlainTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet(
            "background-color: #0E1013; color: #E5E7EB; font-family: 'Consolas', monospace; font-size: 12px; border: 1px solid #282D35; border-radius: 6px;"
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


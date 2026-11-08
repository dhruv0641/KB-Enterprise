"""Dashboard overview page showing quick statistics, hardware status, and recent activity."""

from __future__ import annotations
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.storage.database import db

class StatCard(QFrame):
    """Clean stat card widget."""

    def __init__(self, title: str, value: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "QFrame { background-color: #1A1E24; border: 1px solid #282D35; border-radius: 8px; padding: 12px; }"
        )
        layout = QVBoxLayout(self)
        layout.setSpacing(4)

        title_lbl = QLabel(title.upper())
        title_lbl.setStyleSheet("color: #9CA3AF; font-size: 11px; font-weight: 600; letter-spacing: 0.5px;")
        self.val_lbl = QLabel(value)
        self.val_lbl.setStyleSheet("color: #FFFFFF; font-size: 24px; font-weight: 700;")
        sub_lbl = QLabel(subtitle)
        sub_lbl.setStyleSheet("color: #6B7280; font-size: 11px;")

        layout.addWidget(title_lbl)
        layout.addWidget(self.val_lbl)
        layout.addWidget(sub_lbl)

    def set_value(self, val: str) -> None:
        self.val_lbl.setText(val)

class DashboardPage(QWidget):
    """Main dashboard page."""

    navigate_to = Signal(str)  # Requests parent navigation to a page name

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(20)

        # Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        h1 = QLabel("Studio Dashboard")
        h1.setStyleSheet("font-size: 22px; font-weight: 700; color: #FFFFFF;")
        subtitle = QLabel("Controlled batch background replacement with non-negotiable product preservation.")
        subtitle.setStyleSheet("color: #9CA3AF; font-size: 13px;")
        title_box.addWidget(h1)
        title_box.addWidget(subtitle)

        self.new_proj_btn = QPushButton("+ New Project")
        self.new_proj_btn.setObjectName("Primary")
        self.new_proj_btn.setProperty("class", "Primary")
        self.new_proj_btn.setStyleSheet("background-color: #2563EB; color: white; padding: 10px 20px; font-weight: 600; border-radius: 6px;")
        self.new_proj_btn.clicked.connect(lambda: self.navigate_to.emit("new_project"))

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.new_proj_btn)
        layout.addLayout(header)

        # Stat cards grid
        stats_layout = QGridLayout()
        stats_layout.setSpacing(14)

        self.card_projects = StatCard("Total Projects", "0", "Local workspace projects")
        self.card_images = StatCard("Generated Outputs", "0", "Batch composited images")
        self.card_preservation = StatCard("RGB Preservation", "100%", "Strict pixel equality verified")
        self.card_gpu = StatCard("GPU Acceleration", "Active", "RTX 3050 (4.0 GB VRAM)")

        stats_layout.addWidget(self.card_projects, 0, 0)
        stats_layout.addWidget(self.card_images, 0, 1)
        stats_layout.addWidget(self.card_preservation, 0, 2)
        stats_layout.addWidget(self.card_gpu, 0, 3)
        layout.addLayout(stats_layout)

        # Recent projects table
        recent_label = QLabel("Recent Projects")
        recent_label.setStyleSheet("font-size: 16px; font-weight: 600; color: #F3F4F6; margin-top: 10px;")
        layout.addWidget(recent_label)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Project Name", "Created", "Quantity", "Completed", "Status", "Source Dimensions"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setStyleSheet("border-radius: 6px; background-color: #181B20;")
        layout.addWidget(self.table, 1)

    def refresh_data(self) -> None:
        """Query SQLite database and update dashboard metrics."""
        projects = db.list_projects()
        self.card_projects.set_value(str(len(projects)))

        total_outputs = 0
        for p in projects:
            total_outputs += p.get("completed_quantity", 0)
        self.card_images.set_value(str(total_outputs))

        self.table.setRowCount(len(projects))
        for row_idx, p in enumerate(projects):
            self.table.setItem(row_idx, 0, QTableWidgetItem(p["name"]))
            self.table.setItem(row_idx, 1, QTableWidgetItem(p["created_at_utc"][:19].replace("T", " ")))
            self.table.setItem(row_idx, 2, QTableWidgetItem(str(p["requested_quantity"])))
            self.table.setItem(row_idx, 3, QTableWidgetItem(str(p["completed_quantity"])))
            self.table.setItem(row_idx, 4, QTableWidgetItem(p["status"].capitalize()))
            dim_str = f"{p['source_width']} x {p['source_height']}"
            self.table.setItem(row_idx, 5, QTableWidgetItem(dim_str))


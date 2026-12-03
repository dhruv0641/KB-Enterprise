"""Dashboard overview page for RAJA AI Product Studio with simple language and modern metrics."""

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
    """Modern metric card with clean typography and subtle borders."""

    def __init__(self, title: str, value: str, subtitle: str = "", accent_color: str = "#6366F1", parent=None):
        super().__init__(parent)
        self.setObjectName("StatCard")
        self.setStyleSheet(
            "QFrame#StatCard { background-color: #121520; border: 1px solid #1E2332; border-radius: 10px; }"
            "QFrame#StatCard:hover { border-color: #2D374D; background-color: #151926; }"
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(6)

        title_lbl = QLabel(title.upper())
        title_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 700; letter-spacing: 0.8px;")
        
        self.val_lbl = QLabel(value)
        self.val_lbl.setStyleSheet(f"color: #FFFFFF; font-size: 26px; font-weight: 800; font-family: 'Segoe UI', sans-serif;")
        
        sub_lbl = QLabel(subtitle)
        sub_lbl.setStyleSheet("color: #64748B; font-size: 12px; font-weight: 400;")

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
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(22)

        # Header Hero
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(4)
        
        h1 = QLabel("Welcome to RAJA Studio")
        h1.setStyleSheet("font-size: 24px; font-weight: 800; color: #FFFFFF; letter-spacing: -0.5px;")
        
        subtitle = QLabel("Create high-converting, studio-grade product photos with automated AI backgrounds in seconds.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        title_box.addWidget(h1)
        title_box.addWidget(subtitle)

        self.new_proj_btn = QPushButton("✨  Create New Photos")
        self.new_proj_btn.setObjectName("Primary")
        self.new_proj_btn.setProperty("class", "Primary")
        self.new_proj_btn.setStyleSheet(
            "background-color: #6366F1; color: white; padding: 12px 22px; font-weight: 700; font-size: 13px; border-radius: 8px;"
        )
        self.new_proj_btn.clicked.connect(lambda: self.navigate_to.emit("new_project"))

        header.addLayout(title_box)
        header.addStretch()
        header.addWidget(self.new_proj_btn)
        layout.addLayout(header)

        # Stat cards grid
        stats_layout = QGridLayout()
        stats_layout.setSpacing(16)

        self.card_projects = StatCard("Projects", "0", "Total product photo shoots")
        self.card_images = StatCard("Photos Created", "0", "Finished studio composites ready to use")
        self.card_preservation = StatCard("Product Safety", "100%", "Original product is never altered or distorted")
        self.card_gpu = StatCard("AI Speed", "Fast", "Hardware accelerated with RTX 3050")

        stats_layout.addWidget(self.card_projects, 0, 0)
        stats_layout.addWidget(self.card_images, 0, 1)
        stats_layout.addWidget(self.card_preservation, 0, 2)
        stats_layout.addWidget(self.card_gpu, 0, 3)
        layout.addLayout(stats_layout)

        # Recent projects table section
        table_header_row = QHBoxLayout()
        recent_label = QLabel("Recent Photo Shoots")
        recent_label.setStyleSheet("font-size: 16px; font-weight: 700; color: #F1F5F9; margin-top: 10px;")
        
        view_all_btn = QPushButton("View All Projects →")
        view_all_btn.setStyleSheet(
            "background: transparent; color: #818CF8; border: none; font-size: 12px; font-weight: 600; text-align: right;"
        )
        view_all_btn.clicked.connect(lambda: self.navigate_to.emit("gallery"))
        
        table_header_row.addWidget(recent_label)
        table_header_row.addStretch()
        table_header_row.addWidget(view_all_btn)
        layout.addLayout(table_header_row)

        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Product Name", "Date Created", "Requested", "Completed", "Status", "Resolution"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setStyleSheet(
            "QTableWidget { border-radius: 8px; background-color: #11141E; border: 1px solid #1E2330; }"
            "QTableWidget::item { padding: 10px 8px; }"
        )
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
            # Clean up display name if it's a long web filename
            display_name = p["name"]
            if len(display_name) > 36:
                display_name = display_name[:32] + "..."

            self.table.setItem(row_idx, 0, QTableWidgetItem(display_name))
            
            # Format clean date (e.g. 2026-11-08 12:15)
            created_str = p["created_at_utc"][:16].replace("T", " ")
            self.table.setItem(row_idx, 1, QTableWidgetItem(created_str))
            
            self.table.setItem(row_idx, 2, QTableWidgetItem(f"{p['requested_quantity']} photos"))
            self.table.setItem(row_idx, 3, QTableWidgetItem(f"{p['completed_quantity']} ready"))
            
            status_text = p["status"].capitalize()
            if status_text.lower() == "completed":
                status_text = "✅ Ready"
            elif status_text.lower() == "running":
                status_text = "⚡ Generating"
            
            self.table.setItem(row_idx, 4, QTableWidgetItem(status_text))
            
            dim_str = f"{p['source_width']} × {p['source_height']}"
            self.table.setItem(row_idx, 5, QTableWidgetItem(dim_str))

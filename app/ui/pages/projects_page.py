"""Projects management page for RAJA AI Product Studio."""

from __future__ import annotations
import os
from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.storage.database import db

class ProjectsPage(QWidget):
    """Lists all saved local projects."""

    view_gallery = Signal(str)  # Emits project_id
    resume_project = Signal(str)  # Emits project_id

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()

    def _init_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 24, 32, 24)
        layout.setSpacing(18)

        # Header
        header = QHBoxLayout()
        header_box = QVBoxLayout()
        header_box.setSpacing(4)
        
        h1 = QLabel("My Projects")
        h1.setStyleSheet("font-size: 22px; font-weight: 800; color: #FFFFFF;")
        
        subtitle = QLabel("Browse your previous photoshoot sessions and access generated images.")
        subtitle.setStyleSheet("color: #94A3B8; font-size: 13px;")
        
        header_box.addWidget(h1)
        header_box.addWidget(subtitle)
        header.addLayout(header_box)
        header.addStretch()

        self.refresh_btn = QPushButton("🔄  Refresh")
        self.refresh_btn.setStyleSheet(
            "background-color: #1A1F2C; color: #F1F5F9; border: 1px solid #283042; border-radius: 8px; padding: 8px 16px;"
        )
        self.refresh_btn.clicked.connect(self.load_projects)
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels([
            "Photo Shoot Name", "Date Created", "Total Photos", "Ready", "Status", "Actions"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setStyleSheet(
            "QTableWidget { border-radius: 8px; background-color: #11141E; border: 1px solid #1E2330; }"
            "QTableWidget::item { padding: 10px 8px; }"
        )
        layout.addWidget(self.table, 1)

    def load_projects(self) -> None:
        projects = db.list_projects()
        self.table.setRowCount(len(projects))

        for row, p in enumerate(projects):
            p_id = p["id"]
            name_display = p["name"]
            if len(name_display) > 36:
                name_display = name_display[:32] + "..."

            self.table.setItem(row, 0, QTableWidgetItem(name_display))
            
            created_str = p["created_at_utc"][:16].replace("T", " ")
            self.table.setItem(row, 1, QTableWidgetItem(created_str))
            
            self.table.setItem(row, 2, QTableWidgetItem(f"{p['requested_quantity']} photos"))
            self.table.setItem(row, 3, QTableWidgetItem(f"{p['completed_quantity']} ready"))
            
            status_text = p["status"].capitalize()
            if status_text.lower() == "completed":
                status_text = "✅ Ready"
            elif status_text.lower() == "running":
                status_text = "⚡ Generating"
            self.table.setItem(row, 4, QTableWidgetItem(status_text))

            # Action buttons cell
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(6)

            gallery_btn = QPushButton("🖼️ Gallery")
            gallery_btn.setStyleSheet(
                "background-color: #6366F1; color: white; border: none; border-radius: 6px; padding: 4px 10px; font-weight: 600;"
            )
            gallery_btn.clicked.connect(lambda _, pid=p_id: self.view_gallery.emit(pid))

            folder_btn = QPushButton("📁 Folder")
            folder_btn.setStyleSheet(
                "background-color: #1E2330; color: #CBD5E1; border: 1px solid #2B3346; border-radius: 6px; padding: 4px 10px;"
            )
            folder_btn.clicked.connect(lambda _, path=p["source_path"]: self._open_folder(path))

            action_layout.addWidget(gallery_btn)
            action_layout.addWidget(folder_btn)
            self.table.setCellWidget(row, 5, action_widget)

    def _open_folder(self, source_path_str: str) -> None:
        proj_dir = Path(source_path_str).parent.parent
        if proj_dir.exists():
            os.startfile(str(proj_dir))
        else:
            QMessageBox.warning(self, "Folder Not Found", f"Project directory does not exist: {proj_dir}")

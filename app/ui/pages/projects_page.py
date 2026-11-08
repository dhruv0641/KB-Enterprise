"""Projects management page: listing, filtering, reopening, and viewing project galleries."""

from __future__ import annotations
import os
import subprocess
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

from app.services.project_service import project_service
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
        layout.setContentsMargins(28, 20, 28, 20)
        layout.setSpacing(16)

        # Header
        header = QHBoxLayout()
        h1 = QLabel("Projects")
        h1.setStyleSheet("font-size: 20px; font-weight: 700; color: #FFFFFF;")
        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.load_projects)

        header.addWidget(h1)
        header.addStretch()
        header.addWidget(self.refresh_btn)
        layout.addLayout(header)

        # Table
        self.table = QTableWidget()
        self.table.setColumnCount(7)
        self.table.setHorizontalHeaderLabels([
            "ID", "Name", "Created", "Quantity", "Completed", "Status", "Actions"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        layout.addWidget(self.table, 1)

    def load_projects(self) -> None:
        projects = db.list_projects()
        self.table.setRowCount(len(projects))

        for row, p in enumerate(projects):
            p_id = p["id"]
            self.table.setItem(row, 0, QTableWidgetItem(p_id))
            self.table.setItem(row, 1, QTableWidgetItem(p["name"]))
            self.table.setItem(row, 2, QTableWidgetItem(p["created_at_utc"][:19].replace("T", " ")))
            self.table.setItem(row, 3, QTableWidgetItem(str(p["requested_quantity"])))
            self.table.setItem(row, 4, QTableWidgetItem(str(p["completed_quantity"])))
            self.table.setItem(row, 5, QTableWidgetItem(p["status"].capitalize()))

            # Action buttons cell
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(4, 2, 4, 2)
            action_layout.setSpacing(6)

            gallery_btn = QPushButton("Gallery")
            gallery_btn.clicked.connect(lambda _, pid=p_id: self.view_gallery.emit(pid))

            folder_btn = QPushButton("Folder")
            folder_btn.clicked.connect(lambda _, path=p["source_path"]: self._open_folder(path))

            action_layout.addWidget(gallery_btn)
            action_layout.addWidget(folder_btn)
            self.table.setCellWidget(row, 6, action_widget)

    def _open_folder(self, source_path_str: str) -> None:
        proj_dir = Path(source_path_str).parent.parent
        if proj_dir.exists():
            os.startfile(str(proj_dir))
        else:
            QMessageBox.warning(self, "Folder Not Found", f"Project directory does not exist: {proj_dir}")


"""Main application window with sidebar navigation and page stack."""

from __future__ import annotations
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.pages.dashboard_page import DashboardPage
from app.ui.pages.gallery_page import GalleryPage
from app.ui.pages.logs_page import LogsPage
from app.ui.pages.model_page import ModelPage
from app.ui.pages.new_project_page import NewProjectPage
from app.ui.pages.projects_page import ProjectsPage
from app.ui.pages.queue_page import QueuePage
from app.ui.pages.settings_page import SettingsPage
from app.ui.theme import STUDIO_STYLE

class MainWindow(QMainWindow):
    """Main window for Product Background Studio."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Product Background Studio — Enterprise Desktop Edition")
        self.resize(1280, 820)
        self.setMinimumSize(1024, 680)

        self._init_ui()
        self.setStyleSheet(STUDIO_STYLE)

    def _init_ui(self) -> None:
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # Left Sidebar Frame
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(12, 16, 12, 16)
        sidebar_layout.setSpacing(6)

        # Brand / App Title
        brand_lbl = QLabel("PRODUCT\nBACKGROUND\nSTUDIO")
        brand_lbl.setStyleSheet("color: #FFFFFF; font-size: 13px; font-weight: 800; letter-spacing: 1px; line-height: 1.2; margin-bottom: 12px; margin-left: 6px;")
        sidebar_layout.addWidget(brand_lbl)

        # Navigation Buttons Group
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)

        self.btn_dashboard = self._create_nav_btn("  Dashboard", 0)
        self.btn_new_proj = self._create_nav_btn("  + New Project", 1)
        self.btn_projects = self._create_nav_btn("  Projects", 2)
        self.btn_queue = self._create_nav_btn("  Processing Queue", 3)
        self.btn_gallery = self._create_nav_btn("  Output Gallery", 4)
        self.btn_models = self._create_nav_btn("  Model Manager", 5)
        self.btn_settings = self._create_nav_btn("  Settings", 6)
        self.btn_logs = self._create_nav_btn("  Logs / Diagnostics", 7)

        for btn in [
            self.btn_dashboard,
            self.btn_new_proj,
            self.btn_projects,
            self.btn_queue,
            self.btn_gallery,
            self.btn_models,
            self.btn_settings,
            self.btn_logs,
        ]:
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()

        # Footer hardware indicator
        gpu_badge = QLabel("RTX 3050 (4GB) Active")
        gpu_badge.setStyleSheet("color: #34D399; font-size: 11px; font-weight: 600; padding: 6px; background-color: #121418; border-radius: 4px; border: 1px solid #1E232B;")
        sidebar_layout.addWidget(gpu_badge)

        root_layout.addWidget(sidebar)

        # Right Content: Stacked Widget
        self.stack = QStackedWidget()

        # Instantiate Pages
        self.page_dashboard = DashboardPage()
        self.page_new_project = NewProjectPage()
        self.page_projects = ProjectsPage()
        self.page_queue = QueuePage()
        self.page_gallery = GalleryPage()
        self.page_models = ModelPage()
        self.page_settings = SettingsPage()
        self.page_logs = LogsPage()

        self.stack.addWidget(self.page_dashboard)   # 0
        self.stack.addWidget(self.page_new_project) # 1
        self.stack.addWidget(self.page_projects)    # 2
        self.stack.addWidget(self.page_queue)       # 3
        self.stack.addWidget(self.page_gallery)     # 4
        self.stack.addWidget(self.page_models)      # 5
        self.stack.addWidget(self.page_settings)    # 6
        self.stack.addWidget(self.page_logs)        # 7

        root_layout.addWidget(self.stack, 1)

        # Wire Inter-Page Signals
        self.page_dashboard.navigate_to.connect(self._handle_navigation_request)
        self.page_new_project.project_created.connect(self._on_project_created)
        self.page_projects.view_gallery.connect(self._view_project_gallery)

        # Default Page
        self.btn_dashboard.setChecked(True)
        self.stack.setCurrentIndex(0)

    def _create_nav_btn(self, text: str, page_index: int) -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setCheckable(True)
        btn.setSizePolicy(btn.sizePolicy().horizontalPolicy(), btn.sizePolicy().verticalPolicy())
        btn.setMinimumHeight(38)
        btn.setProperty("class", "NavButton")
        btn.clicked.connect(lambda: self.switch_page(page_index))
        self.nav_group.addButton(btn, page_index)
        return btn

    def switch_page(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        btn = self.nav_group.button(index)
        if btn:
            btn.setChecked(True)

        # Refresh page data on navigation
        if index == 0:
            self.page_dashboard.refresh_data()
        elif index == 2:
            self.page_projects.load_projects()
        elif index == 4:
            self.page_gallery.load_projects()
        elif index == 7:
            self.page_logs.reload_logs()

    def _handle_navigation_request(self, target: str) -> None:
        if target == "new_project":
            self.switch_page(1)
        elif target == "gallery":
            self.switch_page(4)

    def _on_project_created(self, project_id: str, quantity: int) -> None:
        # Navigate to Processing Queue and begin batch execution
        self.switch_page(3)
        self.page_queue.start_batch(project_id)

    def _view_project_gallery(self, project_id: str) -> None:
        self.switch_page(4)
        self.page_gallery.load_projects(select_project_id=project_id)


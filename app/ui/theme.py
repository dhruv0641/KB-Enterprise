"""Modern professional dark theme stylesheet and styling tokens."""

STUDIO_STYLE = """
QMainWindow {
    background-color: #121418;
    color: #E1E4EA;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
    font-size: 13px;
}

QWidget {
    background-color: #121418;
    color: #E1E4EA;
    selection-background-color: #3B82F6;
    selection-color: #FFFFFF;
}

QFrame#Sidebar {
    background-color: #181B20;
    border-right: 1px solid #282D35;
    min-width: 210px;
    max-width: 230px;
}

QToolButton.NavButton {
    background-color: transparent;
    color: #9CA3AF;
    border: none;
    border-radius: 6px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
}

QToolButton.NavButton:hover {
    background-color: #22262E;
    color: #FFFFFF;
}

QToolButton.NavButton:checked {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

QPushButton {
    background-color: #262B33;
    color: #FFFFFF;
    border: 1px solid #374151;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #323842;
    border-color: #4B5563;
}

QPushButton:pressed {
    background-color: #1E2229;
}

QPushButton.Primary {
    background-color: #2563EB;
    border: 1px solid #3B82F6;
}

QPushButton.Primary:hover {
    background-color: #1D4ED8;
    border-color: #60A5FA;
}

QPushButton.Success {
    background-color: #059669;
    border: 1px solid #10B981;
}

QPushButton.Success:hover {
    background-color: #047857;
}

QPushButton.Danger {
    background-color: #DC2626;
    border: 1px solid #EF4444;
}

QPushButton.Danger:hover {
    background-color: #B91C1C;
}

QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background-color: #1C2026;
    color: #F3F4F6;
    border: 1px solid #2F3642;
    border-radius: 6px;
    padding: 6px 10px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #3B82F6;
    background-color: #21262E;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QProgressBar {
    background-color: #1F242C;
    border: 1px solid #2F3642;
    border-radius: 4px;
    text-align: center;
    color: #FFFFFF;
    height: 18px;
}

QProgressBar::chunk {
    background-color: #3B82F6;
    border-radius: 3px;
}

QTableWidget, QTreeWidget, QListWidget {
    background-color: #181B20;
    border: 1px solid #282D35;
    border-radius: 6px;
    gridline-color: #22262E;
}

QHeaderView::section {
    background-color: #1F242C;
    color: #9CA3AF;
    padding: 6px;
    border: none;
    border-bottom: 1px solid #282D35;
    font-weight: 600;
}

QScrollBar:vertical {
    background-color: #121418;
    width: 10px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #2A303B;
    border-radius: 5px;
    min-height: 20px;
}

QScrollBar::handle:vertical:hover {
    background-color: #3B4352;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QGroupBox {
    border: 1px solid #282D35;
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 14px;
    font-weight: 600;
    color: #9CA3AF;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 8px;
    color: #60A5FA;
}
"""


"""Modern, sleek, premium dark theme stylesheet and UI design tokens for RAJA AI Product Studio."""

from __future__ import annotations

RAJA_STYLE = """
/* Global Window & Font Settings */
QMainWindow {
    background-color: #0B0D13;
    color: #F1F5F9;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, "Helvetica Neue", sans-serif;
    font-size: 13px;
}

QWidget {
    background-color: #0B0D13;
    color: #E2E8F0;
    selection-background-color: #6366F1;
    selection-color: #FFFFFF;
}

/* Sidebar Navigation */
QFrame#Sidebar {
    background-color: #11141D;
    border-right: 1px solid #1E2330;
    min-width: 220px;
    max-width: 240px;
}

QToolButton.NavButton {
    background-color: transparent;
    color: #94A3B8;
    border: none;
    border-radius: 8px;
    padding: 10px 14px;
    text-align: left;
    font-size: 13px;
    font-weight: 500;
    margin: 1px 0px;
}

QToolButton.NavButton:hover {
    background-color: #1A1F2C;
    color: #F8FAFC;
}

QToolButton.NavButton:checked {
    background-color: #6366F1;
    color: #FFFFFF;
    font-weight: 600;
}

/* Standard & Primary Buttons */
QPushButton {
    background-color: #1A1E29;
    color: #F1F5F9;
    border: 1px solid #2B3346;
    border-radius: 8px;
    padding: 8px 16px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #242B3B;
    border-color: #3E4962;
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #161A24;
}

QPushButton:disabled {
    background-color: #13161F;
    color: #4B5563;
    border-color: #1E2330;
}

QPushButton.Primary, QPushButton#Primary {
    background-color: #6366F1;
    color: #FFFFFF;
    border: 1px solid #818CF8;
    font-weight: 600;
}

QPushButton.Primary:hover, QPushButton#Primary:hover {
    background-color: #4F46E5;
    border-color: #A5B4FC;
}

QPushButton.Primary:pressed, QPushButton#Primary:pressed {
    background-color: #4338CA;
}

QPushButton.Success {
    background-color: #059669;
    color: #FFFFFF;
    border: 1px solid #10B981;
    font-weight: 600;
}

QPushButton.Success:hover {
    background-color: #047857;
}

QPushButton.Danger {
    background-color: #DC2626;
    color: #FFFFFF;
    border: 1px solid #EF4444;
    font-weight: 600;
}

QPushButton.Danger:hover {
    background-color: #B91C1C;
}

/* Input Fields & Controls */
QLineEdit, QTextEdit, QPlainTextEdit, QSpinBox, QComboBox {
    background-color: #141722;
    color: #F8FAFC;
    border: 1px solid #262D3D;
    border-radius: 8px;
    padding: 8px 12px;
    font-size: 13px;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #6366F1;
    background-color: #181C2A;
}

QComboBox {
    padding-right: 24px;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #161A26;
    border: 1px solid #283042;
    selection-background-color: #6366F1;
    selection-color: #FFFFFF;
    color: #F1F5F9;
    padding: 4px;
    border-radius: 6px;
}

/* Smooth Progress Bar */
QProgressBar {
    background-color: #141722;
    border: 1px solid #232938;
    border-radius: 8px;
    text-align: center;
    color: #FFFFFF;
    font-weight: 600;
    font-size: 12px;
    height: 22px;
}

QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #6366F1, stop:1 #8B5CF6);
    border-radius: 7px;
}

/* Tables */
QTableWidget, QTreeWidget, QListWidget {
    background-color: #11141E;
    border: 1px solid #1E2330;
    border-radius: 8px;
    gridline-color: #1A1F2C;
    outline: none;
}

QTableWidget::item {
    padding: 8px;
    border-bottom: 1px solid #181C26;
}

QTableWidget::item:selected {
    background-color: #1E2436;
    color: #FFFFFF;
}

QHeaderView::section {
    background-color: #151924;
    color: #94A3B8;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #1E2330;
    font-weight: 600;
    font-size: 12px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

/* Scrollbars */
QScrollBar:vertical {
    background-color: transparent;
    width: 8px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #262D3D;
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background-color: #3B465E;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: transparent;
    height: 8px;
    margin: 0;
}

QScrollBar::handle:horizontal {
    background-color: #262D3D;
    border-radius: 4px;
    min-width: 24px;
}

/* Group Boxes / Cards */
QGroupBox {
    border: 1px solid #1E2330;
    border-radius: 10px;
    margin-top: 14px;
    padding: 18px 14px 14px 14px;
    font-weight: 600;
    font-size: 13px;
    color: #E2E8F0;
    background-color: #121520;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 10px;
    color: #A5B4FC;
    font-weight: 600;
}

/* Checkboxes */
QCheckBox {
    spacing: 8px;
    color: #E2E8F0;
    font-size: 13px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid #2B3346;
    border-radius: 4px;
    background-color: #141722;
}

QCheckBox::indicator:hover {
    border-color: #6366F1;
}

QCheckBox::indicator:checked {
    background-color: #6366F1;
    border-color: #818CF8;
    image: none;
}
"""

# Alias for backwards compatibility
STUDIO_STYLE = RAJA_STYLE

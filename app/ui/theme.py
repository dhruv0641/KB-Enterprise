"""Modern, sleek, premium dark theme stylesheet and UI design tokens for RAJA AI Product Studio."""

from __future__ import annotations
from typing import Optional
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QScrollArea,
    QTextEdit,
    QWidget,
)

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

QLabel, QCheckBox, QRadioButton {
    background-color: transparent;
    border: none;
}

QScrollArea {
    background-color: transparent;
    border: none;
}

QScrollArea > QWidget > QWidget {
    background-color: transparent;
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
QLineEdit, QSpinBox, QComboBox {
    background-color: #141722;
    color: #F8FAFC;
    border: 1px solid #262D3D;
    border-radius: 8px;
    padding: 6px 10px;
    min-height: 22px;
    font-size: 13px;
}

QTextEdit, QPlainTextEdit {
    background-color: #141722;
    color: #F8FAFC;
    border: 1px solid #262D3D;
    border-radius: 8px;
    padding: 6px 10px;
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
    background-color: #0E1119;
    width: 10px;
    border-radius: 5px;
    margin: 2px 0 2px 2px;
}

QScrollBar::handle:vertical {
    background-color: #334155;
    border-radius: 4px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background-color: #6366F1;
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
    margin-top: 12px;
    padding: 16px 12px 12px 12px;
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
    width: 16px;
    height: 16px;
    border: 2px solid #475569;
    border-radius: 4px;
    background-color: #0F172A;
}

QCheckBox::indicator:hover {
    border-color: #818CF8;
}

QCheckBox::indicator:checked {
    background-color: #6366F1;
    border: 3px solid #E0E7FF;
}
"""

# Alias for backwards compatibility
STUDIO_STYLE = RAJA_STYLE


class ScrollWheelGuard(QObject):
    """Forwards unfocused mouse-wheel scrolling to the enclosing QScrollArea without mutating fields."""

    def __init__(self, scroll_area: Optional[QScrollArea] = None, parent: Optional[QObject] = None) -> None:
        super().__init__(parent or scroll_area)
        self.scroll_area = scroll_area

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.Wheel:
            return False

        # QAbstractScrollArea widgets (like QTextEdit) deliver wheel events to their viewport child.
        owner = obj.parent() if obj.objectName() == "qt_scrollarea_viewport" else obj
        if isinstance(owner, QComboBox) and owner.view().isVisible():
            return False
        if isinstance(owner, QTextEdit) and owner.verticalScrollBar().maximum() > 0:
            return False

        if self.scroll_area is not None:
            forwarded = QWheelEvent(
                event.position(),
                event.globalPosition(),
                event.pixelDelta(),
                event.angleDelta(),
                event.buttons(),
                event.modifiers(),
                event.phase(),
                event.inverted(),
                event.source(),
            )
            QApplication.sendEvent(self.scroll_area.viewport(), forwarded)

        event.ignore()
        return True


def install_scroll_wheel_guard(
    scroll_area: Optional[QScrollArea],
    *widgets: QWidget,
    parent: Optional[QObject] = None,
) -> ScrollWheelGuard:
    """Install wheel protection so scrolling passes through inputs to scroll_area without changing values."""
    guard = ScrollWheelGuard(scroll_area=scroll_area, parent=parent or scroll_area)
    for widget in widgets:
        if isinstance(widget, (QComboBox, QAbstractSpinBox)):
            widget.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        widget.installEventFilter(guard)
        if isinstance(widget, QTextEdit) and widget.viewport() is not None:
            widget.viewport().installEventFilter(guard)
    return guard

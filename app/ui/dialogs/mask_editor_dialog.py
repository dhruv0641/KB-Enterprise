"""Interactive manual mask editor dialog for fine-grained boundary refinement."""

from __future__ import annotations
import copy
from typing import List, Optional
import numpy as np
from PIL import Image, ImageDraw
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

class MaskCanvas(QWidget):
    """Drawing canvas for mask brush adjustments."""

    def __init__(self, original_img: Image.Image, initial_mask: Image.Image, parent=None):
        super().__init__(parent)
        self.original_img = original_img.convert("RGB")
        self.mask_img = initial_mask.convert("L").resize(self.original_img.size)

        self.brush_size = 25
        self.brush_mode = "add"  # "add" (paint 255) or "erase" (paint 0)
        self.show_checkerboard = True

        # Undo stack (stores PIL Image copies of mask)
        self.undo_stack: List[Image.Image] = [self.mask_img.copy()]
        self.redo_stack: List[Image.Image] = []

        self.last_point: Optional[QPoint] = None
        self.drawing = False

        self.setMinimumSize(400, 400)
        self._update_display()

    def set_brush_size(self, size: int) -> None:
        self.brush_size = size

    def set_brush_mode(self, mode: str) -> None:
        self.brush_mode = mode

    def set_checkerboard(self, enabled: bool) -> None:
        self.show_checkerboard = enabled
        self._update_display()

    def undo(self) -> None:
        if len(self.undo_stack) > 1:
            self.redo_stack.append(self.undo_stack.pop())
            self.mask_img = self.undo_stack[-1].copy()
            self._update_display()

    def redo(self) -> None:
        if self.redo_stack:
            item = self.redo_stack.pop()
            self.undo_stack.append(item.copy())
            self.mask_img = item.copy()
            self._update_display()

    def reset_mask(self, original_mask: Image.Image) -> None:
        self.mask_img = original_mask.convert("L").resize(self.original_img.size)
        self.undo_stack.append(self.mask_img.copy())
        self.redo_stack.clear()
        self._update_display()

    def _update_display(self) -> None:
        # Generate composite for preview
        fg_arr = np.array(self.original_img)
        mask_arr = np.array(self.mask_img)

        h, w = mask_arr.shape
        rgba = np.zeros((h, w, 4), dtype=np.uint8)
        rgba[:, :, :3] = fg_arr
        rgba[:, :, 3] = mask_arr

        qimg = QImage(rgba.data, w, h, 4 * w, QImage.Format.Format_RGBA8888)
        self.display_pixmap = QPixmap.fromImage(qimg)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.drawing = True
            self.last_point = self._canvas_pos(event.position().toPoint())
            self._apply_brush(self.last_point)

    def mouseMoveEvent(self, event):
        if self.drawing and self.last_point:
            cur_pos = self._canvas_pos(event.position().toPoint())
            self._apply_brush_line(self.last_point, cur_pos)
            self.last_point = cur_pos

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.drawing:
            self.drawing = False
            self.last_point = None
            self.undo_stack.append(self.mask_img.copy())
            self.redo_stack.clear()
            if len(self.undo_stack) > 30:
                self.undo_stack.pop(0)

    def _canvas_pos(self, widget_pos: QPoint) -> QPoint:
        # Account for aspect ratio scaling inside widget
        scale = min(self.width() / self.mask_img.width, self.height() / self.mask_img.height)
        scaled_w = int(self.mask_img.width * scale)
        scaled_h = int(self.mask_img.height * scale)
        offset_x = (self.width() - scaled_w) // 2
        offset_y = (self.height() - scaled_h) // 2

        x = int((widget_pos.x() - offset_x) / scale)
        y = int((widget_pos.y() - offset_y) / scale)
        return QPoint(max(0, min(self.mask_img.width - 1, x)), max(0, min(self.mask_img.height - 1, y)))

    def _apply_brush(self, pt: QPoint) -> None:
        draw = ImageDraw.Draw(self.mask_img)
        r = self.brush_size // 2
        color = 255 if self.brush_mode == "add" else 0
        draw.ellipse([pt.x() - r, pt.y() - r, pt.x() + r, pt.y() + r], fill=color)
        self._update_display()

    def _apply_brush_line(self, p1: QPoint, p2: QPoint) -> None:
        draw = ImageDraw.Draw(self.mask_img)
        color = 255 if self.brush_mode == "add" else 0
        draw.line([p1.x(), p1.y(), p2.x(), p2.y()], fill=color, width=self.brush_size)
        r = self.brush_size // 2
        draw.ellipse([p2.x() - r, p2.y() - r, p2.x() + r, p2.y() + r], fill=color)
        self._update_display()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(24, 27, 32))

        scale = min(self.width() / self.mask_img.width, self.height() / self.mask_img.height)
        scaled_w = int(self.mask_img.width * scale)
        scaled_h = int(self.mask_img.height * scale)
        offset_x = (self.width() - scaled_w) // 2
        offset_y = (self.height() - scaled_h) // 2

        # Draw checkerboard background if enabled
        if self.show_checkerboard:
            step = 16
            for y in range(offset_y, offset_y + scaled_h, step):
                for x in range(offset_x, offset_x + scaled_w, step):
                    c = 45 if ((x // step) + (y // step)) % 2 == 0 else 32
                    painter.fillRect(x, y, step, step, QColor(c, c, c))

        scaled_pixmap = self.display_pixmap.scaled(
            scaled_w, scaled_h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        painter.drawPixmap(offset_x, offset_y, scaled_pixmap)

class MaskEditorDialog(QDialog):
    """Dialog allowing the user to inspect and edit the foreground segmentation mask."""

    def __init__(self, original_img: Image.Image, initial_mask: Image.Image, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mask Editor — Refine Product Foreground")
        self.resize(950, 700)
        self.initial_mask = initial_mask.copy()

        layout = QVBoxLayout(self)

        # Toolbar
        toolbar = QHBoxLayout()
        self.add_btn = QPushButton("Brush: Add Foreground (+)")
        self.erase_btn = QPushButton("Brush: Remove / Erase (-)")
        self.add_btn.setCheckable(True)
        self.erase_btn.setCheckable(True)
        self.add_btn.setChecked(True)

        btn_group = QButtonGroup(self)
        btn_group.addButton(self.add_btn)
        btn_group.addButton(self.erase_btn)

        self.size_label = QLabel("Brush Size: 25px")
        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(2, 100)
        self.size_slider.setValue(25)
        self.size_slider.valueChanged.connect(self._on_size_change)

        self.undo_btn = QPushButton("Undo")
        self.redo_btn = QPushButton("Redo")
        self.reset_btn = QPushButton("Reset Mask")

        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.erase_btn)
        toolbar.addWidget(self.size_label)
        toolbar.addWidget(self.size_slider)
        toolbar.addWidget(self.undo_btn)
        toolbar.addWidget(self.redo_btn)
        toolbar.addWidget(self.reset_btn)
        toolbar.addStretch()

        layout.addLayout(toolbar)

        # Canvas
        self.canvas = MaskCanvas(original_img, initial_mask, self)
        layout.addWidget(self.canvas, 1)

        # Dialog Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        # Connect actions
        self.add_btn.clicked.connect(lambda: self.canvas.set_brush_mode("add"))
        self.erase_btn.clicked.connect(lambda: self.canvas.set_brush_mode("erase"))
        self.undo_btn.clicked.connect(self.canvas.undo)
        self.redo_btn.clicked.connect(self.canvas.redo)
        self.reset_btn.clicked.connect(lambda: self.canvas.reset_mask(self.initial_mask))

    def _on_size_change(self, val: int) -> None:
        self.size_label.setText(f"Brush Size: {val}px")
        self.canvas.set_brush_size(val)

    def get_mask(self) -> Image.Image:
        """Return the edited mask."""
        return self.canvas.mask_img.copy()


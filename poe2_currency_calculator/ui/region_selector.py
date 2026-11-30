"""Frozen-frame region selector overlay for defining the Currency Stash Tab area."""

from __future__ import annotations

from PIL import Image
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from capture.screen_capture import pil_to_qpixmap


class RegionSelectorDialog(QDialog):
    """Displays a single frozen desktop frame so the user can drag the Currency Stash region."""

    def __init__(self, frozen_image: Image.Image, parent=None) -> None:
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self._full_w = frozen_image.width
        self._full_h = frozen_image.height
        self._bg_pixmap = pil_to_qpixmap(frozen_image)

        self._dragging = False
        self._start_pt = QPoint()
        self._end_pt = QPoint()
        self.selected_region: dict | None = None

        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.showFullScreen()

        # Instruction banner at top-center
        banner = QWidget(self)
        banner.setStyleSheet(
            "background-color: rgba(10, 12, 16, 225); "
            "border: 1px solid #E3C27A; border-radius: 3px;"
        )
        b_layout = QHBoxLayout(banner)
        b_layout.setContentsMargins(14, 8, 14, 8)
        b_layout.setSpacing(12)

        lbl = QLabel(
            "Drag a rectangle around the PoE2 Currency Stash Tab grid, then click Confirm (or press Esc to cancel)."
        )
        lbl.setStyleSheet("border: none; color: #ECE6DA; font-weight: 600; font-size: 13px;")
        b_layout.addWidget(lbl)

        self.confirm_btn = QPushButton("Confirm Region")
        self.confirm_btn.setObjectName("PrimaryGoldBtn")
        self.confirm_btn.setEnabled(False)
        self.confirm_btn.clicked.connect(self._accept_region)
        b_layout.addWidget(self.confirm_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        b_layout.addWidget(cancel_btn)

        banner.adjustSize()
        banner.move(max(12, (self.width() - banner.width()) // 2), 16)

    def _widget_to_physical_rect(self) -> QRect:
        r = QRect(self._start_pt, self._end_pt).normalized()
        if self.width() <= 0 or self.height() <= 0:
            return r
        sx = self._full_w / float(self.width())
        sy = self._full_h / float(self.height())
        return QRect(
            int(round(r.x() * sx)),
            int(round(r.y() * sy)),
            int(round(r.width() * sx)),
            int(round(r.height() * sy)),
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._start_pt = event.pos()
            self._end_pt = event.pos()
            self.update()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging:
            self._end_pt = event.pos()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._end_pt = event.pos()
            phys = self._widget_to_physical_rect()
            self.confirm_btn.setEnabled(phys.width() >= 120 and phys.height() >= 120)
            self.update()

    def _accept_region(self) -> None:
        phys = self._widget_to_physical_rect()
        if phys.width() < 120 or phys.height() < 120:
            return
        self.selected_region = {
            "x": phys.x(),
            "y": phys.y(),
            "w": phys.width(),
            "h": phys.height(),
            "resolution": [self._full_w, self._full_h],
        }
        self.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and self.confirm_btn.isEnabled():
            self._accept_region()
            return
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.drawPixmap(self.rect(), self._bg_pixmap)
        # Dim background slightly
        painter.fillRect(self.rect(), QColor(0, 0, 0, 120))

        sel = QRect(self._start_pt, self._end_pt).normalized()
        if sel.width() > 4 and sel.height() > 4:
            # Draw clear un-dimmed interior
            src_rect = self._widget_to_physical_rect()
            painter.drawPixmap(sel, self._bg_pixmap, src_rect)
            pen = QPen(QColor("#E3C27A"), 2)
            painter.setPen(pen)
            painter.drawRect(sel)

            dim_txt = f"{src_rect.width()} × {src_rect.height()} px"
            painter.setPen(QColor("#E3C27A"))
            painter.drawText(sel.x() + 6, max(16, sel.y() - 6), dim_txt)

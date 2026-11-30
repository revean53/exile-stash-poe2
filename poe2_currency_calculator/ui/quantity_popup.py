"""Compact PoE2-styled quantity input popup anchored to clicked currency slots."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QIntValidator, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyItem, CurrencyManager


class QuantityPopup(QDialog):
    """Compact popup for entering or adjusting a currency's collected quantity."""

    quantity_confirmed = Signal(str, int)

    def __init__(
        self,
        item: CurrencyItem,
        current_qty: int,
        icon_path: Path | None,
        unit_divine: float | None,
        unit_exalted: float | None,
        anchor_global: QPoint,
        parent=None,
    ) -> None:
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.currency_id = item.id
        self.setObjectName("QuantityPopup")
        self.setStyleSheet(
            """
            #QuantityPopup {
                background-color: #0d0f14;
                border: 2px solid #a88446;
                border-radius: 3px;
            }
            """
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # Header with icon + name + unit price
        header = QHBoxLayout()
        header.setSpacing(8)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(34, 34)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #07080b; border: 1px solid #5a4629;")
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path)).scaled(
                28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            icon_lbl.setPixmap(pix)
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        tier_info = CurrencyManager.get_tier_badge(item.name)
        tier_prefix = f"[{tier_info[0]}] " if tier_info is not None else ""
        name_lbl = QLabel(f"{tier_prefix}{item.name}")
        name_lbl.setStyleSheet("font-weight: 700; color: #f0c975; font-size: 13px;")
        title_col.addWidget(name_lbl)

        if unit_divine is not None:
            div_txt = ProfitCalculator.format_divine(unit_divine)
            ex_txt = ProfitCalculator.format_exalted(unit_exalted)
            price_txt = f"1x = {div_txt} Div  |  {ex_txt} Ex"
        else:
            price_txt = "Market price unavailable"
        price_lbl = QLabel(price_txt)
        price_lbl.setStyleSheet("color: #a39782; font-size: 11px;")
        title_col.addWidget(price_lbl)
        header.addLayout(title_col)
        root.addLayout(header)

        # Quantity input row (- [qty] +) without confusing up/down spin arrows
        qty_row = QHBoxLayout()
        qty_row.setSpacing(6)

        dec_btn = QPushButton("−")
        dec_btn.setFixedSize(34, 34)
        dec_btn.setFocusPolicy(Qt.NoFocus)
        dec_btn.setStyleSheet(
            "QPushButton { padding: 0px; font-weight: 800; font-size: 16px; "
            "color: #e89b96; background: #1e1314; border: 1px solid #633432; }"
            "QPushButton:hover { background: #2e1b1d; border: 1px solid #a84942; color: #ffffff; }"
        )
        dec_btn.clicked.connect(lambda: self._add_delta(-1))
        qty_row.addWidget(dec_btn)

        self.qty_input = QLineEdit()
        self.qty_input.setValidator(QIntValidator(0, 999999, self.qty_input))
        self.qty_input.setText(str(current_qty if current_qty > 0 else 1))
        self.qty_input.setAlignment(Qt.AlignCenter)
        self.qty_input.setFixedHeight(34)
        self.qty_input.setStyleSheet(
            "QLineEdit { padding: 0px 6px; font-size: 16px; font-weight: 800; "
            "color: #f7ebd2; background-color: #090b0f; border: 1px solid #8c6d3f; border-radius: 2px; }"
            "QLineEdit:focus { border: 1px solid #dfc07c; }"
        )
        qty_row.addWidget(self.qty_input, 1)

        inc_btn = QPushButton("+")
        inc_btn.setFixedSize(34, 34)
        inc_btn.setFocusPolicy(Qt.NoFocus)
        inc_btn.setStyleSheet(
            "QPushButton { padding: 0px; font-weight: 800; font-size: 16px; "
            "color: #a6e3b3; background: #132117; border: 1px solid #3c6e47; }"
            "QPushButton:hover { background: #1b3021; border: 1px solid #6bc47d; color: #ffffff; }"
        )
        inc_btn.clicked.connect(lambda: self._add_delta(1))
        qty_row.addWidget(inc_btn)

        root.addLayout(qty_row)

        # Quick-add buttons
        quick_row = QHBoxLayout()
        quick_row.setSpacing(4)
        for delta in (1, 5, 10, 50):
            btn = QPushButton(f"+{delta}")
            btn.setFixedHeight(26)
            btn.clicked.connect(lambda _=False, d=delta: self._add_delta(d))
            quick_row.addWidget(btn)
        root.addLayout(quick_row)

        # Action buttons
        actions = QHBoxLayout()
        actions.setSpacing(6)

        remove_btn = QPushButton("Remove")
        remove_btn.setObjectName("DangerBtn")
        remove_btn.clicked.connect(self._remove)
        actions.addWidget(remove_btn)

        apply_btn = QPushButton("Set Quantity")
        apply_btn.setObjectName("PrimaryGoldBtn")
        apply_btn.setDefault(True)
        apply_btn.clicked.connect(self._confirm)
        actions.addWidget(apply_btn)
        root.addLayout(actions)

        self.adjustSize()
        self._position_near(anchor_global)
        self.qty_input.setFocus()
        self.qty_input.selectAll()

    def _current_value(self) -> int:
        txt = self.qty_input.text().strip()
        return max(0, min(999999, int(txt))) if txt.isdigit() else 0

    def _position_near(self, anchor: QPoint) -> None:
        screen = self.screen()
        x = anchor.x() + 8
        y = anchor.y() + 8
        if screen is not None:
            geo = screen.availableGeometry()
            if x + self.width() > geo.right():
                x = max(geo.left(), anchor.x() - self.width() - 8)
            if y + self.height() > geo.bottom():
                y = max(geo.top(), anchor.y() - self.height() - 8)
        self.move(x, y)

    def _add_delta(self, delta: int) -> None:
        new_val = max(0, min(999999, self._current_value() + delta))
        self.qty_input.setText(str(new_val))
        self.qty_input.setFocus()

    def _confirm(self) -> None:
        self.quantity_confirmed.emit(self.currency_id, self._current_value())
        self.accept()

    def _remove(self) -> None:
        self.quantity_confirmed.emit(self.currency_id, 0)
        self.accept()

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._confirm()
            return
        if event.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

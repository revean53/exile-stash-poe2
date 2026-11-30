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
        self._unit_divine = unit_divine
        self._unit_exalted = unit_exalted
        self._is_existing = current_qty > 0

        self.setObjectName("QuantityPopup")
        self.setStyleSheet(
            """
            #QuantityPopup {
                background-color: #0d0f14;
                border: 2px solid #B5934D;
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
        icon_lbl.setFixedSize(36, 36)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #08090c; border: 1px solid #4A3D26;")
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path)).scaled(
                30, 30, Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
            icon_lbl.setPixmap(pix)
        header.addWidget(icon_lbl)

        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        tier_info = CurrencyManager.get_tier_badge(item.name)
        tier_prefix = f"[{tier_info[0]}] " if tier_info is not None else ""
        name_lbl = QLabel(f"{tier_prefix}{item.name}")
        name_lbl.setStyleSheet("font-weight: 700; color: #E3C27A; font-size: 13px;")
        title_col.addWidget(name_lbl)

        if unit_divine is not None:
            div_txt = ProfitCalculator.format_divine(unit_divine)
            ex_txt = ProfitCalculator.format_exalted(unit_exalted)
            price_txt = f"1x = {div_txt} Div · {ex_txt} Ex"
        else:
            price_txt = "Market price unavailable"
        price_lbl = QLabel(price_txt)
        price_lbl.setStyleSheet("color: #A8A29A; font-size: 11px;")
        title_col.addWidget(price_lbl)
        header.addLayout(title_col)
        root.addLayout(header)

        # Quantity input row (- [qty] +) with neutral buttons until hover
        qty_row = QHBoxLayout()
        qty_row.setSpacing(6)

        neutral_btn = (
            "QPushButton { padding: 0px; font-weight: 700; font-size: 16px; "
            "color: #A8A29A; background: #161920; border: 1px solid #353129; border-radius: 2px; }"
        )
        dec_btn = QPushButton("−")
        dec_btn.setFixedSize(34, 34)
        dec_btn.setFocusPolicy(Qt.NoFocus)
        dec_btn.setStyleSheet(
            neutral_btn
            + "QPushButton:hover { background: #2e1b1d; border: 1px solid #a84942; color: #f5c2bf; }"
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
            "color: #ECE6DA; background-color: #08090c; border: 1px solid #4A3D26; border-radius: 2px; }"
            "QLineEdit:focus { border: 1px solid #E3C27A; }"
        )
        self.qty_input.textChanged.connect(self._update_live_total)
        qty_row.addWidget(self.qty_input, 1)

        inc_btn = QPushButton("+")
        inc_btn.setFixedSize(34, 34)
        inc_btn.setFocusPolicy(Qt.NoFocus)
        inc_btn.setStyleSheet(
            neutral_btn
            + "QPushButton:hover { background: #1b3021; border: 1px solid #6bc47d; color: #c7f2d0; }"
        )
        inc_btn.clicked.connect(lambda: self._add_delta(1))
        qty_row.addWidget(inc_btn)
        root.addLayout(qty_row)

        # Live total preview
        self.live_total_lbl = QLabel("")
        self.live_total_lbl.setAlignment(Qt.AlignCenter)
        self.live_total_lbl.setStyleSheet("color: #E3C27A; font-size: 12px; font-weight: 600;")
        root.addWidget(self.live_total_lbl)

        # Quick-add buttons
        quick_row = QHBoxLayout()
        quick_row.setSpacing(4)
        for delta in (1, 5, 10, 50):
            btn = QPushButton(f"+{delta}")
            btn.setFixedHeight(26)
            btn.setFocusPolicy(Qt.NoFocus)
            btn.clicked.connect(lambda _=False, d=delta: self._add_delta(d))
            quick_row.addWidget(btn)
        root.addLayout(quick_row)

        # Action buttons: Cancel + Add to Bag (new item) vs Remove + Update (existing item)
        actions = QHBoxLayout()
        actions.setSpacing(6)

        if self._is_existing:
            left_btn = QPushButton("Remove")
            left_btn.setStyleSheet(
                "QPushButton { color: #D4635D; border: 1px solid #592927; background: #1a1010; }"
                "QPushButton:hover { background: #3b1c1c; border: 1px solid #a84942; color: #ffffff; }"
            )
            left_btn.clicked.connect(self._remove)
            right_text = "Update"
        else:
            left_btn = QPushButton("Cancel")
            left_btn.clicked.connect(self.reject)
            right_text = "Add to Bag"

        left_btn.setFocusPolicy(Qt.NoFocus)
        actions.addWidget(left_btn)

        apply_btn = QPushButton(right_text)
        apply_btn.setObjectName("PrimaryGoldBtn")
        apply_btn.setDefault(True)
        apply_btn.setFocusPolicy(Qt.NoFocus)
        apply_btn.clicked.connect(self._confirm)
        actions.addWidget(apply_btn)
        root.addLayout(actions)

        self._update_live_total()
        self.adjustSize()
        self._position_near(anchor_global)
        self.qty_input.setFocus()
        self.qty_input.selectAll()

    def _current_value(self) -> int:
        txt = self.qty_input.text().strip()
        return max(0, min(999999, int(txt))) if txt.isdigit() else 0

    def _update_live_total(self) -> None:
        qty = self._current_value()
        if self._unit_divine is None:
            self.live_total_lbl.setText(f"{qty:,}x · Price unavailable")
            self.live_total_lbl.setStyleSheet("color: #A8A29A; font-size: 11px;")
            return
        tot_div = ProfitCalculator.format_divine(self._unit_divine * qty)
        if self._unit_exalted is not None:
            tot_ex = ProfitCalculator.format_exalted(self._unit_exalted * qty)
            self.live_total_lbl.setText(f"{qty:,}x = {tot_div} Div · {tot_ex} Ex")
        else:
            self.live_total_lbl.setText(f"{qty:,}x = {tot_div} Div")
        self.live_total_lbl.setStyleSheet("color: #E3C27A; font-size: 12px; font-weight: 600;")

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

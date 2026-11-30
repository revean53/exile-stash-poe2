"""Loot Bag (Shopping Cart) panel displaying selected PoE2 currencies and live values."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.calculator import CartLineValue, PortfolioSummary, ProfitCalculator
from core.currency_manager import CurrencyManager


class CartItemRow(QFrame):
    """Single dark-themed Loot Bag row with fixed, aligned columns."""

    quantity_changed = Signal(str, int)
    removed = Signal(str)

    def __init__(
        self,
        line: CartLineValue,
        icon_path: Path | None,
        divine_icon: Path | None,
        exalted_icon: Path | None,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.currency_id = line.currency_id
        self.setObjectName("CartItemRow")
        self.setStyleSheet(
            """
            #CartItemRow {
                background-color: #10131a;
                border: 1px solid #2b261e;
                border-radius: 2px;
            }
            #CartItemRow:hover {
                border: 1px solid #6b5736;
                background-color: #151922;
            }
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        # Column 1: Currency icon (fixed 32x32)
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(32, 32)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #08090c; border: 1px solid #383022;")
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path))
            if not pix.isNull():
                icon_lbl.setPixmap(
                    pix.scaled(26, 26, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
        layout.addWidget(icon_lbl)

        # Column 2: Name (flex with Ignored policy so it never clips right columns) + unit price
        info_col = QVBoxLayout()
        info_col.setContentsMargins(0, 0, 0, 0)
        info_col.setSpacing(1)

        name_lbl = QLabel(line.name)
        name_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        name_lbl.setMinimumWidth(40)
        name_lbl.setToolTip(line.name)
        name_lbl.setStyleSheet(
            "background: transparent; border: none; font-weight: 700; "
            "color: #ECE6DA; font-size: 12px;"
        )
        info_col.addWidget(name_lbl)

        if line.has_price:
            unit_div = ProfitCalculator.format_divine(line.unit_divine)
            unit_ex = ProfitCalculator.format_exalted(line.unit_exalted)
            est_tag = " ~" if line.estimated else ""
            sub_txt = f"{unit_div} Div · {unit_ex} Ex / ea{est_tag}"
            sub_color = "#A8A29A"
        else:
            sub_txt = "Price unavailable"
            sub_color = "#D4635D"
        sub_lbl = QLabel(sub_txt)
        sub_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        sub_lbl.setMinimumWidth(40)
        sub_lbl.setStyleSheet(
            f"background: transparent; border: none; color: {sub_color}; font-size: 11px;"
        )
        info_col.addWidget(sub_lbl)
        layout.addLayout(info_col, 1)

        # Column 3: Stepper (fixed 102px width)
        stepper_wrap = QWidget()
        stepper_wrap.setFixedWidth(102)
        stepper_wrap.setStyleSheet("background: transparent; border: none;")
        qty_box = QHBoxLayout(stepper_wrap)
        qty_box.setContentsMargins(0, 0, 0, 0)
        qty_box.setSpacing(3)

        neutral_btn = (
            "QPushButton { padding: 0px; font-weight: 700; font-size: 13px; "
            "color: #A8A29A; background: #161920; border: 1px solid #353129; border-radius: 2px; }"
        )
        minus_btn = QPushButton("−")
        minus_btn.setFixedSize(22, 24)
        minus_btn.setFocusPolicy(Qt.NoFocus)
        minus_btn.setToolTip("Decrease by 1")
        minus_btn.setStyleSheet(
            neutral_btn
            + "QPushButton:hover { background: #2e1b1d; border: 1px solid #a84942; color: #f5c2bf; }"
        )
        minus_btn.clicked.connect(
            lambda: self.quantity_changed.emit(self.currency_id, max(0, line.quantity - 1))
        )
        qty_box.addWidget(minus_btn)

        self.qty_input = QLineEdit()
        self.qty_input.setValidator(QIntValidator(1, 999999, self.qty_input))
        self.qty_input.setAlignment(Qt.AlignCenter)
        self.qty_input.setFocusPolicy(Qt.ClickFocus)
        self.qty_input.setFixedSize(52, 24)
        self.qty_input.setText(str(line.quantity))
        self.qty_input.setStyleSheet(
            "QLineEdit { padding: 0px 2px; margin: 0px; font-weight: 700; "
            "font-size: 12px; color: #ECE6DA; background-color: #08090c; "
            "border: 1px solid #4A3D26; border-radius: 2px; }"
            "QLineEdit:focus { border: 1px solid #E3C27A; }"
        )
        self.qty_input.editingFinished.connect(self._on_qty_edited)
        qty_box.addWidget(self.qty_input)

        plus_btn = QPushButton("+")
        plus_btn.setFixedSize(22, 24)
        plus_btn.setFocusPolicy(Qt.NoFocus)
        plus_btn.setToolTip("Increase by 1")
        plus_btn.setStyleSheet(
            neutral_btn
            + "QPushButton:hover { background: #1b3021; border: 1px solid #6bc47d; color: #c7f2d0; }"
        )
        plus_btn.clicked.connect(
            lambda: self.quantity_changed.emit(self.currency_id, line.quantity + 1)
        )
        qty_box.addWidget(plus_btn)

        layout.addWidget(stepper_wrap)

        # Column 4: Total value (fixed 86px, right-aligned with 15px/14px icons)
        total_wrap = QWidget()
        total_wrap.setFixedWidth(86)
        total_wrap.setStyleSheet("background: transparent; border: none;")
        val_col = QVBoxLayout(total_wrap)
        val_col.setContentsMargins(0, 0, 0, 0)
        val_col.setSpacing(1)
        val_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        if line.has_price:
            div_row = QHBoxLayout()
            div_row.setContentsMargins(0, 0, 0, 0)
            div_row.setSpacing(4)
            div_row.setAlignment(Qt.AlignRight)

            tot_div_lbl = QLabel(ProfitCalculator.format_divine(line.total_divine))
            tot_div_lbl.setAlignment(Qt.AlignRight)
            tot_div_lbl.setStyleSheet(
                "background: transparent; border: none; font-weight: 700; "
                "color: #E3C27A; font-size: 12px;"
            )
            div_row.addWidget(tot_div_lbl)
            div_row.addWidget(self._mini_icon(divine_icon, "Div", 15))
            val_col.addLayout(div_row)

            ex_row = QHBoxLayout()
            ex_row.setContentsMargins(0, 0, 0, 0)
            ex_row.setSpacing(4)
            ex_row.setAlignment(Qt.AlignRight)

            tot_ex_lbl = QLabel(ProfitCalculator.format_exalted(line.total_exalted))
            tot_ex_lbl.setAlignment(Qt.AlignRight)
            tot_ex_lbl.setStyleSheet(
                "background: transparent; border: none; color: #A8A29A; font-size: 11px;"
            )
            ex_row.addWidget(tot_ex_lbl)
            ex_row.addWidget(self._mini_icon(exalted_icon, "Ex", 14))
            val_col.addLayout(ex_row)
        else:
            na_lbl = QLabel("N/A")
            na_lbl.setAlignment(Qt.AlignRight)
            na_lbl.setStyleSheet("color: #D4635D; font-weight: 700; font-size: 12px;")
            val_col.addWidget(na_lbl)

        layout.addWidget(total_wrap)

        # Column 5: Remove button (fixed 24x24, neutral until hover)
        rm_btn = QPushButton("✕")
        rm_btn.setFixedSize(24, 24)
        rm_btn.setFocusPolicy(Qt.NoFocus)
        rm_btn.setToolTip("Remove from Loot Bag")
        rm_btn.setStyleSheet(
            "QPushButton { padding: 0px; font-size: 11px; font-weight: 700; "
            "color: #A8A29A; background: #161920; border: 1px solid #353129; border-radius: 2px; }"
            "QPushButton:hover { background: #3b1c1c; border: 1px solid #a84942; color: #ffffff; }"
        )
        rm_btn.clicked.connect(lambda: self.removed.emit(self.currency_id))
        layout.addWidget(rm_btn)

    @staticmethod
    def _mini_icon(icon_path: Path | None, fallback: str, size: int) -> QLabel:
        lbl = QLabel()
        lbl.setFixedSize(size, size)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("background: transparent; border: none;")
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path))
            if not pix.isNull():
                lbl.setPixmap(pix.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                return lbl
        lbl.setText(fallback)
        lbl.setStyleSheet("background: transparent; border: none; color: #A8A29A; font-size: 9px;")
        return lbl

    def _on_qty_edited(self) -> None:
        self.qty_input.clearFocus()
        text = self.qty_input.text().strip()
        val = int(text) if text.isdigit() and int(text) > 0 else 1
        self.quantity_changed.emit(self.currency_id, val)


class ShoppingCartWidget(QFrame):
    """Right-side dark-fantasy Loot Bag for selected map currencies."""

    quantity_changed = Signal(str, int)
    item_removed = Signal(str)
    clear_requested = Signal()
    undo_requested = Signal()

    def __init__(self, currency_manager: CurrencyManager, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("CartFrame")
        self.currency_manager = currency_manager
        self.setMinimumWidth(455)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(8)

        # Header
        header = QHBoxLayout()
        header.setSpacing(8)
        title = QLabel("LOOT BAG")
        title.setObjectName("SectionHeader")
        header.addWidget(title)

        self.badge_lbl = QLabel("0 types · 0 items")
        self.badge_lbl.setStyleSheet("color: #A8A29A; font-size: 12px;")
        header.addWidget(self.badge_lbl)
        header.addStretch(1)

        self.undo_btn = QPushButton("↶ Undo")
        self.undo_btn.setEnabled(False)
        self.undo_btn.setToolTip("Restore last removed or cleared loot")
        self.undo_btn.clicked.connect(self.undo_requested.emit)
        header.addWidget(self.undo_btn)

        self.clear_btn = QPushButton("Clear All")
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header.addWidget(self.clear_btn)
        root.addLayout(header)

        # Scrollable cart list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet("QScrollArea { background: #08090c; border: 1px solid #2b2419; }")

        self.list_host = QWidget()
        self.list_host.setStyleSheet("background-color: #08090c;")
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(8, 8, 12, 8)
        self.list_layout.setSpacing(6)
        self.list_layout.setAlignment(Qt.AlignTop)

        self.empty_label = QLabel(
            "Your Loot Bag is empty.\n\n"
            "Click any currency slot in the stash\n"
            "to record collected map drops."
        )
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color: #7A746C; padding: 40px 16px; font-size: 12px;")
        self.list_layout.addWidget(self.empty_label)

        self.scroll.setWidget(self.list_host)
        root.addWidget(self.scroll, 1)

    def set_can_undo(self, can_undo: bool) -> None:
        self.undo_btn.setEnabled(can_undo)

    def update_summary(self, summary: PortfolioSummary) -> None:
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None and w is not self.empty_label:
                w.setParent(None)
                w.deleteLater()

        has_items = len(summary.lines) > 0
        self.clear_btn.setEnabled(has_items)
        self.badge_lbl.setText(
            f"{summary.distinct_currencies} types · {summary.total_items_count:,} items"
        )

        if not has_items:
            self.list_layout.addWidget(self.empty_label)
            self.empty_label.show()
            return

        self.empty_label.hide()
        div_icon = self.currency_manager.get_icon_path("divine")
        ex_icon = self.currency_manager.get_icon_path("exalted")

        for line in summary.lines:
            icon_path = self.currency_manager.get_icon_path(line.currency_id)
            row = CartItemRow(line, icon_path, div_icon, ex_icon, self.list_host)
            row.quantity_changed.connect(self.quantity_changed.emit)
            row.removed.connect(self.item_removed.emit)
            self.list_layout.addWidget(row)

"""Shopping Cart panel displaying selected PoE2 currencies and live market values."""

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
    QVBoxLayout,
    QWidget,
)

from core.calculator import CartLineValue, PortfolioSummary, ProfitCalculator
from core.currency_manager import CurrencyManager


class CartItemRow(QFrame):
    """Single dark-themed shopping cart row for a selected currency."""

    quantity_changed = Signal(str, int)
    removed = Signal(str)

    def __init__(self, line: CartLineValue, icon_path: Path | None, parent=None) -> None:
        super().__init__(parent)
        self.currency_id = line.currency_id
        self.setObjectName("CartItemRow")
        self.setStyleSheet(
            """
            #CartItemRow {
                background-color: #12151d;
                border: 1px solid #332a1d;
                border-radius: 2px;
            }
            #CartItemRow:hover {
                border: 1px solid #7d6237;
                background-color: #171b25;
            }
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 7, 8, 7)
        layout.setSpacing(8)

        # Currency icon
        icon_lbl = QLabel()
        icon_lbl.setFixedSize(34, 34)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("background-color: #08090d; border: 1px solid #3c301e;")
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path))
            if not pix.isNull():
                icon_lbl.setPixmap(
                    pix.scaled(28, 28, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
        layout.addWidget(icon_lbl)

        # Name + tier badge + unit price
        info_col = QVBoxLayout()
        info_col.setSpacing(1)
        name_row = QHBoxLayout()
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setSpacing(5)

        tier_info = CurrencyManager.get_tier_badge(line.name)
        if tier_info is not None:
            roman, txt_color, border_color = tier_info
            tier_lbl = QLabel(roman)
            tier_lbl.setStyleSheet(
                f"background-color: #090b0f; color: {txt_color}; "
                f"border: 1px solid {border_color}; border-radius: 2px; "
                "font-family: 'Cinzel', 'Georgia', serif; font-size: 9px; "
                "font-weight: 800; padding: 0px 3px;"
            )
            name_row.addWidget(tier_lbl)

        name_lbl = QLabel(line.name)
        name_lbl.setStyleSheet("font-weight: 700; color: #e8dec8; font-size: 12px;")
        name_row.addWidget(name_lbl, 1)
        info_col.addLayout(name_row)

        if line.has_price:
            unit_div = ProfitCalculator.format_divine(line.unit_divine)
            unit_ex = ProfitCalculator.format_exalted(line.unit_exalted)
            est_tag = " ~" if line.estimated else ""
            sub_txt = f"{unit_div} Div  |  {unit_ex} Ex / ea{est_tag}"
            sub_color = "#9b8e78"
        else:
            sub_txt = "Market price unavailable"
            sub_color = "#d4635d"
        sub_lbl = QLabel(sub_txt)
        sub_lbl.setStyleSheet(f"color: {sub_color}; font-size: 10px;")
        info_col.addWidget(sub_lbl)
        layout.addLayout(info_col, 1)

        # Quantity stepper (- [qty] +)
        qty_box = QHBoxLayout()
        qty_box.setSpacing(2)

        minus_btn = QPushButton("−")
        minus_btn.setFixedSize(26, 26)
        minus_btn.setFocusPolicy(Qt.NoFocus)
        minus_btn.setToolTip("Decrease by 1")
        minus_btn.setStyleSheet(
            "QPushButton { padding: 0px; font-weight: 800; font-size: 14px; "
            "color: #e89b96; background: #1e1314; border: 1px solid #633432; }"
            "QPushButton:hover { background: #2e1b1d; border: 1px solid #a84942; color: #ffffff; }"
        )
        minus_btn.clicked.connect(lambda: self.quantity_changed.emit(self.currency_id, max(0, line.quantity - 1)))
        qty_box.addWidget(minus_btn)

        self.qty_input = QLineEdit()
        self.qty_input.setValidator(QIntValidator(1, 999999, self.qty_input))
        self.qty_input.setAlignment(Qt.AlignCenter)
        self.qty_input.setFocusPolicy(Qt.ClickFocus)
        self.qty_input.setFixedSize(56, 26)
        self.qty_input.setText(str(line.quantity))
        self.qty_input.setStyleSheet(
            "QLineEdit { padding: 0px 2px; margin: 0px; font-weight: 700; "
            "font-size: 12px; color: #f5ebd6; background-color: #090b0f; "
            "border: 1px solid #5a4629; border-radius: 2px; }"
            "QLineEdit:focus { border: 1px solid #dfc07c; }"
        )
        self.qty_input.editingFinished.connect(self._on_qty_edited)
        qty_box.addWidget(self.qty_input)

        plus_btn = QPushButton("+")
        plus_btn.setFixedSize(26, 26)
        plus_btn.setFocusPolicy(Qt.NoFocus)
        plus_btn.setToolTip("Increase by 1")
        plus_btn.setStyleSheet(
            "QPushButton { padding: 0px; font-weight: 800; font-size: 14px; "
            "color: #a6e3b3; background: #132117; border: 1px solid #3c6e47; }"
            "QPushButton:hover { background: #1b3021; border: 1px solid #6bc47d; color: #ffffff; }"
        )
        plus_btn.clicked.connect(lambda: self.quantity_changed.emit(self.currency_id, line.quantity + 1))
        qty_box.addWidget(plus_btn)

        layout.addLayout(qty_box)

        # Total value column
        val_col = QVBoxLayout()
        val_col.setSpacing(1)
        val_col.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        if line.has_price:
            tot_div_lbl = QLabel(f"{ProfitCalculator.format_divine(line.total_divine)} Div")
            tot_div_lbl.setAlignment(Qt.AlignRight)
            tot_div_lbl.setStyleSheet("font-weight: 700; color: #f0c975; font-size: 12px;")
            val_col.addWidget(tot_div_lbl)

            tot_ex_lbl = QLabel(f"{ProfitCalculator.format_exalted(line.total_exalted)} Ex")
            tot_ex_lbl.setAlignment(Qt.AlignRight)
            tot_ex_lbl.setStyleSheet("color: #d49442; font-size: 10px;")
            val_col.addWidget(tot_ex_lbl)
        else:
            na_lbl = QLabel("N/A")
            na_lbl.setAlignment(Qt.AlignRight)
            na_lbl.setStyleSheet("color: #d4635d; font-weight: 700; font-size: 12px;")
            val_col.addWidget(na_lbl)

        layout.addLayout(val_col)

        # Remove button
        rm_btn = QPushButton("✕")
        rm_btn.setFixedSize(24, 24)
        rm_btn.setObjectName("DangerBtn")
        rm_btn.setStyleSheet("padding: 0px; font-size: 11px;")
        rm_btn.setToolTip("Remove from cart")
        rm_btn.clicked.connect(lambda: self.removed.emit(self.currency_id))
        layout.addWidget(rm_btn)

    def _on_qty_edited(self) -> None:
        self.qty_input.clearFocus()
        text = self.qty_input.text().strip()
        val = int(text) if text.isdigit() and int(text) > 0 else 1
        self.quantity_changed.emit(self.currency_id, val)


class ShoppingCartWidget(QFrame):
    """Right-side dark-fantasy shopping cart for selected map currencies."""

    quantity_changed = Signal(str, int)
    item_removed = Signal(str)
    clear_requested = Signal()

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
        title = QLabel("LOOT BAG")
        title.setObjectName("SectionHeader")
        header.addWidget(title)

        self.badge_lbl = QLabel("0 items")
        self.badge_lbl.setStyleSheet("color: #8e8370; font-size: 11px;")
        header.addWidget(self.badge_lbl)
        header.addStretch(1)

        self.clear_btn = QPushButton("Clear All")
        self.clear_btn.setObjectName("DangerBtn")
        self.clear_btn.setEnabled(False)
        self.clear_btn.clicked.connect(self.clear_requested.emit)
        header.addWidget(self.clear_btn)
        root.addLayout(header)

        # Scrollable cart list
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { background: #08090d; border: 1px solid #2b2419; }")

        self.list_host = QWidget()
        self.list_host.setStyleSheet("background-color: #08090d;")
        self.list_layout = QVBoxLayout(self.list_host)
        self.list_layout.setContentsMargins(8, 8, 8, 8)
        self.list_layout.setSpacing(6)
        self.list_layout.setAlignment(Qt.AlignTop)

        self.empty_label = QLabel(
            "Your loot cart is empty.\n\n"
            "Click any currency slot in the stash\n"
            "to record collected map drops."
        )
        self.empty_label.setAlignment(Qt.AlignCenter)
        self.empty_label.setStyleSheet("color: #6c6559; padding: 40px 16px; font-size: 12px;")
        self.list_layout.addWidget(self.empty_label)

        self.scroll.setWidget(self.list_host)
        root.addWidget(self.scroll, 1)

    def update_summary(self, summary: PortfolioSummary) -> None:
        # Remove existing row widgets (keep empty_label)
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            w = item.widget()
            if w is not None and w is not self.empty_label:
                w.setParent(None)
                w.deleteLater()

        has_items = len(summary.lines) > 0
        self.clear_btn.setEnabled(has_items)
        self.badge_lbl.setText(
            f"({summary.distinct_currencies} • {summary.total_items_count:,})"
        )

        if not has_items:
            self.list_layout.addWidget(self.empty_label)
            self.empty_label.show()
            return

        self.empty_label.hide()
        for line in summary.lines:
            icon_path = self.currency_manager.get_icon_path(line.currency_id)
            row = CartItemRow(line, icon_path, self.list_host)
            row.quantity_changed.connect(self.quantity_changed.emit)
            row.removed.connect(self.item_removed.emit)
            self.list_layout.addWidget(row)

"""Square Path of Exile 2 Currency Stash inventory slot widget."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyItem, CurrencyManager


class CurrencySlotWidget(QFrame):
    """Authentic PoE2-inspired square inventory slot for a single currency."""

    clicked = Signal(str, QPoint)
    quick_increment = Signal(str, int)

    SLOT_SIZE = 82

    def __init__(self, item: CurrencyItem, icon_path: Path | None, parent=None) -> None:
        super().__init__(parent)
        self.item = item
        self._icon_path = icon_path
        self._quantity = 0
        self._unit_divine: float | None = None
        self._unit_exalted: float | None = None
        self._change_7d: float = 0.0

        self.setFixedSize(self.SLOT_SIZE, self.SLOT_SIZE)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("CurrencySlot")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 3)
        layout.setSpacing(0)

        # Center icon
        self.icon_label = QLabel(self)
        self.icon_label.setAlignment(Qt.AlignCenter)
        self.icon_label.setStyleSheet("background: transparent; border: none;")
        self._load_icon()
        layout.addWidget(self.icon_label, 1)

        # Bottom compact price tag
        self.price_label = QLabel("--", self)
        self.price_label.setAlignment(Qt.AlignCenter)
        self.price_label.setStyleSheet(
            "background: rgba(7, 8, 11, 185); color: #9c917d; "
            "font-size: 10px; font-weight: 600; border: none; padding: 1px 2px;"
        )
        layout.addWidget(self.price_label)

        # Top-right quantity badge (floating overlay)
        self.qty_badge = QLabel("", self)
        self.qty_badge.setAlignment(Qt.AlignCenter)
        self.qty_badge.setStyleSheet(
            "background-color: #14110b; color: #f7e4b4; "
            "border: 1px solid #c8a45d; border-radius: 2px; "
            "font-size: 11px; font-weight: 800; padding: 0px 4px;"
        )
        self.qty_badge.hide()

        # Top-left Roman numeral tier badge (I / II / III)
        self.tier_badge = QLabel("", self)
        self.tier_badge.setAlignment(Qt.AlignCenter)
        tier_info = CurrencyManager.get_tier_badge(self.item.name)
        if tier_info is not None:
            roman, txt_color, border_color = tier_info
            self.tier_badge.setText(roman)
            self.tier_badge.setStyleSheet(
                f"background-color: rgba(10, 12, 16, 225); color: {txt_color}; "
                f"border: 1px solid {border_color}; border-radius: 2px; "
                "font-family: 'Cinzel', 'Georgia', serif; font-size: 10px; "
                "font-weight: 800; padding: 0px 3px;"
            )
            self.tier_badge.adjustSize()
            self.tier_badge.move(4, 4)
            self.tier_badge.show()
        else:
            self.tier_badge.hide()

        self._apply_slot_style()
        self._refresh_tooltip()

    def _load_icon(self) -> None:
        if self._icon_path and self._icon_path.exists():
            pix = QPixmap(str(self._icon_path))
            if not pix.isNull():
                self.icon_label.setPixmap(
                    pix.scaled(46, 46, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                return
        # Fallback monogram (never emoji)
        abbr = "".join(w[0] for w in self.item.name.split()[:2]).upper() or "?"
        self.icon_label.setText(abbr)
        self.icon_label.setStyleSheet(
            "background: transparent; border: none; color: #8c7a5b; "
            "font-family: 'Cinzel', 'Georgia', serif; font-size: 16px; font-weight: 700;"
        )

    def set_icon_path(self, icon_path: Path | None) -> None:
        self._icon_path = icon_path
        self._load_icon()

    def set_quantity(self, qty: int) -> None:
        self._quantity = max(0, int(qty))
        if self._quantity > 0:
            txt = f"{self._quantity:,}" if self._quantity < 10000 else f"{self._quantity // 1000}k"
            self.qty_badge.setText(txt)
            self.qty_badge.adjustSize()
            self.qty_badge.move(self.width() - self.qty_badge.width() - 4, 4)
            self.qty_badge.show()
        else:
            self.qty_badge.hide()
        self._apply_slot_style()
        self._refresh_tooltip()

    def set_market_price(
        self,
        unit_divine: float | None,
        unit_exalted: float | None,
        change_7d: float = 0.0,
    ) -> None:
        self._unit_divine = unit_divine
        self._unit_exalted = unit_exalted
        self._change_7d = change_7d

        if unit_divine is None:
            self.price_label.setText("N/A")
            self.price_label.setStyleSheet(
                "background: rgba(7, 8, 11, 185); color: #6c6559; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        elif unit_divine >= 0.5:
            self.price_label.setText(f"{ProfitCalculator.format_divine(unit_divine)} Div")
            self.price_label.setStyleSheet(
                "background: rgba(7, 8, 11, 195); color: #f0c975; "
                "font-size: 10px; font-weight: 700; border: none;"
            )
        elif unit_exalted is not None:
            self.price_label.setText(f"{ProfitCalculator.format_exalted(unit_exalted)} Ex")
            self.price_label.setStyleSheet(
                "background: rgba(7, 8, 11, 195); color: #d49442; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        else:
            self.price_label.setText(f"{ProfitCalculator.format_divine(unit_divine)} Div")
            self.price_label.setStyleSheet(
                "background: rgba(7, 8, 11, 195); color: #c7b899; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        self._refresh_tooltip()

    def _apply_slot_style(self) -> None:
        if self._quantity > 0:
            self.setStyleSheet(
                """
                #CurrencySlot {
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.7,
                        stop:0 #262015, stop:1 #0d0c09);
                    border: 2px solid #dfc07c;
                    border-radius: 2px;
                }
                #CurrencySlot:hover {
                    border: 2px solid #fff0c2;
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.7,
                        stop:0 #332a1a, stop:1 #14120d);
                }
                """
            )
        else:
            self.setStyleSheet(
                """
                #CurrencySlot {
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.75,
                        stop:0 #141720, stop:1 #08090d);
                    border: 1px solid #2b2720;
                    border-radius: 2px;
                }
                #CurrencySlot:hover {
                    border: 1px solid #a88446;
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.75,
                        stop:0 #1d212b, stop:1 #0e1017);
                }
                """
            )

    def _refresh_tooltip(self) -> None:
        lines = [f"<b style='color:#f0c975'>{self.item.name}</b>"]
        lines.append(f"<span style='color:#8e8370'>{self.item.item_category}</span>")
        if self._unit_divine is not None:
            div_s = ProfitCalculator.format_divine(self._unit_divine)
            ex_s = ProfitCalculator.format_exalted(self._unit_exalted)
            lines.append(f"Unit: <b style='color:#f0c975'>{div_s} Div</b> | <b style='color:#d49442'>{ex_s} Ex</b>")
            if self._change_7d:
                color = "#6bc47d" if self._change_7d > 0 else "#d4635d"
                sign = "+" if self._change_7d > 0 else ""
                lines.append(f"7d Trend: <span style='color:{color}'>{sign}{self._change_7d:.1f}%</span>")
        else:
            lines.append("<span style='color:#d4635d'>Market price unavailable</span>")

        if self._quantity > 0:
            lines.append(f"<hr/>Selected: <b>{self._quantity:,}</b>")
            if self._unit_divine is not None:
                tot_d = ProfitCalculator.format_divine(self._unit_divine * self._quantity)
                tot_e = ProfitCalculator.format_exalted(
                    (self._unit_exalted * self._quantity) if self._unit_exalted is not None else None
                )
                lines.append(f"Total: <b style='color:#f0c975'>{tot_d} Div</b> ({tot_e} Ex)")
        lines.append("<span style='color:#6c6559;font-size:10px'>Left-click: Set qty • Right-click: +1</span>")
        self.setToolTip("<br>".join(lines))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.item.id, event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.RightButton:
            self.quick_increment.emit(self.item.id, 1)
            event.accept()
            return
        super().mousePressEvent(event)

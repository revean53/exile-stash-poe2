"""Square Path of Exile 2 Currency Stash inventory slot widget."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QLabel, QVBoxLayout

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

        self._glow = QGraphicsDropShadowEffect(self)
        self._glow.setOffset(0, 0)
        self._glow.setBlurRadius(12)
        self._glow.setColor(QColor(227, 194, 122, 110))
        self._glow.setEnabled(False)
        self.setGraphicsEffect(self._glow)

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
            "background: #080a0e; color: #A8A29A; "
            "font-size: 10px; font-weight: 600; border: none; padding: 1px 2px;"
        )
        layout.addWidget(self.price_label)

        # Top-right quantity badge (solid dark backing, consistent 16px height)
        self.qty_badge = QLabel("", self)
        self.qty_badge.setAlignment(Qt.AlignCenter)
        self.qty_badge.setFixedHeight(16)
        self.qty_badge.setStyleSheet(
            "background-color: #16130d; color: #ECE6DA; "
            "border: 1px solid #E3C27A; border-radius: 2px; "
            "font-size: 10px; font-weight: 800; padding: 0px 4px;"
        )
        self.qty_badge.hide()

        # Top-left Roman numeral tier badge (solid backing, consistent 16px height)
        self.tier_badge = QLabel("", self)
        self.tier_badge.setAlignment(Qt.AlignCenter)
        self.tier_badge.setFixedHeight(16)
        tier_info = CurrencyManager.get_tier_badge(self.item.name)
        if tier_info is not None:
            roman, txt_color, border_color = tier_info
            self.tier_badge.setText(roman)
            self.tier_badge.setStyleSheet(
                f"background-color: #0e1016; color: {txt_color}; "
                f"border: 1px solid {border_color}; border-radius: 2px; "
                "font-family: 'Cinzel', 'Georgia', serif; font-size: 9px; "
                "font-weight: 800; padding: 0px 4px;"
            )
            self.tier_badge.adjustSize()
            self.tier_badge.setFixedHeight(16)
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
            self.qty_badge.setFixedHeight(16)
            self.qty_badge.move(self.width() - self.qty_badge.width() - 4, 4)
            self.qty_badge.show()
            self._glow.setEnabled(True)
        else:
            self.qty_badge.hide()
            self._glow.setEnabled(False)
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
                "background: #080a0e; color: #7A746C; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        elif unit_divine >= 0.5:
            self.price_label.setText(f"{ProfitCalculator.format_divine(unit_divine)} Div")
            self.price_label.setStyleSheet(
                "background: #080a0e; color: #E3C27A; "
                "font-size: 10px; font-weight: 700; border: none;"
            )
        elif unit_exalted is not None:
            self.price_label.setText(f"{ProfitCalculator.format_exalted(unit_exalted)} Ex")
            self.price_label.setStyleSheet(
                "background: #080a0e; color: #D49A4A; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        else:
            self.price_label.setText(f"{ProfitCalculator.format_divine(unit_divine)} Div")
            self.price_label.setStyleSheet(
                "background: #080a0e; color: #A8A29A; "
                "font-size: 10px; font-weight: 600; border: none;"
            )
        self._refresh_tooltip()

    def _apply_slot_style(self) -> None:
        if self._quantity > 0:
            self.setStyleSheet(
                """
                #CurrencySlot {
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.75,
                        stop:0 #262015, stop:0.75 #110f0b, stop:1 #090806);
                    border: 2px solid #E3C27A;
                    border-radius: 2px;
                }
                #CurrencySlot:hover {
                    border: 2px solid #FFF2CC;
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.75,
                        stop:0 #302819, stop:0.75 #16130d, stop:1 #0b0a07);
                }
                """
            )
        else:
            self.setStyleSheet(
                """
                #CurrencySlot {
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.8,
                        stop:0 #141720, stop:0.8 #0b0d12, stop:1 #07080b);
                    border: 1px solid #2A2620;
                    border-radius: 2px;
                }
                #CurrencySlot:hover {
                    border: 1px solid #705C3A;
                    background: qradialgradient(cx:0.5, cy:0.45, radius:0.8,
                        stop:0 #1b1f2a, stop:0.8 #10131a, stop:1 #090b0f);
                }
                """
            )

    def _refresh_tooltip(self) -> None:
        lines = [f"<b style='color:#E3C27A'>{self.item.name}</b>"]
        lines.append(f"<span style='color:#A8A29A'>{self.item.item_category}</span>")
        if self._unit_divine is not None:
            div_s = ProfitCalculator.format_divine(self._unit_divine)
            ex_s = ProfitCalculator.format_exalted(self._unit_exalted)
            lines.append(
                f"Unit: <b style='color:#E3C27A'>{div_s} Div</b> · "
                f"<b style='color:#D49A4A'>{ex_s} Ex</b>"
            )
            if self._change_7d:
                color = "#6BC47D" if self._change_7d > 0 else "#D4635D"
                sign = "+" if self._change_7d > 0 else ""
                lines.append(f"7d Trend: <span style='color:{color}'>{sign}{self._change_7d:.1f}%</span>")
        else:
            lines.append("<span style='color:#D4635D'>Market price unavailable</span>")

        if self._quantity > 0:
            lines.append(f"<hr/>Selected: <b>{self._quantity:,}</b>")
            if self._unit_divine is not None:
                tot_d = ProfitCalculator.format_divine(self._unit_divine * self._quantity)
                tot_e = ProfitCalculator.format_exalted(
                    (self._unit_exalted * self._quantity) if self._unit_exalted is not None else None
                )
                lines.append(f"Total: <b style='color:#E3C27A'>{tot_d} Div</b> ({tot_e} Ex)")
        lines.append(
            "<span style='color:#A8A29A;font-size:11px'>"
            "Click: Set qty · Shift: +10 · Ctrl: +50 · Right-click: −1"
            "</span>"
        )
        self.setToolTip("<br>".join(lines))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            mods = event.modifiers()
            if mods & Qt.ControlModifier:
                self.quick_increment.emit(self.item.id, 50)
            elif mods & Qt.ShiftModifier:
                self.quick_increment.emit(self.item.id, 10)
            else:
                self.clicked.emit(self.item.id, event.globalPosition().toPoint())
            event.accept()
            return
        if event.button() == Qt.RightButton:
            self.quick_increment.emit(self.item.id, -1)
            event.accept()
            return
        super().mousePressEvent(event)

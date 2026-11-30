"""Path of Exile 2 Currency Stash Tab grid with category filters, sorting, and search."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from config import UI_CATEGORIES
from core.currency_manager import CurrencyItem, CurrencyManager
from ui.currency_slot import CurrencySlotWidget


class CurrencyStashWidget(QFrame):
    """Left/center PoE2 Currency Stash grid with category tabs, sort, and search."""

    slot_clicked = Signal(str, QPoint)
    slot_quick_increment = Signal(str, int)

    def __init__(self, currency_manager: CurrencyManager, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("StashFrame")
        self.currency_manager = currency_manager

        self._active_group = "all"
        self._search_text = ""
        self._selected_only = False
        self._sort_mode = "stash"
        self._selections: dict[str, int] = {}
        self._snapshot: dict[str, Any] | None = None

        self._slots: dict[str, CurrencySlotWidget] = {}
        self._visible_items: list[CurrencyItem] = []
        self._last_cols = 0

        self._build_ui()
        self.rebuild_slots()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 12)
        root.setSpacing(8)

        # Header + controls row
        top_row = QHBoxLayout()
        top_row.setSpacing(8)

        title = QLabel("CURRENCY STASH TAB")
        title.setObjectName("SectionHeader")
        top_row.addWidget(title)

        self.count_label = QLabel("")
        self.count_label.setStyleSheet("color: #A8A29A; font-size: 12px;")
        top_row.addWidget(self.count_label)
        top_row.addStretch(1)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Sort: Stash", "stash")
        self.sort_combo.addItem("Sort: Value ↓", "value")
        self.sort_combo.setFixedWidth(128)
        self.sort_combo.currentIndexChanged.connect(self._on_sort_changed)
        top_row.addWidget(self.sort_combo)

        self.selected_only_btn = QPushButton("○ Selected Only")
        self.selected_only_btn.setCheckable(True)
        self.selected_only_btn.setProperty("togglePill", True)
        self.selected_only_btn.toggled.connect(self._on_selected_only_toggled)
        top_row.addWidget(self.selected_only_btn)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search currency...")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.setFocusPolicy(Qt.ClickFocus)
        self.search_input.setFixedWidth(190)
        self.search_input.textChanged.connect(self._on_search_changed)
        self.search_input.returnPressed.connect(self.search_input.clearFocus)
        top_row.addWidget(self.search_input)

        root.addLayout(top_row)

        # Category filter tabs
        cat_container = QWidget()
        cat_layout = QHBoxLayout(cat_container)
        cat_layout.setContentsMargins(0, 0, 0, 0)
        cat_layout.setSpacing(4)

        self.cat_group = QButtonGroup(self)
        self.cat_group.setExclusive(True)
        for label, key in UI_CATEGORIES:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setProperty("categoryTab", True)
            if key == "all":
                btn.setChecked(True)
            btn.clicked.connect(lambda _=False, k=key: self._on_category_selected(k))
            self.cat_group.addButton(btn)
            cat_layout.addWidget(btn)
        cat_layout.addStretch(1)

        cat_scroll = QScrollArea()
        cat_scroll.setWidgetResizable(True)
        cat_scroll.setFixedHeight(36)
        cat_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        cat_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        cat_scroll.setWidget(cat_container)
        root.addWidget(cat_scroll)

        # Stash grid scroll area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet(
            "QScrollArea { background-color: #08090c; border: 1px solid #2b2419; }"
        )

        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background-color: #08090c;")
        self.grid_layout = QGridLayout(self.grid_host)
        self.grid_layout.setContentsMargins(10, 10, 10, 10)
        self.grid_layout.setSpacing(7)
        self.grid_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)

        self.scroll_area.setWidget(self.grid_host)
        root.addWidget(self.scroll_area, 1)

    def rebuild_slots(self) -> None:
        """Create slot widgets for all currencies in the catalog."""
        for slot in self._slots.values():
            slot.setParent(None)
            slot.deleteLater()
        self._slots.clear()

        for item in self.currency_manager.get_all():
            icon_path = self.currency_manager.get_icon_path(item.id)
            slot = CurrencySlotWidget(item, icon_path, self.grid_host)
            slot.clicked.connect(self.slot_clicked.emit)
            slot.quick_increment.connect(self.slot_quick_increment.emit)
            self._slots[item.id] = slot

        self._apply_market_prices()
        self._apply_quantities()
        self._refresh_grid()

    def sync_new_items(self) -> None:
        """Add slots for any newly discovered items without rebuilding existing ones."""
        added = False
        for item in self.currency_manager.get_all():
            if item.id not in self._slots:
                icon_path = self.currency_manager.get_icon_path(item.id)
                slot = CurrencySlotWidget(item, icon_path, self.grid_host)
                slot.clicked.connect(self.slot_clicked.emit)
                slot.quick_increment.connect(self.slot_quick_increment.emit)
                self._slots[item.id] = slot
                added = True
            else:
                slot = self._slots[item.id]
                slot.set_icon_path(self.currency_manager.get_icon_path(item.id))
        if added:
            self._apply_market_prices()
            self._apply_quantities()
            self._refresh_grid()

    def set_market_snapshot(self, snapshot: dict[str, Any] | None) -> None:
        self._snapshot = snapshot
        self._apply_market_prices()
        if self._sort_mode == "value":
            self._refresh_grid()

    def set_selections(self, selections: dict[str, int]) -> None:
        self._selections = dict(selections)
        self._apply_quantities()
        if self._selected_only:
            self._refresh_grid()

    def _apply_market_prices(self) -> None:
        prices = (self._snapshot or {}).get("prices", {})
        ex_per_div = (self._snapshot or {}).get("exalted_per_divine")
        for cid, slot in self._slots.items():
            entry = prices.get(cid)
            if entry and entry.get("divine_value") is not None:
                unit_div = float(entry["divine_value"])
                unit_ex = unit_div * ex_per_div if ex_per_div is not None else None
                change_7d = float(entry.get("change_7d", 0.0))
                slot.set_market_price(unit_div, unit_ex, change_7d)
            else:
                slot.set_market_price(None, None, 0.0)

    def _apply_quantities(self) -> None:
        for cid, slot in self._slots.items():
            slot.set_quantity(self._selections.get(cid, 0))

    def _on_category_selected(self, key: str) -> None:
        self._active_group = key
        self._refresh_grid()

    def _on_search_changed(self, text: str) -> None:
        self._search_text = text
        self._refresh_grid()

    def _on_sort_changed(self) -> None:
        self._sort_mode = str(self.sort_combo.currentData() or "stash")
        self._refresh_grid()

    def _on_selected_only_toggled(self, checked: bool) -> None:
        self._selected_only = checked
        self.selected_only_btn.setText("✓ Selected Only" if checked else "○ Selected Only")
        self._refresh_grid()

    def _compute_columns(self) -> int:
        vp_w = self.scroll_area.viewport().width()
        avail_w = max(240, vp_w - 22)
        cell_w = CurrencySlotWidget.SLOT_SIZE + self.grid_layout.spacing()
        return max(3, (avail_w + self.grid_layout.spacing()) // cell_w)

    def _refresh_grid(self) -> None:
        filtered = self.currency_manager.filter(self._active_group, self._search_text)
        if self._selected_only:
            filtered = [it for it in filtered if self._selections.get(it.id, 0) > 0]

        if self._sort_mode == "value":
            prices = (self._snapshot or {}).get("prices", {})
            filtered.sort(
                key=lambda it: (
                    -(float((prices.get(it.id) or {}).get("divine_value") or -1.0)),
                    it.sort_order,
                )
            )

        self._visible_items = filtered

        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()

        cols = self._compute_columns()
        self._last_cols = cols

        for idx, item in enumerate(self._visible_items):
            slot = self._slots.get(item.id)
            if slot is None:
                continue
            row = idx // cols
            col = idx % cols
            self.grid_layout.addWidget(slot, row, col)
            slot.show()

        total = len(self._slots)
        shown = len(self._visible_items)
        self.count_label.setText(f"{shown} of {total}")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        QTimer.singleShot(0, self._reflow_if_needed)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._reflow_if_needed()

    def _reflow_if_needed(self) -> None:
        cols = self._compute_columns()
        if cols != self._last_cols:
            self._refresh_grid()

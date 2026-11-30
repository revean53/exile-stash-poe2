"""Map History & Profitability Comparison dialog."""

from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyManager
from core.map_tracker import MapSession, MapTracker
from ui.profit_panel import format_duration


class MapHistoryDialog(QDialog):
    """Displays saved map sessions and compares profitability across runs."""

    load_session_requested = Signal(object)

    def __init__(
        self,
        map_tracker: MapTracker,
        currency_manager: CurrencyManager,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.map_tracker = map_tracker
        self.currency_manager = currency_manager
        self._sessions: list[MapSession] = []

        self.setWindowTitle("Map Profit History & Comparison")
        self.resize(820, 540)
        self._build_ui()
        self._reload()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        # Stats summary bar
        stats_frame = QFrame()
        stats_frame.setStyleSheet(
            "background-color: #0d0f14; border: 1px solid #5a4629; border-radius: 2px;"
        )
        stats_layout = QHBoxLayout(stats_frame)
        stats_layout.setContentsMargins(12, 10, 12, 10)
        stats_layout.setSpacing(20)

        self.total_maps_lbl = self._make_stat(stats_layout, "SAVED MAPS", "0")
        self.total_div_lbl = self._make_stat(stats_layout, "TOTAL DIVINE PROFIT", "0.00 Div", "#f0c975")
        self.avg_div_lbl = self._make_stat(stats_layout, "AVG PROFIT / MAP", "0.00 Div", "#d49442")
        self.best_map_lbl = self._make_stat(stats_layout, "MOST PROFITABLE MAP", "--", "#6bc47d")
        root.addWidget(stats_frame)

        # Table of sessions
        self.table = QTableWidget(0, 10)
        self.table.setHorizontalHeaderLabels(
            ["Date", "Map Session", "League", "Duration", "Orbs", "Gross Div", "Cost Div", "Net Div", "Net Ex", "Div/h"]
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        root.addWidget(self.table, 1)

        # Breakdown preview
        self.detail_lbl = QLabel("Select a map session to inspect its collected currencies.")
        self.detail_lbl.setWordWrap(True)
        self.detail_lbl.setStyleSheet(
            "background-color: #090b0f; border: 1px solid #2b2419; "
            "padding: 8px 10px; color: #c7b899; font-size: 12px;"
        )
        root.addWidget(self.detail_lbl)

        # Action buttons
        btn_row = QHBoxLayout()
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.setObjectName("DangerBtn")
        self.delete_btn.setEnabled(False)
        self.delete_btn.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.delete_btn)

        btn_row.addStretch(1)

        self.load_btn = QPushButton("Load into Cart")
        self.load_btn.setObjectName("PrimaryGoldBtn")
        self.load_btn.setEnabled(False)
        self.load_btn.clicked.connect(self._load_selected)
        btn_row.addWidget(self.load_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def _make_stat(
        self, parent_layout: QHBoxLayout, title: str, initial: str, color: str = "#e8dec8"
    ) -> QLabel:
        col = QVBoxLayout()
        col.setSpacing(2)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("border: none; color: #8e8370; font-size: 10px; font-weight: 700;")
        v_lbl = QLabel(initial)
        v_lbl.setStyleSheet(f"border: none; color: {color}; font-size: 15px; font-weight: 800;")
        col.addWidget(t_lbl)
        col.addWidget(v_lbl)
        parent_layout.addLayout(col)
        return v_lbl

    def _reload(self) -> None:
        self._sessions = self.map_tracker.list_sessions()
        stats = self.map_tracker.get_summary_stats()

        self.total_maps_lbl.setText(str(stats["count"]))
        self.total_div_lbl.setText(f"{ProfitCalculator.format_divine(stats['total_divine'])} Div")
        self.avg_div_lbl.setText(f"{ProfitCalculator.format_divine(stats['avg_divine'])} Div")
        best: MapSession | None = stats["best_session"]
        if best:
            self.best_map_lbl.setText(
                f"{best.name} ({ProfitCalculator.format_divine(best.total_divine)} Div)"
            )
        else:
            self.best_map_lbl.setText("--")

        self.table.setRowCount(len(self._sessions))
        for row, s in enumerate(self._sessions):
            dt_str = datetime.fromtimestamp(s.created_at).strftime("%Y-%m-%d %H:%M")
            dur_str = format_duration(s.duration_seconds) if s.duration_seconds > 0 else "--"
            div_hr = s.divine_per_hour
            div_hr_str = f"{ProfitCalculator.format_divine(div_hr)}/h" if div_hr is not None else "--"
            gross_val = s.gross_divine if s.gross_divine is not None else s.total_divine
            net_val = s.effective_net_divine
            items = [
                QTableWidgetItem(dt_str),
                QTableWidgetItem(s.name),
                QTableWidgetItem(s.league),
                QTableWidgetItem(dur_str),
                QTableWidgetItem(f"{s.total_items:,}"),
                QTableWidgetItem(f"{ProfitCalculator.format_divine(gross_val)} Div"),
                QTableWidgetItem(f"{ProfitCalculator.format_divine(s.cost_divine)} Div"),
                QTableWidgetItem(f"{ProfitCalculator.format_divine(net_val)} Div"),
                QTableWidgetItem(f"{ProfitCalculator.format_exalted(s.total_exalted)} Ex"),
                QTableWidgetItem(div_hr_str),
            ]
            for col_idx in (3, 4, 5, 6, 7, 8, 9):
                items[col_idx].setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            for col, it in enumerate(items):
                self.table.setItem(row, col, it)

        self.table.resizeColumnsToContents()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self._on_selection_changed()

    def _selected_session(self) -> MapSession | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        idx = rows[0].row()
        if 0 <= idx < len(self._sessions):
            return self._sessions[idx]
        return None

    def _on_selection_changed(self) -> None:
        s = self._selected_session()
        has_sel = s is not None
        self.delete_btn.setEnabled(has_sel)
        self.load_btn.setEnabled(has_sel)
        if s is None:
            self.detail_lbl.setText("Select a map session to inspect its collected currencies.")
            return
        parts = []
        for cid, qty in sorted(s.currencies.items(), key=lambda kv: -kv[1]):
            c_item = self.currency_manager.get_by_id(cid)
            cname = c_item.name if c_item else cid
            parts.append(f"{qty}x {cname}")
        self.detail_lbl.setText(f"<b>{s.name}:</b> " + ", ".join(parts))

    def _delete_selected(self) -> None:
        s = self._selected_session()
        if s is None:
            return
        self.map_tracker.delete_session(s.id)
        self._reload()

    def _load_selected(self) -> None:
        s = self._selected_session()
        if s is None:
            return
        self.load_session_requested.emit(s)
        self.accept()

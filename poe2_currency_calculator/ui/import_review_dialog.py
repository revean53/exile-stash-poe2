"""Review dialog for Start/End Currency Stash snapshots before applying to Loot Bag."""

from __future__ import annotations

from typing import Any, Literal

from PySide6.QtCore import Qt
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyManager


def compute_snapshot_diffs(
    before_counts: dict[str, int | Literal["unknown"]],
    after_counts: dict[str, int | Literal["unknown"]],
) -> tuple[dict[str, int], dict[str, int]]:
    """Return (positive_loot_diffs, negative_cost_diffs) for resolved integer counts."""
    positives: dict[str, int] = {}
    costs: dict[str, int] = {}
    all_ids = set(before_counts.keys()) | set(after_counts.keys())
    for cid in all_ids:
        b = before_counts.get(cid, 0)
        a = after_counts.get(cid, 0)
        if b == "unknown" or a == "unknown":
            continue
        diff = int(a) - int(b)
        if diff > 0:
            positives[cid] = diff
        elif diff < 0:
            costs[cid] = abs(diff)
    return positives, costs


class ImportReviewDialog(QDialog):
    """Displays Start vs End snapshot comparison, flags unknowns, and calculates net value."""

    def __init__(
        self,
        currency_manager: CurrencyManager,
        snapshot: dict[str, Any] | None,
        before_data: dict[str, Any],
        after_data: dict[str, Any],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.currency_manager = currency_manager
        self.market_snapshot = snapshot or {}
        self._before: dict[str, int | Literal["unknown"]] = dict(before_data["counts"])
        self._after: dict[str, int | Literal["unknown"]] = dict(after_data["counts"])
        self._before_conf: dict[str, float] = dict(before_data.get("confidences", {}))
        self._after_conf: dict[str, float] = dict(after_data.get("confidences", {}))
        self._cids = list(self._before.keys())

        self.result_positives: dict[str, int] = {}
        self.result_costs: dict[str, int] = {}

        self.setWindowTitle("Review Stash Snapshot Import")
        self.setModal(True)
        self.resize(820, 480)
        self._build_ui()
        self._populate_table()
        self._recompute_totals()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        root.setSpacing(10)

        hdr = QLabel("STASH SNAPSHOT REVIEW (START → END)")
        hdr.setObjectName("SectionHeader")
        root.addWidget(hdr)

        self.warn_lbl = QLabel(
            "⚠ Some slots could not be read with high confidence ('unknown'). "
            "Enter the exact integer counts before confirming."
        )
        self.warn_lbl.setStyleSheet(
            "background-color: #21180d; border: 1px solid #8c6d3f; "
            "color: #E3C27A; padding: 6px 10px; font-size: 12px;"
        )
        self.warn_lbl.hide()
        root.addWidget(self.warn_lbl)

        self.table = QTableWidget(len(self._cids), 6)
        self.table.setHorizontalHeaderLabels(
            ["Item", "Before", "After", "Difference", "Value (Div / Ex)", "Confidence"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        root.addWidget(self.table, 1)

        # Summary bar
        sum_frame = QFrame()
        sum_frame.setStyleSheet(
            "background-color: #08090c; border: 1px solid #4A3D26; border-radius: 2px;"
        )
        sum_layout = QHBoxLayout(sum_frame)
        sum_layout.setContentsMargins(12, 8, 12, 8)
        sum_layout.setSpacing(20)

        self.gross_lbl = QLabel("Loot (+): 0.00 Div")
        self.gross_lbl.setStyleSheet("border: none; color: #6BC47D; font-weight: 700; font-size: 13px;")
        sum_layout.addWidget(self.gross_lbl)

        self.cost_lbl = QLabel("Map Cost (−): 0.00 Div")
        self.cost_lbl.setStyleSheet("border: none; color: #D4635D; font-weight: 700; font-size: 13px;")
        sum_layout.addWidget(self.cost_lbl)

        self.net_lbl = QLabel("Net: 0.00 Div")
        self.net_lbl.setStyleSheet("border: none; color: #E3C27A; font-weight: 800; font-size: 14px;")
        sum_layout.addWidget(self.net_lbl)
        sum_layout.addStretch(1)
        root.addWidget(sum_frame)

        # Disclaimer + buttons
        foot = QHBoxLayout()
        disc = QLabel("This product isn't affiliated with or endorsed by Grinding Gear Games in any way.")
        disc.setStyleSheet("color: #7A746C; font-size: 11px;")
        foot.addWidget(disc)
        foot.addStretch(1)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        foot.addWidget(cancel_btn)

        self.confirm_btn = QPushButton("Confirm Import")
        self.confirm_btn.setObjectName("PrimaryGoldBtn")
        self.confirm_btn.clicked.connect(self._on_confirm)
        foot.addWidget(self.confirm_btn)
        root.addLayout(foot)

    def _populate_table(self) -> None:
        for row, cid in enumerate(self._cids):
            item = self.currency_manager.get_by_id(cid)
            name = item.name if item else cid
            name_it = QTableWidgetItem(name)
            name_it.setFlags(Qt.ItemIsEnabled)
            self.table.setItem(row, 0, name_it)

            for col, store in ((1, self._before), (2, self._after)):
                val = store.get(cid, 0)
                edit = QLineEdit()
                edit.setValidator(QIntValidator(0, 999999, edit))
                edit.setAlignment(Qt.AlignCenter)
                if val == "unknown":
                    edit.setPlaceholderText("unknown")
                    edit.setStyleSheet("border: 1px solid #D4635D; background: #1e1212; color: #ECE6DA;")
                else:
                    edit.setText(str(val))
                edit.textChanged.connect(lambda txt, r=row, c=col: self._on_cell_edited(r, c, txt))
                self.table.setCellWidget(row, col, edit)

            diff_it = QTableWidgetItem("--")
            diff_it.setFlags(Qt.ItemIsEnabled)
            diff_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 3, diff_it)

            val_it = QTableWidgetItem("--")
            val_it.setFlags(Qt.ItemIsEnabled)
            val_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 4, val_it)

            c_min = min(self._before_conf.get(cid, 0.0), self._after_conf.get(cid, 0.0))
            conf_txt = f"{int(round(c_min * 100))}%" if (self._before[cid] != "unknown" and self._after[cid] != "unknown") else "Unknown"
            conf_it = QTableWidgetItem(conf_txt)
            conf_it.setFlags(Qt.ItemIsEnabled)
            conf_it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 5, conf_it)

    def _on_cell_edited(self, row: int, col: int, text: str) -> None:
        cid = self._cids[row]
        store = self._before if col == 1 else self._after
        clean = text.strip()
        if clean.isdigit():
            store[cid] = int(clean)
            w = self.table.cellWidget(row, col)
            if w:
                w.setStyleSheet("")
        else:
            store[cid] = "unknown"
            w = self.table.cellWidget(row, col)
            if w:
                w.setStyleSheet("border: 1px solid #D4635D; background: #1e1212; color: #ECE6DA;")
        self._recompute_totals()

    def _recompute_totals(self) -> None:
        prices = self.market_snapshot.get("prices", {})
        ex_per_div = self.market_snapshot.get("exalted_per_divine")

        has_unknown = False
        gross_div = 0.0
        cost_div = 0.0

        for row, cid in enumerate(self._cids):
            b = self._before.get(cid, 0)
            a = self._after.get(cid, 0)
            diff_it = self.table.item(row, 3)
            val_it = self.table.item(row, 4)

            if b == "unknown" or a == "unknown":
                has_unknown = True
                diff_it.setText("Resolve")
                val_it.setText("--")
                continue

            diff = int(a) - int(b)
            diff_it.setText(f"+{diff:,}" if diff > 0 else f"{diff:,}")

            unit_div = (prices.get(cid) or {}).get("divine_value")
            if unit_div is not None:
                d_val = diff * float(unit_div)
                if d_val > 0:
                    gross_div += d_val
                elif d_val < 0:
                    cost_div += abs(d_val)
                if ex_per_div is not None:
                    e_val = d_val * float(ex_per_div)
                    val_it.setText(f"{ProfitCalculator.format_divine(d_val)} Div ({ProfitCalculator.format_exalted(e_val)} Ex)")
                else:
                    val_it.setText(f"{ProfitCalculator.format_divine(d_val)} Div")
            else:
                val_it.setText("N/A")

        net_div = gross_div - cost_div
        self.gross_lbl.setText(f"Loot (+): +{ProfitCalculator.format_divine(gross_div)} Div")
        self.cost_lbl.setText(f"Map Cost (−): −{ProfitCalculator.format_divine(cost_div)} Div")
        self.net_lbl.setText(f"Net: {ProfitCalculator.format_divine(net_div)} Div")

        self.warn_lbl.setVisible(has_unknown)
        self.confirm_btn.setEnabled(not has_unknown)

    def _on_confirm(self) -> None:
        if any(v == "unknown" for v in self._before.values()) or any(v == "unknown" for v in self._after.values()):
            return
        self.result_positives, self.result_costs = compute_snapshot_diffs(self._before, self._after)
        self.accept()

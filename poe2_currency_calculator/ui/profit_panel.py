"""Bottom summary, unified profit display, Farm Recorder (Div/h), & map session bar."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from core.calculator import PortfolioSummary, ProfitCalculator
from core.currency_manager import CurrencyManager


def format_duration(seconds: float) -> str:
    total = max(0, int(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


class ProfitPanelWidget(QFrame):
    """Bottom summary bar with unified Divine/Exalted wealth, Farm Recorder, and Map controls."""

    new_map_requested = Signal()
    save_map_requested = Signal(str)
    history_requested = Signal()
    timer_changed = Signal()

    def __init__(self, currency_manager: CurrencyManager, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("SummaryBar")
        self.currency_manager = currency_manager

        self._accumulated_sec: float = 0.0
        self._run_started_monotonic: float | None = None
        self._is_recording: bool = False
        self._last_summary: PortfolioSummary | None = None
        self._has_market_data: bool = False
        self._cost_divine: float = 0.0
        self._cost_exalted: float = 0.0

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        # Unified Total Profit card (Divine primary, Exalted equivalent underneath)
        profit_card = QFrame()
        profit_card.setStyleSheet(
            """
            QFrame {
                background-color: #080a0e;
                border: 1px solid #4A3D26;
                border-left: 3px solid #E3C27A;
                border-radius: 2px;
            }
            """
        )
        p_layout = QHBoxLayout(profit_card)
        p_layout.setContentsMargins(12, 7, 16, 7)
        p_layout.setSpacing(11)

        div_icon_lbl = QLabel()
        div_icon_lbl.setFixedSize(38, 38)
        div_icon_lbl.setAlignment(Qt.AlignCenter)
        div_icon_lbl.setStyleSheet("border: none; background: transparent;")
        div_path = self.currency_manager.get_icon_path("divine")
        if div_path and div_path.exists():
            pix = QPixmap(str(div_path))
            if not pix.isNull():
                div_icon_lbl.setPixmap(pix.scaled(36, 36, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        p_layout.addWidget(div_icon_lbl)

        p_text = QVBoxLayout()
        p_text.setSpacing(1)

        p_title = QLabel("TOTAL PROFIT")
        p_title.setStyleSheet(
            "border: none; background: transparent; color: #A8A29A; "
            "font-size: 10px; font-weight: 700; letter-spacing: 0.8px;"
        )
        p_text.addWidget(p_title)

        self.div_value_lbl = QLabel("0.00 Div")
        self.div_value_lbl.setStyleSheet(
            "border: none; background: transparent; color: #E3C27A; "
            "font-size: 21px; font-weight: 800;"
        )
        p_text.addWidget(self.div_value_lbl)

        ex_equiv_row = QHBoxLayout()
        ex_equiv_row.setContentsMargins(0, 0, 0, 0)
        ex_equiv_row.setSpacing(5)

        ex_mini = QLabel()
        ex_mini.setFixedSize(13, 13)
        ex_mini.setStyleSheet("border: none; background: transparent;")
        ex_path = self.currency_manager.get_icon_path("exalted")
        if ex_path and ex_path.exists():
            epix = QPixmap(str(ex_path))
            if not epix.isNull():
                ex_mini.setPixmap(epix.scaled(13, 13, Qt.KeepAspectRatio, Qt.SmoothTransformation))

        self.ex_value_lbl = QLabel("≈ 0.00 Ex")
        self.ex_value_lbl.setStyleSheet(
            "border: none; background: transparent; color: #A8A29A; "
            "font-size: 12px; font-weight: 600;"
        )
        ex_equiv_row.addWidget(self.ex_value_lbl)
        ex_equiv_row.addWidget(ex_mini)
        ex_equiv_row.addStretch(1)
        p_text.addLayout(ex_equiv_row)

        p_layout.addLayout(p_text)
        root.addWidget(profit_card)

        # Farm Recorder (Timer + Div/h) card
        rec_frame = QFrame()
        rec_frame.setStyleSheet(
            """
            QFrame {
                background-color: #080a0e;
                border: 1px solid #4A3D26;
                border-radius: 2px;
            }
            """
        )
        rec_layout = QHBoxLayout(rec_frame)
        rec_layout.setContentsMargins(12, 7, 10, 7)
        rec_layout.setSpacing(12)

        rec_info = QVBoxLayout()
        rec_info.setSpacing(1)

        rec_top = QHBoxLayout()
        rec_top.setSpacing(8)
        self.rec_status_lbl = QLabel("● IDLE")
        self.rec_status_lbl.setStyleSheet(
            "border: none; background: transparent; color: #A8A29A; "
            "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )
        rec_top.addWidget(self.rec_status_lbl)

        self.timer_lbl = QLabel("00:00:00")
        self.timer_lbl.setStyleSheet(
            "border: none; background: transparent; color: #ECE6DA; "
            "font-family: 'Consolas', 'Courier New', monospace; font-size: 14px; font-weight: 700;"
        )
        rec_top.addWidget(self.timer_lbl)
        rec_info.addLayout(rec_top)

        self.div_hr_lbl = QLabel("-- Div/h")
        self.div_hr_lbl.setStyleSheet(
            "border: none; background: transparent; color: #E3C27A; "
            "font-size: 16px; font-weight: 800;"
        )
        rec_info.addWidget(self.div_hr_lbl)

        self.ex_hr_lbl = QLabel("-- Ex/h")
        self.ex_hr_lbl.setStyleSheet(
            "border: none; background: transparent; color: #A8A29A; font-size: 12px;"
        )
        rec_info.addWidget(self.ex_hr_lbl)
        rec_layout.addLayout(rec_info)

        rec_btns = QVBoxLayout()
        rec_btns.setSpacing(4)
        self.record_btn = QPushButton("▶ Start Farm")
        self.record_btn.setFixedWidth(104)
        self.record_btn.clicked.connect(self.toggle_recording)
        rec_btns.addWidget(self.record_btn)

        self.reset_timer_btn = QPushButton("↺ Reset")
        self.reset_timer_btn.setFixedWidth(104)
        self.reset_timer_btn.clicked.connect(self.reset_timer)
        rec_btns.addWidget(self.reset_timer_btn)
        rec_layout.addLayout(rec_btns)

        root.addWidget(rec_frame)

        # Quiet metadata (count & rate)
        meta_col = QVBoxLayout()
        meta_col.setSpacing(3)
        self.count_lbl = QLabel("0 types · 0 items")
        self.count_lbl.setStyleSheet("color: #ECE6DA; font-size: 12px; font-weight: 600;")
        meta_col.addWidget(self.count_lbl)

        self.rate_lbl = QLabel("1 Div = -- Ex")
        self.rate_lbl.setStyleSheet("color: #A8A29A; font-size: 12px;")
        meta_col.addWidget(self.rate_lbl)

        self.warn_lbl = QLabel("")
        self.warn_lbl.setStyleSheet("color: #D49A4A; font-size: 11px;")
        self.warn_lbl.hide()
        meta_col.addWidget(self.warn_lbl)
        root.addLayout(meta_col)

        root.addStretch(1)

        # Map Session Controls (Save Map Session is the ONLY filled gold CTA)
        session_col = QVBoxLayout()
        session_col.setSpacing(6)

        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        lbl = QLabel("Map:")
        lbl.setStyleSheet("color: #A8A29A; font-size: 12px; font-weight: 600;")
        name_row.addWidget(lbl)

        self.map_name_input = QLineEdit()
        self.map_name_input.setPlaceholderText("e.g. T15 Breach - Savanna")
        self.map_name_input.setFocusPolicy(Qt.ClickFocus)
        self.map_name_input.setFixedWidth(230)
        self.map_name_input.returnPressed.connect(self.map_name_input.clearFocus)
        name_row.addWidget(self.map_name_input)
        session_col.addLayout(name_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.new_map_btn = QPushButton("New Map")
        self.new_map_btn.setToolTip("Clear current cart, reset timer, and start a new map")
        self.new_map_btn.clicked.connect(self.new_map_requested.emit)
        btn_row.addWidget(self.new_map_btn)

        self.save_map_btn = QPushButton("Save Map Session")
        self.save_map_btn.setObjectName("PrimaryGoldBtn")
        self.save_map_btn.setEnabled(False)
        self.save_map_btn.clicked.connect(self._on_save_clicked)
        btn_row.addWidget(self.save_map_btn)

        self.history_btn = QPushButton("Map History")
        self.history_btn.clicked.connect(self.history_requested.emit)
        btn_row.addWidget(self.history_btn)

        session_col.addLayout(btn_row)
        root.addLayout(session_col)

    # ---- Farm Recorder methods ----

    def elapsed_seconds(self) -> float:
        if self._is_recording and self._run_started_monotonic is not None:
            return self._accumulated_sec + (time.monotonic() - self._run_started_monotonic)
        return self._accumulated_sec

    def set_elapsed_seconds(self, seconds: float) -> None:
        self._accumulated_sec = max(0.0, float(seconds))
        self._run_started_monotonic = time.monotonic() if self._is_recording else None
        self._sync_timer_chrome()
        self._refresh_timer_display()

    def toggle_recording(self) -> None:
        if self._is_recording:
            self.stop_recording()
        else:
            self.start_recording()

    def start_recording(self) -> None:
        if self._is_recording:
            return
        self._is_recording = True
        self._run_started_monotonic = time.monotonic()
        self._tick_timer.start()
        self._sync_timer_chrome()
        self._refresh_timer_display()
        self.timer_changed.emit()

    def stop_recording(self) -> None:
        if not self._is_recording:
            return
        self._accumulated_sec = self.elapsed_seconds()
        self._run_started_monotonic = None
        self._is_recording = False
        self._tick_timer.stop()
        self._sync_timer_chrome()
        self._refresh_timer_display()
        self.timer_changed.emit()

    def reset_timer(self) -> None:
        self._tick_timer.stop()
        self._is_recording = False
        self._accumulated_sec = 0.0
        self._run_started_monotonic = None
        self._sync_timer_chrome()
        self._refresh_timer_display()
        self.timer_changed.emit()

    def _sync_timer_chrome(self) -> None:
        if self._is_recording:
            self.rec_status_lbl.setText("● REC")
            self.rec_status_lbl.setStyleSheet(
                "border: none; background: transparent; color: #EF5350; "
                "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
            )
            self.record_btn.setText("■ Stop")
            self.record_btn.setStyleSheet(
                "background: #2b1313; border: 1px solid #a84942; color: #f5c2bf;"
            )
        elif self._accumulated_sec > 0:
            self.rec_status_lbl.setText("❚❚ PAUSED")
            self.rec_status_lbl.setStyleSheet(
                "border: none; background: transparent; color: #D49A4A; "
                "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
            )
            self.record_btn.setText("▶ Resume")
            self.record_btn.setStyleSheet("")
        else:
            self.rec_status_lbl.setText("● IDLE")
            self.rec_status_lbl.setStyleSheet(
                "border: none; background: transparent; color: #A8A29A; "
                "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
            )
            self.record_btn.setText("▶ Start Farm")
            self.record_btn.setStyleSheet("")

    def _on_tick(self) -> None:
        self._refresh_timer_display()

    def _refresh_timer_display(self) -> None:
        elapsed = self.elapsed_seconds()
        self.timer_lbl.setText(format_duration(elapsed))

        if not self._has_market_data or self._last_summary is None or elapsed < 5.0:
            self.div_hr_lbl.setText("-- Div/h")
            if self._is_recording:
                self.ex_hr_lbl.setText("Calculating in 5s...")
            elif elapsed > 0:
                self.ex_hr_lbl.setText("Need 5s+ to calculate")
            else:
                self.ex_hr_lbl.setText("Press Start Farm")
            return

        hours = elapsed / 3600.0
        net_div = self._last_summary.total_divine - self._cost_divine
        div_hr = net_div / hours
        self.div_hr_lbl.setText(f"{ProfitCalculator.format_divine(div_hr)} Div/h")
        if self._last_summary.exalted_per_divine is not None:
            net_ex = self._last_summary.total_exalted - self._cost_exalted
            ex_hr = net_ex / hours
            self.ex_hr_lbl.setText(f"{ProfitCalculator.format_exalted(ex_hr)} Ex/h")
        else:
            self.ex_hr_lbl.setText("-- Ex/h")

    # ---- Map session & portfolio methods ----

    def _on_save_clicked(self) -> None:
        self.save_map_requested.emit(self.map_name_input.text())

    def set_map_name(self, name: str) -> None:
        self.map_name_input.setText(name)

    def update_summary(
        self,
        summary: PortfolioSummary,
        has_market_data: bool,
        cost_divine: float = 0.0,
        cost_exalted: float = 0.0,
    ) -> None:
        self._last_summary = summary
        self._has_market_data = has_market_data
        self._cost_divine = max(0.0, float(cost_divine))
        self._cost_exalted = max(0.0, float(cost_exalted))

        net_div = summary.total_divine - self._cost_divine
        net_ex = summary.total_exalted - self._cost_exalted

        self.div_value_lbl.setText(
            f"{ProfitCalculator.format_divine(net_div)} Div" if has_market_data else "N/A"
        )
        if has_market_data and summary.exalted_per_divine is not None:
            self.ex_value_lbl.setText(f"≈ {ProfitCalculator.format_exalted(net_ex)} Ex")
            if self._cost_divine > 0:
                self.rate_lbl.setText(
                    f"Gross {ProfitCalculator.format_divine(summary.total_divine)} · "
                    f"Cost −{ProfitCalculator.format_divine(self._cost_divine)} Div"
                )
            else:
                self.rate_lbl.setText(
                    f"1 Div = {ProfitCalculator.format_exalted(summary.exalted_per_divine)} Ex"
                )
        else:
            self.ex_value_lbl.setText("≈ N/A")
            self.rate_lbl.setText("1 Div = -- Ex")

        self.count_lbl.setText(
            f"{summary.distinct_currencies} types · {summary.total_items_count:,} items"
        )
        self.save_map_btn.setEnabled(summary.total_items_count > 0 or self._cost_divine > 0)

        warnings: list[str] = []
        if summary.unpriced_count > 0:
            warnings.append(f"{summary.unpriced_count} unpriced item(s)")
        if summary.has_estimated_values and summary.total_items_count > 0:
            warnings.append("Estimated rate")

        if warnings:
            self.warn_lbl.setText("⚠ " + " · ".join(warnings))
            self.warn_lbl.show()
        else:
            self.warn_lbl.hide()

        self._refresh_timer_display()

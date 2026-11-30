"""Bottom summary, Farm Recorder (Div/h), & map session bar."""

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
    """Bottom summary bar with Divine/Exalted totals, Farm Recorder (Div/h), and Map Session controls."""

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

        self._tick_timer = QTimer(self)
        self._tick_timer.setInterval(1000)
        self._tick_timer.timeout.connect(self._on_tick)

        self._build_ui()

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 10)
        root.setSpacing(14)

        # Divine Orb total card
        div_card = self._make_value_card("TOTAL DIVINE VALUE", "divine", "#f0c975")
        self.div_value_lbl = div_card["value"]
        self.div_sub_lbl = div_card["sub"]
        root.addWidget(div_card["frame"])

        # Exalted Orb total card
        ex_card = self._make_value_card("TOTAL EXALTED VALUE", "exalted", "#d49442")
        self.ex_value_lbl = ex_card["value"]
        self.ex_sub_lbl = ex_card["sub"]
        root.addWidget(ex_card["frame"])

        # Farm Recorder (Timer + Div/h) card
        rec_frame = QFrame()
        rec_frame.setStyleSheet(
            """
            QFrame {
                background-color: #090b0f;
                border: 1px solid #5a4629;
                border-left: 3px solid #6bc47d;
                border-radius: 2px;
            }
            """
        )
        rec_layout = QHBoxLayout(rec_frame)
        rec_layout.setContentsMargins(10, 6, 10, 6)
        rec_layout.setSpacing(10)

        rec_info = QVBoxLayout()
        rec_info.setSpacing(1)

        rec_top = QHBoxLayout()
        rec_top.setSpacing(6)
        self.rec_status_lbl = QLabel("● IDLE")
        self.rec_status_lbl.setStyleSheet(
            "border: none; background: transparent; color: #8e8370; "
            "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )
        rec_top.addWidget(self.rec_status_lbl)

        self.timer_lbl = QLabel("00:00:00")
        self.timer_lbl.setStyleSheet(
            "border: none; background: transparent; color: #e8dec8; "
            "font-family: 'Consolas', 'Courier New', monospace; font-size: 14px; font-weight: 700;"
        )
        rec_top.addWidget(self.timer_lbl)
        rec_info.addLayout(rec_top)

        self.div_hr_lbl = QLabel("-- Div/h")
        self.div_hr_lbl.setStyleSheet(
            "border: none; background: transparent; color: #f0c975; "
            "font-size: 15px; font-weight: 800;"
        )
        rec_info.addWidget(self.div_hr_lbl)

        self.ex_hr_lbl = QLabel("-- Ex/h")
        self.ex_hr_lbl.setStyleSheet(
            "border: none; background: transparent; color: #d49442; font-size: 10px;"
        )
        rec_info.addWidget(self.ex_hr_lbl)
        rec_layout.addLayout(rec_info)

        rec_btns = QVBoxLayout()
        rec_btns.setSpacing(4)
        self.record_btn = QPushButton("▶ Start Farm")
        self.record_btn.setFixedWidth(104)
        self.record_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1d3b24, stop:1 #112416);"
            "border: 1px solid #4e8c5b; color: #b9f0c4; padding: 4px 8px; font-size: 11px;"
        )
        self.record_btn.clicked.connect(self.toggle_recording)
        rec_btns.addWidget(self.record_btn)

        self.reset_timer_btn = QPushButton("↺ Reset")
        self.reset_timer_btn.setFixedWidth(104)
        self.reset_timer_btn.setStyleSheet("padding: 3px 8px; font-size: 11px;")
        self.reset_timer_btn.clicked.connect(self.reset_timer)
        rec_btns.addWidget(self.reset_timer_btn)
        rec_layout.addLayout(rec_btns)

        root.addWidget(rec_frame)

        # Count & rate info
        meta_col = QVBoxLayout()
        meta_col.setSpacing(3)
        self.count_lbl = QLabel("0 Currencies (0 Orbs)")
        self.count_lbl.setStyleSheet("font-weight: 700; color: #e8dec8; font-size: 12px;")
        meta_col.addWidget(self.count_lbl)

        self.rate_lbl = QLabel("1 Divine = -- Exalted")
        self.rate_lbl.setStyleSheet("color: #a39782; font-size: 11px;")
        meta_col.addWidget(self.rate_lbl)

        self.warn_lbl = QLabel("")
        self.warn_lbl.setStyleSheet("color: #d49442; font-size: 10px;")
        self.warn_lbl.hide()
        meta_col.addWidget(self.warn_lbl)
        root.addLayout(meta_col)

        root.addStretch(1)

        # Map Session Controls
        session_col = QVBoxLayout()
        session_col.setSpacing(5)

        name_row = QHBoxLayout()
        name_row.setSpacing(6)
        lbl = QLabel("Map Session:")
        lbl.setStyleSheet("color: #a39782; font-size: 11px; font-weight: 600;")
        name_row.addWidget(lbl)

        self.map_name_input = QLineEdit()
        self.map_name_input.setPlaceholderText("e.g. T15 Breach - Savanna")
        self.map_name_input.setFocusPolicy(Qt.ClickFocus)
        self.map_name_input.setFixedWidth(210)
        self.map_name_input.returnPressed.connect(self.map_name_input.clearFocus)
        name_row.addWidget(self.map_name_input)
        session_col.addLayout(name_row)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.new_map_btn = QPushButton("New Map")
        self.new_map_btn.setToolTip("Clear current cart, reset timer, and start a new map session")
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

    def _make_value_card(self, title: str, currency_id: str, accent_color: str) -> dict:
        frame = QFrame()
        frame.setStyleSheet(
            f"""
            QFrame {{
                background-color: #090b0f;
                border: 1px solid #5a4629;
                border-left: 3px solid {accent_color};
                border-radius: 2px;
            }}
            """
        )
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(10, 6, 12, 6)
        layout.setSpacing(9)

        icon_lbl = QLabel()
        icon_lbl.setFixedSize(34, 34)
        icon_lbl.setAlignment(Qt.AlignCenter)
        icon_lbl.setStyleSheet("border: none; background: transparent;")
        icon_path = self.currency_manager.get_icon_path(currency_id)
        if icon_path and icon_path.exists():
            pix = QPixmap(str(icon_path))
            if not pix.isNull():
                icon_lbl.setPixmap(pix.scaled(32, 32, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(icon_lbl)

        text_col = QVBoxLayout()
        text_col.setSpacing(0)

        title_lbl = QLabel(title)
        title_lbl.setStyleSheet(
            "border: none; background: transparent; color: #a39782; "
            "font-size: 10px; font-weight: 700; letter-spacing: 0.7px;"
        )
        text_col.addWidget(title_lbl)

        val_lbl = QLabel("0.00")
        val_lbl.setStyleSheet(
            f"border: none; background: transparent; color: {accent_color}; "
            "font-size: 20px; font-weight: 800;"
        )
        text_col.addWidget(val_lbl)

        sub_lbl = QLabel("Divine Orbs" if currency_id == "divine" else "Exalted Orbs")
        sub_lbl.setStyleSheet("border: none; background: transparent; color: #6c6559; font-size: 10px;")
        text_col.addWidget(sub_lbl)

        layout.addLayout(text_col)
        return {"frame": frame, "value": val_lbl, "sub": sub_lbl}

    # ---- Farm Recorder methods ----

    def elapsed_seconds(self) -> float:
        if self._is_recording and self._run_started_monotonic is not None:
            return self._accumulated_sec + (time.monotonic() - self._run_started_monotonic)
        return self._accumulated_sec

    def set_elapsed_seconds(self, seconds: float) -> None:
        self._accumulated_sec = max(0.0, float(seconds))
        self._run_started_monotonic = time.monotonic() if self._is_recording else None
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
        self.rec_status_lbl.setText("● REC")
        self.rec_status_lbl.setStyleSheet(
            "border: none; background: transparent; color: #ef5350; "
            "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )
        self.record_btn.setText("■ Stop")
        self.record_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4a1c1c, stop:1 #2b1010);"
            "border: 1px solid #a84942; color: #f5c2bf; padding: 4px 8px; font-size: 11px;"
        )
        self._refresh_timer_display()
        self.timer_changed.emit()

    def stop_recording(self) -> None:
        if not self._is_recording:
            return
        self._accumulated_sec = self.elapsed_seconds()
        self._run_started_monotonic = None
        self._is_recording = False
        self._tick_timer.stop()
        self.rec_status_lbl.setText("❚❚ PAUSED" if self._accumulated_sec > 0 else "● IDLE")
        self.rec_status_lbl.setStyleSheet(
            f"border: none; background: transparent; color: {'#d49442' if self._accumulated_sec > 0 else '#8e8370'}; "
            "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )
        self.record_btn.setText("▶ Resume" if self._accumulated_sec > 0 else "▶ Start Farm")
        self.record_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1d3b24, stop:1 #112416);"
            "border: 1px solid #4e8c5b; color: #b9f0c4; padding: 4px 8px; font-size: 11px;"
        )
        self._refresh_timer_display()
        self.timer_changed.emit()

    def reset_timer(self) -> None:
        self._tick_timer.stop()
        self._is_recording = False
        self._accumulated_sec = 0.0
        self._run_started_monotonic = None
        self.rec_status_lbl.setText("● IDLE")
        self.rec_status_lbl.setStyleSheet(
            "border: none; background: transparent; color: #8e8370; "
            "font-size: 10px; font-weight: 800; letter-spacing: 0.6px;"
        )
        self.record_btn.setText("▶ Start Farm")
        self.record_btn.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1d3b24, stop:1 #112416);"
            "border: 1px solid #4e8c5b; color: #b9f0c4; padding: 4px 8px; font-size: 11px;"
        )
        self._refresh_timer_display()
        self.timer_changed.emit()

    def _on_tick(self) -> None:
        self._refresh_timer_display()

    def _refresh_timer_display(self) -> None:
        elapsed = self.elapsed_seconds()
        self.timer_lbl.setText(format_duration(elapsed))

        if not self._has_market_data or self._last_summary is None or elapsed < 5.0:
            self.div_hr_lbl.setText("-- Div/h")
            self.ex_hr_lbl.setText("-- Ex/h")
            return

        hours = elapsed / 3600.0
        div_hr = self._last_summary.total_divine / hours
        self.div_hr_lbl.setText(f"{ProfitCalculator.format_divine(div_hr)} Div/h")
        if self._last_summary.exalted_per_divine is not None:
            ex_hr = self._last_summary.total_exalted / hours
            self.ex_hr_lbl.setText(f"{ProfitCalculator.format_exalted(ex_hr)} Ex/h")
        else:
            self.ex_hr_lbl.setText("-- Ex/h")

    # ---- Map session & portfolio methods ----

    def _on_save_clicked(self) -> None:
        self.save_map_requested.emit(self.map_name_input.text())

    def set_map_name(self, name: str) -> None:
        self.map_name_input.setText(name)

    def update_summary(self, summary: PortfolioSummary, has_market_data: bool) -> None:
        self._last_summary = summary
        self._has_market_data = has_market_data

        self.div_value_lbl.setText(
            ProfitCalculator.format_divine(summary.total_divine) if has_market_data else "N/A"
        )
        if has_market_data and summary.exalted_per_divine is not None:
            self.ex_value_lbl.setText(ProfitCalculator.format_exalted(summary.total_exalted))
            self.rate_lbl.setText(
                f"1 Divine = {ProfitCalculator.format_exalted(summary.exalted_per_divine)} Exalted"
            )
        else:
            self.ex_value_lbl.setText("N/A")
            self.rate_lbl.setText("1 Divine = -- Exalted")

        self.count_lbl.setText(
            f"{summary.distinct_currencies} Currencies  ({summary.total_items_count:,} Orbs)"
        )
        self.save_map_btn.setEnabled(summary.total_items_count > 0)

        warnings: list[str] = []
        if summary.unpriced_count > 0:
            warnings.append(f"{summary.unpriced_count} unpriced item(s) excluded")
        if summary.has_estimated_values and summary.total_items_count > 0:
            warnings.append("Includes estimated conversion")

        if warnings:
            self.warn_lbl.setText("⚠ " + " • ".join(warnings))
            self.warn_lbl.show()
        else:
            self.warn_lbl.hide()

        self._refresh_timer_display()

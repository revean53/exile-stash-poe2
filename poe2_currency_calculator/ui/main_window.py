"""Main application window for the PoE2 Currency Stash & Map Profit Calculator."""

from __future__ import annotations

from datetime import datetime
import json
from typing import Any

from PySide6.QtCore import QObject, QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from api.market_cache import MarketCache
from api.poe_ninja import PoeNinjaClient, PoeNinjaError
from config import (
    APP_NAME,
    APP_STATE_FILE,
    APP_SUBTITLE,
    AUTO_REFRESH_SECONDS,
    DEFAULT_LEAGUE,
    FALLBACK_LEAGUES,
)
from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyManager
from core.map_tracker import MapSession, MapTracker
from ui.currency_stash import CurrencyStashWidget
from ui.map_history_dialog import MapHistoryDialog
from ui.profit_panel import ProfitPanelWidget
from ui.quantity_popup import QuantityPopup
from ui.shopping_cart import ShoppingCartWidget


class LeaguesWorker(QObject):
    finished = Signal(list)

    def __init__(self, client: PoeNinjaClient) -> None:
        super().__init__()
        self.client = client

    def run(self) -> None:
        leagues = self.client.fetch_leagues()
        self.finished.emit(leagues)


class MarketWorker(QObject):
    succeeded = Signal(str, dict, list)
    failed = Signal(str, str)

    def __init__(self, client: PoeNinjaClient, league: str) -> None:
        super().__init__()
        self.client = client
        self.league = league

    def run(self) -> None:
        try:
            snapshot = self.client.fetch_market_snapshot(self.league)
            # Download any missing icons in background thread
            new_icons: list[str] = []
            for cid, item in (snapshot.get("items") or {}).items():
                img = item.get("image_path", "")
                if img and self.client.download_icon_if_missing(cid, img):
                    new_icons.append(cid)
            self.succeeded.emit(self.league, snapshot, new_icons)
        except PoeNinjaError as exc:
            self.failed.emit(self.league, str(exc))
        except Exception as exc:  # pragma: no cover - defensive guard
            self.failed.emit(self.league, str(exc))


class MainWindow(QMainWindow):
    """Primary desktop window combining the PoE2 Currency Stash and Shopping Cart."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} — {APP_SUBTITLE}")
        self.resize(1340, 840)
        self.setMinimumSize(1020, 680)

        self.client = PoeNinjaClient()
        self.cache = MarketCache()
        self.currency_manager = CurrencyManager()
        self.calculator = ProfitCalculator(self.currency_manager)
        self.map_tracker = MapTracker()

        self._league = DEFAULT_LEAGUE
        self._selections: dict[str, int] = {}
        self._snapshot: dict[str, Any] | None = None
        self._active_threads: list[QThread] = []
        self._is_fetching = False

        self._load_app_state()
        self._build_ui()
        self._apply_cached_or_fetch()

        # Auto-refresh timer
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(AUTO_REFRESH_SECONDS * 1000)
        self._refresh_timer.timeout.connect(lambda: self.refresh_market(force=True))
        self._refresh_timer.start()

        # Fetch league list asynchronously
        self._fetch_leagues_async()

    def _load_app_state(self) -> None:
        if not APP_STATE_FILE.exists():
            return
        try:
            state = json.loads(APP_STATE_FILE.read_text(encoding="utf-8"))
            if isinstance(state, dict):
                self._league = str(state.get("league") or DEFAULT_LEAGUE)
                raw_sel = state.get("selections") or {}
                if isinstance(raw_sel, dict):
                    self._selections = {
                        str(k): int(v) for k, v in raw_sel.items() if int(v) > 0
                    }
                self._saved_map_name = str(state.get("map_name") or "")
                self._saved_elapsed_sec = float(state.get("elapsed_seconds") or 0.0)
                return
        except (OSError, json.JSONDecodeError, ValueError):
            pass
        self._saved_map_name = ""
        self._saved_elapsed_sec = 0.0

    def _save_app_state(self) -> None:
        APP_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "league": self._league,
            "map_name": self.profit_panel.map_name_input.text() if hasattr(self, "profit_panel") else "",
            "elapsed_seconds": self.profit_panel.elapsed_seconds() if hasattr(self, "profit_panel") else 0.0,
            "selections": self._selections,
        }
        APP_STATE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # TOP BAR
        top_bar = QFrame()
        top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 10, 16, 10)
        top_layout.setSpacing(14)

        # Emblem icon (Divine Orb)
        emblem = QLabel()
        emblem.setFixedSize(36, 36)
        emblem.setAlignment(Qt.AlignCenter)
        div_icon = self.currency_manager.get_icon_path("divine")
        if div_icon and div_icon.exists():
            emblem.setPixmap(
                QPixmap(str(div_icon)).scaled(34, 34, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            )
        top_layout.addWidget(emblem)

        title_lbl = QLabel(APP_NAME.upper())
        title_lbl.setObjectName("AppTitle")
        top_layout.addWidget(title_lbl)

        top_layout.addStretch(1)

        # League selector
        league_lbl = QLabel("League:")
        league_lbl.setStyleSheet("color: #a39782; font-weight: 600;")
        top_layout.addWidget(league_lbl)

        self.league_combo = QComboBox()
        self.league_combo.setMinimumWidth(170)
        for name in FALLBACK_LEAGUES:
            self.league_combo.addItem(name, name)
        idx = self.league_combo.findData(self._league)
        if idx >= 0:
            self.league_combo.setCurrentIndex(idx)
        else:
            self.league_combo.addItem(self._league, self._league)
            self.league_combo.setCurrentIndex(self.league_combo.count() - 1)
        self.league_combo.currentIndexChanged.connect(self._on_league_changed)
        top_layout.addWidget(self.league_combo)

        # API status & last update
        self.status_pill = QLabel("● Initializing")
        self.status_pill.setStyleSheet(
            "background-color: #13161e; border: 1px solid #3c301e; "
            "border-radius: 2px; padding: 4px 10px; color: #a39782; font-weight: 700; font-size: 11px;"
        )
        top_layout.addWidget(self.status_pill)

        self.updated_lbl = QLabel("Last update: --")
        self.updated_lbl.setStyleSheet("color: #8e8370; font-size: 11px;")
        top_layout.addWidget(self.updated_lbl)

        self.refresh_btn = QPushButton("Refresh Prices")
        self.refresh_btn.clicked.connect(lambda: self.refresh_market(force=True))
        top_layout.addWidget(self.refresh_btn)

        root.addWidget(top_bar)

        # MAIN CONTENT AREA (Stash + Shopping Cart)
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 12, 12, 12)
        body_layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)

        self.stash_widget = CurrencyStashWidget(self.currency_manager)
        self.stash_widget.slot_clicked.connect(self._on_slot_clicked)
        self.stash_widget.slot_quick_increment.connect(self._on_quick_increment)
        splitter.addWidget(self.stash_widget)

        self.cart_widget = ShoppingCartWidget(self.currency_manager)
        self.cart_widget.quantity_changed.connect(self._set_currency_quantity)
        self.cart_widget.item_removed.connect(lambda cid: self._set_currency_quantity(cid, 0))
        self.cart_widget.clear_requested.connect(self._clear_cart)
        splitter.addWidget(self.cart_widget)

        splitter.setStretchFactor(0, 65)
        splitter.setStretchFactor(1, 35)
        body_layout.addWidget(splitter, 1)

        # BOTTOM SUMMARY BAR
        self.profit_panel = ProfitPanelWidget(self.currency_manager)
        if getattr(self, "_saved_map_name", ""):
            self.profit_panel.set_map_name(self._saved_map_name)
        if getattr(self, "_saved_elapsed_sec", 0.0) > 0:
            self.profit_panel.set_elapsed_seconds(self._saved_elapsed_sec)
        self.profit_panel.map_name_input.textChanged.connect(lambda _: self._save_app_state())
        self.profit_panel.timer_changed.connect(self._save_app_state)
        self.profit_panel.new_map_requested.connect(self._start_new_map)
        self.profit_panel.save_map_requested.connect(self._save_map_session)
        self.profit_panel.history_requested.connect(self._open_history_dialog)
        body_layout.addWidget(self.profit_panel)

        root.addWidget(body, 1)

        # Initial UI sync
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()

    def _set_status(self, text: str, color: str, border: str = "#3c301e") -> None:
        self.status_pill.setText(text)
        self.status_pill.setStyleSheet(
            f"background-color: #13161e; border: 1px solid {border}; "
            f"border-radius: 2px; padding: 4px 10px; color: {color}; font-weight: 700; font-size: 11px;"
        )

    def _update_timestamp_label(self, updated_at: float | None) -> None:
        if not updated_at:
            self.updated_lbl.setText("Last update: --")
            return
        dt = datetime.fromtimestamp(updated_at).strftime("%H:%M:%S")
        self.updated_lbl.setText(f"Updated: {dt}")

    def _apply_cached_or_fetch(self) -> None:
        cached = self.cache.get_snapshot(self._league)
        if cached:
            self._snapshot = cached
            self.stash_widget.set_market_snapshot(cached)
            self._recalculate_portfolio()
            self._update_timestamp_label(cached.get("updated_at"))
            if self.cache.is_fresh(self._league):
                self._set_status("● Cached (Fresh)", "#6bc47d", "#335e3c")
                return
            self._set_status("● Cached (Refreshing...)", "#d49442", "#6e4e22")
        self.refresh_market(force=True)

    def _fetch_leagues_async(self) -> None:
        thread = QThread(self)
        worker = LeaguesWorker(self.client)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_leagues_loaded)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: self._cleanup_thread(thread))
        self._active_threads.append(thread)
        thread.start()

    def _on_leagues_loaded(self, leagues: list[dict[str, Any]]) -> None:
        if not leagues:
            return
        current = self._league
        self.league_combo.blockSignals(True)
        self.league_combo.clear()
        for lg in leagues:
            name = lg.get("name")
            if name:
                label = f"{name} ★" if lg.get("indexed") else name
                self.league_combo.addItem(label, name)
        idx = self.league_combo.findData(current)
        if idx >= 0:
            self.league_combo.setCurrentIndex(idx)
        self.league_combo.blockSignals(False)

    def refresh_market(self, force: bool = False) -> None:
        if self._is_fetching:
            return
        if not force and self.cache.is_fresh(self._league):
            return

        self._is_fetching = True
        self.refresh_btn.setEnabled(False)
        self._set_status("● Syncing poe.ninja...", "#f0c975", "#8c6d3f")

        thread = QThread(self)
        worker = MarketWorker(self.client, self._league)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.succeeded.connect(self._on_market_succeeded)
        worker.failed.connect(self._on_market_failed)
        worker.succeeded.connect(thread.quit)
        worker.failed.connect(thread.quit)
        worker.succeeded.connect(worker.deleteLater)
        worker.failed.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(lambda: self._cleanup_thread(thread))
        self._active_threads.append(thread)
        thread.start()

    def _cleanup_thread(self, thread: QThread) -> None:
        if thread in self._active_threads:
            self._active_threads.remove(thread)

    def _on_market_succeeded(
        self, league: str, snapshot: dict[str, Any], _new_icons: list[str]
    ) -> None:
        self._is_fetching = False
        self.refresh_btn.setEnabled(True)
        self.cache.save_snapshot(league, snapshot)

        if league != self._league:
            return

        self._snapshot = snapshot
        discovered = snapshot.get("items") or {}
        if discovered:
            self.currency_manager.merge_discovered_items(discovered)
            self.stash_widget.sync_new_items()

        self.stash_widget.set_market_snapshot(snapshot)
        self._recalculate_portfolio()
        self._update_timestamp_label(snapshot.get("updated_at"))
        self._set_status("● Live (poe.ninja)", "#6bc47d", "#335e3c")

    def _on_market_failed(self, league: str, error_msg: str) -> None:
        self._is_fetching = False
        self.refresh_btn.setEnabled(True)
        if league != self._league:
            return
        if self._snapshot:
            self._set_status("● Offline (Using Cache)", "#d49442", "#6e4e22")
        else:
            self._set_status("● API Offline", "#d4635d", "#6e302c")
        self.statusBar().showMessage(f"Market sync failed: {error_msg}", 6000)

    def _on_league_changed(self) -> None:
        new_league = self.league_combo.currentData()
        if not new_league or new_league == self._league:
            return
        self._league = str(new_league)
        self._snapshot = None
        self._save_app_state()
        self._apply_cached_or_fetch()

    def _on_slot_clicked(self, currency_id: str, global_pos: QPoint) -> None:
        item = self.currency_manager.get_by_id(currency_id)
        if not item:
            return
        current_qty = self._selections.get(currency_id, 0)
        icon_path = self.currency_manager.get_icon_path(currency_id)

        prices = (self._snapshot or {}).get("prices", {})
        ex_per_div = (self._snapshot or {}).get("exalted_per_divine")
        entry = prices.get(currency_id)
        unit_div = float(entry["divine_value"]) if entry and entry.get("divine_value") is not None else None
        unit_ex = (unit_div * ex_per_div) if (unit_div is not None and ex_per_div is not None) else None

        popup = QuantityPopup(
            item=item,
            current_qty=current_qty,
            icon_path=icon_path,
            unit_divine=unit_div,
            unit_exalted=unit_ex,
            anchor_global=global_pos,
            parent=self,
        )
        popup.quantity_confirmed.connect(self._set_currency_quantity)
        popup.exec()

    def _on_quick_increment(self, currency_id: str, delta: int) -> None:
        new_qty = max(0, self._selections.get(currency_id, 0) + delta)
        self._set_currency_quantity(currency_id, new_qty)

    def _set_currency_quantity(self, currency_id: str, quantity: int) -> None:
        if quantity <= 0:
            self._selections.pop(currency_id, None)
        else:
            self._selections[currency_id] = int(quantity)
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _clear_cart(self) -> None:
        if not self._selections:
            return
        self._selections.clear()
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _recalculate_portfolio(self) -> None:
        summary = self.calculator.calculate(self._selections, self._snapshot)
        self.cart_widget.update_summary(summary)
        self.profit_panel.update_summary(summary, has_market_data=self._snapshot is not None)

    def _start_new_map(self) -> None:
        self._selections.clear()
        self.profit_panel.set_map_name("")
        self.profit_panel.reset_timer()
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _save_map_session(self, map_name: str) -> None:
        if not self._selections:
            return
        self.profit_panel.stop_recording()
        elapsed = self.profit_panel.elapsed_seconds()
        summary = self.calculator.calculate(self._selections, self._snapshot)
        session = self.map_tracker.save_session(
            name=map_name,
            league=self._league,
            currencies=self._selections,
            total_divine=summary.total_divine,
            total_exalted=summary.total_exalted,
            total_items=summary.total_items_count,
            exalted_per_divine=summary.exalted_per_divine,
            duration_seconds=elapsed,
        )
        div_hr_line = ""
        if session.divine_per_hour is not None:
            div_hr_line = f"\nSpeed: {ProfitCalculator.format_divine(session.divine_per_hour)} Div/h"
        QMessageBox.information(
            self,
            "Map Session Saved",
            f"Saved '{session.name}' ({session.league})\n"
            f"Total Profit: {ProfitCalculator.format_divine(session.total_divine)} Divine "
            f"({ProfitCalculator.format_exalted(session.total_exalted)} Exalted)"
            f"{div_hr_line}",
        )
        self._start_new_map()

    def _open_history_dialog(self) -> None:
        dlg = MapHistoryDialog(self.map_tracker, self.currency_manager, self)
        dlg.load_session_requested.connect(self._load_map_session)
        dlg.exec()

    def _load_map_session(self, session: MapSession) -> None:
        self._selections = dict(session.currencies)
        self.profit_panel.set_map_name(session.name)
        self.profit_panel.set_elapsed_seconds(session.duration_seconds)
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def closeEvent(self, event) -> None:
        self._save_app_state()
        for thread in list(self._active_threads):
            if thread.isRunning():
                thread.quit()
                thread.wait(2000)
        super().closeEvent(event)

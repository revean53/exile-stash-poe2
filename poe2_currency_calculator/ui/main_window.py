"""Main application window for the PoE2 Currency Stash & Map Profit Calculator."""

from __future__ import annotations

from datetime import datetime
import ctypes
import json
import sys
import time
from typing import Any

import uuid

from PySide6.QtCore import QObject, QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from api.market_cache import MarketCache
from api.poe_ninja import PoeNinjaClient, PoeNinjaError
from capture.hotkey_manager import GlobalHotkeyManager
from capture.screen_capture import (
    capture_virtual_desktop_physical,
    crop_physical_region,
    read_clipboard_image,
)
from config import (
    APP_NAME,
    APP_STATE_FILE,
    APP_SUBTITLE,
    AUTO_REFRESH_SECONDS,
    CACHE_TTL_SECONDS,
    DEFAULT_LEAGUE,
    ENABLE_STASH_IMPORT,
    FALLBACK_LEAGUES,
)
from core.calculator import ProfitCalculator
from core.currency_manager import CurrencyManager
from core.map_tracker import MapSession, MapTracker
from recognition.stash_reader import StashReader
from ui.currency_stash import CurrencyStashWidget
from ui.import_notice_dialog import ImportNoticeDialog
from ui.import_review_dialog import ImportReviewDialog
from ui.map_history_dialog import MapHistoryDialog
from ui.profit_panel import ProfitPanelWidget
from ui.quantity_popup import QuantityPopup
from ui.region_selector import RegionSelectorDialog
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
            # Emit prices immediately so UI updates within ~1-2s; download only truly missing icons
            self.succeeded.emit(self.league, snapshot, [])
            for cid, item in (snapshot.get("items") or {}).items():
                img = item.get("image_path", "")
                if img:
                    self.client.download_icon_if_missing(cid, img)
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
        self._map_cost: dict[str, int] = {}
        self._undo_stack: list[tuple[dict[str, int], dict[str, int], str | None]] = []
        self._snapshot: dict[str, Any] | None = None
        self._active_threads: list[tuple[QThread, QObject]] = []
        self._is_fetching = False

        # Stash Screenshot Import state
        self._import_notice_accepted = False
        self._capture_hotkey = "Ctrl+Shift+S"
        self._capture_region: dict | None = None
        self._capture_mode: str = "start"  # "start" | "end"
        self._start_snapshot: dict[str, Any] | None = None
        self._end_snapshot: dict[str, Any] | None = None
        self._applied_pair_ids: set[str] = set()

        self.stash_reader = StashReader() if ENABLE_STASH_IMPORT else None
        self.hotkey_manager = GlobalHotkeyManager(self) if ENABLE_STASH_IMPORT else None
        if self.hotkey_manager is not None:
            self.hotkey_manager.triggered.connect(self._on_global_hotkey_triggered)

        self._load_app_state()
        self._build_ui()
        self._apply_dark_titlebar()

        # Syncing spinner timer (must exist before _apply_cached_or_fetch)
        self._spin_frames = ["◐", "◓", "◑", "◒"]
        self._spin_idx = 0
        self._spin_timer = QTimer(self)
        self._spin_timer.setInterval(140)
        self._spin_timer.timeout.connect(self._on_spin_tick)

        self._apply_cached_or_fetch()

        if ENABLE_STASH_IMPORT:
            # Ctrl+V clipboard paste shortcut (single clipboard read per press)
            self._paste_shortcut = QShortcut(QKeySequence("Ctrl+V"), self)
            self._paste_shortcut.activated.connect(self._on_paste_shortcut)

            if self._import_notice_accepted and self._capture_hotkey and self.hotkey_manager is not None:
                ok, err = self.hotkey_manager.register(self._capture_hotkey)
                if not ok and err:
                    self.statusBar().showMessage(err, 8000)

        # Auto-refresh timer
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(AUTO_REFRESH_SECONDS * 1000)
        self._refresh_timer.timeout.connect(lambda: self.refresh_market(force=True))
        self._refresh_timer.start()

        # Relative age update timer (every 30s)
        self._age_timer = QTimer(self)
        self._age_timer.setInterval(30_000)
        self._age_timer.timeout.connect(self._refresh_freshness_indicator)
        self._age_timer.start()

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
                raw_cost = state.get("map_cost") or {}
                if isinstance(raw_cost, dict):
                    self._map_cost = {str(k): int(v) for k, v in raw_cost.items() if int(v) > 0}
                self._import_notice_accepted = bool(state.get("import_notice_accepted", False))
                self._capture_hotkey = str(state.get("capture_hotkey") or "Ctrl+Shift+S")
                region = state.get("capture_region")
                if isinstance(region, dict) and {"x", "y", "w", "h"}.issubset(region.keys()):
                    self._capture_region = region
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
            "map_cost": self._map_cost,
            "import_notice_accepted": self._import_notice_accepted,
            "capture_hotkey": self._capture_hotkey,
            "capture_region": self._capture_region,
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
        league_lbl.setStyleSheet("color: #A8A29A; font-size: 12px; font-weight: 600;")
        top_layout.addWidget(league_lbl)

        self.league_combo = QComboBox()
        self.league_combo.setMinimumWidth(175)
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
            "border-radius: 2px; padding: 4px 10px; color: #A8A29A; font-weight: 700; font-size: 11px;"
        )
        top_layout.addWidget(self.status_pill)

        self.updated_lbl = QLabel("Updated: --")
        self.updated_lbl.setStyleSheet("color: #A8A29A; font-size: 12px;")
        top_layout.addWidget(self.updated_lbl)

        self.refresh_btn = QPushButton("Refresh Prices")
        self.refresh_btn.clicked.connect(lambda: self.refresh_market(force=True))
        top_layout.addWidget(self.refresh_btn)

        root.addWidget(top_bar)

        # SCREENSHOT IMPORT BAR (Single-shot manual capture, Start/End Snapshot)
        import_bar = QFrame()
        import_bar.setStyleSheet(
            "QFrame { background-color: #0b0d12; border-bottom: 1px solid #2b2419; }"
        )
        imp_layout = QHBoxLayout(import_bar)
        imp_layout.setContentsMargins(16, 6, 16, 6)
        imp_layout.setSpacing(8)

        imp_lbl = QLabel("STASH IMPORT:")
        imp_lbl.setStyleSheet("border: none; color: #A8A29A; font-size: 11px; font-weight: 700;")
        imp_layout.addWidget(imp_lbl)

        self.start_mode_btn = QPushButton("1. Start Snapshot")
        self.start_mode_btn.setCheckable(True)
        self.start_mode_btn.setChecked(True)
        self.start_mode_btn.setProperty("togglePill", True)
        self.start_mode_btn.clicked.connect(lambda: self._set_capture_mode("start"))
        imp_layout.addWidget(self.start_mode_btn)

        self.end_mode_btn = QPushButton("2. End Snapshot")
        self.end_mode_btn.setCheckable(True)
        self.end_mode_btn.setProperty("togglePill", True)
        self.end_mode_btn.clicked.connect(lambda: self._set_capture_mode("end"))
        imp_layout.addWidget(self.end_mode_btn)

        self.snap_status_lbl = QLabel("Start: --  |  End: --")
        self.snap_status_lbl.setStyleSheet("border: none; color: #A8A29A; font-size: 12px;")
        imp_layout.addWidget(self.snap_status_lbl)

        self.review_import_btn = QPushButton("Review & Import")
        self.review_import_btn.setEnabled(False)
        self.review_import_btn.clicked.connect(self._open_import_review)
        imp_layout.addWidget(self.review_import_btn)

        imp_layout.addStretch(1)

        hk_lbl = QLabel("Hotkey:")
        hk_lbl.setStyleSheet("border: none; color: #A8A29A; font-size: 11px;")
        imp_layout.addWidget(hk_lbl)

        self.hotkey_input = QLineEdit(self._capture_hotkey)
        self.hotkey_input.setFixedWidth(105)
        self.hotkey_input.setFocusPolicy(Qt.ClickFocus)
        imp_layout.addWidget(self.hotkey_input)

        set_hk_btn = QPushButton("Set")
        set_hk_btn.clicked.connect(self._on_set_hotkey_clicked)
        imp_layout.addWidget(set_hk_btn)

        reselect_btn = QPushButton("Reselect Area")
        reselect_btn.setToolTip("Freeze one frame and select the Currency Stash Tab region")
        reselect_btn.clicked.connect(self._reselect_capture_region)
        imp_layout.addWidget(reselect_btn)

        disc_lbl = QLabel("Not affiliated with Grinding Gear Games")
        disc_lbl.setToolTip("This product isn't affiliated with or endorsed by Grinding Gear Games in any way.")
        disc_lbl.setStyleSheet("border: none; color: #7A746C; font-size: 11px;")
        imp_layout.addWidget(disc_lbl)

        root.addWidget(import_bar)
        if not ENABLE_STASH_IMPORT:
            import_bar.hide()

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
        self.cart_widget.item_removed.connect(self._remove_currency_item)
        self.cart_widget.clear_requested.connect(self._clear_cart)
        self.cart_widget.undo_requested.connect(self._undo_last_action)
        splitter.addWidget(self.cart_widget)

        splitter.setStretchFactor(0, 60)
        splitter.setStretchFactor(1, 40)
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

    def _apply_dark_titlebar(self) -> None:
        if sys.platform != "win32":
            return
        try:
            hwnd = int(self.winId())
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(value), ctypes.sizeof(value)
            )
        except Exception:
            pass

    def _on_spin_tick(self) -> None:
        self._spin_idx = (self._spin_idx + 1) % len(self._spin_frames)
        frame = self._spin_frames[self._spin_idx]
        self._set_status(f"{frame} Syncing...", "#E3C27A", "#705C3A")

    @staticmethod
    def _format_age(updated_at: float | None) -> str:
        if not updated_at:
            return "--"
        age_sec = max(0, int(time.time() - float(updated_at)))
        if age_sec < 60:
            return "Just now"
        if age_sec < 3600:
            return f"{age_sec // 60}m ago"
        return datetime.fromtimestamp(updated_at).strftime("%H:%M")

    def _update_timestamp_label(self, updated_at: float | None) -> None:
        if not updated_at:
            self.updated_lbl.setText("Updated: --")
            return
        self.updated_lbl.setText(f"Updated: {self._format_age(updated_at)}")

    def _refresh_freshness_indicator(self) -> None:
        if not self._snapshot or self._is_fetching:
            return
        updated_at = self._snapshot.get("updated_at")
        self._update_timestamp_label(updated_at)
        if updated_at and (time.time() - float(updated_at)) > CACHE_TTL_SECONDS:
            self._set_status("● Stale (Refresh)", "#D49A4A", "#6e4e22")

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
        thread.finished.connect(lambda t=thread, w=worker: self._cleanup_thread(t, w))
        self._active_threads.append((thread, worker))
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
        self._spin_idx = 0
        self._set_status("◐ Syncing...", "#E3C27A", "#705C3A")
        self._spin_timer.start()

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
        thread.finished.connect(lambda t=thread, w=worker: self._cleanup_thread(t, w))
        self._active_threads.append((thread, worker))
        thread.start()

    def _cleanup_thread(self, thread: QThread, worker: QObject) -> None:
        pair = (thread, worker)
        if pair in self._active_threads:
            self._active_threads.remove(pair)

    def _on_market_succeeded(
        self, league: str, snapshot: dict[str, Any], _new_icons: list[str]
    ) -> None:
        self._is_fetching = False
        self._spin_timer.stop()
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
        self._spin_timer.stop()
        self.refresh_btn.setEnabled(True)
        if league != self._league:
            return
        if self._snapshot:
            age = self._format_age(self._snapshot.get("updated_at"))
            self._set_status(f"● Offline · {age} prices", "#D49A4A", "#6e4e22")
        else:
            self._set_status("● Offline · No cache", "#D4635D", "#6e302c")
        self.status_pill.setToolTip(f"Last error: {error_msg}")
        self.statusBar().showMessage(f"Market sync failed: {error_msg}", 8000)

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

    def _push_undo(self, applied_pair_id: str | None = None) -> None:
        self._undo_stack.append((dict(self._selections), dict(self._map_cost), applied_pair_id))
        if len(self._undo_stack) > 15:
            self._undo_stack.pop(0)
        self.cart_widget.set_can_undo(True)

    def _undo_last_action(self) -> None:
        if not self._undo_stack:
            return
        prev_sel, prev_cost, pair_id = self._undo_stack.pop()
        self._selections = prev_sel
        self._map_cost = prev_cost
        if pair_id:
            self._applied_pair_ids.discard(pair_id)
        self.cart_widget.set_can_undo(len(self._undo_stack) > 0)
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _remove_currency_item(self, currency_id: str) -> None:
        if currency_id in self._selections:
            self._push_undo()
            self._selections.pop(currency_id, None)
            self.stash_widget.set_selections(self._selections)
            self._recalculate_portfolio()
            self._save_app_state()

    def _set_currency_quantity(self, currency_id: str, quantity: int) -> None:
        if quantity <= 0:
            self._remove_currency_item(currency_id)
            return
        self._selections[currency_id] = int(quantity)
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _clear_cart(self) -> None:
        if not self._selections and not self._map_cost:
            return
        self._push_undo()
        self._selections.clear()
        self._map_cost.clear()
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _calculate_cost_totals(self) -> tuple[float, float]:
        if not self._map_cost or not self._snapshot:
            return 0.0, 0.0
        cost_summary = self.calculator.calculate(self._map_cost, self._snapshot)
        return cost_summary.total_divine, cost_summary.total_exalted

    def _recalculate_portfolio(self) -> None:
        summary = self.calculator.calculate(self._selections, self._snapshot)
        cost_div, cost_ex = self._calculate_cost_totals()
        self.cart_widget.update_summary(summary)
        self.profit_panel.update_summary(
            summary,
            has_market_data=self._snapshot is not None,
            cost_divine=cost_div,
            cost_exalted=cost_ex,
        )

    def _start_new_map(self) -> None:
        self._selections.clear()
        self._map_cost.clear()
        self.profit_panel.set_map_name("")
        self.profit_panel.reset_timer()
        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

    def _save_map_session(self, map_name: str) -> None:
        if not self._selections and not self._map_cost:
            return
        self.profit_panel.stop_recording()
        elapsed = self.profit_panel.elapsed_seconds()
        summary = self.calculator.calculate(self._selections, self._snapshot)
        cost_div, cost_ex = self._calculate_cost_totals()
        net_div = summary.total_divine - cost_div
        net_ex = summary.total_exalted - cost_ex

        session = self.map_tracker.save_session(
            name=map_name,
            league=self._league,
            currencies=self._selections,
            total_divine=net_div,
            total_exalted=net_ex,
            total_items=summary.total_items_count,
            exalted_per_divine=summary.exalted_per_divine,
            duration_seconds=elapsed,
            gross_divine=summary.total_divine,
            cost_divine=cost_div,
            net_divine=net_div,
        )
        div_hr_line = ""
        if session.divine_per_hour is not None:
            div_hr_line = f"\nSpeed: {ProfitCalculator.format_divine(session.divine_per_hour)} Div/h"
        QMessageBox.information(
            self,
            "Map Session Saved",
            f"Saved '{session.name}' ({session.league})\n"
            f"Net Profit: {ProfitCalculator.format_divine(net_div)} Divine "
            f"(Gross {ProfitCalculator.format_divine(summary.total_divine)} · Cost {ProfitCalculator.format_divine(cost_div)})"
            f"{div_hr_line}",
        )
        self._start_new_map()

    # ---- Stash Screenshot Import flow ----

    def _ensure_import_notice(self) -> bool:
        if self._import_notice_accepted:
            return True
        dlg = ImportNoticeDialog(self)
        if dlg.exec() != ImportNoticeDialog.Accepted:
            return False
        self._import_notice_accepted = True
        self._save_app_state()
        ok, err = self.hotkey_manager.register(self._capture_hotkey)
        if not ok and err:
            QMessageBox.warning(self, "Hotkey Registration", err)
        return True

    def _set_capture_mode(self, mode: str) -> None:
        self._capture_mode = mode
        self.start_mode_btn.setChecked(mode == "start")
        self.end_mode_btn.setChecked(mode == "end")

    def _on_set_hotkey_clicked(self) -> None:
        if not self._ensure_import_notice():
            return
        new_hk = self.hotkey_input.text().strip()
        ok, err = self.hotkey_manager.register(new_hk)
        if not ok:
            QMessageBox.warning(self, "Hotkey Conflict", err)
            self.hotkey_input.setText(self._capture_hotkey)
            return
        self._capture_hotkey = new_hk
        self._save_app_state()
        self.statusBar().showMessage(f"Global capture hotkey set to {new_hk}", 4000)

    def _reselect_capture_region(self) -> None:
        if not self._ensure_import_notice():
            return
        full_img, _ = capture_virtual_desktop_physical()
        sel_dlg = RegionSelectorDialog(full_img, self)
        if sel_dlg.exec() == RegionSelectorDialog.Accepted and sel_dlg.selected_region:
            self._capture_region = sel_dlg.selected_region
            self._save_app_state()
            self.statusBar().showMessage("Currency Stash capture region updated.", 4000)

    def _on_global_hotkey_triggered(self) -> None:
        if not self._ensure_import_notice():
            return
        full_img, meta = capture_virtual_desktop_physical()
        if self._capture_region is None:
            sel_dlg = RegionSelectorDialog(full_img, self)
            if sel_dlg.exec() != RegionSelectorDialog.Accepted or not sel_dlg.selected_region:
                return
            self._capture_region = sel_dlg.selected_region
            self._save_app_state()

        try:
            cropped = crop_physical_region(full_img, self._capture_region)
        except ValueError as exc:
            QMessageBox.warning(self, "Capture Region Error", str(exc))
            return

        self._process_captured_region(
            cropped,
            region_key=dict(self._capture_region),
            resolution=meta["resolution"],
        )

    def _on_paste_shortcut(self) -> None:
        if not self._ensure_import_notice():
            return
        pasted = read_clipboard_image()
        if pasted is None:
            QMessageBox.information(self, "Clipboard Empty", "No image found in clipboard.")
            return
        self._process_captured_region(
            pasted,
            region_key={"x": 0, "y": 0, "w": pasted.width, "h": pasted.height},
            resolution=[pasted.width, pasted.height],
        )

    def _process_captured_region(
        self,
        region_img,
        region_key: dict,
        resolution: list[int],
    ) -> None:
        report = self.stash_reader.read_stash(region_img)
        if not report.is_valid_tab:
            QMessageBox.warning(self, "Invalid Stash Tab", report.error_message)
            return

        snap_data = {
            "id": str(uuid.uuid4())[:8],
            "counts": {cid: res.quantity for cid, res in report.slots.items()},
            "confidences": {cid: res.confidence for cid, res in report.slots.items()},
            "league": self._league,
            "region": {k: region_key.get(k) for k in ("x", "y", "w", "h")},
            "resolution": list(resolution),
        }

        if self._capture_mode == "start":
            self._start_snapshot = snap_data
            self._set_capture_mode("end")
        else:
            self._end_snapshot = snap_data

        self._update_snapshot_status()

    def _update_snapshot_status(self) -> None:
        s_txt = f"Start: {self._start_snapshot['league']}" if self._start_snapshot else "Start: --"
        e_txt = f"End: {self._end_snapshot['league']}" if self._end_snapshot else "End: --"
        self.snap_status_lbl.setText(f"{s_txt}  |  {e_txt}")
        self.review_import_btn.setEnabled(
            self._start_snapshot is not None and self._end_snapshot is not None
        )

    @staticmethod
    def validate_snapshot_pair(start: dict[str, Any], end: dict[str, Any]) -> tuple[bool, str]:
        if start.get("league") != end.get("league"):
            return False, f"League mismatch: Start ({start.get('league')}) vs End ({end.get('league')})."
        if start.get("region") != end.get("region"):
            return False, "Capture region changed between Start and End snapshots."
        if start.get("resolution") != end.get("resolution"):
            return False, "Screen resolution changed between Start and End snapshots."
        return True, ""

    def _open_import_review(self) -> None:
        if not self._start_snapshot or not self._end_snapshot:
            return
        pair_id = f"{self._start_snapshot['id']}_{self._end_snapshot['id']}"
        if pair_id in self._applied_pair_ids:
            QMessageBox.warning(self, "Already Imported", "This snapshot pair has already been imported.")
            return

        ok, err = self.validate_snapshot_pair(self._start_snapshot, self._end_snapshot)
        if not ok:
            QMessageBox.warning(self, "Snapshot Pair Rejected", err)
            return

        dlg = ImportReviewDialog(
            self.currency_manager,
            self._snapshot,
            self._start_snapshot,
            self._end_snapshot,
            self,
        )
        if dlg.exec() != ImportReviewDialog.Accepted:
            return

        # Single-apply guard + Undo snapshot + additive import
        self._push_undo(applied_pair_id=pair_id)
        self._applied_pair_ids.add(pair_id)

        for cid, qty in dlg.result_positives.items():
            self._selections[cid] = self._selections.get(cid, 0) + qty
        for cid, cost_qty in dlg.result_costs.items():
            self._map_cost[cid] = self._map_cost.get(cid, 0) + cost_qty

        self.stash_widget.set_selections(self._selections)
        self._recalculate_portfolio()
        self._save_app_state()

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
        if self.hotkey_manager is not None:
            self.hotkey_manager.unregister()
        self._save_app_state()
        for thread, _worker in list(self._active_threads):
            if thread.isRunning():
                thread.quit()
                thread.wait(2000)
        super().closeEvent(event)

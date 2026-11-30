"""Windows global hotkey registration using RegisterHotKey with MOD_NOREPEAT."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import sys

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312

_VK_MAP: dict[str, int] = {
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{chr(c): c for c in range(ord("0"), ord("9") + 1)},
    "SPACE": 0x20,
    "INSERT": 0x2D,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
}


def parse_hotkey(hotkey_str: str) -> tuple[int, int] | None:
    """Parse 'Ctrl+Shift+S' or 'F9' into (win32_modifiers, vk_code)."""
    parts = [p.strip().upper() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        return None
    mods = MOD_NOREPEAT
    vk: int | None = None
    for part in parts:
        if part in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif part == "SHIFT":
            mods |= MOD_SHIFT
        elif part == "ALT":
            mods |= MOD_ALT
        elif part in _VK_MAP:
            vk = _VK_MAP[part]
        else:
            return None
    if vk is None:
        return None
    return mods, vk


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, hotkey_id: int, callback) -> None:
        super().__init__()
        self.hotkey_id = hotkey_id
        self.callback = callback

    def nativeEventFilter(self, event_type, message):  # type: ignore[override]
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == self.hotkey_id:
                self.callback()
                return True, 0
        return False, 0


class GlobalHotkeyManager(QObject):
    """Registers a single global Windows hotkey without polling or hooks."""

    triggered = Signal()
    HOTKEY_ID = 0x2E01

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._registered = False
        self._current_hotkey = ""
        self._filter: _WinHotkeyFilter | None = None

    @property
    def current_hotkey(self) -> str:
        return self._current_hotkey

    def register(self, hotkey_str: str) -> tuple[bool, str]:
        """Register a global hotkey. Returns (ok, error_message)."""
        self.unregister()
        parsed = parse_hotkey(hotkey_str)
        if parsed is None:
            return False, f"Invalid hotkey format: '{hotkey_str}' (use e.g. Ctrl+Shift+S or F9)."

        if sys.platform != "win32":
            self._current_hotkey = hotkey_str
            return True, ""

        mods, vk = parsed
        ok = bool(ctypes.windll.user32.RegisterHotKey(None, self.HOTKEY_ID, mods, vk))
        if not ok:
            err = ctypes.GetLastError()
            if err == 1409:
                return False, f"Hotkey '{hotkey_str}' is already in use by another application."
            return False, f"Could not register hotkey '{hotkey_str}' (Windows error {err})."

        app = QApplication.instance()
        if app is not None:
            self._filter = _WinHotkeyFilter(self.HOTKEY_ID, self.triggered.emit)
            app.installNativeEventFilter(self._filter)

        self._registered = True
        self._current_hotkey = hotkey_str
        return True, ""

    def unregister(self) -> None:
        app = QApplication.instance()
        if app is not None and self._filter is not None:
            app.removeNativeEventFilter(self._filter)
            self._filter = None
        if self._registered and sys.platform == "win32":
            ctypes.windll.user32.UnregisterHotKey(None, self.HOTKEY_ID)
        self._registered = False

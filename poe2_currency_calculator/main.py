"""Entry point for the Path of Exile 2 Currency Stash & Map Profit Calculator."""

from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from config import BUNDLE_DIR, BUNDLED_ICONS_DIR, CURRENCY_ICONS_DIR
from ui.main_window import MainWindow
from ui.styles import build_stylesheet


def _resolve_app_icon() -> QIcon:
    for candidate in (
        BUNDLE_DIR / "assets" / "exalted.ico",
        CURRENCY_ICONS_DIR / "exalted.png",
        BUNDLED_ICONS_DIR / "exalted.png",
    ):
        if candidate.exists():
            return QIcon(str(candidate))
    return QIcon()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Exile Stash")
    app.setCursorFlashTime(0)
    app.setStyleSheet(build_stylesheet())

    app_icon = _resolve_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    window = MainWindow()
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

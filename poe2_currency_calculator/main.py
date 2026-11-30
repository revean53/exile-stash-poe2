"""Entry point for the Path of Exile 2 Currency Stash & Map Profit Calculator."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow
from ui.styles import build_stylesheet


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("PoE2 Currency Stash")
    app.setCursorFlashTime(0)
    app.setStyleSheet(build_stylesheet())

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

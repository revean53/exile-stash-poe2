"""First-run compliance & privacy notice for Stash Screenshot Import."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class ImportNoticeDialog(QDialog):
    """Explicitly informs the user about single-shot local capture before enabling import."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Stash Screenshot Import — Privacy & Policy Notice")
        self.setModal(True)
        self.resize(520, 340)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("STASH SCREENSHOT IMPORT")
        title.setObjectName("SectionHeader")
        root.addWidget(title)

        body = QLabel(
            "<b>What is captured:</b><br>"
            "• Exactly <b>one</b> screen frame (cropped to your selected Currency Stash region) "
            "or <b>one</b> clipboard image per manual hotkey / Ctrl+V press.<br><br>"
            "<b>How it is processed:</b><br>"
            "• All image analysis runs 100% locally on your PC.<br>"
            "• Captured images are never uploaded, saved, or kept in memory after reading.<br>"
            "• No background timers, polling, file watchers, or game interaction are used.<br><br>"
            "<span style='color:#A8A29A'>This product isn't affiliated with or endorsed by "
            "Grinding Gear Games in any way.</span>"
        )
        body.setWordWrap(True)
        body.setStyleSheet(
            "background-color: #08090c; border: 1px solid #4A3D26; "
            "padding: 12px; color: #ECE6DA; font-size: 12px; line-height: 1.4;"
        )
        root.addWidget(body, 1)

        btns = QHBoxLayout()
        btns.addStretch(1)

        cancel_btn = QPushButton("Decline")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        accept_btn = QPushButton("I Understand & Accept")
        accept_btn.setObjectName("PrimaryGoldBtn")
        accept_btn.clicked.connect(self.accept)
        btns.addWidget(accept_btn)
        root.addLayout(btns)

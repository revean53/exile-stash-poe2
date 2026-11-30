"""Dark fantasy Path of Exile 2 inspired QSS theme and color tokens."""

PALETTE = {
    "bg_void": "#07080b",
    "bg_panel": "#0d0f14",
    "bg_surface": "#13161e",
    "bg_elevated": "#1a1e28",
    "bg_slot": "#090b0f",
    "bg_slot_hover": "#151922",
    "bg_slot_selected": "#191610",
    "border_dark": "#252932",
    "border_bronze": "#5a4629",
    "border_gold": "#a88446",
    "border_gold_bright": "#dfc07c",
    "text_primary": "#e8dec8",
    "text_secondary": "#a39782",
    "text_muted": "#6c6559",
    "divine_gold": "#f0c975",
    "exalted_amber": "#d49442",
    "positive_green": "#6bc47d",
    "negative_red": "#d4635d",
    "danger_red": "#9e3b36",
}


def build_stylesheet() -> str:
    p = PALETTE
    return f"""
    QMainWindow, QDialog {{
        background-color: {p['bg_void']};
        color: {p['text_primary']};
        font-family: "Segoe UI", "Roboto", sans-serif;
        font-size: 13px;
    }}

    QWidget {{
        color: {p['text_primary']};
        font-family: "Segoe UI", "Roboto", sans-serif;
        outline: none;
    }}

    /* Top Header Bar */
    #TopBar {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #141720, stop:1 #0b0d12);
        border-bottom: 2px solid {p['border_bronze']};
    }}

    #AppTitle {{
        font-family: "Cinzel", "Georgia", "Times New Roman", serif;
        font-size: 19px;
        font-weight: 700;
        color: {p['divine_gold']};
        letter-spacing: 1px;
    }}

    #AppSubtitle {{
        font-size: 11px;
        color: {p['text_secondary']};
        letter-spacing: 0.5px;
    }}

    /* Stash & Cart Main Frames */
    #StashFrame, #CartFrame, #SummaryBar {{
        background-color: {p['bg_panel']};
        border: 1px solid {p['border_bronze']};
        border-radius: 3px;
    }}

    #SectionHeader {{
        font-family: "Cinzel", "Georgia", serif;
        font-size: 14px;
        font-weight: 700;
        color: {p['divine_gold']};
        letter-spacing: 0.8px;
        padding: 2px 0px;
    }}

    /* Inputs & Comboboxes */
    QLineEdit, QComboBox, QSpinBox {{
        background-color: {p['bg_slot']};
        color: {p['text_primary']};
        border: 1px solid {p['border_bronze']};
        border-radius: 2px;
        padding: 4px 8px;
        selection-background-color: {p['border_gold']};
        selection-color: #07080b;
    }}

    QSpinBox QLineEdit {{
        padding: 0px;
        border: none;
        background: transparent;
        color: {p['text_primary']};
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid {p['border_gold_bright']};
    }}

    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border_gold']};
        selection-background-color: #2c2416;
        selection-color: {p['divine_gold']};
    }}

    /* Buttons */
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #23201b, stop:1 #141210);
        color: {p['text_primary']};
        border: 1px solid {p['border_bronze']};
        border-radius: 2px;
        padding: 6px 12px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #30291e, stop:1 #1c1813);
        border: 1px solid {p['border_gold']};
        color: {p['divine_gold']};
    }}

    QPushButton:pressed {{
        background-color: #0e0d0b;
    }}

    QPushButton:disabled {{
        color: {p['text_muted']};
        border-color: {p['border_dark']};
        background: #101217;
    }}

    QPushButton#PrimaryGoldBtn {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #6e5326, stop:1 #453214);
        border: 1px solid {p['border_gold_bright']};
        color: #fff3d6;
    }}

    QPushButton#PrimaryGoldBtn:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #876630, stop:1 #59411b);
        color: #ffffff;
    }}

    QPushButton#DangerBtn {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #3a1a1a, stop:1 #241010);
        border: 1px solid #6e302c;
        color: #f0b8b5;
    }}

    QPushButton#DangerBtn:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #522323, stop:1 #361616);
        border: 1px solid #a84942;
    }}

    /* Category Filter Pills */
    QPushButton[categoryTab="true"] {{
        background: {p['bg_surface']};
        border: 1px solid {p['border_dark']};
        color: {p['text_secondary']};
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton[categoryTab="true"]:hover {{
        border-color: {p['border_bronze']};
        color: {p['text_primary']};
    }}

    QPushButton[categoryTab="true"]:checked {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #332817, stop:1 #1c160d);
        border: 1px solid {p['border_gold']};
        color: {p['divine_gold']};
    }}

    /* Scroll Areas */
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: {p['bg_void']};
        width: 9px;
        margin: 0px;
    }}

    QScrollBar::handle:vertical {{
        background: {p['border_bronze']};
        min-height: 28px;
        border-radius: 2px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: {p['border_gold']};
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}

    QScrollBar:horizontal {{
        background: {p['bg_void']};
        height: 8px;
    }}

    QScrollBar::handle:horizontal {{
        background: {p['border_bronze']};
        min-width: 28px;
        border-radius: 2px;
    }}

    /* Tooltips */
    QToolTip {{
        background-color: #0b0c10;
        color: {p['text_primary']};
        border: 1px solid {p['border_gold']};
        padding: 6px 8px;
        font-size: 12px;
    }}

    /* Table in Map History */
    QTableWidget {{
        background-color: {p['bg_slot']};
        alternate-background-color: {p['bg_panel']};
        gridline-color: {p['border_dark']};
        border: 1px solid {p['border_bronze']};
        selection-background-color: #2b2316;
        selection-color: {p['divine_gold']};
    }}

    QHeaderView::section {{
        background-color: {p['bg_surface']};
        color: {p['divine_gold']};
        border: 1px solid {p['border_dark']};
        padding: 6px;
        font-weight: 700;
    }}
    """

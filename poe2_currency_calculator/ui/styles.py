"""Dark fantasy Path of Exile 2 inspired QSS theme and color tokens."""

from config import BUNDLE_DIR

PALETTE = {
    "bg_void": "#08090c",
    "bg_panel": "#0d0f14",
    "bg_surface": "#13161e",
    "bg_elevated": "#1a1e28",
    "bg_slot": "#0a0c10",
    "border_dark": "#252932",
    "border_bronze": "#4A3D26",
    "border_bronze_hover": "#705C3A",
    "border_gold": "#B5934D",
    "border_gold_bright": "#E3C27A",
    "text_primary": "#ECE6DA",
    "text_secondary": "#A8A29A",
    "text_muted": "#7A746C",
    "divine_gold": "#E3C27A",
    "exalted_amber": "#D49A4A",
    "positive_green": "#6BC47D",
    "negative_red": "#D4635D",
}


def build_stylesheet() -> str:
    p = PALETTE
    chevron_path = (BUNDLE_DIR / "assets" / "chevron_down.png").as_posix()
    return f"""
    QMainWindow, QDialog {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #0b0c10, stop:0.5 #08090c, stop:1 #060709);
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
            stop:0 #14171f, stop:1 #0c0e13);
        border-bottom: 1px solid {p['border_bronze']};
    }}

    #AppTitle {{
        font-family: "Cinzel", "Georgia", "Times New Roman", serif;
        font-size: 18px;
        font-weight: 700;
        color: {p['text_primary']};
        letter-spacing: 1.4px;
    }}

    /* Stash, Cart & Summary Frames */
    #StashFrame, #CartFrame, #SummaryBar {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #101218, stop:1 #0b0d11);
        border: 1px solid {p['border_bronze']};
        border-radius: 3px;
    }}

    #SectionHeader {{
        font-family: "Cinzel", "Georgia", serif;
        font-size: 13px;
        font-weight: 700;
        color: {p['text_primary']};
        letter-spacing: 0.9px;
        padding: 2px 0px;
    }}

    /* Inputs & Comboboxes */
    QLineEdit, QComboBox, QSpinBox {{
        background-color: {p['bg_slot']};
        color: {p['text_primary']};
        border: 1px solid {p['border_bronze']};
        border-radius: 2px;
        padding: 4px 8px;
        min-height: 20px;
        selection-background-color: {p['border_gold']};
        selection-color: #07080b;
    }}

    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{
        border: 1px solid {p['border_gold_bright']};
    }}

    QSpinBox QLineEdit {{
        padding: 0px;
        border: none;
        background: transparent;
        color: {p['text_primary']};
    }}

    QComboBox {{
        padding-right: 26px;
    }}

    QComboBox:hover {{
        border-color: {p['border_bronze_hover']};
    }}

    QComboBox::drop-down {{
        subcontrol-origin: padding;
        subcontrol-position: top right;
        width: 22px;
        border-left: 1px solid {p['border_bronze']};
        background-color: #13161e;
    }}

    QComboBox::down-arrow {{
        image: url("{chevron_path}");
        width: 10px;
        height: 7px;
    }}

    QComboBox QAbstractItemView {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border_bronze_hover']};
        selection-background-color: #2b2316;
        selection-color: {p['divine_gold']};
    }}

    /* Buttons (quiet dark bronze by default; only PrimaryGoldBtn is filled gold) */
    QPushButton {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #1a1d24, stop:1 #111319);
        color: {p['text_primary']};
        border: 1px solid {p['border_bronze']};
        border-radius: 2px;
        padding: 5px 11px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #232730, stop:1 #171a22);
        border: 1px solid {p['border_bronze_hover']};
        color: #ffffff;
    }}

    QPushButton:pressed {{
        background-color: #0b0d11;
    }}

    QPushButton:disabled {{
        color: {p['text_muted']};
        border-color: {p['border_dark']};
        background: #0e1015;
    }}

    QPushButton#PrimaryGoldBtn {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #85652c, stop:1 #543e18);
        border: 1px solid {p['border_gold_bright']};
        color: #fff6df;
        font-weight: 700;
    }}

    QPushButton#PrimaryGoldBtn:hover {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #9c7735, stop:1 #664b1d);
        color: #ffffff;
    }}

    QPushButton#PrimaryGoldBtn:disabled {{
        background: #1a1814;
        border: 1px solid #383022;
        color: {p['text_muted']};
    }}

    /* Category Filter Tabs */
    QPushButton[categoryTab="true"] {{
        background: {p['bg_surface']};
        border: 1px solid {p['border_dark']};
        color: {p['text_secondary']};
        padding: 4px 10px;
        font-size: 12px;
        font-weight: 600;
    }}

    QPushButton[categoryTab="true"]:hover {{
        border-color: {p['border_bronze_hover']};
        color: {p['text_primary']};
    }}

    QPushButton[categoryTab="true"]:checked {{
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
            stop:0 #282217, stop:1 #17140d);
        border: 1px solid {p['border_gold']};
        color: {p['divine_gold']};
    }}

    /* Toggle Pill (Selected Only) */
    QPushButton[togglePill="true"] {{
        background: {p['bg_slot']};
        border: 1px solid {p['border_bronze']};
        color: {p['text_secondary']};
        padding: 4px 10px;
        font-size: 12px;
    }}

    QPushButton[togglePill="true"]:checked {{
        background: #282114;
        border: 1px solid {p['border_gold_bright']};
        color: {p['divine_gold']};
    }}

    /* Slim Themed Scrollbars */
    QScrollArea {{
        border: none;
        background-color: transparent;
    }}

    QScrollBar:vertical {{
        background: #07080b;
        width: 7px;
        margin: 2px 0px;
    }}

    QScrollBar::handle:vertical {{
        background: #3d3322;
        min-height: 28px;
        border-radius: 3px;
    }}

    QScrollBar::handle:vertical:hover {{
        background: #6b5736;
    }}

    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        height: 0px;
        background: none;
    }}

    QScrollBar:horizontal {{
        background: #07080b;
        height: 7px;
        margin: 0px 2px;
    }}

    QScrollBar::handle:horizontal {{
        background: #3d3322;
        min-width: 28px;
        border-radius: 3px;
    }}

    QScrollBar::handle:horizontal:hover {{
        background: #6b5736;
    }}

    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        width: 0px;
        background: none;
    }}

    /* Tooltips */
    QToolTip {{
        background-color: #0b0c10;
        color: {p['text_primary']};
        border: 1px solid {p['border_gold']};
        padding: 6px 9px;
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
        color: {p['text_primary']};
        border: 1px solid {p['border_dark']};
        padding: 6px;
        font-weight: 700;
    }}
    """

"""Application configuration and constants for PoE2 Currency Stash & Map Profit Calculator."""

import os
from pathlib import Path
import sys

APP_NAME = "Exile Stash"
APP_SUBTITLE = "PoE2"
APP_VERSION = "1.0.2"
ENABLE_STASH_IMPORT = False

IS_FROZEN = bool(getattr(sys, "frozen", False))
BASE_DIR = Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))

if IS_FROZEN:
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "ExileStash" / "data"
    USER_ICONS_DIR = DATA_DIR / "icons"
else:
    DATA_DIR = BASE_DIR / "data"
    USER_ICONS_DIR = BASE_DIR / "assets" / "currencies"

ASSETS_DIR = BUNDLE_DIR / "assets"
BUNDLED_ICONS_DIR = ASSETS_DIR / "currencies"
BUNDLED_CURRENCIES_FILE = BUNDLE_DIR / "data" / "currencies.json"
CURRENCY_ICONS_DIR = USER_ICONS_DIR

CURRENCIES_FILE = DATA_DIR / "currencies.json"
MAP_HISTORY_FILE = DATA_DIR / "map_history.json"
MARKET_CACHE_FILE = DATA_DIR / "market_cache.json"
APP_STATE_FILE = DATA_DIR / "app_state.json"

POE_NINJA_BASE_URL = "https://poe.ninja/poe2/api"
POE_NINJA_INDEX_STATE_URL = f"{POE_NINJA_BASE_URL}/data/index-state"
POE_NINJA_EXCHANGE_OVERVIEW_URL = f"{POE_NINJA_BASE_URL}/economy/exchange/current/overview"
POE_CDN_BASE_URL = "https://web.poecdn.com"

# Exchange overview categories to fetch from poe.ninja PoE2 API
EXCHANGE_CATEGORIES = [
    "Currency",
    "Delirium",
    "Breach",
    "Ritual",
    "Essences",
    "Fragments",
    "Runes",
    "SoulCores",
    "Expedition",
]

DEFAULT_LEAGUE = "Runes of Aldur"
FALLBACK_LEAGUES = [
    "Runes of Aldur",
    "HC Runes of Aldur",
    "Forbidden Rites",
    "HC Forbidden Rites",
    "Standard",
    "Hardcore",
]

# Cache & auto-refresh settings
CACHE_TTL_SECONDS = 300        # 5 minutes cache freshness
AUTO_REFRESH_SECONDS = 300     # 5 minutes background refresh interval
HTTP_TIMEOUT_SECONDS = 12
USER_AGENT = "PoE2-Currency-Stash-Calculator/1.0"

# UI Category tabs (display label -> internal filter key)
UI_CATEGORIES = [
    ("All", "all"),
    ("Core Currency", "Currency"),
    ("Vaal", "Vaal"),
    ("Distilled", "Delirium"),
    ("Omens", "Ritual"),
    ("Catalysts && Breach", "Breach"),
    ("Essences", "Essences"),
    ("Fragments", "Fragments"),
    ("Runes && Cores", "RunesAndCores"),
    ("Expedition", "Expedition"),
]

# Ensure required directories exist
for _dir in (DATA_DIR, USER_ICONS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

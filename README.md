# Exile Stash — Path of Exile 2 Currency & Map Profit Calculator

![Exile Stash Preview](docs/preview.png)

A dark-fantasy desktop companion application for **Path of Exile 2** inspired by the in-game Currency Stash Tab, combined with a modern shopping-cart workflow, live **poe.ninja** market pricing, and a **Div/h** farm session recorder.

## Features

- **PoE2 Currency Stash Grid:** Authentic PoE2 currency icons, category tabs (`Core Currency`, `Vaal`, `Distilled`, `Omens`, `Catalysts & Breach`, `Essences`, `Fragments`, `Runes & Cores`, `Expedition`), search bar, and Roman numeral tier badges (`I`, `II`, `III`) for tiered currencies.
- **Loot Bag (Shopping Cart):** Click any currency slot to set quantities with quick-add controls (`+1`, `+5`, `+10`, `+50`), or right-click to increment by `1`. Edit, increment/decrement, or remove entries directly in the Loot Bag.
- **Live Market Pricing (`poe.ninja`):** Non-blocking background sync across PoE2 exchange categories with automatic refresh, league switching, and local JSON caching for offline resilience.
- **Divine & Exalted Profit Engine:** Calculates total loot value in both **Divine Orbs** and **Exalted Orbs** using a single canonical reference currency.
- **Farm Recorder (`Div/h` & `Ex/h`):** Built-in farm stopwatch (`Start Farm` / `Stop` / `Resume` / `Reset`) that tracks elapsed time and live Divine/hour and Exalted/hour rates.
- **Map Session History:** Save named map runs with duration and `Div/h`, inspect collected drops, compare profitability across maps, or reload any past session.

## Download (Windows)

Download the latest **`ExileStash.exe`** from the [Releases](https://github.com/revean53/exile-stash-poe2/releases) page and double-click to run — no Python installation required.

## Setup & Run (From Source)

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r poe2_currency_calculator\requirements.txt

# 3. Launch the application
python poe2_currency_calculator\main.py
```

## Project Structure

```text
poe2project/
├── .gitignore
├── README.md
└── poe2_currency_calculator/
    ├── main.py
    ├── config.py
    ├── requirements.txt
    ├── api/          # poe.ninja PoE2 API client & local market cache
    ├── core/         # Currency catalog, profit calculator & map tracker
    ├── ui/           # PySide6 dark-fantasy stash, loot bag, recorder & dialogs
    ├── assets/       # PoE2 currency icons
    └── data/         # Currency catalog & local persistence JSONs
```

## Disclaimer

This is an unofficial, fan-made companion tool and is **not affiliated with, endorsed by, or associated with Grinding Gear Games** or **poe.ninja**. All Path of Exile 2 item artwork and icons are the property of Grinding Gear Games.

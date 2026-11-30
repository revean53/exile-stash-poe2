"""Manages the PoE2 currency catalog, filtering, and icon resolution."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from config import BUNDLED_CURRENCIES_FILE, BUNDLED_ICONS_DIR, CURRENCIES_FILE, CURRENCY_ICONS_DIR


@dataclass(slots=True)
class CurrencyItem:
    id: str
    name: str
    api_category: str
    item_category: str
    ui_group: str
    image_path: str
    details_id: str
    sort_order: int = 9999


class CurrencyManager:
    """Loads, queries, and updates the local PoE2 currency catalog."""

    def __init__(self, catalog_file: Path = CURRENCIES_FILE) -> None:
        self.catalog_file = catalog_file
        self._items: dict[str, CurrencyItem] = {}
        self._load()

    def _load(self) -> None:
        source_file = self.catalog_file
        if not source_file.exists() and BUNDLED_CURRENCIES_FILE.exists():
            source_file = BUNDLED_CURRENCIES_FILE
        if not source_file.exists():
            self._items = {}
            return
        try:
            raw = json.loads(source_file.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                for idx, entry in enumerate(raw):
                    cid = entry.get("id")
                    if not cid:
                        continue
                    self._items[cid] = CurrencyItem(
                        id=cid,
                        name=entry.get("name", cid),
                        api_category=entry.get("api_category", "Currency"),
                        item_category=entry.get("item_category", "Currency"),
                        ui_group=entry.get("ui_group", "Currency"),
                        image_path=entry.get("image_path", ""),
                        details_id=entry.get("details_id", cid),
                        sort_order=int(entry.get("sort_order", idx)),
                    )
        except (OSError, json.JSONDecodeError):
            self._items = {}

    def save(self) -> None:
        self.catalog_file.parent.mkdir(parents=True, exist_ok=True)
        ordered = self.get_all()
        payload = [
            {
                "id": it.id,
                "name": it.name,
                "api_category": it.api_category,
                "item_category": it.item_category,
                "ui_group": it.ui_group,
                "image_path": it.image_path,
                "details_id": it.details_id,
                "sort_order": it.sort_order,
            }
            for it in ordered
        ]
        self.catalog_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def merge_discovered_items(self, discovered: dict[str, dict[str, Any]]) -> list[CurrencyItem]:
        """Add any newly discovered PoE2 items from poe.ninja and return new items."""
        new_items: list[CurrencyItem] = []
        next_order = max((it.sort_order for it in self._items.values()), default=-1) + 1
        changed = False
        for cid, data in discovered.items():
            if cid not in self._items:
                item = CurrencyItem(
                    id=cid,
                    name=data.get("name", cid),
                    api_category=data.get("api_category", "Currency"),
                    item_category=data.get("item_category", "Currency"),
                    ui_group=data.get("ui_group", "Currency"),
                    image_path=data.get("image_path", ""),
                    details_id=data.get("details_id", cid),
                    sort_order=next_order,
                )
                self._items[cid] = item
                new_items.append(item)
                next_order += 1
                changed = True
            elif not self._items[cid].image_path and data.get("image_path"):
                self._items[cid].image_path = data["image_path"]
                changed = True
        if changed:
            self.save()
        return new_items

    def get_all(self) -> list[CurrencyItem]:
        return sorted(self._items.values(), key=lambda it: (it.sort_order, it.name.lower()))

    def get_by_id(self, currency_id: str) -> CurrencyItem | None:
        return self._items.get(currency_id)

    def filter(self, ui_group: str = "all", search_text: str = "") -> list[CurrencyItem]:
        query = search_text.strip().lower()
        result: list[CurrencyItem] = []
        for item in self.get_all():
            if ui_group != "all" and item.ui_group != ui_group:
                continue
            if query and query not in item.name.lower() and query not in item.id.lower():
                continue
            result.append(item)
        return result

    @staticmethod
    def get_icon_path(currency_id: str) -> Path | None:
        for directory in (CURRENCY_ICONS_DIR, BUNDLED_ICONS_DIR):
            path = directory / f"{currency_id}.png"
            if path.exists() and path.stat().st_size > 0:
                return path
        return None

    @staticmethod
    def get_tier_badge(name: str) -> tuple[str, str, str] | None:
        """Return (roman_numeral, text_color, border_color) for tiered PoE2 currencies."""
        tiered_base_orbs = {
            "Exalted Orb",
            "Chaos Orb",
            "Regal Orb",
            "Orb of Augmentation",
            "Orb of Transmutation",
        }
        if name.startswith("Perfect "):
            return ("III", "#ffe082", "#dfc07c")
        if name.startswith("Greater "):
            return ("II", "#82d4ff", "#4682a8")
        if name.startswith("Lesser ") or name in tiered_base_orbs:
            return ("I", "#b5a68e", "#5a4d3c")
        return None

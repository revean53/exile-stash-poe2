"""poe.ninja Path of Exile 2 Economy API client."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import time
from typing import Any
from urllib.parse import quote

import requests
try:
    import certifi
    _CA_BUNDLE: str | bool = certifi.where()
except ImportError:  # pragma: no cover
    _CA_BUNDLE = True

from config import (
    BUNDLED_ICONS_DIR,
    CURRENCY_ICONS_DIR,
    EXCHANGE_CATEGORIES,
    FALLBACK_LEAGUES,
    HTTP_TIMEOUT_SECONDS,
    POE_CDN_BASE_URL,
    POE_NINJA_EXCHANGE_OVERVIEW_URL,
    POE_NINJA_INDEX_STATE_URL,
    USER_AGENT,
)


class PoeNinjaError(Exception):
    """Raised when poe.ninja API requests fail."""


class PoeNinjaClient:
    """Thread-safe HTTP client for poe.ninja PoE2 exchange endpoints."""

    def __init__(self, timeout: int = HTTP_TIMEOUT_SECONDS) -> None:
        self.timeout = timeout
        self._headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}

    def _get_json(self, url: str) -> dict[str, Any]:
        try:
            resp = requests.get(
                url,
                headers=self._headers,
                timeout=self.timeout,
                verify=_CA_BUNDLE,
            )
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict):
                raise PoeNinjaError(f"Unexpected JSON payload from {url}")
            return data
        except requests.RequestException as exc:
            raise PoeNinjaError(f"Network error fetching {url}: {exc}") from exc
        except ValueError as exc:
            raise PoeNinjaError(f"Invalid JSON from {url}: {exc}") from exc

    def fetch_leagues(self) -> list[dict[str, Any]]:
        """Fetch active PoE2 economy leagues from index-state."""
        try:
            data = self._get_json(POE_NINJA_INDEX_STATE_URL)
            leagues = data.get("economyLeagues", [])
            if not leagues:
                return [{"name": name, "displayName": name, "indexed": False} for name in FALLBACK_LEAGUES]
            # Sort indexed leagues first, preserve API order within groups
            return sorted(leagues, key=lambda l: (0 if l.get("indexed") else 1))
        except PoeNinjaError:
            return [{"name": name, "displayName": name, "indexed": False} for name in FALLBACK_LEAGUES]

    def _fetch_category(self, league: str, category: str) -> tuple[str, dict[str, Any]]:
        encoded_league = quote(league, safe="")
        url = f"{POE_NINJA_EXCHANGE_OVERVIEW_URL}?league={encoded_league}&type={quote(category, safe='')}"
        return category, self._get_json(url)

    def fetch_market_snapshot(self, league: str) -> dict[str, Any]:
        """Fetch all PoE2 exchange categories for a league and normalize into a snapshot."""
        prices: dict[str, dict[str, Any]] = {}
        discovered_items: dict[str, dict[str, Any]] = {}
        exalted_per_divine: float | None = None
        chaos_per_divine: float | None = None
        rate_estimated = False
        errors: list[str] = []

        with ThreadPoolExecutor(max_workers=6) as pool:
            futures = [pool.submit(self._fetch_category, league, cat) for cat in EXCHANGE_CATEGORIES]
            for fut in as_completed(futures):
                try:
                    cat, payload = fut.result()
                except PoeNinjaError as exc:
                    errors.append(str(exc))
                    continue

                core = payload.get("core") or {}
                rates = core.get("rates") or {}
                if exalted_per_divine is None and rates.get("exalted"):
                    try:
                        val = float(rates["exalted"])
                        if val > 0:
                            exalted_per_divine = val
                    except (TypeError, ValueError):
                        pass
                if chaos_per_divine is None and rates.get("chaos"):
                    try:
                        val = float(rates["chaos"])
                        if val > 0:
                            chaos_per_divine = val
                    except (TypeError, ValueError):
                        pass

                # Map items metadata
                for item in payload.get("items") or []:
                    cid = item.get("id")
                    if not cid:
                        continue
                    raw_cat = item.get("category") or cat
                    if cat == "Currency":
                        ui_group = "Vaal" if raw_cat == "Vaal" else "Currency"
                    elif cat in ("Runes", "SoulCores"):
                        ui_group = "RunesAndCores"
                    else:
                        ui_group = cat
                    discovered_items[cid] = {
                        "id": cid,
                        "name": item.get("name", cid),
                        "api_category": cat,
                        "item_category": raw_cat,
                        "ui_group": ui_group,
                        "image_path": item.get("image", ""),
                        "details_id": item.get("detailsId", cid),
                    }

                # Map price lines (primaryValue is denominated in core.primary = Divine Orb)
                for line in payload.get("lines") or []:
                    cid = line.get("id")
                    if not cid:
                        continue
                    primary_val = line.get("primaryValue")
                    if primary_val is None:
                        continue
                    try:
                        div_val = float(primary_val)
                    except (TypeError, ValueError):
                        continue
                    if div_val < 0:
                        continue

                    sparkline = line.get("sparkline") or {}
                    change_7d = sparkline.get("totalChange")
                    vol = line.get("volumePrimaryValue")
                    prices[cid] = {
                        "divine_value": div_val,
                        "volume_divine": float(vol) if vol is not None else 0.0,
                        "change_7d": float(change_7d) if change_7d is not None else 0.0,
                        "estimated": False,
                    }

        if not prices and errors:
            raise PoeNinjaError(errors[0])

        # Ensure Divine Orb itself is always exactly 1.0 Divine when market data loaded
        if "divine" in prices or prices:
            prices.setdefault("divine", {"divine_value": 1.0, "volume_divine": 0.0, "change_7d": 0.0, "estimated": False})
            prices["divine"]["divine_value"] = 1.0

        # Fallback derivation of exalted_per_divine from exalted line if core.rates omitted it
        if exalted_per_divine is None and "exalted" in prices:
            ex_div = prices["exalted"]["divine_value"]
            if ex_div > 0:
                exalted_per_divine = 1.0 / ex_div
                rate_estimated = True

        return {
            "league": league,
            "updated_at": time.time(),
            "exalted_per_divine": exalted_per_divine,
            "chaos_per_divine": chaos_per_divine,
            "rate_estimated": rate_estimated,
            "prices": prices,
            "items": discovered_items,
            "partial_errors": errors,
        }

    def download_icon_if_missing(self, currency_id: str, image_path: str) -> bool:
        """Download an authentic PoE2 currency icon if not cached locally or bundled."""
        if not image_path:
            return False
        bundled = BUNDLED_ICONS_DIR / f"{currency_id}.png"
        if bundled.exists() and bundled.stat().st_size > 100:
            return False
        target = CURRENCY_ICONS_DIR / f"{currency_id}.png"
        if target.exists() and target.stat().st_size > 100:
            return False
        url = f"{POE_CDN_BASE_URL}{image_path}" if image_path.startswith("/") else image_path
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=self.timeout,
                verify=_CA_BUNDLE,
            )
            resp.raise_for_status()
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(resp.content)
            return True
        except requests.RequestException:
            return False

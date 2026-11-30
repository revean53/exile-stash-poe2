"""Local JSON cache for poe.ninja PoE2 market snapshots."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from config import CACHE_TTL_SECONDS, MARKET_CACHE_FILE


class MarketCache:
    """Manages persistent caching of league market snapshots on disk."""

    def __init__(self, cache_file: Path = MARKET_CACHE_FILE) -> None:
        self.cache_file = cache_file
        self._data: dict[str, dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if not self.cache_file.exists():
            self._data = {}
            return
        try:
            raw = json.loads(self.cache_file.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                self._data = raw
        except (OSError, json.JSONDecodeError):
            self._data = {}

    def _save(self) -> None:
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = self.cache_file.with_suffix(".tmp")
        tmp_path.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp_path.replace(self.cache_file)

    def get_snapshot(self, league: str) -> dict[str, Any] | None:
        """Return cached snapshot dict for a league, or None if absent."""
        return self._data.get(league)

    def is_fresh(self, league: str, ttl_seconds: int = CACHE_TTL_SECONDS) -> bool:
        """Return True if cached snapshot exists and is within TTL."""
        snap = self._data.get(league)
        if not snap:
            return False
        updated_at = snap.get("updated_at", 0)
        return (time.time() - float(updated_at)) < ttl_seconds

    def save_snapshot(self, league: str, snapshot: dict[str, Any]) -> None:
        """Persist a league market snapshot to disk."""
        self._data[league] = snapshot
        self._save()

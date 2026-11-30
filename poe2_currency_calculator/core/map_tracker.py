"""Map session tracking and JSON persistence."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import time
from typing import Any
import uuid

from config import MAP_HISTORY_FILE


@dataclass(slots=True)
class MapSession:
    id: str
    name: str
    league: str
    created_at: float
    currencies: dict[str, int]
    total_divine: float
    total_exalted: float
    total_items: int
    exalted_per_divine: float | None = None
    duration_seconds: float = 0.0
    gross_divine: float | None = None
    cost_divine: float = 0.0
    net_divine: float | None = None
    notes: str = ""

    @property
    def effective_net_divine(self) -> float:
        if self.net_divine is not None:
            return self.net_divine
        return self.total_divine

    @property
    def divine_per_hour(self) -> float | None:
        if self.duration_seconds <= 0:
            return None
        return self.effective_net_divine / (self.duration_seconds / 3600.0)


class MapTracker:
    """Persists completed map runs and computes session comparison metrics."""

    def __init__(self, history_file: Path = MAP_HISTORY_FILE) -> None:
        self.history_file = history_file
        self._sessions: list[MapSession] = []
        self._load()

    def _load(self) -> None:
        if not self.history_file.exists():
            self._sessions = []
            return
        try:
            raw = json.loads(self.history_file.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                self._sessions = [
                    MapSession(
                        id=str(entry.get("id", uuid.uuid4())),
                        name=str(entry.get("name", "Unnamed Map")),
                        league=str(entry.get("league", "Standard")),
                        created_at=float(entry.get("created_at", time.time())),
                        currencies={k: int(v) for k, v in (entry.get("currencies") or {}).items() if int(v) > 0},
                        total_divine=float(entry.get("total_divine", 0.0)),
                        total_exalted=float(entry.get("total_exalted", 0.0)),
                        total_items=int(entry.get("total_items", 0)),
                        exalted_per_divine=entry.get("exalted_per_divine"),
                        duration_seconds=float(entry.get("duration_seconds", 0.0)),
                        gross_divine=entry.get("gross_divine"),
                        cost_divine=float(entry.get("cost_divine", 0.0)),
                        net_divine=entry.get("net_divine"),
                        notes=str(entry.get("notes", "")),
                    )
                    for entry in raw
                    if isinstance(entry, dict)
                ]
        except (OSError, json.JSONDecodeError, ValueError):
            self._sessions = []

    def _save(self) -> None:
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(s) for s in self._sessions]
        tmp = self.history_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self.history_file)

    def save_session(
        self,
        name: str,
        league: str,
        currencies: dict[str, int],
        total_divine: float,
        total_exalted: float,
        total_items: int,
        exalted_per_divine: float | None = None,
        duration_seconds: float = 0.0,
        gross_divine: float | None = None,
        cost_divine: float = 0.0,
        net_divine: float | None = None,
        notes: str = "",
    ) -> MapSession:
        clean_name = name.strip() or f"Map #{len(self._sessions) + 1}"
        gross_val = round(float(gross_divine if gross_divine is not None else total_divine), 4)
        cost_val = round(max(0.0, float(cost_divine)), 4)
        net_val = round(float(net_divine if net_divine is not None else (gross_val - cost_val)), 4)
        session = MapSession(
            id=str(uuid.uuid4())[:8],
            name=clean_name,
            league=league,
            created_at=time.time(),
            currencies={k: int(v) for k, v in currencies.items() if int(v) > 0},
            total_divine=net_val,
            total_exalted=round(float(total_exalted), 2),
            total_items=int(total_items),
            exalted_per_divine=exalted_per_divine,
            duration_seconds=round(max(0.0, float(duration_seconds)), 1),
            gross_divine=gross_val,
            cost_divine=cost_val,
            net_divine=net_val,
            notes=notes.strip(),
        )
        self._sessions.insert(0, session)
        self._save()
        return session

    def delete_session(self, session_id: str) -> None:
        self._sessions = [s for s in self._sessions if s.id != session_id]
        self._save()

    def list_sessions(self) -> list[MapSession]:
        return list(self._sessions)

    def get_summary_stats(self) -> dict[str, Any]:
        if not self._sessions:
            return {
                "count": 0,
                "total_divine": 0.0,
                "total_exalted": 0.0,
                "avg_divine": 0.0,
                "best_session": None,
            }
        total_div = sum(s.total_divine for s in self._sessions)
        total_ex = sum(s.total_exalted for s in self._sessions)
        best = max(self._sessions, key=lambda s: s.total_divine)
        return {
            "count": len(self._sessions),
            "total_divine": total_div,
            "total_exalted": total_ex,
            "avg_divine": total_div / len(self._sessions),
            "best_session": best,
        }

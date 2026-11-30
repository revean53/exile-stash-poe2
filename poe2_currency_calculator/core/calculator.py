"""Profit calculation engine using a single canonical reference currency (Divine Orb)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core.currency_manager import CurrencyManager


@dataclass(slots=True)
class CartLineValue:
    currency_id: str
    name: str
    quantity: int
    unit_divine: float | None
    unit_exalted: float | None
    total_divine: float | None
    total_exalted: float | None
    has_price: bool
    estimated: bool
    change_7d: float = 0.0


@dataclass(slots=True)
class PortfolioSummary:
    lines: list[CartLineValue]
    total_divine: float
    total_exalted: float
    total_items_count: int
    distinct_currencies: int
    unpriced_count: int
    exalted_per_divine: float | None
    has_estimated_values: bool


class ProfitCalculator:
    """Calculates live portfolio value in Divine Orbs and Exalted Orbs."""

    def __init__(self, currency_manager: CurrencyManager) -> None:
        self.currency_manager = currency_manager

    def calculate(
        self,
        selections: dict[str, int],
        snapshot: dict[str, Any] | None,
    ) -> PortfolioSummary:
        prices = (snapshot or {}).get("prices", {})
        exalted_per_divine: float | None = (snapshot or {}).get("exalted_per_divine")
        rate_estimated = bool((snapshot or {}).get("rate_estimated", False))

        lines: list[CartLineValue] = []
        total_divine = 0.0
        total_exalted = 0.0
        total_items = 0
        unpriced_count = 0
        has_estimated = rate_estimated

        for cid, qty in selections.items():
            if qty <= 0:
                continue
            total_items += qty
            item = self.currency_manager.get_by_id(cid)
            name = item.name if item else cid

            price_entry = prices.get(cid)
            if price_entry and price_entry.get("divine_value") is not None:
                unit_div = float(price_entry["divine_value"])
                line_estimated = bool(price_entry.get("estimated", False))
                change_7d = float(price_entry.get("change_7d", 0.0))
                total_div = unit_div * qty
                total_divine += total_div

                if exalted_per_divine is not None:
                    unit_ex = unit_div * exalted_per_divine
                    total_ex = total_div * exalted_per_divine
                    total_exalted += total_ex
                    if rate_estimated:
                        line_estimated = True
                else:
                    unit_ex = None
                    total_ex = None

                if line_estimated:
                    has_estimated = True

                lines.append(
                    CartLineValue(
                        currency_id=cid,
                        name=name,
                        quantity=qty,
                        unit_divine=unit_div,
                        unit_exalted=unit_ex,
                        total_divine=total_div,
                        total_exalted=total_ex,
                        has_price=True,
                        estimated=line_estimated,
                        change_7d=change_7d,
                    )
                )
            else:
                unpriced_count += 1
                lines.append(
                    CartLineValue(
                        currency_id=cid,
                        name=name,
                        quantity=qty,
                        unit_divine=None,
                        unit_exalted=None,
                        total_divine=None,
                        total_exalted=None,
                        has_price=False,
                        estimated=False,
                    )
                )

        # Sort cart lines by highest total divine value first, then name
        lines.sort(
            key=lambda l: (
                0 if l.has_price else 1,
                -(l.total_divine or 0.0),
                l.name.lower(),
            )
        )

        return PortfolioSummary(
            lines=lines,
            total_divine=total_divine,
            total_exalted=total_exalted,
            total_items_count=total_items,
            distinct_currencies=len(lines),
            unpriced_count=unpriced_count,
            exalted_per_divine=exalted_per_divine,
            has_estimated_values=has_estimated,
        )

    @staticmethod
    def format_divine(value: float | None) -> str:
        if value is None:
            return "N/A"
        if value == 0:
            return "0.00"
        av = abs(value)
        if av >= 1000:
            return f"{value:,.0f}"
        if av >= 100:
            return f"{value:,.1f}"
        if av >= 0.01:
            return f"{value:,.2f}"
        return "<0.01"

    @staticmethod
    def format_exalted(value: float | None) -> str:
        if value is None:
            return "N/A"
        if value == 0:
            return "0.00"
        av = abs(value)
        if av >= 1000:
            return f"{value:,.0f}"
        if av >= 100:
            return f"{value:,.1f}"
        if av >= 0.01:
            return f"{value:,.2f}"
        return "<0.01"

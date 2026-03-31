"""
Leading Economic Indicators — FRED series that predict economic turning points.

Series:
  - PERMIT    : Building Permits (monthly, thousands, leading ~9 months)
  - AWHMAN    : Avg Weekly Hours, Manufacturing (leading ~3 months)
  - NEWORDER  : Manufacturers' New Orders, Consumer Goods (leading ~6 months)
  - UMCSENT   : UMich Consumer Sentiment (already in sentiment_service, skip)
  - T10Y2Y    : 10Y-2Y Treasury Spread (already in bonds, skip)
  - ANFCI     : Chicago Fed National Financial Conditions Index (0 = avg, + = tight)
  - DGORDER   : Durable Goods New Orders (monthly, millions)
  - RETAILSMSA: Retail Sales (monthly, millions)
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_BASE = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="


def _parse_fred_csv(text: str) -> list[tuple[str, float]]:
    rows = []
    for line in text.strip().split("\n")[1:]:
        parts = line.split(",")
        if len(parts) == 2 and parts[1].strip() not in (".", ""):
            try:
                rows.append((parts[0].strip(), float(parts[1].strip())))
            except ValueError:
                continue
    return rows


def _yoy(rows: list[tuple[str, float]], offset: int = 12) -> float | None:
    if len(rows) > offset and rows[-offset][1]:
        return round((rows[-1][1] - rows[-offset][1]) / rows[-offset][1] * 100, 1)
    return None


def _mom(rows: list[tuple[str, float]]) -> float | None:
    if len(rows) >= 2 and rows[-2][1]:
        return round((rows[-1][1] - rows[-2][1]) / rows[-2][1] * 100, 1)
    return None


async def _fetch_fred(series: str) -> list[tuple[str, float]]:
    async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
        r = await c.get(f"{FRED_BASE}{series}")
        if r.status_code != 200:
            return []
        return _parse_fred_csv(r.text)


def _signal_permits(yoy: float | None) -> str:
    if yoy is None:
        return "UNKNOWN"
    if yoy > 10:
        return "EXPANSION"
    if yoy > 0:
        return "STABLE"
    if yoy > -10:
        return "SLOWING"
    return "CONTRACTION"


def _signal_hours(value: float | None) -> str:
    if value is None:
        return "UNKNOWN"
    if value >= 41.5:
        return "STRONG"
    if value >= 40.5:
        return "NORMAL"
    if value >= 39.5:
        return "WEAKENING"
    return "RECESSION_WARNING"


def _signal_orders(yoy: float | None) -> str:
    if yoy is None:
        return "UNKNOWN"
    if yoy > 10:
        return "EXPANSION"
    if yoy > 0:
        return "STABLE"
    if yoy > -5:
        return "SLOWING"
    return "CONTRACTION"


def _signal_retail(yoy: float | None) -> str:
    if yoy is None:
        return "UNKNOWN"
    if yoy > 6:
        return "STRONG"
    if yoy > 2:
        return "STABLE"
    if yoy > 0:
        return "SLOWING"
    return "CONTRACTION"


def _signal_nfci(value: float | None) -> str:
    if value is None:
        return "UNKNOWN"
    if value < -0.5:
        return "VERY_LOOSE"
    if value < 0:
        return "LOOSE"
    if value < 0.5:
        return "NEUTRAL"
    if value < 1.0:
        return "TIGHT"
    return "VERY_TIGHT"


async def get_leading_indicators() -> dict:
    """Get leading economic indicators from FRED."""
    if "leading" in _cache:
        return _cache["leading"]

    try:
        permit_rows, hours_rows, orders_rows, nfci_rows, retail_rows = await asyncio.gather(
            _fetch_fred("PERMIT"),
            _fetch_fred("AWHMAN"),
            _fetch_fred("DGORDER"),
            _fetch_fred("ANFCI"),
            _fetch_fred("RETAILSMSA"),
        )
    except Exception:
        return {"error": "Could not fetch leading indicator data."}

    # Building Permits
    permit_val = permit_rows[-1][1] if permit_rows else None
    permit_yoy = _yoy(permit_rows)
    permit_mom = _mom(permit_rows)

    # Avg Weekly Hours, Manufacturing
    hours_val = hours_rows[-1][1] if hours_rows else None
    hours_prev = hours_rows[-2][1] if len(hours_rows) >= 2 else None

    # Durable Goods Orders
    orders_val = orders_rows[-1][1] if orders_rows else None
    orders_yoy = _yoy(orders_rows)
    orders_mom = _mom(orders_rows)

    # Chicago Fed NFCI
    nfci_val = nfci_rows[-1][1] if nfci_rows else None

    # Retail Sales
    retail_val = retail_rows[-1][1] if retail_rows else None
    retail_yoy = _yoy(retail_rows)
    retail_mom = _mom(retail_rows)

    result = {
        "building_permits": {
            "value": permit_val,
            "yoy_pct": permit_yoy,
            "mom_pct": permit_mom,
            "signal": _signal_permits(permit_yoy),
            "unit": "thousands",
            "description": "Building permits issued. Leading indicator ~9 months. Declining permits signal housing/construction slowdown.",
            "history": [{"date": d, "value": v} for d, v in permit_rows[-36:]],
        },
        "manufacturing_hours": {
            "value": hours_val,
            "prev_month": hours_prev,
            "signal": _signal_hours(hours_val),
            "unit": "hours/week",
            "description": "Avg weekly hours in manufacturing. Leading ~3 months. Below 40 hours signals recession risk.",
            "history": [{"date": d, "value": v} for d, v in hours_rows[-36:]],
        },
        "durable_goods_orders": {
            "value": round(orders_val / 1000, 1) if orders_val else None,
            "yoy_pct": orders_yoy,
            "mom_pct": orders_mom,
            "signal": _signal_orders(orders_yoy),
            "unit": "billions",
            "description": "Durable goods new orders. Leading ~6 months. Declining orders signal capex slowdown.",
            "history": [{"date": d, "value": round(v / 1000, 1)} for d, v in orders_rows[-36:]],
        },
        "financial_conditions": {
            "value": round(nfci_val, 2) if nfci_val is not None else None,
            "signal": _signal_nfci(nfci_val),
            "description": "Chicago Fed NFCI. 0 = average, positive = tighter than average. Above 0 historically precedes slowdowns.",
            "history": [{"date": d, "value": round(v, 3)} for d, v in nfci_rows[-52:]],
        },
        "retail_sales": {
            "value": round(retail_val / 1000, 1) if retail_val else None,
            "yoy_pct": retail_yoy,
            "mom_pct": retail_mom,
            "signal": _signal_retail(retail_yoy),
            "unit": "billions",
            "description": "Total retail and food services sales. Consumer spending health indicator.",
            "history": [{"date": d, "value": round(v / 1000, 1)} for d, v in retail_rows[-36:]],
        },
    }
    _cache["leading"] = result
    return result

"""
Credit Health — Corporate Debt + Household Debt Service Ratio.
Munger-style: watch the system's leverage.
FRED: BCNSDODNS (nonfinancial corp debt, quarterly, millions)
FRED: TDSP (household debt service ratio, quarterly, %)
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}


async def _fetch_fred(series_id: str, client: httpx.AsyncClient) -> list[tuple[str, float]]:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    try:
        r = await client.get(url, timeout=15.0)
        if r.status_code != 200:
            return []
        rows = []
        for line in r.text.strip().split("\n")[1:]:
            parts = line.split(",")
            if len(parts) == 2 and parts[1].strip() not in (".", ""):
                try:
                    rows.append((parts[0].strip(), float(parts[1].strip())))
                except ValueError:
                    continue
        return rows
    except Exception:
        return []


def _pct(current: float, n_back: int, rows: list[tuple[str, float]]) -> float | None:
    """Percent change vs n quarters ago."""
    if len(rows) <= n_back:
        return None
    prev = rows[-(n_back + 1)][1]
    if prev == 0:
        return None
    return round((current - prev) / prev * 100, 1)


def _abs_change(current: float, n_back: int, rows: list[tuple[str, float]]) -> float | None:
    """Absolute change vs n quarters ago."""
    if len(rows) <= n_back:
        return None
    return round(current - rows[-(n_back + 1)][1], 2)


async def get_credit_health() -> dict:
    """Get corporate debt level and household debt service ratio."""
    if "ch" in _cache:
        return _cache["ch"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        corp_rows, hh_rows = await asyncio.gather(
            _fetch_fred("BCNSDODNS", c),
            _fetch_fred("TDSP", c),
        )

    # Corporate Debt (value in millions → trillions)
    corp = {}
    if corp_rows:
        val = corp_rows[-1][1]
        level_t = round(val / 1_000_000, 2)

        changes = {
            "qoq_pct": _pct(val, 1, corp_rows),
            "yoy_pct": _pct(val, 4, corp_rows),
            "change_3y_pct": _pct(val, 12, corp_rows),
            "change_5y_pct": _pct(val, 20, corp_rows),
        }

        # History (last 80 quarters = 20 years)
        hist = [{"date": d, "value": round(v / 1_000_000, 2)} for d, v in corp_rows[-80:]]

        yoy = changes["yoy_pct"]
        if yoy is not None and yoy > 8:
            sig = "LEVERAGING"
            desc = f"Corporate debt at ${level_t}T, growing {yoy}% YoY. Rapid leverage buildup."
        elif yoy is not None and yoy < -2:
            sig = "DELEVERAGING"
            desc = f"Corporate debt at ${level_t}T, shrinking {yoy}% YoY. Corporates reducing debt."
        else:
            sig = "NORMAL"
            desc = f"Corporate debt at ${level_t}T. {f'{yoy:+.1f}% YoY — ' if yoy else ''}Normal growth."

        corp = {
            "level_t": level_t,
            "latest_date": corp_rows[-1][0],
            **changes,
            "signal": sig,
            "description": desc,
            "history": hist,
        }
    else:
        corp = {"level_t": None, "latest_date": None, "qoq_pct": None, "yoy_pct": None,
                "change_3y_pct": None, "change_5y_pct": None,
                "signal": "UNKNOWN", "description": "Could not fetch data.", "history": []}

    # Household Debt Service Ratio (already in %)
    hh = {}
    if hh_rows:
        val = hh_rows[-1][1]
        latest_date = hh_rows[-1][0]

        changes = {
            "qoq_change": _abs_change(val, 1, hh_rows),
            "yoy_change": _abs_change(val, 4, hh_rows),
            "change_3y": _abs_change(val, 12, hh_rows),
            "change_5y": _abs_change(val, 20, hh_rows),
        }

        # History (last 80 quarters = 20 years)
        hist = [{"date": d, "value": round(v, 2)} for d, v in hh_rows[-80:]]
        peak = max(v for _, v in hh_rows)
        trough = min(v for _, v in hh_rows)

        if val > 13:
            sig = "STRESSED"
            desc = f"Household debt service at {val:.1f}% of income. Consumers strained — risk of defaults."
        elif val > 11:
            sig = "ELEVATED"
            desc = f"Household debt service at {val:.1f}% of income. Above average, watch for stress."
        elif val > 9:
            sig = "NORMAL"
            desc = f"Household debt service at {val:.1f}% of income. Manageable."
        else:
            sig = "LOW"
            desc = f"Household debt service at {val:.1f}% of income. Consumers healthy — room to spend."

        hh = {
            "value": round(val, 2),
            "latest_date": latest_date,
            "peak": round(peak, 2),
            "trough": round(trough, 2),
            **changes,
            "signal": sig,
            "description": desc,
            "history": hist,
        }
    else:
        hh = {"value": None, "latest_date": None, "peak": None, "trough": None,
              "qoq_change": None, "yoy_change": None, "change_3y": None, "change_5y": None,
              "signal": "UNKNOWN", "description": "Could not fetch data.", "history": []}

    result = {"corporate_debt": corp, "household_debt": hh}
    _cache["ch"] = result
    return result

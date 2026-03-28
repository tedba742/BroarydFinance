"""
Consumer Sentiment (UMich) + Industrial Production — economic cycle indicators.
FRED series: UMCSENT (monthly), INDPRO (monthly, index 2017=100).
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


def _yoy(rows: list[tuple[str, float]], periods_back: int = 12) -> float | None:
    if len(rows) <= periods_back:
        return None
    cur = rows[-1][1]
    prev = rows[-(periods_back + 1)][1]
    if prev == 0:
        return None
    return round((cur - prev) / prev * 100, 1)


async def get_sentiment() -> dict:
    """Get consumer sentiment and industrial production."""
    if "sent" in _cache:
        return _cache["sent"]

    async with httpx.AsyncClient(headers=HEADERS) as c:
        umich_rows, indpro_rows = await asyncio.gather(
            _fetch_fred("UMCSENT", c),
            _fetch_fred("INDPRO", c),
        )

    # Consumer Sentiment
    umich = {}
    if umich_rows:
        val = umich_rows[-1][1]
        yoy = _yoy(umich_rows)
        hist = [{"date": d, "value": v} for d, v in umich_rows[-60:]]

        if val > 90:
            sig, desc = "OPTIMISTIC", f"Consumer sentiment at {val:.1f} — strong confidence."
        elif val > 70:
            sig, desc = "NEUTRAL", f"Consumer sentiment at {val:.1f} — moderate."
        elif val > 55:
            sig, desc = "PESSIMISTIC", f"Consumer sentiment at {val:.1f} — consumers worried."
        else:
            sig, desc = "CRISIS", f"Consumer sentiment at {val:.1f} — extreme pessimism. Historically a contrarian buy signal."

        umich = {
            "value": round(val, 1),
            "yoy_pct": yoy,
            "signal": sig,
            "description": desc,
            "history": hist,
        }
    else:
        umich = {"value": None, "yoy_pct": None, "signal": "UNKNOWN", "description": "Could not fetch data.", "history": []}

    # Industrial Production
    indpro = {}
    if indpro_rows:
        val = indpro_rows[-1][1]
        yoy = _yoy(indpro_rows)
        hist = [{"date": d, "value": v} for d, v in indpro_rows[-60:]]

        if yoy is not None:
            if yoy > 3:
                sig, desc = "EXPANDING", f"Industrial production +{yoy}% YoY. Economy expanding."
            elif yoy > 0:
                sig, desc = "SLOW", f"Industrial production +{yoy}% YoY. Modest growth."
            elif yoy > -3:
                sig, desc = "STALLING", f"Industrial production {yoy}% YoY. Economy stalling."
            else:
                sig, desc = "CONTRACTING", f"Industrial production {yoy}% YoY. Recessionary signal."
        else:
            sig, desc = "UNKNOWN", f"Industrial production index at {val:.1f}."

        indpro = {
            "value": round(val, 1),
            "yoy_pct": yoy,
            "signal": sig,
            "description": desc,
            "history": hist,
        }
    else:
        indpro = {"value": None, "yoy_pct": None, "signal": "UNKNOWN", "description": "Could not fetch data.", "history": []}

    result = {"consumer_sentiment": umich, "industrial_production": indpro}
    _cache["sent"] = result
    return result

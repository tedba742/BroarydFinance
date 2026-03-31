"""
DXY Dollar Index — via Yahoo Finance DX-Y.NYB.
Strong dollar = tight global conditions.
"""
import httpx
from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)


def _pct(current: float | None, ref: float | None) -> float | None:
    if current is None or ref is None or ref == 0:
        return None
    return round((current - ref) / ref * 100, 2)


def _close_n_ago(closes: list[float], n: int) -> float | None:
    if len(closes) <= n:
        return closes[0] if closes else None
    return closes[-(n + 1)]


async def get_dxy() -> dict:
    """Get DXY dollar index with changes and history."""
    if "dxy" in _cache:
        return _cache["dxy"]

    url = "https://query1.finance.yahoo.com/v8/finance/chart/DX-Y.NYB?range=6mo&interval=1d"
    try:
        async with httpx.AsyncClient(headers=YAHOO_HEADERS, timeout=10.0) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return {"level": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch DXY data."}
            data = r.json()
            result = data["chart"]["result"][0]
            price = result["meta"]["regularMarketPrice"]
            closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            closes = [x for x in closes if x is not None]
    except Exception:
        return {"level": None, "signal": "UNKNOWN", "history": [], "description": "Could not fetch DXY data."}

    prev = closes[-2] if len(closes) >= 2 else None

    # Signal
    if price > 108:
        signal = "STRONG"
        desc = f"DXY at {price:.1f} — strong dollar. Tightens global liquidity, pressures EM and commodities."
    elif price > 100:
        signal = "NEUTRAL"
        desc = f"DXY at {price:.1f} — neutral range."
    elif price > 95:
        signal = "WEAK"
        desc = f"DXY at {price:.1f} — weak dollar. Eases global conditions, bullish for risk assets."
    else:
        signal = "VERY_WEAK"
        desc = f"DXY at {price:.1f} — very weak dollar. Maximum liquidity tailwind."

    out = {
        "level": round(price, 2),
        "change_1d": _pct(price, prev),
        "change_1w": _pct(price, _close_n_ago(closes, 5)),
        "change_1m": _pct(price, _close_n_ago(closes, 21)),
        "change_3m": _pct(price, _close_n_ago(closes, 63)),
        "signal": signal,
        "history": [round(x, 2) for x in closes[-60:]],
        "description": desc,
    }
    _cache["dxy"] = out
    return out

"""
Commodity Monitor — Copper/Gold ratio + Oil prices via Yahoo Finance.
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)

SYMBOLS = {
    "copper": "HG=F",
    "gold": "GC=F",
    "wti": "CL=F",
    "brent": "BZ=F",
}


async def _fetch_yahoo(symbol: str, client: httpx.AsyncClient) -> dict:
    """Fetch commodity from Yahoo Finance chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=3mo&interval=1d"
    try:
        r = await client.get(url, timeout=10.0)
        if r.status_code != 200:
            return {}
        data = r.json()
        result = data["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [c for c in closes if c is not None]
        return {"price": price, "closes": closes}
    except Exception:
        return {}


def _pct(current: float | None, ref: float | None) -> float | None:
    if current is None or ref is None or ref == 0:
        return None
    return round((current - ref) / ref * 100, 2)


def _close_n_ago(closes: list[float], n: int) -> float | None:
    if len(closes) <= n:
        return closes[0] if closes else None
    return closes[-(n + 1)]


async def get_commodities() -> dict:
    """Get copper/gold ratio and oil prices."""
    if "comm" in _cache:
        return _cache["comm"]

    async with httpx.AsyncClient(headers=YAHOO_HEADERS) as c:
        results = await asyncio.gather(*[_fetch_yahoo(sym, c) for sym in SYMBOLS.values()])

    data = dict(zip(SYMBOLS.keys(), results))

    copper_price = data["copper"].get("price")
    gold_price = data["gold"].get("price")

    # Copper/Gold ratio (multiply by 1000 for readable number)
    cg_ratio = None
    cg_signal = "UNKNOWN"
    if copper_price and gold_price and gold_price > 0:
        cg_ratio = round(copper_price / gold_price * 1000, 2)
        # Thresholds based on 2020-2026 range (~0.8 to ~2.5)
        if cg_ratio > 1.8:
            cg_signal = "RISK_ON"
        elif cg_ratio > 1.2:
            cg_signal = "NEUTRAL"
        else:
            cg_signal = "RISK_OFF"

    # Oil data
    def _oil_info(key: str) -> dict:
        d = data.get(key, {})
        price = d.get("price")
        closes = d.get("closes", [])
        prev = closes[-2] if len(closes) >= 2 else None
        return {
            "price": round(price, 2) if price else None,
            "change_1d": _pct(price, prev),
            "change_1w": _pct(price, _close_n_ago(closes, 5)),
            "change_1m": _pct(price, _close_n_ago(closes, 21)),
        }

    result = {
        "copper_gold_ratio": cg_ratio,
        "cg_signal": cg_signal,
        "copper_price": round(copper_price, 2) if copper_price else None,
        "gold_price": round(gold_price, 2) if gold_price else None,
        "wti": _oil_info("wti"),
        "brent": _oil_info("brent"),
    }
    _cache["comm"] = result
    return result

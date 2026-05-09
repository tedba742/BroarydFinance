"""
VIX Term Structure — Spot VIX vs forward VIX (9D, 3M, 6M, 1Y).
Contango (spot < 3M) = complacency. Backwardation (spot > 3M) = fear/crisis.
Howard Marks: "Risk is highest when the perception of risk is lowest."
"""
import asyncio

import httpx
from cachetools import TTLCache

from config import settings
from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_cache: TTLCache = TTLCache(maxsize=2, ttl=settings.cache_ttl_quotes)

SYMBOLS = {
    "spot": "^VIX",
    "vix_9d": "^VIX9D",
    "vix_3m": "^VIX3M",
    "vix_6m": "^VIX6M",
    "vix_1y": "^VIX1Y",
}


async def _fetch(symbol: str, client: httpx.AsyncClient) -> dict | None:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=6mo&interval=1d"
    try:
        r = await client.get(url, timeout=10.0)
        if r.status_code != 200:
            return None
        result = r.json()["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [c for c in closes if c is not None]
        return {"price": price, "closes": closes}
    except Exception:
        return None


async def get_vix_term_structure() -> dict:
    if "data" in _cache:
        return _cache["data"]

    async with httpx.AsyncClient(headers=YAHOO_HEADERS) as client:
        results = await asyncio.gather(*[_fetch(sym, client) for sym in SYMBOLS.values()])

    raw = dict(zip(SYMBOLS.keys(), results))

    def price(key: str) -> float | None:
        return raw[key]["price"] if raw[key] else None

    spot = price("spot")
    vix_9d = price("vix_9d")
    vix_3m = price("vix_3m")
    vix_6m = price("vix_6m")
    vix_1y = price("vix_1y")

    # Spot / 3M ratio — the key term structure metric
    ratio_3m = round(spot / vix_3m, 3) if spot and vix_3m else None

    if ratio_3m is not None:
        if ratio_3m > 1.1:
            structure = "BACKWARDATION"
        elif ratio_3m > 0.95:
            structure = "FLAT"
        else:
            structure = "CONTANGO"
    else:
        structure = "UNKNOWN"

    # VIX percentile from 6-month history
    spot_closes = raw["spot"]["closes"] if raw["spot"] else []
    if spot and spot_closes:
        below = sum(1 for c in spot_closes if c <= spot)
        percentile = round(below / len(spot_closes) * 100, 1)
    else:
        percentile = None

    # Curve for chart
    curve = []
    for label, key in [("9D", "vix_9d"), ("Spot", "spot"), ("3M", "vix_3m"), ("6M", "vix_6m"), ("1Y", "vix_1y")]:
        v = price(key)
        curve.append({"tenor": label, "value": round(v, 2) if v else None})

    # Spot history for sparkline
    spot_history = [round(c, 2) for c in spot_closes[-60:]]

    if structure == "BACKWARDATION":
        desc = "VIX in backwardation — market prices more fear NOW than in the future. Crisis signal. Marks: 'When others are fearful, be greedy.'"
    elif structure == "CONTANGO":
        desc = "VIX in contango — complacency reigns, calm waters expected. Marks: 'Risk is highest when the perception of risk is lowest.'"
    else:
        desc = "VIX term structure is flat — transitional phase, direction uncertain."

    result = {
        "spot": round(spot, 2) if spot else None,
        "vix_9d": round(vix_9d, 2) if vix_9d else None,
        "vix_3m": round(vix_3m, 2) if vix_3m else None,
        "vix_6m": round(vix_6m, 2) if vix_6m else None,
        "vix_1y": round(vix_1y, 2) if vix_1y else None,
        "ratio_spot_3m": ratio_3m,
        "structure": structure,
        "percentile": percentile,
        "curve": curve,
        "spot_history": spot_history,
        "description": desc,
    }
    _cache["data"] = result
    return result

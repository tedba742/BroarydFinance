"""
Currency dashboard — FX rates via Yahoo Finance chart API.
No API key required.
"""
import asyncio

import httpx

from config import settings
from services._cache import cached
from services._http import YAHOO_HEADERS, get_client

FX_PAIRS = [
    {"pair": "EUR/USD", "yahoo": "EURUSD=X", "flag": "🇪🇺"},
    {"pair": "GBP/USD", "yahoo": "GBPUSD=X", "flag": "🇬🇧"},
    {"pair": "USD/SEK", "yahoo": "USDSEK=X", "flag": "🇸🇪"},
    {"pair": "USD/JPY", "yahoo": "USDJPY=X", "flag": "🇯🇵"},
    {"pair": "USD/CAD", "yahoo": "USDCAD=X", "flag": "🇨🇦"},
]


async def _fetch_fx(yahoo_symbol: str, client: httpx.AsyncClient) -> dict:
    """Fetch FX pair from Yahoo Finance chart API."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo_symbol}?range=1mo&interval=1d"
    try:
        r = await client.get(url)
        if r.status_code != 200:
            return {}
        data = r.json()
        result = data["chart"]["result"][0]
        price = result["meta"]["regularMarketPrice"]
        closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
        closes = [c for c in closes if c is not None]
        return {"rate": price, "closes": closes}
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


@cached(ttl=settings.cache_ttl_quotes, maxsize=4)
async def get_all_currencies() -> list[dict]:
    """Fetch all FX pairs with 1D/1W/1M changes."""
    async with get_client(headers=YAHOO_HEADERS, timeout=settings.http_timeout_fast) as client:
        raw = await asyncio.gather(*[_fetch_fx(p["yahoo"], client) for p in FX_PAIRS])

    results = []
    for cfg, d in zip(FX_PAIRS, raw):
        rate = d.get("rate")
        closes = d.get("closes", [])
        prev = closes[-2] if len(closes) >= 2 else None
        week_ref = _close_n_ago(closes, 5)
        month_ref = closes[0] if closes else None

        results.append({
            "pair": cfg["pair"],
            "flag": cfg["flag"],
            "rate": round(rate, 4) if rate else None,
            "change_1d": _pct(rate, prev),
            "change_1w": _pct(rate, week_ref),
            "change_1m": _pct(rate, month_ref),
        })

    return results

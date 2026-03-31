"""
Buffett Indicator — Total US Market Cap / GDP.

Sources:
  - Wilshire 5000 (proxy for total market cap): Yahoo Finance chart API
  - US GDP (quarterly): FRED CSV endpoint (no API key)
"""
import io
from datetime import datetime

import httpx
from cachetools import TTLCache

from services.yahoo_limiter import HEADERS as YAHOO_HEADERS

_gdp_cache: TTLCache = TTLCache(maxsize=4, ttl=43200)  # 12 hours
_wilshire_cache: TTLCache = TTLCache(maxsize=4, ttl=900)  # 15 min

# Wilshire 5000 index level to market cap conversion
# As of 2024-2025, Wilshire 5000 level ~65000 ≈ $55T market cap
# Scaling factor: ~0.85 billion per index point (approximate)
WILSHIRE_TO_MCAP_FACTOR = 0.85  # billions per index point


async def _fetch_wilshire() -> dict:
    """Fetch Wilshire 5000 current level and YTD history."""
    if "wilshire" in _wilshire_cache:
        return _wilshire_cache["wilshire"]

    url = "https://query1.finance.yahoo.com/v8/finance/chart/%5EW5000?range=ytd&interval=1d"
    try:
        async with httpx.AsyncClient(headers=YAHOO_HEADERS, timeout=10.0) as c:
            r = await c.get(url)
            if r.status_code != 200:
                return {}
            data = r.json()
            result = data["chart"]["result"][0]
            price = result["meta"]["regularMarketPrice"]
            closes = result.get("indicators", {}).get("quote", [{}])[0].get("close", [])
            closes = [x for x in closes if x is not None]
            _wilshire_cache["wilshire"] = {"level": price, "closes": closes}
            return _wilshire_cache["wilshire"]
    except Exception:
        return {}


async def _fetch_gdp() -> float | None:
    """Fetch latest US GDP from FRED CSV (quarterly, billions)."""
    if "gdp" in _gdp_cache:
        return _gdp_cache["gdp"]

    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=GDP"
    try:
        async with httpx.AsyncClient(headers=YAHOO_HEADERS, timeout=15.0) as c:
            r = await c.get(url)
            if r.status_code != 200 or "observation_date" not in r.text[:100]:
                return None
            # Parse CSV — last non-empty line
            lines = r.text.strip().split("\n")
            for line in reversed(lines):
                parts = line.split(",")
                if len(parts) == 2 and parts[1].strip() != ".":
                    try:
                        gdp = float(parts[1])
                        _gdp_cache["gdp"] = gdp
                        return gdp
                    except ValueError:
                        continue
    except Exception:
        pass
    return None


async def get_buffett_indicator() -> dict:
    """Calculate Buffett Indicator: total market cap / GDP."""
    wilshire_data = await _fetch_wilshire()
    gdp = await _fetch_gdp()

    level = wilshire_data.get("level")
    if not level or not gdp:
        return {
            "ratio": None,
            "signal": "UNKNOWN",
            "wilshire_level": level,
            "market_cap_t": None,
            "gdp_t": round(gdp / 1000, 2) if gdp else None,
            "description": "Data unavailable",
        }

    market_cap_b = level * WILSHIRE_TO_MCAP_FACTOR
    ratio = round(market_cap_b / gdp * 100, 1)  # as percentage

    # Signal thresholds (Buffett Indicator as % of GDP)
    if ratio > 180:
        signal = "STRONGLY_OVERVALUED"
        desc = "Significantly above historical norms. Buffett would urge extreme caution."
    elif ratio > 140:
        signal = "OVERVALUED"
        desc = "Above historical average. Expected future returns are lower."
    elif ratio > 100:
        signal = "FAIR"
        desc = "Near historical average. Market is fairly valued."
    elif ratio > 70:
        signal = "UNDERVALUED"
        desc = "Below average. Historically a good entry point."
    else:
        signal = "STRONGLY_UNDERVALUED"
        desc = "Rare territory. Buffett would be buying aggressively."

    return {
        "ratio": ratio,
        "signal": signal,
        "wilshire_level": round(level, 0),
        "market_cap_t": round(market_cap_b / 1000, 2),
        "gdp_t": round(gdp / 1000, 2),
        "description": desc,
    }

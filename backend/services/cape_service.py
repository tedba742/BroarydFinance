"""
Shiller CAPE Ratio — cyclically adjusted P/E for S&P 500.
Scraped from multpl.com (canonical source).
"""
import re

import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_fundamentals)

HEADERS = {"User-Agent": "Mozilla/5.0"}
HISTORICAL_MEAN = 17.1  # Long-run Shiller CAPE average


async def get_cape() -> dict:
    """Get current Shiller CAPE ratio with signal."""
    if "cape" in _cache:
        return _cache["cape"]

    ratio = None
    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=10.0) as c:
            r = await c.get("https://www.multpl.com/shiller-pe")
            if r.status_code == 200:
                # Value appears in meta description: "Current Shiller PE Ratio is 36.65"
                m = re.search(r"Current Shiller PE Ratio is ([\d.]+)", r.text)
                if m:
                    ratio = float(m.group(1))
    except Exception:
        pass

    if ratio is None:
        return {
            "ratio": None,
            "signal": "UNKNOWN",
            "mean": HISTORICAL_MEAN,
            "description": "Could not fetch CAPE data.",
        }

    if ratio < 15:
        signal, desc = "CHEAP", f"CAPE at {ratio:.1f} — well below historical mean of {HISTORICAL_MEAN}. Stocks are historically cheap."
    elif ratio < 25:
        signal, desc = "FAIR", f"CAPE at {ratio:.1f} — near historical norms. Fair valuation."
    elif ratio < 35:
        signal, desc = "EXPENSIVE", f"CAPE at {ratio:.1f} — elevated. Expect lower future returns."
    else:
        signal, desc = "BUBBLE", f"CAPE at {ratio:.1f} — extreme. Historically precedes major corrections."

    result = {
        "ratio": round(ratio, 1),
        "signal": signal,
        "mean": HISTORICAL_MEAN,
        "description": desc,
    }
    _cache["cape"] = result
    return result

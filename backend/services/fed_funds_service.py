"""
Fed Funds Rate — daily effective federal funds rate from FRED DFF series.
"""
import httpx
from cachetools import TTLCache

from config import settings

_cache: TTLCache = TTLCache(maxsize=4, ttl=settings.cache_ttl_quotes)

HEADERS = {"User-Agent": "Mozilla/5.0"}
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF"


async def get_fed_funds() -> dict:
    """Get current fed funds rate with recent history."""
    if "ff" in _cache:
        return _cache["ff"]

    try:
        async with httpx.AsyncClient(headers=HEADERS, timeout=15.0) as c:
            r = await c.get(FRED_URL)
            if r.status_code != 200:
                return {"rate": None, "history": [], "description": "Could not fetch fed funds data."}

            rows = []
            for line in r.text.strip().split("\n")[1:]:
                parts = line.split(",")
                if len(parts) == 2 and parts[1].strip() not in (".", ""):
                    try:
                        rows.append({"date": parts[0].strip(), "value": float(parts[1].strip())})
                    except ValueError:
                        continue
    except Exception:
        return {"rate": None, "history": [], "description": "Could not fetch fed funds data."}

    if not rows:
        return {"rate": None, "history": [], "description": "No fed funds data available."}

    current = rows[-1]["value"]
    history = [r["value"] for r in rows[-60:]]  # Last 60 trading days

    # Determine trend
    if len(rows) >= 30:
        prev = rows[-30]["value"]
        if current > prev + 0.1:
            trend = "HIKING"
            desc = f"Fed funds rate at {current:.2f}%. Rate hiking cycle."
        elif current < prev - 0.1:
            trend = "CUTTING"
            desc = f"Fed funds rate at {current:.2f}%. Rate cutting cycle — bullish for risk assets."
        else:
            trend = "HOLD"
            desc = f"Fed funds rate at {current:.2f}%. Holding steady."
    else:
        trend = "UNKNOWN"
        desc = f"Fed funds rate at {current:.2f}%."

    result = {
        "rate": round(current, 2),
        "trend": trend,
        "history": [round(v, 2) for v in history],
        "description": desc,
    }
    _cache["ff"] = result
    return result
